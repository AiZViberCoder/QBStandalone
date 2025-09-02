import React from 'react';
import { format } from 'date-fns';

// Types based on the backend API
interface InvoicePreview {
  preview_id: string;
  invoice_number: string;
  client_id: string;
  invoice_date: string;
  due_date: string;
  status: string;
  line_items: Array<Record<string, any>>;
  subtotal: number;
  discount_amount: number;
  tax_amount: number;
  total_amount: number;
  currency: string;
  notes?: string;
  calculation_details?: Record<string, any>;
  applied_policy?: Record<string, any>;
  metadata?: Record<string, any>;
  created_at: string;
  updated_at: string;
}

interface InvoicePreviewCardProps {
  invoice: InvoicePreview;
  onView?: (previewId: string) => void;
  onEdit?: (previewId: string) => void;
  onApprove?: (previewId: string) => void;
  onReject?: (previewId: string) => void;
  onCancel?: (previewId: string) => void;
  onGenerate?: (previewId: string) => void;
  showActions?: boolean;
  compact?: boolean;
}

const InvoicePreviewCard: React.FC<InvoicePreviewCardProps> = ({
  invoice,
  onView,
  onEdit,
  onApprove,
  onReject,
  onCancel,
  onGenerate,
  showActions = true,
  compact = false,
}) => {
  const getStatusColor = (status: string): string => {
    switch (status.toLowerCase()) {
      case 'draft':
        return 'bg-gray-100 text-gray-800 border-gray-200';
      case 'pending_approval':
      case 'pending approval':
        return 'bg-yellow-100 text-yellow-800 border-yellow-200';
      case 'approved':
        return 'bg-green-100 text-green-800 border-green-200';
      case 'rejected':
        return 'bg-red-100 text-red-800 border-red-200';
      case 'cancelled':
        return 'bg-gray-100 text-gray-600 border-gray-200';
      case 'generated':
        return 'bg-blue-100 text-blue-800 border-blue-200';
      default:
        return 'bg-gray-100 text-gray-800 border-gray-200';
    }
  };

  const formatCurrency = (amount: number, currency: string = 'USD'): string => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: currency,
    }).format(amount);
  };

  const formatDate = (dateString: string): string => {
    try {
      return format(new Date(dateString), 'MMM dd, yyyy');
    } catch {
      return dateString;
    }
  };

  const getStatusDisplayName = (status: string): string => {
    switch (status.toLowerCase()) {
      case 'pending_approval':
        return 'Pending Approval';
      case 'pending approval':
        return 'Pending Approval';
      default:
        return status.charAt(0).toUpperCase() + status.slice(1).toLowerCase();
    }
  };

  const canEdit = ['draft', 'rejected'].includes(invoice.status.toLowerCase());
  const canApprove = invoice.status.toLowerCase() === 'pending_approval' || invoice.status.toLowerCase() === 'pending approval';
  const canGenerate = invoice.status.toLowerCase() === 'approved';
  const canCancel = !['cancelled', 'generated'].includes(invoice.status.toLowerCase());

  return (
    <div className={`bg-white rounded-lg border border-gray-200 shadow-sm hover:shadow-md transition-shadow duration-200 ${compact ? 'p-4' : 'p-6'}`}>
      {/* Header */}
      <div className="flex items-start justify-between mb-4">
        <div className="flex-1">
          <div className="flex items-center gap-3 mb-2">
            <h3 className={`font-semibold text-gray-900 ${compact ? 'text-lg' : 'text-xl'}`}>
              {invoice.invoice_number}
            </h3>
            <span
              className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${getStatusColor(
                invoice.status
              )}`}
            >
              {getStatusDisplayName(invoice.status)}
            </span>
          </div>
          <p className="text-sm text-gray-600">
            Client: <span className="font-medium">{invoice.client_id}</span>
          </p>
        </div>
        <div className="text-right">
          <div className={`font-bold text-gray-900 ${compact ? 'text-lg' : 'text-2xl'}`}>
            {formatCurrency(invoice.total_amount, invoice.currency)}
          </div>
          {!compact && invoice.discount_amount > 0 && (
            <div className="text-sm text-green-600">
              Discount: -{formatCurrency(invoice.discount_amount, invoice.currency)}
            </div>
          )}
        </div>
      </div>

      {/* Details */}
      {!compact && (
        <div className="grid grid-cols-2 gap-4 mb-4 text-sm">
          <div>
            <span className="text-gray-500">Invoice Date:</span>
            <div className="font-medium">{formatDate(invoice.invoice_date)}</div>
          </div>
          <div>
            <span className="text-gray-500">Due Date:</span>
            <div className="font-medium">{formatDate(invoice.due_date)}</div>
          </div>
          <div>
            <span className="text-gray-500">Line Items:</span>
            <div className="font-medium">{invoice.line_items.length} items</div>
          </div>
          <div>
            <span className="text-gray-500">Subtotal:</span>
            <div className="font-medium">{formatCurrency(invoice.subtotal, invoice.currency)}</div>
          </div>
        </div>
      )}

      {/* Compact details */}
      {compact && (
        <div className="flex justify-between items-center mb-3 text-sm text-gray-600">
          <span>Due: {formatDate(invoice.due_date)}</span>
          <span>{invoice.line_items.length} items</span>
        </div>
      )}

      {/* Notes */}
      {invoice.notes && !compact && (
        <div className="mb-4">
          <span className="text-sm text-gray-500">Notes:</span>
          <p className="text-sm text-gray-700 mt-1 line-clamp-2">{invoice.notes}</p>
        </div>
      )}

      {/* Actions */}
      {showActions && (
        <div className="flex flex-wrap gap-2 pt-4 border-t border-gray-100">
          {/* View button - always available */}
          <button
            onClick={() => onView?.(invoice.preview_id)}
            className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 transition-colors"
          >
            <svg className="w-4 h-4 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
            </svg>
            View
          </button>

          {/* Edit button - only for draft/rejected */}
          {canEdit && (
            <button
              onClick={() => onEdit?.(invoice.preview_id)}
              className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-blue-700 bg-blue-50 border border-blue-200 rounded-md hover:bg-blue-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 transition-colors"
            >
              <svg className="w-4 h-4 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
              </svg>
              Edit
            </button>
          )}

          {/* Approve button - only for pending approval */}
          {canApprove && (
            <button
              onClick={() => onApprove?.(invoice.preview_id)}
              className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-green-700 bg-green-50 border border-green-200 rounded-md hover:bg-green-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-green-500 transition-colors"
            >
              <svg className="w-4 h-4 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
              Approve
            </button>
          )}

          {/* Reject button - only for pending approval */}
          {canApprove && (
            <button
              onClick={() => onReject?.(invoice.preview_id)}
              className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-red-700 bg-red-50 border border-red-200 rounded-md hover:bg-red-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500 transition-colors"
            >
              <svg className="w-4 h-4 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
              Reject
            </button>
          )}

          {/* Generate button - only for approved */}
          {canGenerate && (
            <button
              onClick={() => onGenerate?.(invoice.preview_id)}
              className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-white bg-blue-600 border border-transparent rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 transition-colors"
            >
              <svg className="w-4 h-4 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              Generate
            </button>
          )}

          {/* Cancel button - available for most statuses */}
          {canCancel && (
            <button
              onClick={() => onCancel?.(invoice.preview_id)}
              className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-500 transition-colors"
            >
              <svg className="w-4 h-4 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
              </svg>
              Cancel
            </button>
          )}
        </div>
      )}

      {/* Footer metadata */}
      {!compact && (
        <div className="flex justify-between items-center mt-4 pt-3 border-t border-gray-100 text-xs text-gray-500">
          <span>Created: {formatDate(invoice.created_at)}</span>
          <span>Updated: {formatDate(invoice.updated_at)}</span>
        </div>
      )}
    </div>
  );
};

export default InvoicePreviewCard;