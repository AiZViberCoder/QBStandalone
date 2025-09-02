import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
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
  TrashIcon,
  ArrowLeftIcon,
  EyeIcon,
  PrinterIcon,
  ShareIcon,
  ChevronDownIcon,
  ChevronRightIcon
} from '@heroicons/react/24/outline';
import { CheckCircleIcon, XCircleIcon } from '@heroicons/react/24/solid';

import InvoicePreviewDetail from '../components/invoicing/InvoicePreviewDetail';
import ApprovalWorkflow from '../components/invoicing/ApprovalWorkflow';
import LoadingSpinner from '../components/common/LoadingSpinner';
import StatusBadge from '../components/common/StatusBadge';
import { 
  getCompleteInvoicePreview,
  modifyInvoicePreview,
  approveStep,
  rejectStep,
  escalateApproval,
  validatePreviewForQuickBooks
} from '../api/invoicing';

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
  preview_id: string;
  has_workflow: boolean;
  status?: 'pending' | 'approved' | 'rejected' | 'escalated';
  current_step?: number;
  current_level?: string;
  current_approver_role?: string;
  approval_history: Array<{
    step: number;
    level: string;
    approver_role: string;
    action: 'approved' | 'rejected' | 'escalated';
    approved_by?: string;
    rejected_by?: string;
    escalated_by?: string;
    notes?: string;
    timestamp: string;
  }>;
  escalations: Array<{
    escalated_by: string;
    escalation_reason: string;
    target_role?: string;
    timestamp: string;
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

interface ValidationResult {
  is_valid: boolean;
  errors: string[];
  warnings: string[];
  quickbooks_format?: Record<string, any>;
}

const InvoicePreviewDetailPage: React.FC = () => {
  const { previewId } = useParams<{ previewId: string }>();
  const navigate = useNavigate();

  // State management
  const [preview, setPreview] = useState<InvoicePreview | null>(null);
  const [workflowStatus, setWorkflowStatus] = useState<ApprovalWorkflowStatus | null>(null);
  const [calculationDetails, setCalculationDetails] = useState<CalculationDetails | null>(null);
  const [validation, setValidation] = useState<ValidationResult | null>(null);
  
  const [isEditMode, setIsEditMode] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isValidating, setIsValidating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  
  // UI state
  const [expandedSections, setExpandedSections] = useState({
    overview: true,
    lineItems: true,
    calculations: false,
    policy: false,
    workflow: true,
    validation: false,
    history: false
  });

  // Form state for editing
  const [editedPreview, setEditedPreview] = useState<Partial<InvoicePreview>>({});
  const [editedLineItems, setEditedLineItems] = useState<LineItem[]>([]);

  // User context (would typically come from auth context)
  const currentUserRole = 'manager'; // This would come from authentication context
  const currentUserId = 'current_user'; // This would come from authentication context

  useEffect(() => {
    if (previewId) {
      loadPreviewData();
    }
  }, [previewId]);

  const loadPreviewData = async () => {
    if (!previewId) return;

    try {
      setIsLoading(true);
      setError(null);

      const data = await getCompleteInvoicePreview(previewId);
      
      setPreview(data.preview);
      setWorkflowStatus(data.workflowStatus);
      setCalculationDetails(data.calculationDetails.calculation_details);
      
      // Initialize edit state
      setEditedPreview(data.preview);
      setEditedLineItems([...data.preview.line_items]);

    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load preview data');
    } finally {
      setIsLoading(false);
    }
  };

  const handleValidateForQuickBooks = async () => {
    if (!previewId) return;

    try {
      setIsValidating(true);
      const validationResult = await validatePreviewForQuickBooks(previewId);
      setValidation(validationResult);
      setExpandedSections(prev => ({ ...prev, validation: true }));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to validate preview');
    } finally {
      setIsValidating(false);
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
    if (!preview || !previewId) return;

    try {
      setIsSaving(true);
      setError(null);

      const modifications = {
        line_items: editedLineItems,
        notes: editedPreview.notes
      };

      const updatedPreview = await modifyInvoicePreview(
        previewId,
        modifications,
        currentUserId,
        'Manual modifications from detail page'
      );

      setPreview(updatedPreview);
      setIsEditMode(false);
      
      // Reload complete data to get updated calculations
      await loadPreviewData();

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

  const handleApprovalAction = async (action: 'approve' | 'reject' | 'escalate', notes?: string) => {
    if (!previewId) return;

    try {
      setError(null);
      
      const actionRequest = {
        approved_by: currentUserId,
        approver_role: currentUserRole,
        notes
      };

      switch (action) {
        case 'approve':
          await approveStep(previewId, actionRequest);
          break;
        case 'reject':
          await rejectStep(previewId, actionRequest);
          break;
        case 'escalate':
          await escalateApproval(previewId, {
            escalated_by: currentUserId,
            escalation_reason: notes || 'Escalated for review',
            target_role: undefined
          });
          break;
      }

      // Reload data to get updated workflow status
      await loadPreviewData();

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

  const formatDateTime = (dateString: string) => {
    return new Date(dateString).toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'draft': return 'bg-gray-100 text-gray-800 border-gray-200';
      case 'pending_approval': return 'bg-yellow-100 text-yellow-800 border-yellow-200';
      case 'approved': return 'bg-green-100 text-green-800 border-green-200';
      case 'rejected': return 'bg-red-100 text-red-800 border-red-200';
      case 'cancelled': return 'bg-gray-100 text-gray-800 border-gray-200';
      case 'generated': return 'bg-blue-100 text-blue-800 border-blue-200';
      default: return 'bg-gray-100 text-gray-800 border-gray-200';
    }
  };

  const canEdit = () => {
    return preview?.status === 'draft' || preview?.status === 'rejected';
  };

  const canApprove = () => {
    return workflowStatus?.status === 'pending' && 
           workflowStatus?.current_approver_role === currentUserRole;
  };

  if (isLoading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <LoadingSpinner size="large" />
        <span className="ml-3 text-lg text-gray-600">Loading invoice preview...</span>
      </div>
    );
  }

  if (error && !preview) {
    return (
      <div className="min-h-screen bg-gray-50 p-6">
        <div className="max-w-4xl mx-auto">
          <div className="bg-red-50 border border-red-200 rounded-md p-6">
            <div className="flex">
              <ExclamationTriangleIcon className="h-6 w-6 text-red-400" />
              <div className="ml-3">
                <h3 className="text-lg font-medium text-red-800">Error Loading Invoice</h3>
                <p className="mt-2 text-sm text-red-700">{error}</p>
                <div className="mt-4 flex space-x-3">
                  <button
                    onClick={loadPreviewData}
                    className="bg-red-100 px-4 py-2 text-sm font-medium text-red-800 rounded-md hover:bg-red-200"
                  >
                    Try Again
                  </button>
                  <button
                    onClick={() => navigate('/invoices')}
                    className="bg-white px-4 py-2 text-sm font-medium text-red-800 border border-red-300 rounded-md hover:bg-red-50"
                  >
                    Back to Invoices
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (!preview) {
    return (
      <div className="min-h-screen bg-gray-50 p-6">
        <div className="max-w-4xl mx-auto text-center py-12">
          <DocumentTextIcon className="mx-auto h-16 w-16 text-gray-400" />
          <h3 className="mt-4 text-lg font-medium text-gray-900">Invoice Preview Not Found</h3>
          <p className="mt-2 text-sm text-gray-500">
            The invoice preview you're looking for doesn't exist or has been removed.
          </p>
          <button
            onClick={() => navigate('/invoices')}
            className="mt-4 bg-blue-600 px-4 py-2 text-sm font-medium text-white rounded-md hover:bg-blue-700"
          >
            Back to Invoices
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <div className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center space-x-4">
              <button
                onClick={() => navigate('/invoices')}
                className="p-2 text-gray-400 hover:text-gray-600 rounded-md"
              >
                <ArrowLeftIcon className="h-5 w-5" />
              </button>
              <div>
                <h1 className="text-xl font-semibold text-gray-900">
                  Invoice {preview.invoice_number}
                </h1>
                <p className="text-sm text-gray-500">
                  Preview ID: {preview.preview_id}
                </p>
              </div>
            </div>
            
            <div className="flex items-center space-x-3">
              <StatusBadge 
                status={preview.status} 
                className={`px-3 py-1 rounded-full text-sm font-medium border ${getStatusColor(preview.status)}`}
              />
              
              {/* Action buttons */}
              <div className="flex space-x-2">
                <button
                  onClick={handleValidateForQuickBooks}
                  disabled={isValidating}
                  className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 disabled:opacity-50"
                >
                  <EyeIcon className="h-4 w-4 mr-1" />
                  {isValidating ? 'Validating...' : 'Validate'}
                </button>
                
                <button className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50">
                  <PrinterIcon className="h-4 w-4 mr-1" />
                  Print
                </button>
                
                <button className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50">
                  <ShareIcon className="h-4 w-4 mr-1" />
                  Share
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="bg-red-50 border-l-4 border-red-400 p-4 mx-4 mt-4 rounded-r-md">
          <div className="flex">
            <ExclamationTriangleIcon className="h-5 w-5 text-red-400" />
            <div className="ml-3">
              <p className="text-sm text-red-700">{error}</p>
              <button
                onClick={() => setError(null)}
                className="mt-1 text-sm text-red-600 hover:text-red-500 underline"
              >
                Dismiss
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          
          {/* Left Column - Main Content */}
          <div className="lg:col-span-2 space-y-6">
            
            {/* Overview Section */}
            <div className="bg-white shadow rounded-lg">
              <div className="px-6 py-4 border-b border-gray-200">
                <button
                  onClick={() => toggleSection('overview')}
                  className="flex items-center justify-between w-full text-left"
                >
                  <h2 className="text-lg font-medium text-gray-900">Invoice Overview</h2>
                  {expandedSections.overview ? (
                    <ChevronDownIcon className="h-5 w-5 text-gray-400" />
                  ) : (
                    <ChevronRightIcon className="h-5 w-5 text-gray-400" />
                  )}
                </button>
              </div>
              
              {expandedSections.overview && (
                <div className="p-6">
                  <div className="grid grid-cols-2 gap-6">
                    <div>
                      <dl className="space-y-3">
                        <div>
                          <dt className="text-sm font-medium text-gray-500">Client</dt>
                          <dd className="text-sm text-gray-900">{preview.client_id}</dd>
                        </div>
                        <div>
                          <dt className="text-sm font-medium text-gray-500">Invoice Date</dt>
                          <dd className="text-sm text-gray-900">{formatDate(preview.invoice_date)}</dd>
                        </div>
                        <div>
                          <dt className="text-sm font-medium text-gray-500">Due Date</dt>
                          <dd className="text-sm text-gray-900">{formatDate(preview.due_date)}</dd>
                        </div>
                      </dl>
                    </div>
                    <div>
                      <dl className="space-y-3">
                        <div>
                          <dt className="text-sm font-medium text-gray-500">Currency</dt>
                          <dd className="text-sm text-gray-900">{preview.currency}</dd>
                        </div>
                        <div>
                          <dt className="text-sm font-medium text-gray-500">Total Amount</dt>
                          <dd className="text-lg font-semibold text-gray-900">
                            {formatCurrency(preview.total_amount, preview.currency)}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-sm font-medium text-gray-500">Created</dt>
                          <dd className="text-sm text-gray-900">{formatDateTime(preview.created_at)}</dd>
                        </div>
                      </dl>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Line Items Section */}
            <div className="bg-white shadow rounded-lg">
              <div className="px-6 py-4 border-b border-gray-200">
                <div className="flex items-center justify-between">
                  <button
                    onClick={() => toggleSection('lineItems')}
                    className="flex items-center text-left"
                  >
                    <h2 className="text-lg font-medium text-gray-900">Line Items</h2>
                    {expandedSections.lineItems ? (
                      <ChevronDownIcon className="ml-2 h-5 w-5 text-gray-400" />
                    ) : (
                      <ChevronRightIcon className="ml-2 h-5 w-5 text-gray-400" />
                    )}
                  </button>
                  
                  {canEdit() && !isEditMode && (
                    <button
                      onClick={handleEdit}
                      className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                    >
                      <PencilIcon className="h-4 w-4 mr-1" />
                      Edit
                    </button>
                  )}
                  
                  {isEditMode && (
                    <div className="flex space-x-2">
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
                    </div>
                  )}
                </div>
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
                          <tr key={index} className="hover:bg-gray-50">
                            <td className="px-6 py-4">
                              {isEditMode ? (
                                <input
                                  type="text"
                                  value={item.description}
                                  onChange={(e) => handleLineItemChange(index, 'description', e.target.value)}
                                  className="w-full border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500 text-sm"
                                  placeholder="Item description"
                                />
                              ) : (
                                <div className="text-sm text-gray-900">{item.description}</div>
                              )}
                            </td>
                            <td className="px-6 py-4">
                              {isEditMode ? (
                                <input
                                  type="number"
                                  value={item.quantity}
                                  onChange={(e) => handleLineItemChange(index, 'quantity', e.target.value)}
                                  className="w-20 border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500 text-sm"
                                  min="0"
                                  step="0.01"
                                />
                              ) : (
                                <div className="text-sm text-gray-900">{item.quantity}</div>
                              )}
                            </td>
                            <td className="px-6 py-4">
                              {isEditMode ? (
                                <input
                                  type="number"
                                  value={item.rate}
                                  onChange={(e) => handleLineItemChange(index, 'rate', e.target.value)}
                                  className="w-24 border-gray-300 rounded-md shadow-sm focus:ring-blue-500 focus:border-blue-500 text-sm"
                                  min="0"
                                  step="0.01"
                                />
                              ) : (
                                <div className="text-sm text-gray-900">{formatCurrency(item.rate, preview.currency)}</div>
                              )}
                            </td>
                            <td className="px-6 py-4">
                              <div className="text-sm font-medium text-gray-900">
                                {formatCurrency(item.amount, preview.currency)}
                              </div>
                            </td>
                            {isEditMode && (
                              <td className="px-6 py-4">
                                <button
                                  onClick={() => handleRemoveLineItem(index)}
                                  className="text-red-600 hover:text-red-900 p-1"
                                  title="Remove item"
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
                  
                  {/* Totals */}
                  <div className="mt-6 border-t pt-4">
                    <div className="flex justify-end">
                      <div className="w-64">
                        <dl className="space-y-2">
                          <div className="flex justify-between text-sm">
                            <dt className="text-gray-600">Subtotal:</dt>
                            <dd className="font-medium text-gray-900">
                              {formatCurrency(isEditMode ? editedPreview.subtotal || 0 : preview.subtotal, preview.currency)}
                            </dd>
                          </div>
                          <div className="flex justify-between text-sm">
                            <dt className="text-gray-600">Discount:</dt>
                            <dd className="font-medium text-gray-900">
                              -{formatCurrency(preview.discount_amount, preview.currency)}
                            </dd>
                          </div>
                          <div className="flex justify-between text-sm">
                            <dt className="text-gray-600">Tax:</dt>
                            <dd className="font-medium text-gray-900">
                              {formatCurrency(preview.tax_amount, preview.currency)}
                            </dd>
                          </div>
                          <div className="flex justify-between text-base font-semibold border-t pt-2">
                            <dt className="text-gray-900">Total:</dt>
                            <dd className="text-gray-900">
                              {formatCurrency(isEditMode ? editedPreview.total_amount || 0 : preview.total_amount, preview.currency)}
                            </dd>
                          </div>
                        </dl>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Calculation Details */}
            {calculationDetails && (
              <div className="bg-white shadow rounded-lg">
                <div className="px-6 py-4 border-b border-gray-200">
                  <button
                    onClick={() => toggleSection('calculations')}
                    className="flex items-center justify-between w-full text-left"
                  >
                    <h2 className="text-lg font-medium text-gray-900">Calculation Details</h2>
                    {expandedSections.calculations ? (
                      <ChevronDownIcon className="h-5 w-5 text-gray-400" />
                    ) : (
                      <ChevronRightIcon className="h-5 w-5 text-gray-400" />
                    )}
                  </button>
                </div>
                
                {expandedSections.calculations && (
                  <div className="p-6">
                    {calculationDetails.applied_rules && calculationDetails.applied_rules.length > 0 && (
                      <div className="mb-6">
                        <h3 className="text-sm font-medium text-gray-900 mb-3">Applied Rules</h3>
                        <div className="space-y-3">
                          {calculationDetails.applied_rules.map((rule, index) => (
                            <div key={index} className="bg-blue-50 p-3 rounded-md">
                              <div className="flex justify-between items-start">
                                <div>
                                  <div className="font-medium text-blue-900">{rule.rule_name}</div>
                                  <div className="text-sm text-blue-700">{rule.description}</div>
                                  <div className="text-xs text-blue-600 mt-1">Type: {rule.rule_type}</div>
                                </div>
                                <div className="text-sm font-semibold text-blue-900">
                                  {formatCurrency(rule.applied_amount, preview.currency)}
                                </div>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                    
                    {calculationDetails.line_item_breakdown && calculationDetails.line_item_breakdown.length > 0 && (
                      <div>
                        <h3 className="text-sm font-medium text-gray-900 mb-3">Line Item Breakdown</h3>
                        <div className="space-y-3">
                          {calculationDetails.line_item_breakdown.map((item, index) => (
                            <div key={index} className="bg-gray-50 p-3 rounded-md">
                              <div className="flex justify-between items-start mb-2">
                                <div className="font-medium text-gray-900">{item.description}</div>
                                <div className="text-sm font-semibold text-gray-900">
                                  {formatCurrency(item.final_amount, preview.currency)}
                                </div>
                              </div>
                              <div className="text-sm text-gray-600">
                                Base: {formatCurrency(item.base_amount, preview.currency)}
                              </div>
                              {item.adjustments && item.adjustments.length > 0 && (
                                <div className="mt-2 space-y-1">
                                  {item.adjustments.map((adjustment, adjIndex) => (
                                    <div key={adjIndex} className="text-xs text-gray-500 flex justify-between">
                                      <span>{adjustment.type}: {adjustment.reason}</span>
                                      <span>{formatCurrency(adjustment.amount, preview.currency)}</span>
                                    </div>
                                  ))}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* Applied Policy */}
            {preview.applied_policy && (
              <div className="bg-white shadow rounded-lg">
                <div className="px-6 py-4 border-b border-gray-200">
                  <button
                    onClick={() => toggleSection('policy')}
                    className="flex items-center justify-between w-full text-left"
                  >
                    <h2 className="text-lg font-medium text-gray-900">Applied Policy</h2>
                    {expandedSections.policy ? (
                      <ChevronDownIcon className="h-5 w-5 text-gray-400" />
                    ) : (
                      <ChevronRightIcon className="h-5 w-5 text-gray-400" />
                    )}
                  </button>
                </div>
                
                {expandedSections.policy && (
                  <div className="p-6">
                    <div className="bg-blue-50 p-4 rounded-md">
                      <h3 className="text-sm font-medium text-blue-900">{preview.applied_policy.policy_name}</h3>
                      <p className="text-sm text-blue-700 mt-1">{preview.applied_policy.description}</p>
                      <div className="mt-3 grid grid-cols-2 gap-4 text-sm">
                        <div>
                          <span className="text-blue-600">Type: </span>
                          <span className="text-blue-800">{preview.applied_policy.policy_type}</span>
                        </div>
                        <div>
                          <span className="text-blue-600">Total Impact: </span>
                          <span className="text-blue-800 font-medium">
                            {formatCurrency(preview.applied_policy.total_impact, preview.currency)}
                          </span>
                        </div>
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

            {/* Validation Results */}
            {validation && (
              <div className="bg-white shadow rounded-lg">
                <div className="px-6 py-4 border-b border-gray-200">
                  <button
                    onClick={() => toggleSection('validation')}
                    className="flex items-center justify-between w-full text-left"
                  >
                    <h2 className="text-lg font-medium text-gray-900">QuickBooks Validation</h2>
                    {expandedSections.validation ? (
                      <ChevronDownIcon className="h-5 w-5 text-gray-400" />
                    ) : (
                      <ChevronRightIcon className="h-5 w-5 text-gray-400" />
                    )}
                  </button>
                </div>
                
                {expandedSections.validation && (
                  <div className="p-6">
                    <div className={`p-4 rounded-md ${validation.is_valid ? 'bg-green-50' : 'bg-red-50'}`}>
                      <div className="flex items-center">
                        {validation.is_valid ? (
                          <CheckCircleIcon className="h-5 w-5 text-green-400" />
                        ) : (
                          <XCircleIcon className="h-5 w-5 text-red-400" />
                        )}
                        <span className={`ml-2 font-medium ${validation.is_valid ? 'text-green-800' : 'text-red-800'}`}>
                          {validation.is_valid ? 'Valid for QuickBooks' : 'Validation Failed'}
                        </span>
                      </div>
                      
                      {validation.errors.length > 0 && (
                        <div className="mt-3">
                          <h4 className="text-sm font-medium text-red-800">Errors:</h4>
                          <ul className="mt-1 text-sm text-red-700 list-disc list-inside">
                            {validation.errors.map((error, index) => (
                              <li key={index}>{error}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      
                      {validation.warnings.length > 0 && (
                        <div className="mt-3">
                          <h4 className="text-sm font-medium text-yellow-800">Warnings:</h4>
                          <ul className="mt-1 text-sm text-yellow-700 list-disc list-inside">
                            {validation.warnings.map((warning, index) => (
                              <li key={index}>{warning}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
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
          </div>

          {/* Right Column - Workflow & Actions */}
          <div className="space-y-6">
            
            {/* Approval Workflow */}
            {workflowStatus && (
              <div className="bg-white shadow rounded-lg">
                <div className="px-6 py-4 border-b border-gray-200">
                  <button
                    onClick={() => toggleSection('workflow')}
                    className="flex items-center justify-between w-full text-left"
                  >
                    <h2 className="text-lg font-medium text-gray-900">Approval Workflow</h2>
                    {expandedSections.workflow ? (
                      <ChevronDownIcon className="h-5 w-5 text-gray-400" />
                    ) : (
                      <ChevronRightIcon className="h-5 w-5 text-gray-400" />
                    )}
                  </button>
                </div>
                
                {expandedSections.workflow && (
                  <div className="p-6">
                    <ApprovalWorkflow
                      previewId={preview.preview_id}
                      hasWorkflow={workflowStatus.has_workflow}
                      status={workflowStatus.status}
                      currentStep={workflowStatus.current_step}
                      currentLevel={workflowStatus.current_level}
                      currentApproverRole={workflowStatus.current_approver_role}
                      approvalHistory={workflowStatus.approval_history}
                      escalations={workflowStatus.escalations}
                      submittedBy={workflowStatus.submitted_by}
                      submittedAt={workflowStatus.submitted_at}
                      onApprove={(notes) => handleApprovalAction('approve', notes)}
                      onReject={(notes) => handleApprovalAction('reject', notes)}
                      onEscalate={(reason) => handleApprovalAction('escalate', reason)}
                      userRole={currentUserRole}
                      isLoading={false}
                    />
                  </div>
                )}
              </div>
            )}

            {/* Quick Actions */}
            <div className="bg-white shadow rounded-lg p-6">
              <h2 className="text-lg font-medium text-gray-900 mb-4">Quick Actions</h2>
              <div className="space-y-3">
                {canApprove() && (
                  <>
                    <button
                      onClick={() => handleApprovalAction('approve')}
                      className="w-full inline-flex items-center justify-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-green-600 hover:bg-green-700"
                    >
                      <CheckIcon className="h-4 w-4 mr-2" />
                      Quick Approve
                    </button>
                    <button
                      onClick={() => handleApprovalAction('reject')}
                      className="w-full inline-flex items-center justify-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-red-600 hover:bg-red-700"
                    >
                      <XMarkIcon className="h-4 w-4 mr-2" />
                      Quick Reject
                    </button>
                  </>
                )}
                
                <button
                  onClick={() => navigate(`/invoices/${preview.preview_id}/edit`)}
                  disabled={!canEdit()}
                  className="w-full inline-flex items-center justify-center px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <PencilIcon className="h-4 w-4 mr-2" />
                  Edit Invoice
                </button>
                
                <button
                  onClick={() => navigate(`/invoices/${preview.preview_id}/duplicate`)}
                  className="w-full inline-flex items-center justify-center px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                >
                  Duplicate
                </button>
              </div>
            </div>

            {/* Metadata */}
            <div className="bg-white shadow rounded-lg p-6">
              <h2 className="text-lg font-medium text-gray-900 mb-4">Metadata</h2>
              <dl className="space-y-3 text-sm">
                <div>
                  <dt className="font-medium text-gray-500">Preview ID</dt>
                  <dd className="text-gray-900 font-mono text-xs break-all">{preview.preview_id}</dd>
                </div>
                <div>
                  <dt className="font-medium text-gray-500">Created</dt>
                  <dd className="text-gray-900">{formatDateTime(preview.created_at)}</dd>
                </div>
                <div>
                  <dt className="font-medium text-gray-500">Last Updated</dt>
                  <dd className="text-gray-900">{formatDateTime(preview.updated_at)}</dd>
                </div>
                {workflowStatus?.submitted_by && (
                  <div>
                    <dt className="font-medium text-gray-500">Submitted By</dt>
                    <dd className="text-gray-900">{workflowStatus.submitted_by}</dd>
                  </div>
                )}
                {workflowStatus?.submitted_at && (
                  <div>
                    <dt className="font-medium text-gray-500">Submitted At</dt>
                    <dd className="text-gray-900">{formatDateTime(workflowStatus.submitted_at)}</dd>
                  </div>
                )}
              </dl>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default InvoicePreviewDetailPage;