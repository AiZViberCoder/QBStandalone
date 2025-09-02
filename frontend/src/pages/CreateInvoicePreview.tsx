import React, { useState, useEffect } from 'react';
import { useForm, SubmitHandler, Controller } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import * as z from 'zod';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';

import { createInvoicePreview, validatePreviewForQuickBooks } from '../api/invoicing';
import { InvoicePreviewCreateRequest, InvoicePreviewResponse, ValidationResponse } from '../api/types';
import LoadingSpinner from '../components/common/LoadingSpinner';
import StatusBadge from '../components/common/StatusBadge';

// Form validation schema
const createInvoiceSchema = z.object({
  client_id: z.string().min(1, 'Client is required'),
  transaction_ids: z.array(z.string()).min(1, 'At least one transaction must be selected'),
  interpreted_rule_id: z.number().min(1, 'Interpreted rule is required'),
  invoice_date: z.date({
    required_error: 'Invoice date is required',
    invalid_type_error: 'Invalid invoice date'
  }),
  due_date: z.date({
    required_error: 'Due date is required',
    invalid_type_error: 'Invalid due date'
  }),
  currency: z.string().min(1, 'Currency is required'),
  notes: z.string().optional()
}).refine(
  (data) => data.due_date >= data.invoice_date,
  {
    message: 'Due date must be on or after invoice date',
    path: ['due_date']
  }
);

type CreateInvoiceFormData = z.infer<typeof createInvoiceSchema>;

// Mock data - in real app, these would come from API calls
const mockClients = [
  { id: 'client-1', name: 'Acme Corporation', email: 'billing@acme.com' },
  { id: 'client-2', name: 'TechStart Inc.', email: 'finance@techstart.com' },
  { id: 'client-3', name: 'Global Solutions Ltd.', email: 'accounts@globalsolutions.com' }
];

const mockTransactions = [
  { 
    id: 'txn-1', 
    description: 'Software Development Services - Q1 2024', 
    amount: 15000.00, 
    date: '2024-01-15',
    client_id: 'client-1'
  },
  { 
    id: 'txn-2', 
    description: 'Consulting Services - January 2024', 
    amount: 8500.00, 
    date: '2024-01-20',
    client_id: 'client-1'
  },
  { 
    id: 'txn-3', 
    description: 'System Integration Project', 
    amount: 25000.00, 
    date: '2024-01-25',
    client_id: 'client-2'
  },
  { 
    id: 'txn-4', 
    description: 'Monthly Support Services', 
    amount: 3500.00, 
    date: '2024-01-30',
    client_id: 'client-2'
  },
  { 
    id: 'txn-5', 
    description: 'Training and Documentation', 
    amount: 12000.00, 
    date: '2024-02-01',
    client_id: 'client-3'
  }
];

const mockInterpretedRules = [
  { id: 1, name: 'Standard Billing Rule', description: 'Standard hourly billing with 30-day terms' },
  { id: 2, name: 'Project-Based Billing', description: 'Fixed-price project billing with milestone payments' },
  { id: 3, name: 'Retainer Billing', description: 'Monthly retainer with overage billing' }
];

const currencies = [
  { code: 'USD', name: 'US Dollar' },
  { code: 'EUR', name: 'Euro' },
  { code: 'GBP', name: 'British Pound' },
  { code: 'CAD', name: 'Canadian Dollar' }
];

const CreateInvoicePreview: React.FC = () => {
  const navigate = useNavigate();
  const [selectedClientId, setSelectedClientId] = useState<string>('');
  const [previewData, setPreviewData] = useState<InvoicePreviewResponse | null>(null);
  const [validationResult, setValidationResult] = useState<ValidationResponse | null>(null);
  const [showPreview, setShowPreview] = useState(false);

  const {
    control,
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors, isValid },
    reset
  } = useForm<CreateInvoiceFormData>({
    resolver: zodResolver(createInvoiceSchema),
    defaultValues: {
      client_id: '',
      transaction_ids: [],
      interpreted_rule_id: 1,
      invoice_date: new Date(),
      due_date: new Date(Date.now() + 30 * 24 * 60 * 60 * 1000), // 30 days from now
      currency: 'USD',
      notes: ''
    },
    mode: 'onChange'
  });

  // Watch form values for live preview
  const watchedValues = watch();
  const watchedClientId = watch('client_id');
  const watchedTransactionIds = watch('transaction_ids');

  // Filter transactions based on selected client
  const availableTransactions = selectedClientId 
    ? mockTransactions.filter(txn => txn.client_id === selectedClientId)
    : [];

  // Calculate preview totals
  const selectedTransactions = mockTransactions.filter(txn => 
    watchedTransactionIds.includes(txn.id)
  );
  const previewTotal = selectedTransactions.reduce((sum, txn) => sum + txn.amount, 0);

  // Update selected client when client_id changes
  useEffect(() => {
    if (watchedClientId !== selectedClientId) {
      setSelectedClientId(watchedClientId);
      // Clear selected transactions when client changes
      setValue('transaction_ids', []);
    }
  }, [watchedClientId, selectedClientId, setValue]);

  // Mutation for creating invoice preview
  const createPreviewMutation = useMutation({
    mutationFn: createInvoicePreview,
    onSuccess: (data: InvoicePreviewResponse) => {
      setPreviewData(data);
      setShowPreview(true);
      // Validate the created preview
      validatePreviewMutation.mutate(data.preview_id);
    },
    onError: (error: any) => {
      console.error('Error creating invoice preview:', error);
      alert('Failed to create invoice preview. Please try again.');
    }
  });

  // Mutation for validating preview
  const validatePreviewMutation = useMutation({
    mutationFn: validatePreviewForQuickBooks,
    onSuccess: (data: ValidationResponse) => {
      setValidationResult(data);
    },
    onError: (error: any) => {
      console.error('Error validating preview:', error);
    }
  });

  const onSubmit: SubmitHandler<CreateInvoiceFormData> = async (data) => {
    const request: InvoicePreviewCreateRequest = {
      client_id: data.client_id,
      transaction_ids: data.transaction_ids,
      interpreted_rule_id: data.interpreted_rule_id,
      invoice_date: data.invoice_date.toISOString().split('T')[0],
      due_date: data.due_date.toISOString().split('T')[0],
      currency: data.currency,
      notes: data.notes || undefined,
      metadata: {
        created_from: 'web_ui',
        transaction_count: data.transaction_ids.length,
        estimated_total: previewTotal
      }
    };

    createPreviewMutation.mutate(request);
  };

  const handleCreateAnother = () => {
    setPreviewData(null);
    setValidationResult(null);
    setShowPreview(false);
    setSelectedClientId('');
    reset();
  };

  const handleViewPreview = () => {
    if (previewData) {
      navigate(`/invoice-previews/${previewData.preview_id}`);
    }
  };

  const handleSubmitForApproval = () => {
    if (previewData) {
      navigate(`/invoice-previews/${previewData.preview_id}`, { 
        state: { showApprovalDialog: true } 
      });
    }
  };

  if (showPreview && previewData) {
    return (
      <div className="max-w-4xl mx-auto p-6">
        <div className="bg-white rounded-lg shadow-lg p-6">
          <div className="flex items-center justify-between mb-6">
            <h1 className="text-2xl font-bold text-gray-900">Invoice Preview Created</h1>
            <StatusBadge status={previewData.status} />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
            <div>
              <h3 className="text-lg font-semibold mb-3">Invoice Details</h3>
              <div className="space-y-2">
                <p><span className="font-medium">Invoice Number:</span> {previewData.invoice_number}</p>
                <p><span className="font-medium">Client:</span> {mockClients.find(c => c.id === previewData.client_id)?.name}</p>
                <p><span className="font-medium">Invoice Date:</span> {new Date(previewData.invoice_date).toLocaleDateString()}</p>
                <p><span className="font-medium">Due Date:</span> {new Date(previewData.due_date).toLocaleDateString()}</p>
                <p><span className="font-medium">Currency:</span> {previewData.currency}</p>
              </div>
            </div>

            <div>
              <h3 className="text-lg font-semibold mb-3">Financial Summary</h3>
              <div className="space-y-2">
                <p><span className="font-medium">Subtotal:</span> {previewData.currency} {previewData.subtotal.toLocaleString()}</p>
                <p><span className="font-medium">Discount:</span> {previewData.currency} {previewData.discount_amount.toLocaleString()}</p>
                <p><span className="font-medium">Tax:</span> {previewData.currency} {previewData.tax_amount.toLocaleString()}</p>
                <p className="text-lg font-bold border-t pt-2">
                  <span className="font-medium">Total:</span> {previewData.currency} {previewData.total_amount.toLocaleString()}
                </p>
              </div>
            </div>
          </div>

          <div className="mb-6">
            <h3 className="text-lg font-semibold mb-3">Line Items ({previewData.line_items.length})</h3>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Description</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Quantity</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Rate</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Amount</th>
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-gray-200">
                  {previewData.line_items.map((item, index) => (
                    <tr key={index}>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">{item.description}</td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">{item.quantity}</td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">{previewData.currency} {item.rate.toLocaleString()}</td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">{previewData.currency} {(item.amount || item.quantity * item.rate).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {validationResult && (
            <div className="mb-6">
              <h3 className="text-lg font-semibold mb-3">Validation Results</h3>
              <div className={`p-4 rounded-md ${validationResult.is_valid ? 'bg-green-50 border border-green-200' : 'bg-red-50 border border-red-200'}`}>
                <div className="flex items-center mb-2">
                  <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                    validationResult.is_valid ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
                  }`}>
                    {validationResult.is_valid ? 'Valid' : 'Invalid'}
                  </span>
                </div>
                
                {validationResult.errors.length > 0 && (
                  <div className="mb-2">
                    <h4 className="font-medium text-red-800 mb-1">Errors:</h4>
                    <ul className="list-disc list-inside text-sm text-red-700">
                      {validationResult.errors.map((error, index) => (
                        <li key={index}>{error}</li>
                      ))}
                    </ul>
                  </div>
                )}
                
                {validationResult.warnings.length > 0 && (
                  <div>
                    <h4 className="font-medium text-yellow-800 mb-1">Warnings:</h4>
                    <ul className="list-disc list-inside text-sm text-yellow-700">
                      {validationResult.warnings.map((warning, index) => (
                        <li key={index}>{warning}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          )}

          {previewData.notes && (
            <div className="mb-6">
              <h3 className="text-lg font-semibold mb-3">Notes</h3>
              <p className="text-gray-700 bg-gray-50 p-3 rounded-md">{previewData.notes}</p>
            </div>
          )}

          <div className="flex flex-wrap gap-3">
            <button
              onClick={handleViewPreview}
              className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-md font-medium transition-colors"
            >
              View Full Preview
            </button>
            
            {validationResult?.is_valid && (
              <button
                onClick={handleSubmitForApproval}
                className="bg-green-600 hover:bg-green-700 text-white px-4 py-2 rounded-md font-medium transition-colors"
              >
                Submit for Approval
              </button>
            )}
            
            <button
              onClick={handleCreateAnother}
              className="bg-gray-600 hover:bg-gray-700 text-white px-4 py-2 rounded-md font-medium transition-colors"
            >
              Create Another
            </button>
            
            <button
              onClick={() => navigate('/invoice-previews')}
              className="border border-gray-300 hover:bg-gray-50 text-gray-700 px-4 py-2 rounded-md font-medium transition-colors"
            >
              Back to Previews
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto p-6">
      <div className="bg-white rounded-lg shadow-lg p-6">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-gray-900 mb-2">Create Invoice Preview</h1>
          <p className="text-gray-600">
            Create a new invoice preview by selecting a client, transactions, and billing rules.
          </p>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Client Selection */}
            <div>
              <label htmlFor="client_id" className="block text-sm font-medium text-gray-700 mb-2">
                Client *
              </label>
              <select
                {...register('client_id')}
                id="client_id"
                className={`w-full px-3 py-2 border rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 ${
                  errors.client_id ? 'border-red-300' : 'border-gray-300'
                }`}
              >
                <option value="">Select a client</option>
                {mockClients.map(client => (
                  <option key={client.id} value={client.id}>
                    {client.name}
                  </option>
                ))}
              </select>
              {errors.client_id && (
                <p className="mt-1 text-sm text-red-600">{errors.client_id.message}</p>
              )}
            </div>

            {/* Interpreted Rule Selection */}
            <div>
              <label htmlFor="interpreted_rule_id" className="block text-sm font-medium text-gray-700 mb-2">
                Billing Rule *
              </label>
              <select
                {...register('interpreted_rule_id', { valueAsNumber: true })}
                id="interpreted_rule_id"
                className={`w-full px-3 py-2 border rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 ${
                  errors.interpreted_rule_id ? 'border-red-300' : 'border-gray-300'
                }`}
              >
                {mockInterpretedRules.map(rule => (
                  <option key={rule.id} value={rule.id}>
                    {rule.name}
                  </option>
                ))}
              </select>
              {errors.interpreted_rule_id && (
                <p className="mt-1 text-sm text-red-600">{errors.interpreted_rule_id.message}</p>
              )}
              <p className="mt-1 text-sm text-gray-500">
                {mockInterpretedRules.find(r => r.id === watchedValues.interpreted_rule_id)?.description}
              </p>
            </div>
          </div>

          {/* Transaction Selection */}
          {selectedClientId && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Transactions * ({availableTransactions.length} available)
              </label>
              <div className="border border-gray-300 rounded-md max-h-60 overflow-y-auto">
                {availableTransactions.length > 0 ? (
                  <div className="p-3 space-y-2">
                    {availableTransactions.map(transaction => (
                      <label key={transaction.id} className="flex items-start space-x-3 p-2 hover:bg-gray-50 rounded">
                        <input
                          type="checkbox"
                          value={transaction.id}
                          {...register('transaction_ids')}
                          className="mt-1 h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                        />
                        <div className="flex-1 min-w-0">
                          <div className="text-sm font-medium text-gray-900">{transaction.description}</div>
                          <div className="text-sm text-gray-500">
                            {new Date(transaction.date).toLocaleDateString()} • ${transaction.amount.toLocaleString()}
                          </div>
                        </div>
                      </label>
                    ))}
                  </div>
                ) : (
                  <div className="p-4 text-center text-gray-500">
                    No transactions available for this client
                  </div>
                )}
              </div>
              {errors.transaction_ids && (
                <p className="mt-1 text-sm text-red-600">{errors.transaction_ids.message}</p>
              )}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {/* Invoice Date */}
            <div>
              <label htmlFor="invoice_date" className="block text-sm font-medium text-gray-700 mb-2">
                Invoice Date *
              </label>
              <Controller
                name="invoice_date"
                control={control}
                render={({ field }) => (
                  <input
                    type="date"
                    id="invoice_date"
                    value={field.value ? field.value.toISOString().split('T')[0] : ''}
                    onChange={(e) => field.onChange(new Date(e.target.value))}
                    className={`w-full px-3 py-2 border rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 ${
                      errors.invoice_date ? 'border-red-300' : 'border-gray-300'
                    }`}
                  />
                )}
              />
              {errors.invoice_date && (
                <p className="mt-1 text-sm text-red-600">{errors.invoice_date.message}</p>
              )}
            </div>

            {/* Due Date */}
            <div>
              <label htmlFor="due_date" className="block text-sm font-medium text-gray-700 mb-2">
                Due Date *
              </label>
              <Controller
                name="due_date"
                control={control}
                render={({ field }) => (
                  <input
                    type="date"
                    id="due_date"
                    value={field.value ? field.value.toISOString().split('T')[0] : ''}
                    onChange={(e) => field.onChange(new Date(e.target.value))}
                    className={`w-full px-3 py-2 border rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 ${
                      errors.due_date ? 'border-red-300' : 'border-gray-300'
                    }`}
                  />
                )}
              />
              {errors.due_date && (
                <p className="mt-1 text-sm text-red-600">{errors.due_date.message}</p>
              )}
            </div>

            {/* Currency */}
            <div>
              <label htmlFor="currency" className="block text-sm font-medium text-gray-700 mb-2">
                Currency *
              </label>
              <select
                {...register('currency')}
                id="currency"
                className={`w-full px-3 py-2 border rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 ${
                  errors.currency ? 'border-red-300' : 'border-gray-300'
                }`}
              >
                {currencies.map(currency => (
                  <option key={currency.code} value={currency.code}>
                    {currency.code} - {currency.name}
                  </option>
                ))}
              </select>
              {errors.currency && (
                <p className="mt-1 text-sm text-red-600">{errors.currency.message}</p>
              )}
            </div>
          </div>

          {/* Notes */}
          <div>
            <label htmlFor="notes" className="block text-sm font-medium text-gray-700 mb-2">
              Notes
            </label>
            <textarea
              {...register('notes')}
              id="notes"
              rows={3}
              placeholder="Add any additional notes or instructions..."
              className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          {/* Live Preview Summary */}
          {selectedTransactions.length > 0 && (
            <div className="bg-gray-50 p-4 rounded-md">
              <h3 className="text-lg font-semibold mb-3">Preview Summary</h3>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div>
                  <p className="text-sm text-gray-600">Selected Transactions</p>
                  <p className="text-lg font-medium">{selectedTransactions.length}</p>
                </div>
                <div>
                  <p className="text-sm text-gray-600">Estimated Total</p>
                  <p className="text-lg font-medium">{watchedValues.currency} {previewTotal.toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-sm text-gray-600">Client</p>
                  <p className="text-lg font-medium">{mockClients.find(c => c.id === watchedValues.client_id)?.name || '-'}</p>
                </div>
              </div>
              
              <div className="mt-3">
                <p className="text-sm text-gray-600 mb-2">Selected Transactions:</p>
                <div className="space-y-1">
                  {selectedTransactions.map(txn => (
                    <div key={txn.id} className="text-sm text-gray-700 flex justify-between">
                      <span>{txn.description}</span>
                      <span>{watchedValues.currency} {txn.amount.toLocaleString()}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Form Actions */}
          <div className="flex flex-wrap gap-3 pt-6 border-t border-gray-200">
            <button
              type="submit"
              disabled={!isValid || createPreviewMutation.isPending}
              className="bg-blue-600 hover:bg-blue-700 disabled:bg-gray-400 disabled:cursor-not-allowed text-white px-6 py-2 rounded-md font-medium transition-colors flex items-center space-x-2"
            >
              {createPreviewMutation.isPending && <LoadingSpinner size="sm" />}
              <span>Create Invoice Preview</span>
            </button>
            
            <button
              type="button"
              onClick={() => navigate('/invoice-previews')}
              className="border border-gray-300 hover:bg-gray-50 text-gray-700 px-6 py-2 rounded-md font-medium transition-colors"
            >
              Cancel
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default CreateInvoicePreview;