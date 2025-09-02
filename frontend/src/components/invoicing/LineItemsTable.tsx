import React, { useState, useCallback, useMemo } from 'react';
import { Trash2, Plus, Edit3, Check, X, Calculator } from 'lucide-react';

// TypeScript interfaces for line items
export interface LineItem {
  id: string;
  description: string;
  quantity: number;
  rate: number;
  amount: number;
  taxable?: boolean;
  category?: string;
  metadata?: Record<string, any>;
}

export interface LineItemsTableProps {
  lineItems: LineItem[];
  onLineItemsChange: (lineItems: LineItem[]) => void;
  currency?: string;
  readonly?: boolean;
  showTotals?: boolean;
  allowAdd?: boolean;
  allowEdit?: boolean;
  allowDelete?: boolean;
  className?: string;
}

interface EditingState {
  [key: string]: boolean;
}

interface EditingValues {
  [key: string]: Partial<LineItem>;
}

const LineItemsTable: React.FC<LineItemsTableProps> = ({
  lineItems,
  onLineItemsChange,
  currency = 'USD',
  readonly = false,
  showTotals = true,
  allowAdd = true,
  allowEdit = true,
  allowDelete = true,
  className = ''
}) => {
  const [editingState, setEditingState] = useState<EditingState>({});
  const [editingValues, setEditingValues] = useState<EditingValues>({});

  // Calculate totals
  const totals = useMemo(() => {
    const subtotal = lineItems.reduce((sum, item) => sum + item.amount, 0);
    const taxableAmount = lineItems
      .filter(item => item.taxable)
      .reduce((sum, item) => sum + item.amount, 0);
    
    return {
      subtotal,
      taxableAmount,
      itemCount: lineItems.length
    };
  }, [lineItems]);

  // Format currency
  const formatCurrency = useCallback((amount: number): string => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    }).format(amount);
  }, [currency]);

  // Generate new line item ID
  const generateId = useCallback((): string => {
    return `line_item_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  }, []);

  // Create new empty line item
  const createEmptyLineItem = useCallback((): LineItem => ({
    id: generateId(),
    description: '',
    quantity: 1,
    rate: 0,
    amount: 0,
    taxable: false,
    category: '',
    metadata: {}
  }), [generateId]);

  // Calculate amount from quantity and rate
  const calculateAmount = useCallback((quantity: number, rate: number): number => {
    return Math.round(quantity * rate * 100) / 100; // Round to 2 decimal places
  }, []);

  // Start editing a line item
  const startEditing = useCallback((itemId: string) => {
    if (readonly || !allowEdit) return;
    
    const item = lineItems.find(item => item.id === itemId);
    if (item) {
      setEditingState(prev => ({ ...prev, [itemId]: true }));
      setEditingValues(prev => ({ ...prev, [itemId]: { ...item } }));
    }
  }, [lineItems, readonly, allowEdit]);

  // Cancel editing
  const cancelEditing = useCallback((itemId: string) => {
    setEditingState(prev => {
      const newState = { ...prev };
      delete newState[itemId];
      return newState;
    });
    setEditingValues(prev => {
      const newValues = { ...prev };
      delete newValues[itemId];
      return newValues;
    });
  }, []);

  // Save edited line item
  const saveEditing = useCallback((itemId: string) => {
    const editedValues = editingValues[itemId];
    if (!editedValues) return;

    // Validate required fields
    if (!editedValues.description?.trim()) {
      alert('Description is required');
      return;
    }

    if (editedValues.quantity === undefined || editedValues.quantity <= 0) {
      alert('Quantity must be greater than 0');
      return;
    }

    if (editedValues.rate === undefined || editedValues.rate < 0) {
      alert('Rate must be non-negative');
      return;
    }

    // Calculate amount
    const quantity = editedValues.quantity || 0;
    const rate = editedValues.rate || 0;
    const amount = calculateAmount(quantity, rate);

    const updatedItem: LineItem = {
      ...editedValues,
      id: itemId,
      description: editedValues.description?.trim() || '',
      quantity,
      rate,
      amount,
      taxable: editedValues.taxable || false,
      category: editedValues.category || '',
      metadata: editedValues.metadata || {}
    } as LineItem;

    const updatedLineItems = lineItems.map(item =>
      item.id === itemId ? updatedItem : item
    );

    onLineItemsChange(updatedLineItems);
    cancelEditing(itemId);
  }, [editingValues, lineItems, onLineItemsChange, calculateAmount, cancelEditing]);

  // Update editing values
  const updateEditingValue = useCallback((itemId: string, field: keyof LineItem, value: any) => {
    setEditingValues(prev => ({
      ...prev,
      [itemId]: {
        ...prev[itemId],
        [field]: value
      }
    }));
  }, []);

  // Add new line item
  const addLineItem = useCallback(() => {
    if (readonly || !allowAdd) return;
    
    const newItem = createEmptyLineItem();
    const updatedLineItems = [...lineItems, newItem];
    onLineItemsChange(updatedLineItems);
    
    // Start editing the new item immediately
    setTimeout(() => {
      startEditing(newItem.id);
    }, 0);
  }, [lineItems, onLineItemsChange, createEmptyLineItem, startEditing, readonly, allowAdd]);

  // Delete line item
  const deleteLineItem = useCallback((itemId: string) => {
    if (readonly || !allowDelete) return;
    
    if (window.confirm('Are you sure you want to delete this line item?')) {
      const updatedLineItems = lineItems.filter(item => item.id !== itemId);
      onLineItemsChange(updatedLineItems);
      cancelEditing(itemId);
    }
  }, [lineItems, onLineItemsChange, cancelEditing, readonly, allowDelete]);

  // Handle quantity/rate change to auto-calculate amount
  const handleQuantityOrRateChange = useCallback((itemId: string, field: 'quantity' | 'rate', value: number) => {
    const currentValues = editingValues[itemId] || {};
    const quantity = field === 'quantity' ? value : (currentValues.quantity || 0);
    const rate = field === 'rate' ? value : (currentValues.rate || 0);
    const amount = calculateAmount(quantity, rate);

    setEditingValues(prev => ({
      ...prev,
      [itemId]: {
        ...prev[itemId],
        [field]: value,
        amount
      }
    }));
  }, [editingValues, calculateAmount]);

  // Render editable cell
  const renderEditableCell = useCallback((
    itemId: string,
    field: keyof LineItem,
    value: any,
    type: 'text' | 'number' | 'checkbox' = 'text',
    placeholder?: string
  ) => {
    const isEditing = editingState[itemId];
    const editValue = editingValues[itemId]?.[field] ?? value;

    if (!isEditing) {
      if (type === 'checkbox') {
        return (
          <span className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${
            value ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-800'
          }`}>
            {value ? 'Taxable' : 'Non-taxable'}
          </span>
        );
      }
      
      if (field === 'amount' || field === 'rate') {
        return <span className="font-medium">{formatCurrency(value)}</span>;
      }
      
      return <span>{value || '-'}</span>;
    }

    if (type === 'checkbox') {
      return (
        <label className="inline-flex items-center">
          <input
            type="checkbox"
            checked={editValue || false}
            onChange={(e) => updateEditingValue(itemId, field, e.target.checked)}
            className="rounded border-gray-300 text-blue-600 shadow-sm focus:border-blue-300 focus:ring focus:ring-blue-200 focus:ring-opacity-50"
          />
          <span className="ml-2 text-sm">Taxable</span>
        </label>
      );
    }

    return (
      <input
        type={type}
        value={editValue || ''}
        onChange={(e) => {
          const newValue = type === 'number' ? parseFloat(e.target.value) || 0 : e.target.value;
          if (field === 'quantity' || field === 'rate') {
            handleQuantityOrRateChange(itemId, field as 'quantity' | 'rate', newValue as number);
          } else {
            updateEditingValue(itemId, field, newValue);
          }
        }}
        placeholder={placeholder}
        step={type === 'number' ? '0.01' : undefined}
        min={type === 'number' ? '0' : undefined}
        className="w-full px-2 py-1 text-sm border border-gray-300 rounded focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
      />
    );
  }, [editingState, editingValues, updateEditingValue, handleQuantityOrRateChange, formatCurrency]);

  return (
    <div className={`bg-white rounded-lg shadow overflow-hidden ${className}`}>
      {/* Header */}
      <div className="px-6 py-4 border-b border-gray-200 bg-gray-50">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-medium text-gray-900 flex items-center">
            <Calculator className="w-5 h-5 mr-2" />
            Line Items
          </h3>
          {!readonly && allowAdd && (
            <button
              onClick={addLineItem}
              className="inline-flex items-center px-3 py-2 border border-transparent text-sm leading-4 font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 transition-colors duration-200"
            >
              <Plus className="w-4 h-4 mr-1" />
              Add Item
            </button>
          )}
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Description
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Category
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Quantity
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Rate
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Amount
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Taxable
              </th>
              {!readonly && (allowEdit || allowDelete) && (
                <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Actions
                </th>
              )}
            </tr>
          </thead>
          <tbody className="bg-white divide-y divide-gray-200">
            {lineItems.length === 0 ? (
              <tr>
                <td colSpan={readonly ? 6 : 7} className="px-6 py-8 text-center text-gray-500">
                  <div className="flex flex-col items-center">
                    <Calculator className="w-12 h-12 text-gray-300 mb-2" />
                    <p>No line items added yet</p>
                    {!readonly && allowAdd && (
                      <button
                        onClick={addLineItem}
                        className="mt-2 text-blue-600 hover:text-blue-800 text-sm font-medium"
                      >
                        Add your first line item
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ) : (
              lineItems.map((item, index) => {
                const isEditing = editingState[item.id];
                return (
                  <tr key={item.id} className={`${index % 2 === 0 ? 'bg-white' : 'bg-gray-50'} hover:bg-gray-100 transition-colors duration-150`}>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                      {renderEditableCell(item.id, 'description', item.description, 'text', 'Enter description...')}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                      {renderEditableCell(item.id, 'category', item.category, 'text', 'Category')}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                      {renderEditableCell(item.id, 'quantity', item.quantity, 'number')}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                      {renderEditableCell(item.id, 'rate', item.rate, 'number')}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900 font-medium">
                      {formatCurrency(isEditing ? (editingValues[item.id]?.amount || 0) : item.amount)}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                      {renderEditableCell(item.id, 'taxable', item.taxable, 'checkbox')}
                    </td>
                    {!readonly && (allowEdit || allowDelete) && (
                      <td className="px-6 py-4 whitespace-nowrap text-right text-sm font-medium">
                        <div className="flex items-center justify-end space-x-2">
                          {isEditing ? (
                            <>
                              <button
                                onClick={() => saveEditing(item.id)}
                                className="text-green-600 hover:text-green-900 p-1 rounded hover:bg-green-100 transition-colors duration-200"
                                title="Save changes"
                              >
                                <Check className="w-4 h-4" />
                              </button>
                              <button
                                onClick={() => cancelEditing(item.id)}
                                className="text-gray-600 hover:text-gray-900 p-1 rounded hover:bg-gray-100 transition-colors duration-200"
                                title="Cancel editing"
                              >
                                <X className="w-4 h-4" />
                              </button>
                            </>
                          ) : (
                            <>
                              {allowEdit && (
                                <button
                                  onClick={() => startEditing(item.id)}
                                  className="text-blue-600 hover:text-blue-900 p-1 rounded hover:bg-blue-100 transition-colors duration-200"
                                  title="Edit line item"
                                >
                                  <Edit3 className="w-4 h-4" />
                                </button>
                              )}
                              {allowDelete && (
                                <button
                                  onClick={() => deleteLineItem(item.id)}
                                  className="text-red-600 hover:text-red-900 p-1 rounded hover:bg-red-100 transition-colors duration-200"
                                  title="Delete line item"
                                >
                                  <Trash2 className="w-4 h-4" />
                                </button>
                              )}
                            </>
                          )}
                        </div>
                      </td>
                    )}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Totals */}
      {showTotals && lineItems.length > 0 && (
        <div className="px-6 py-4 border-t border-gray-200 bg-gray-50">
          <div className="flex justify-between items-center">
            <div className="text-sm text-gray-600">
              {totals.itemCount} item{totals.itemCount !== 1 ? 's' : ''}
              {totals.taxableAmount > 0 && (
                <span className="ml-4">
                  Taxable: {formatCurrency(totals.taxableAmount)}
                </span>
              )}
            </div>
            <div className="text-right">
              <div className="text-lg font-semibold text-gray-900">
                Subtotal: {formatCurrency(totals.subtotal)}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default LineItemsTable;