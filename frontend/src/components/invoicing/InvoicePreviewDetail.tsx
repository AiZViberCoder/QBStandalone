import React, { useState, useEffect } from 'react';
import { 
  PencilIcon, 
  CheckIcon, 
  XMarkIcon, 
  ClockIcon,
  ExclamationTriangleIcon,
  DocumentTextIcon,
  CurrencyDollarIcon,
  CalendarIcon,
  UserIcon,
  PlusIcon,
  TrashIcon
} from '@heroicons/react/24/outline';

// Types based on backend API models
interface LineItem {
  id?: string;
  description: string;
  quantity: number;
  rate: number;
  amount: number;
  metadata?: Record<string, any>;
}

interface CalculationDetails {
  subtotal: number;
  discount_amount: number;
  tax_amount: number;
  total_amount: number;
  applied_rules: Array<{
    rule_name: string;
    rule_type: string;
    applied_amount: number;
    description: string;
  }>;
  line_item_breakdown: Array<{
    description: string;
    base_amount: number;
    adjustments: Array<{
      type: string;
      amount: number;
      reason: string;
    }>;
    final_amount: number;
  }>;
}

interface AppliedPolicy {
  policy_id: string;
  policy_name: string;
  policy_type: string;
  rules_applied: string[];
  total_impact: number;
  description: string;
}

interface ApprovalWorkflowStatus {
  has_workflow: boolean;
  status?: 'pending' | 'approved' | 'rejected' | 'escalated';
  current_step?: number;
  current_level?: string;
  current_approver_role?: string;
  approval_history: Array<{
    action: string;
    user_id: string;
    approver_role: string;
    notes?: string;
    created_at: string;
  }>;
  escalations: Array<{
    escalated_by: string;
    escalation_reason: string;
    target_role: string;
    created_at: string;
  }>;
  submitted_by?: string;
  submitted_at?: string;
}

interface InvoicePreview {
  preview_id: string;
  invoice_number: string;
  client_id: string;
  invoice_date: string;
  due_date: string;
  status: 'draft' | 'pending_approval' | 'approved' | 'rejected' | 'cancelled' | 'generated';
  line_items: LineItem[];
  subtotal: number;
  discount_amount: number;
  tax_amount: number;
  total_amount: number;
  currency: string;
  notes?: string;
  calculation_details?: CalculationDetails;
  applied_policy?: AppliedPolicy;
  metadata?: Record<string, any>;
  created_at: string;
  updated_at: string;
}

interface InvoicePreviewDetailProps {
  previewId: string;
  onUpdate?: (preview: InvoicePreview) => void;
  onApprovalAction?: (action: 'approve' | 'reject' | 'escalate', previewId: string) => void;
  currentUserRole?: string;
  canEdit?: boolean;
  canApprove?: boolean;
}

const InvoicePreviewDetail: React.FC<InvoicePreviewDetailProps> = ({
  previewId,
  onUpdate,
  onApprovalAction,
  currentUserRole = 'user',
  canEdit = true,
  canApprove = false
}) => {
  const [preview, setPreview] = useState<InvoicePreview | null>(null);
  const [workflowStatus, setWorkflowStatus] = useState<ApprovalWorkflowStatus | null>(null);
  const [isEditMode, setIsEditMode] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedSections, setExpandedSections] = useState({
    lineItems: true,
    calculations: false,
    policy: false,
    workflow: true,
    history: false
  });

  // Form state for editing
  const [editedPreview, setEditedPreview] = useState<Partial<InvoicePreview>>({});
  const [editedLineItems, setEditedLineItems] = useState<LineItem[]>([]);

  useEffect(() => {
    loadPreviewData();
  }, [previewId]);

  const loadPreviewData = async () => {
    try {
      setIsLoading(true);
      setError(null);

      // Load preview data
      const previewResponse = await fetch(`/api/invoicing/preview/${previewId}`);
      if (!previewResponse.ok) {
        throw new Error('Failed to load invoice preview');
      }
      const previewData = await previewResponse.json();
      setPreview(previewData);
      setEditedPreview(previewData);
      setEditedLineItems([...previewData.line_items]);

      // Load workflow status
      try {
        const workflowResponse = await fetch(`/api/invoicing/approval/${previewId}/status`);
        if (workflowResponse.ok) {
          const workflowData = await workflowResponse.json();
          setWorkflowStatus(workflowData);
        }
      } catch (workflowError) {
        console.warn('Failed to load workflow status:', workflowError);
      }

    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load preview data');
    } finally {
      setIsLoading(false);
    }
  };

  const handleEdit = () => {
    setIsEditMode(true);
    setEditedPreview({ ...preview });
    setEditedLineItems([...preview!.line_items]);
  };

  const handleCancelEdit = () => {
    setIsEditMode(false);
    setEditedPreview({ ...preview });
    setEditedLineItems([...preview!.line_items]);
  };

  const handleSave = async () => {
    if (!preview) return;

    try {
      setIsSaving(true);
      setError(null);

      const modifications = {
        line_items: editedLineItems,
        notes: editedPreview.notes
      };

      const response = await fetch(`/api/invoicing/preview/${previewId}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(modifications),
      });

      if (!response.ok) {
        throw new Error('Failed to save changes');
      }

      const updatedPreview = await response.json();
      setPreview(updatedPreview);
      setIsEditMode(false);
      onUpdate?.(updatedPreview);

    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save changes');
    } finally {
      setIsSaving(false);
    }
  };

  const handleLineItemChange = (index: number, field: keyof LineItem, value: string | number) => {
    const updatedItems = [...editedLineItems];
    const item = { ...updatedItems[index] };
    
    if (field === 'quantity' || field === 'rate') {
      item[field] = Number(value);
      item.amount = item.quantity * item.rate;
    } else {
      (item as any)[field] = value;
    }
    
    updatedItems[index] = item;
    setEditedLineItems(updatedItems);
    
    // Recalculate totals
    const subtotal = updatedItems.reduce((sum, item) => sum + item.amount, 0);
    setEditedPreview(prev => ({
      ...prev,
      subtotal,
      total_amount: subtotal - (prev?.discount_amount || 0) + (prev?.tax_amount || 0)
    }));
  };

  const handleAddLineItem = () => {
    const newItem: LineItem = {
      description: '',
      quantity: 1,
      rate: 0,
      amount: 0
    };
    setEditedLineItems([...editedLineItems, newItem]);
  };

  const handleRemoveLineItem = (index: number) => {
    const updatedItems = editedLineItems.filter((_, i) => i !== index);
    setEditedLineItems(updatedItems);
    
    // Recalculate totals
    const subtotal = updatedItems.reduce((sum, item) => sum + item.amount, 0);
    setEditedPreview(prev => ({
      ...prev,
      subtotal,
      total_amount: subtotal - (prev?.discount_amount || 0) + (prev?.tax_amount || 0)
    }));
  };

  const handleApprovalAction = async (action: 'approve' | 'reject' | 'escalate') => {
    if (!preview) return;

    try {
      setError(null);
      
      const endpoint = `/api/invoicing/approval/${previewId}/${action}`;
      const body = {
        approved_by: currentUserRole,
        approver_role: currentUserRole,
        notes: action === 'escalate' ? 'Escalated for review' : undefined
      };

      const response = await fetch(endpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      });

      if (!response.ok) {
        throw new Error(`Failed to ${action} invoice`);
      }

      // Reload workflow status
      await loadPreviewData();
      onApprovalAction?.(action, previewId);

    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to ${action} invoice`);
    }
  };

  const toggleSection = (section: keyof typeof expandedSections) => {
    setExpandedSections(prev => ({
      ...prev,
      [section]: !prev[section]
    }));
  };

  const formatCurrency = (amount: number, currency: string = 'USD') => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: currency
    }).format(amount);
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric'
    });
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'draft': return 'bg-gray-100 text-gray-800';
      case 'pending_approval': return 'bg-yellow-100 text-yellow-800';
      case 'approved': return 'bg-green-100 text-green-800';
      case 'rejected': return 'bg-red-100 text-red-800';
      case 'cancelled': return 'bg-gray-100 text-gray-800';
      case 'generated': return 'bg-blue-100 text-blue-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center p-8">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
        <span className="ml-2 text-gray-600">Loading invoice preview...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-md p-4">
        <div className="flex">
          <ExclamationTriangleIcon className="h-5 w-5 text-red-400" />
          <div className="ml-3">
            <h3 className="text-sm font-medium text-red-800">Error</h3>
            <p className="mt-1 text-sm text-red-700">{error}</p>
            <button
              onClick={loadPreviewData}
              className="mt-2 text-sm text-red-600 hover:text-red-500 underline"
            >
              Try again
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (!preview) {
    return (
      <div className="text-center p-8">
        <DocumentTextIcon className="mx-auto h-12 w-12 text-gray-400" />
        <h3 className="mt-2 text-sm font-medium text-gray-900">Invoice preview not found</h3>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      {/* Header */}
      <div className="bg-white shadow rounded-lg p-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">
              Invoice {preview.invoice_number}
            </h1>
            <div className="mt-2 flex items-center space-x-4 text-sm text-gray-600">
              <div className="flex items-center">
                <UserIcon className="h-4 w-4 mr-1" />
                Client: {preview.client_id}
              </div>
              <div className="flex items-center">
                <CalendarIcon className="h-4 w-4 mr-1" />
                {formatDate(preview.invoice_date)}
              </div>
              <div className="flex items-center">
                <CurrencyDollarIcon className="h-4 w-4 mr-1" />
                {formatCurrency(preview.total_amount, preview.currency)}
              </div>
            </div>
          </div>
          <div className="flex items-center space-x-3">
            <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getStatusColor(preview.status)}`}>
              {preview.status.replace('_', ' ').toUpperCase()}
            </span>
            {canEdit && preview.status === 'draft' && (
              <div className="flex space-x-2">
                {!isEditMode ? (
                  <button
                    onClick={handleEdit}
                    className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                  >
                    <PencilIcon className="h-4 w-4 mr-1" />
                    Edit
                  </button>
                ) : (
                  <>
                    <button
                      onClick={handleSave}
                      disabled={isSaving}
                      className="inline-flex items-center px-3 py-2 border border-transparent text-sm leading-4 font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700 disabled:opacity-50"
                    >
                      <CheckIcon className="h-4 w-4 mr-1" />
                      {isSaving ? 'Saving...' : 'Save'}
                    </button>
                    <button
                      onClick={handleCancelEdit}
                      className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                    >
                      <XMarkIcon className="h-4 w-4 mr-1" />
                      Cancel
                    </button>
                  </>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Line Items */}
      <div className="bg-white shadow rounded-lg">
        <div className="px-6 py-4 border-b border-gray-200">
          <button
            onClick={() => toggleSection('lineItems')}
            className="flex items-center justify-between w-full text-left"
          >
            <h2 className="text-lg font-medium text-gray-900">Line Items</h2>
            <span className="text-sm text-gray-500">
              {expandedSections.lineItems ? 'Collapse' : 'Expand'}
            </span>
          </button>
        </div>
        {expandedSections.lineItems && (
          <div className="p-6">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Description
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
                    {isEditMode && (
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Actions
                      </th>
                    )}
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-gray-200">
                  {(isEditMode ? editedLineItems : preview.line_items).map((item, index) => (
                    <tr key={index}>
                      <td className="px-6 py-4 whitespace-nowrap">
                        {isEditMode ? (
                          <input
                            type="text"
                            value={item.description}
                            onChange={(e) => handleLineItemChange(index, 'description', e.target.value)}
                            className="w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                          />
                        ) : (
                          <div className="text-sm text-gray-900">{item.description}</div>
                        )}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        {isEditMode ? (
                          <input
                            type="number"
                            value={item.quantity}
                            onChange={(e) => handleLineItemChange(index, 'quantity', e.target.value)}
                            className="w-20 border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                            min="0"
                            step="0.01"
                          />
                        ) : (
                          <div className="text-sm text-gray-900">{item.quantity}</div>
                        )}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        {isEditMode ? (
                          <input
                            type="number"
                            value={item.rate}
                            onChange={(e) => handleLineItemChange(index, 'rate', e.target.value)}
                            className="w-24 border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
                            min="0"
                            step="0.01"
                          />
                        ) : (
                          <div className="text-sm text-gray-900">{formatCurrency(item.rate, preview.currency)}</div>
                        )}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        <div className="text-sm font-medium text-gray-900">
                          {formatCurrency(item.amount, preview.currency)}
                        </div>
                      </td>
                      {isEditMode && (
                        <td className="px-6 py-4 whitespace-nowrap">
                          <button
                            onClick={() => handleRemoveLineItem(index)}
                            className="text-red-600 hover:text-red-900"
                          >
                            <TrashIcon className="h-4 w-4" />
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {isEditMode && (
              <div className="mt-4">
                <button
                  onClick={handleAddLineItem}
                  className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                >
                  <PlusIcon className="h-4 w-4 mr-1" />
                  Add Line Item
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Calculations */}
      <div className="bg-white shadow rounded-lg">
        <div className="px-6 py-4 border-b border-gray-200">
          <button
            onClick={() => toggleSection('calculations')}
            className="flex items-center justify-between w-full text-left"
          >
            <h2 className="text-lg font-medium text-gray-900">Calculations</h2>
            <span className="text-sm text-gray-500">
              {expandedSections.calculations ? 'Collapse' : 'Expand'}
            </span>
          </button>
        </div>
        {expandedSections.calculations && (
          <div className="p-6">
            <div className="grid grid-cols-2 gap-6">
              <div>
                <h3 className="text-sm font-medium text-gray-900 mb-3">Summary</h3>
                <dl className="space-y-2">
                  <div className="flex justify-between">
                    <dt className="text-sm text-gray-600">Subtotal:</dt>
                    <dd className="text-sm font-medium text-gray-900">
                      {formatCurrency(isEditMode ? editedPreview.subtotal || 0 : preview.subtotal, preview.currency)}
                    </dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-sm text-gray-600">Discount:</dt>
                    <dd className="text-sm font-medium text-gray-900">
                      -{formatCurrency(preview.discount_amount, preview.currency)}
                    </dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-sm text-gray-600">Tax:</dt>
                    <dd className="text-sm font-medium text-gray-900">
                      {formatCurrency(preview.tax_amount, preview.currency)}
                    </dd>
                  </div>
                  <div className="flex justify-between border-t pt-2">
                    <dt className="text-sm font-medium text-gray-900">Total:</dt>
                    <dd className="text-sm font-bold text-gray-900">
                      {formatCurrency(isEditMode ? editedPreview.total_amount || 0 : preview.total_amount, preview.currency)}
                    </dd>
                  </div>
                </dl>
              </div>
              {preview.calculation_details && (
                <div>
                  <h3 className="text-sm font-medium text-gray-900 mb-3">Applied Rules</h3>
                  <div className="space-y-2">
                    {preview.calculation_details.applied_rules?.map((rule, index) => (
                      <div key={index} className="text-xs bg-gray-50 p-2 rounded">
                        <div className="font-medium">{rule.rule_name}</div>
                        <div className="text-gray-600">{rule.description}</div>
                        <div className="font-medium text-green-600">
                          {formatCurrency(rule.applied_amount, preview.currency)}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Applied Policy */}
      {preview.applied_policy && (
        <div className="bg-white shadow rounded-lg">
          <div className="px-6 py-4 border-b border-gray-200">
            <button
              onClick={() => toggleSection('policy')}
              className="flex items-center justify-between w-full text-left"
            >
              <h2 className="text-lg font-medium text-gray-900">Applied Policy</h2>
              <span className="text-sm text-gray-500">
                {expandedSections.policy ? 'Collapse' : 'Expand'}
              </span>
            </button>
          </div>
          {expandedSections.policy && (
            <div className="p-6">
              <div className="bg-blue-50 p-4 rounded-md">
                <h3 className="text-sm font-medium text-blue-900">{preview.applied_policy.policy_name}</h3>
                <p className="text-sm text-blue-700 mt-1">{preview.applied_policy.description}</p>
                <div className="mt-2 text-xs text-blue-600">
                  Total Impact: {formatCurrency(preview.applied_policy.total_impact, preview.currency)}
                </div>
                <div className="mt-2">
                  <span className="text-xs text-blue-600">Rules Applied: </span>
                  <span className="text-xs text-blue-800">{preview.applied_policy.rules_applied.join(', ')}</span>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Approval Workflow */}
      {workflowStatus?.has_workflow && (
        <div className="bg-white shadow rounded-lg">
          <div className="px-6 py-4 border-b border-gray-200">
            <button
              onClick={() => toggleSection('workflow')}
              className="flex items-center justify-between w-full text-left"
            >
              <h2 className="text-lg font-medium text-gray-900">Approval Workflow</h2>
              <span className="text-sm text-gray-500">
                {expandedSections.workflow ? 'Collapse' : 'Expand'}
              </span>
            </button>
          </div>
          {expandedSections.workflow && (
            <div className="p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <div className="flex items-center space-x-2">
                    <ClockIcon className="h-5 w-5 text-gray-400" />
                    <span className="text-sm font-medium text-gray-900">
                      Current Status: {workflowStatus.status?.toUpperCase()}
                    </span>
                  </div>
                  {workflowStatus.current_level && (
                    <div className="text-sm text-gray-600 mt-1">
                      Level: {workflowStatus.current_level} | Role: {workflowStatus.current_approver_role}
                    </div>
                  )}
                </div>
                {canApprove && workflowStatus.status === 'pending' && workflowStatus.current_approver_role === currentUserRole && (
                  <div className="flex space-x-2">
                    <button
                      onClick={() => handleApprovalAction('approve')}
                      className="inline-flex items-center px-3 py-2 border border-transparent text-sm leading-4 font-medium rounded-md text-white bg-green-600 hover:bg-green-700"
                    >
                      <CheckIcon className="h-4 w-4 mr-1" />
                      Approve
                    </button>
                    <button
                      onClick={() => handleApprovalAction('reject')}
                      className="inline-flex items-center px-3 py-2 border border-transparent text-sm leading-4 font-medium rounded-md text-white bg-red-600 hover:bg-red-700"
                    >
                      <XMarkIcon className="h-4 w-4 mr-1" />
                      Reject
                    </button>
                    <button
                      onClick={() => handleApprovalAction('escalate')}
                      className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                    >
                      Escalate
                    </button>
                  </div>
                )}
              </div>
              
              {workflowStatus.approval_history.length > 0 && (
                <div>
                  <h3 className="text-sm font-medium text-gray-900 mb-3">Approval History</h3>
                  <div className="space-y-3">
                    {workflowStatus.approval_history.map((entry, index) => (
                      <div key={index} className="flex items-start space-x-3 text-sm">
                        <div className={`flex-shrink-0 w-2 h-2 rounded-full mt-2 ${
                          entry.action === 'approved' ? 'bg-green-400' :
                          entry.action === 'rejected' ? 'bg-red-400' :
                          'bg-yellow-400'
                        }`} />
                        <div className="flex-1">
                          <div className="flex items-center space-x-2">
                            <span className="font-medium text-gray-900">{entry.action.toUpperCase()}</span>
                            <span className="text-gray-600">by {entry.user_id} ({entry.approver_role})</span>
                            <span className="text-gray-400">{formatDate(entry.created_at)}</span>
                          </div>
                          {entry.notes && (
                            <p className="text-gray-600 mt-1">{entry.notes}</p>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Notes */}
      {(preview.notes || isEditMode) && (
        <div className="bg-white shadow rounded-lg p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-3">Notes</h2>
          {isEditMode ? (
            <textarea
              value={editedPreview.notes || ''}
              onChange={(e) => setEditedPreview(prev => ({ ...prev, notes: e.target.value }))}
              rows={3}
              className="w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500"
              placeholder="Add notes..."
            />
          ) : (
            <p className="text-sm text-gray-700">{preview.notes || 'No notes'}</p>
          )}
        </div>
      )}

      {/* Metadata */}
      <div className="bg-white shadow rounded-lg p-6">
        <h2 className="text-lg font-medium text-gray-900 mb-3">Metadata</h2>
        <dl className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <dt className="font-medium text-gray-900">Preview ID:</dt>
            <dd className="text-gray-600 font-mono">{preview.preview_id}</dd>
          </div>
          <div>
            <dt className="font-medium text-gray-900">Due Date:</dt>
            <dd className="text-gray-600">{formatDate(preview.due_date)}</dd>
          </div>
          <div>
            <dt className="font-medium text-gray-900">Created:</dt>
            <dd className="text-gray-600">{formatDate(preview.created_at)}</dd>
          </div>
          <div>
            <dt className="font-medium text-gray-900">Last Updated:</dt>
            <dd className="text-gray-600">{formatDate(preview.updated_at)}</dd>
          </div>
        </dl>
      </div>
    </div>
  );
};

export default InvoicePreviewDetail;