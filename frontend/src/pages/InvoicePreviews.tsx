import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'react-hot-toast';

// API imports
import {
  listInvoicePreviews,
  cancelInvoicePreview,
  submitForApproval,
  bulkApproveInvoices
} from '../api/invoicing';
import { InvoicePreviewResponse, InvoiceStatus, InvoicePreviewListParams } from '../api/types';

// Component imports
import InvoicePreviewCard from '../components/invoicing/InvoicePreviewCard';
import LoadingSpinner from '../components/common/LoadingSpinner';
import StatusBadge from '../components/common/StatusBadge';

// Utility imports
import { formatCurrency, formatDate } from '../utils/formatters';
import { debounce } from '../utils/debounce';

// Types
interface FilterState {
  status: InvoiceStatus | 'ALL';
  client_id: string;
  date_from: string;
  date_to: string;
  amount_min: string;
  amount_max: string;
}

interface SortState {
  field: 'invoice_date' | 'due_date' | 'total_amount' | 'created_at' | 'updated_at' | 'invoice_number';
  direction: 'asc' | 'desc';
}

interface BulkActionState {
  selectedIds: Set<string>;
  isPerformingBulkAction: boolean;
  bulkActionType: 'approve' | 'cancel' | 'submit_approval' | null;
}

const ITEMS_PER_PAGE_OPTIONS = [10, 20, 50, 100];
const DEFAULT_PAGE_SIZE = 20;

const InvoicePreviews: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();

  // State management
  const [searchQuery, setSearchQuery] = useState(searchParams.get('search') || '');
  const [debouncedSearchQuery, setDebouncedSearchQuery] = useState(searchQuery);
  const [currentPage, setCurrentPage] = useState(parseInt(searchParams.get('page') || '1'));
  const [pageSize, setPageSize] = useState(parseInt(searchParams.get('page_size') || String(DEFAULT_PAGE_SIZE)));
  const [viewMode, setViewMode] = useState<'grid' | 'table'>('grid');
  const [showFilters, setShowFilters] = useState(false);

  // Filter state
  const [filters, setFilters] = useState<FilterState>({
    status: (searchParams.get('status') as InvoiceStatus) || 'ALL',
    client_id: searchParams.get('client_id') || '',
    date_from: searchParams.get('date_from') || '',
    date_to: searchParams.get('date_to') || '',
    amount_min: searchParams.get('amount_min') || '',
    amount_max: searchParams.get('amount_max') || ''
  });

  // Sort state
  const [sort, setSort] = useState<SortState>({
    field: (searchParams.get('sort_field') as SortState['field']) || 'created_at',
    direction: (searchParams.get('sort_direction') as 'asc' | 'desc') || 'desc'
  });

  // Bulk action state
  const [bulkAction, setBulkAction] = useState<BulkActionState>({
    selectedIds: new Set(),
    isPerformingBulkAction: false,
    bulkActionType: null
  });

  // Debounced search
  const debouncedSearch = useCallback(
    debounce((query: string) => {
      setDebouncedSearchQuery(query);
      setCurrentPage(1); // Reset to first page on search
    }, 300),
    []
  );

  useEffect(() => {
    debouncedSearch(searchQuery);
  }, [searchQuery, debouncedSearch]);

  // Update URL params when state changes
  useEffect(() => {
    const params = new URLSearchParams();
    
    if (debouncedSearchQuery) params.set('search', debouncedSearchQuery);
    if (currentPage > 1) params.set('page', String(currentPage));
    if (pageSize !== DEFAULT_PAGE_SIZE) params.set('page_size', String(pageSize));
    if (filters.status !== 'ALL') params.set('status', filters.status);
    if (filters.client_id) params.set('client_id', filters.client_id);
    if (filters.date_from) params.set('date_from', filters.date_from);
    if (filters.date_to) params.set('date_to', filters.date_to);
    if (filters.amount_min) params.set('amount_min', filters.amount_min);
    if (filters.amount_max) params.set('amount_max', filters.amount_max);
    if (sort.field !== 'created_at') params.set('sort_field', sort.field);
    if (sort.direction !== 'desc') params.set('sort_direction', sort.direction);

    setSearchParams(params);
  }, [debouncedSearchQuery, currentPage, pageSize, filters, sort, setSearchParams]);

  // Build API query parameters
  const queryParams = useMemo((): InvoicePreviewListParams => {
    const params: InvoicePreviewListParams = {
      page: currentPage,
      page_size: pageSize
    };

    if (filters.status !== 'ALL') {
      params.status = filters.status;
    }
    if (filters.client_id) {
      params.client_id = filters.client_id;
    }

    return params;
  }, [currentPage, pageSize, filters]);

  // Fetch invoice previews
  const {
    data: invoiceData,
    isLoading,
    error,
    refetch
  } = useQuery({
    queryKey: ['invoicePreviews', queryParams, debouncedSearchQuery, sort],
    queryFn: () => listInvoicePreviews(queryParams),
    keepPreviousData: true,
    staleTime: 30000, // 30 seconds
  });

  // Client-side filtering and sorting for advanced features
  const filteredAndSortedInvoices = useMemo(() => {
    if (!invoiceData?.previews) return [];

    let filtered = [...invoiceData.previews];

    // Apply search filter
    if (debouncedSearchQuery) {
      const query = debouncedSearchQuery.toLowerCase();
      filtered = filtered.filter(invoice =>
        invoice.invoice_number.toLowerCase().includes(query) ||
        invoice.client_id.toLowerCase().includes(query) ||
        invoice.notes?.toLowerCase().includes(query)
      );
    }

    // Apply date range filters
    if (filters.date_from) {
      const fromDate = new Date(filters.date_from);
      filtered = filtered.filter(invoice => new Date(invoice.invoice_date) >= fromDate);
    }
    if (filters.date_to) {
      const toDate = new Date(filters.date_to);
      filtered = filtered.filter(invoice => new Date(invoice.invoice_date) <= toDate);
    }

    // Apply amount range filters
    if (filters.amount_min) {
      const minAmount = parseFloat(filters.amount_min);
      filtered = filtered.filter(invoice => invoice.total_amount >= minAmount);
    }
    if (filters.amount_max) {
      const maxAmount = parseFloat(filters.amount_max);
      filtered = filtered.filter(invoice => invoice.total_amount <= maxAmount);
    }

    // Apply sorting
    filtered.sort((a, b) => {
      let aValue: any;
      let bValue: any;

      switch (sort.field) {
        case 'invoice_date':
          aValue = new Date(a.invoice_date);
          bValue = new Date(b.invoice_date);
          break;
        case 'due_date':
          aValue = new Date(a.due_date);
          bValue = new Date(b.due_date);
          break;
        case 'total_amount':
          aValue = a.total_amount;
          bValue = b.total_amount;
          break;
        case 'created_at':
          aValue = new Date(a.created_at);
          bValue = new Date(b.created_at);
          break;
        case 'updated_at':
          aValue = new Date(a.updated_at);
          bValue = new Date(b.updated_at);
          break;
        case 'invoice_number':
          aValue = a.invoice_number;
          bValue = b.invoice_number;
          break;
        default:
          return 0;
      }

      if (aValue < bValue) return sort.direction === 'asc' ? -1 : 1;
      if (aValue > bValue) return sort.direction === 'asc' ? 1 : -1;
      return 0;
    });

    return filtered;
  }, [invoiceData?.previews, debouncedSearchQuery, filters, sort]);

  // Pagination for filtered results
  const totalFilteredCount = filteredAndSortedInvoices.length;
  const totalPages = Math.ceil(totalFilteredCount / pageSize);
  const startIndex = (currentPage - 1) * pageSize;
  const endIndex = startIndex + pageSize;
  const paginatedInvoices = filteredAndSortedInvoices.slice(startIndex, endIndex);

  // Mutations
  const cancelMutation = useMutation({
    mutationFn: ({ previewId, notes }: { previewId: string; notes?: string }) =>
      cancelInvoicePreview(previewId, 'current_user', notes),
    onSuccess: () => {
      queryClient.invalidateQueries(['invoicePreviews']);
      toast.success('Invoice preview cancelled successfully');
    },
    onError: (error: any) => {
      toast.error(`Failed to cancel invoice: ${error.message}`);
    }
  });

  const submitApprovalMutation = useMutation({
    mutationFn: ({ previewId, notes }: { previewId: string; notes?: string }) =>
      submitForApproval(previewId, { submitted_by: 'current_user', notes }),
    onSuccess: () => {
      queryClient.invalidateQueries(['invoicePreviews']);
      toast.success('Invoice submitted for approval');
    },
    onError: (error: any) => {
      toast.error(`Failed to submit for approval: ${error.message}`);
    }
  });

  const bulkApproveMutation = useMutation({
    mutationFn: (previewIds: string[]) =>
      bulkApproveInvoices(
        previewIds.map(id => ({
          previewId: id,
          approvedBy: 'current_user',
          approverRole: 'MANAGER',
          notes: 'Bulk approval'
        }))
      ),
    onSuccess: (results) => {
      const successCount = results.filter(r => r.success).length;
      const failureCount = results.filter(r => !r.success).length;
      
      queryClient.invalidateQueries(['invoicePreviews']);
      setBulkAction(prev => ({ ...prev, selectedIds: new Set(), isPerformingBulkAction: false }));
      
      if (successCount > 0) {
        toast.success(`${successCount} invoice(s) approved successfully`);
      }
      if (failureCount > 0) {
        toast.error(`${failureCount} invoice(s) failed to approve`);
      }
    },
    onError: (error: any) => {
      toast.error(`Bulk approval failed: ${error.message}`);
      setBulkAction(prev => ({ ...prev, isPerformingBulkAction: false }));
    }
  });

  // Event handlers
  const handleSort = (field: SortState['field']) => {
    setSort(prev => ({
      field,
      direction: prev.field === field && prev.direction === 'asc' ? 'desc' : 'asc'
    }));
  };

  const handleFilterChange = (key: keyof FilterState, value: string) => {
    setFilters(prev => ({ ...prev, [key]: value }));
    setCurrentPage(1);
  };

  const handleClearFilters = () => {
    setFilters({
      status: 'ALL',
      client_id: '',
      date_from: '',
      date_to: '',
      amount_min: '',
      amount_max: ''
    });
    setSearchQuery('');
    setCurrentPage(1);
  };

  const handleSelectInvoice = (previewId: string, selected: boolean) => {
    setBulkAction(prev => {
      const newSelectedIds = new Set(prev.selectedIds);
      if (selected) {
        newSelectedIds.add(previewId);
      } else {
        newSelectedIds.delete(previewId);
      }
      return { ...prev, selectedIds: newSelectedIds };
    });
  };

  const handleSelectAll = (selected: boolean) => {
    setBulkAction(prev => ({
      ...prev,
      selectedIds: selected ? new Set(paginatedInvoices.map(inv => inv.preview_id)) : new Set()
    }));
  };

  const handleBulkAction = async (actionType: 'approve' | 'cancel' | 'submit_approval') => {
    if (bulkAction.selectedIds.size === 0) {
      toast.error('Please select invoices to perform bulk action');
      return;
    }

    setBulkAction(prev => ({ ...prev, isPerformingBulkAction: true, bulkActionType: actionType }));

    const selectedIds = Array.from(bulkAction.selectedIds);

    try {
      switch (actionType) {
        case 'approve':
          await bulkApproveMutation.mutateAsync(selectedIds);
          break;
        case 'cancel':
          // Implement bulk cancel
          await Promise.all(
            selectedIds.map(id => cancelMutation.mutateAsync({ previewId: id, notes: 'Bulk cancellation' }))
          );
          break;
        case 'submit_approval':
          // Implement bulk submit for approval
          await Promise.all(
            selectedIds.map(id => submitApprovalMutation.mutateAsync({ previewId: id, notes: 'Bulk submission' }))
          );
          break;
      }
    } catch (error) {
      // Error handling is done in mutation callbacks
    } finally {
      setBulkAction(prev => ({ ...prev, isPerformingBulkAction: false, bulkActionType: null }));
    }
  };

  // Individual invoice actions
  const handleViewInvoice = (previewId: string) => {
    navigate(`/invoice-previews/${previewId}`);
  };

  const handleEditInvoice = (previewId: string) => {
    navigate(`/invoice-previews/${previewId}/edit`);
  };

  const handleApproveInvoice = async (previewId: string) => {
    try {
      await bulkApproveMutation.mutateAsync([previewId]);
    } catch (error) {
      // Error handling is done in mutation callback
    }
  };

  const handleCancelInvoice = async (previewId: string) => {
    try {
      await cancelMutation.mutateAsync({ previewId });
    } catch (error) {
      // Error handling is done in mutation callback
    }
  };

  const handleSubmitForApproval = async (previewId: string) => {
    try {
      await submitApprovalMutation.mutateAsync({ previewId });
    } catch (error) {
      // Error handling is done in mutation callback
    }
  };

  const handleGenerateInvoice = (previewId: string) => {
    navigate(`/invoice-previews/${previewId}/generate`);
  };

  if (error) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <div className="text-red-600 text-xl mb-4">Error loading invoice previews</div>
          <p className="text-gray-600 mb-4">{error instanceof Error ? error.message : 'Unknown error'}</p>
          <button
            onClick={() => refetch()}
            className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700"
          >
            Retry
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
          <div className="flex justify-between items-center py-6">
            <div>
              <h1 className="text-3xl font-bold text-gray-900">Invoice Previews</h1>
              <p className="mt-1 text-sm text-gray-500">
                Manage and review invoice previews before approval and generation
              </p>
            </div>
            <div className="flex items-center space-x-3">
              <button
                onClick={() => navigate('/invoice-previews/create')}
                className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
              >
                <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                </svg>
                Create Preview
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Search and Filters */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6 mb-6">
          {/* Search Bar */}
          <div className="flex flex-col sm:flex-row gap-4 mb-4">
            <div className="flex-1">
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                  <svg className="h-5 w-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                  </svg>
                </div>
                <input
                  type="text"
                  placeholder="Search by invoice number, client, or notes..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="block w-full pl-10 pr-3 py-2 border border-gray-300 rounded-md leading-5 bg-white placeholder-gray-500 focus:outline-none focus:placeholder-gray-400 focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
                />
              </div>
            </div>
            <div className="flex items-center space-x-2">
              <button
                onClick={() => setShowFilters(!showFilters)}
                className={`inline-flex items-center px-3 py-2 border border-gray-300 text-sm font-medium rounded-md ${
                  showFilters ? 'bg-blue-50 text-blue-700 border-blue-300' : 'bg-white text-gray-700 hover:bg-gray-50'
                } focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500`}
              >
                <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 4a1 1 0 011-1h16a1 1 0 011 1v2.586a1 1 0 01-.293.707l-6.414 6.414a1 1 0 00-.293.707V17l-4 4v-6.586a1 1 0 00-.293-.707L3.293 7.207A1 1 0 013 6.5V4z" />
                </svg>
                Filters
              </button>
              <div className="flex items-center border border-gray-300 rounded-md">
                <button
                  onClick={() => setViewMode('grid')}
                  className={`p-2 ${viewMode === 'grid' ? 'bg-blue-50 text-blue-600' : 'text-gray-400 hover:text-gray-600'}`}
                >
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" />
                  </svg>
                </button>
                <button
                  onClick={() => setViewMode('table')}
                  className={`p-2 ${viewMode === 'table' ? 'bg-blue-50 text-blue-600' : 'text-gray-400 hover:text-gray-600'}`}
                >
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 10h16M4 14h16M4 18h16" />
                  </svg>
                </button>
              </div>
            </div>
          </div>

          {/* Advanced Filters */}
          {showFilters && (
            <div className="border-t border-gray-200 pt-4">
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Status</label>
                  <select
                    value={filters.status}
                    onChange={(e) => handleFilterChange('status', e.target.value)}
                    className="block w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
                  >
                    <option value="ALL">All Statuses</option>
                    <option value="DRAFT">Draft</option>
                    <option value="PENDING_APPROVAL">Pending Approval</option>
                    <option value="APPROVED">Approved</option>
                    <option value="REJECTED">Rejected</option>
                    <option value="CANCELLED">Cancelled</option>
                    <option value="SENT">Sent</option>
                    <option value="PAID">Paid</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Client ID</label>
                  <input
                    type="text"
                    placeholder="Filter by client..."
                    value={filters.client_id}
                    onChange={(e) => handleFilterChange('client_id', e.target.value)}
                    className="block w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Date From</label>
                  <input
                    type="date"
                    value={filters.date_from}
                    onChange={(e) => handleFilterChange('date_from', e.target.value)}
                    className="block w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Date To</label>
                  <input
                    type="date"
                    value={filters.date_to}
                    onChange={(e) => handleFilterChange('date_to', e.target.value)}
                    className="block w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Min Amount</label>
                  <input
                    type="number"
                    placeholder="0.00"
                    value={filters.amount_min}
                    onChange={(e) => handleFilterChange('amount_min', e.target.value)}
                    className="block w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Max Amount</label>
                  <input
                    type="number"
                    placeholder="0.00"
                    value={filters.amount_max}
                    onChange={(e) => handleFilterChange('amount_max', e.target.value)}
                    className="block w-full border border-gray-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
                  />
                </div>
                <div className="md:col-span-2 flex items-end">
                  <button
                    onClick={handleClearFilters}
                    className="inline-flex items-center px-3 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                  >
                    <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                    </svg>
                    Clear Filters
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Bulk Actions Bar */}
        {bulkAction.selectedIds.size > 0 && (
          <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 mb-6">
            <div className="flex items-center justify-between">
              <div className="flex items-center">
                <span className="text-sm font-medium text-blue-900">
                  {bulkAction.selectedIds.size} invoice(s) selected
                </span>
              </div>
              <div className="flex items-center space-x-2">
                <button
                  onClick={() => handleBulkAction('submit_approval')}
                  disabled={bulkAction.isPerformingBulkAction}
                  className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-yellow-700 bg-yellow-100 border border-yellow-200 rounded-md hover:bg-yellow-200 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  Submit for Approval
                </button>
                <button
                  onClick={() => handleBulkAction('approve')}
                  disabled={bulkAction.isPerformingBulkAction}
                  className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-green-700 bg-green-100 border border-green-200 rounded-md hover:bg-green-200 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  Approve
                </button>
                <button
                  onClick={() => handleBulkAction('cancel')}
                  disabled={bulkAction.isPerformingBulkAction}
                  className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-red-700 bg-red-100 border border-red-200 rounded-md hover:bg-red-200 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  Cancel
                </button>
                <button
                  onClick={() => setBulkAction(prev => ({ ...prev, selectedIds: new Set() }))}
                  className="inline-flex items-center px-3 py-1.5 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50"
                >
                  Clear Selection
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Results Summary and Controls */}
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-6">
          <div className="flex items-center space-x-4 mb-4 sm:mb-0">
            <div className="text-sm text-gray-700">
              Showing {startIndex + 1}-{Math.min(endIndex, totalFilteredCount)} of {totalFilteredCount} results
              {invoiceData && totalFilteredCount !== invoiceData.total_count && (
                <span className="text-gray-500"> (filtered from {invoiceData.total_count} total)</span>
              )}
            </div>
            {isLoading && <LoadingSpinner size="sm" />}
          </div>
          <div className="flex items-center space-x-4">
            <div className="flex items-center space-x-2">
              <label className="text-sm text-gray-700">Sort by:</label>
              <select
                value={`${sort.field}-${sort.direction}`}
                onChange={(e) => {
                  const [field, direction] = e.target.value.split('-') as [SortState['field'], 'asc' | 'desc'];
                  setSort({ field, direction });
                }}
                className="border border-gray-300 rounded-md px-3 py-1 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="created_at-desc">Newest First</option>
                <option value="created_at-asc">Oldest First</option>
                <option value="invoice_date-desc">Invoice Date (Newest)</option>
                <option value="invoice_date-asc">Invoice Date (Oldest)</option>
                <option value="due_date-asc">Due Date (Soonest)</option>
                <option value="due_date-desc">Due Date (Latest)</option>
                <option value="total_amount-desc">Amount (Highest)</option>
                <option value="total_amount-asc">Amount (Lowest)</option>
                <option value="invoice_number-asc">Invoice Number (A-Z)</option>
                <option value="invoice_number-desc">Invoice Number (Z-A)</option>
              </select>
            </div>
            <div className="flex items-center space-x-2">
              <label className="text-sm text-gray-700">Per page:</label>
              <select
                value={pageSize}
                onChange={(e) => {
                  setPageSize(parseInt(e.target.value));
                  setCurrentPage(1);
                }}
                className="border border-gray-300 rounded-md px-3 py-1 text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
              >
                {ITEMS_PER_PAGE_OPTIONS.map(size => (
                  <option key={size} value={size}>{size}</option>
                ))}
              </select>
            </div>
          </div>
        </div>

        {/* Content */}
        {isLoading && !invoiceData ? (
          <div className="flex justify-center items-center py-12">
            <LoadingSpinner size="lg" />
          </div>
        ) : paginatedInvoices.length === 0 ? (
          <div className="text-center py-12">
            <svg className="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
            <h3 className="mt-2 text-sm font-medium text-gray-900">No invoice previews found</h3>
            <p className="mt-1 text-sm text-gray-500">
              {debouncedSearchQuery || Object.values(filters).some(v => v && v !== 'ALL')
                ? 'Try adjusting your search or filters'
                : 'Get started by creating your first invoice preview'
              }
            </p>
            {!debouncedSearchQuery && !Object.values(filters).some(v => v && v !== 'ALL') && (
              <div className="mt-6">
                <button
                  onClick={() => navigate('/invoice-previews/create')}
                  className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700"
                >
                  <svg className="w-4 h-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                  </svg>
                  Create Invoice Preview
                </button>
              </div>
            )}
          </div>
        ) : viewMode === 'grid' ? (
          // Grid View
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {paginatedInvoices.map((invoice) => (
              <div key={invoice.preview_id} className="relative">
                {/* Selection checkbox */}
                <div className="absolute top-4 left-4 z-10">
                  <input
                    type="checkbox"
                    checked={bulkAction.selectedIds.has(invoice.preview_id)}
                    onChange={(e) => handleSelectInvoice(invoice.preview_id, e.target.checked)}
                    className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                  />
                </div>
                <InvoicePreviewCard
                  invoice={invoice}
                  onView={handleViewInvoice}
                  onEdit={handleEditInvoice}
                  onApprove={handleApproveInvoice}
                  onCancel={handleCancelInvoice}
                  onGenerate={handleGenerateInvoice}
                  showActions={true}
                  compact={false}
                />
              </div>
            ))}
          </div>
        ) : (
          // Table View
          <div className="bg-white shadow-sm border border-gray-200 rounded-lg overflow-hidden">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-6 py-3 text-left">
                      <input
                        type="checkbox"
                        checked={paginatedInvoices.length > 0 && paginatedInvoices.every(inv => bulkAction.selectedIds.has(inv.preview_id))}
                        onChange={(e) => handleSelectAll(e.target.checked)}
                        className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                      />
                    </th>
                    <th
                      className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider cursor-pointer hover:bg-gray-100"
                      onClick={() => handleSort('invoice_number')}
                    >
                      <div className="flex items-center">
                        Invoice Number
                        {sort.field === 'invoice_number' && (
                          <svg className={`ml-1 h-4 w-4 ${sort.direction === 'asc' ? 'transform rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                          </svg>
                        )}
                      </div>
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Client
                    </th>
                    <th
                      className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider cursor-pointer hover:bg-gray-100"
                      onClick={() => handleSort('total_amount')}
                    >
                      <div className="flex items-center">
                        Amount
                        {sort.field === 'total_amount' && (
                          <svg className={`ml-1 h-4 w-4 ${sort.direction === 'asc' ? 'transform rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                          </svg>
                        )}
                      </div>
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Status
                    </th>
                    <th
                      className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider cursor-pointer hover:bg-gray-100"
                      onClick={() => handleSort('invoice_date')}
                    >
                      <div className="flex items-center">
                        Invoice Date
                        {sort.field === 'invoice_date' && (
                          <svg className={`ml-1 h-4 w-4 ${sort.direction === 'asc' ? 'transform rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                          </svg>
                        )}
                      </div>
                    </th>
                    <th
                      className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider cursor-pointer hover:bg-gray-100"
                      onClick={() => handleSort('due_date')}
                    >
                      <div className="flex items-center">
                        Due Date
                        {sort.field === 'due_date' && (
                          <svg className={`ml-1 h-4 w-4 ${sort.direction === 'asc' ? 'transform rotate-180' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                          </svg>
                        )}
                      </div>
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-gray-200">
                  {paginatedInvoices.map((invoice) => (
                    <tr key={invoice.preview_id} className="hover:bg-gray-50">
                      <td className="px-6 py-4 whitespace-nowrap">
                        <input
                          type="checkbox"
                          checked={bulkAction.selectedIds.has(invoice.preview_id)}
                          onChange={(e) => handleSelectInvoice(invoice.preview_id, e.target.checked)}
                          className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                        />
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        <button
                          onClick={() => handleViewInvoice(invoice.preview_id)}
                          className="text-blue-600 hover:text-blue-900 font-medium"
                        >
                          {invoice.invoice_number}
                        </button>
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {invoice.client_id}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900 font-medium">
                        {formatCurrency(invoice.total_amount, invoice.currency)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        <StatusBadge status={invoice.status} />
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {formatDate(invoice.invoice_date)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {formatDate(invoice.due_date)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm font-medium">
                        <div className="flex items-center space-x-2">
                          <button
                            onClick={() => handleViewInvoice(invoice.preview_id)}
                            className="text-blue-600 hover:text-blue-900"
                          >
                            View
                          </button>
                          {['DRAFT', 'REJECTED'].includes(invoice.status) && (
                            <button
                              onClick={() => handleEditInvoice(invoice.preview_id)}
                              className="text-blue-600 hover:text-blue-900"
                            >
                              Edit
                            </button>
                          )}
                          {invoice.status === 'PENDING_APPROVAL' && (
                            <button
                              onClick={() => handleApproveInvoice(invoice.preview_id)}
                              className="text-green-600 hover:text-green-900"
                            >
                              Approve
                            </button>
                          )}
                          {invoice.status === 'APPROVED' && (
                            <button
                              onClick={() => handleGenerateInvoice(invoice.preview_id)}
                              className="text-blue-600 hover:text-blue-900"
                            >
                              Generate
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between mt-6">
            <div className="flex items-center">
              <p className="text-sm text-gray-700">
                Page {currentPage} of {totalPages}
              </p>
            </div>
            <div className="flex items-center space-x-2">
              <button
                onClick={() => setCurrentPage(1)}
                disabled={currentPage === 1}
                className="inline-flex items-center px-2 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-500 bg-white hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 19l-7-7 7-7m8 14l-7-7 7-7" />
                </svg>
              </button>
              <button
                onClick={() => setCurrentPage(prev => Math.max(1, prev - 1))}
                disabled={currentPage === 1}
                className="inline-flex items-center px-2 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-500 bg-white hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
                </svg>
              </button>
              
              {/* Page numbers */}
              {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
                let pageNum;
                if (totalPages <= 5) {
                  pageNum = i + 1;
                } else if (currentPage <= 3) {
                  pageNum = i + 1;
                } else if (currentPage >= totalPages - 2) {
                  pageNum = totalPages - 4 + i;
                } else {
                  pageNum = currentPage - 2 + i;
                }
                
                return (
                  <button
                    key={pageNum}
                    onClick={() => setCurrentPage(pageNum)}
                    className={`inline-flex items-center px-4 py-2 border text-sm font-medium rounded-md ${
                      currentPage === pageNum
                        ? 'border-blue-500 bg-blue-50 text-blue-600'
                        : 'border-gray-300 bg-white text-gray-500 hover:bg-gray-50'
                    }`}
                  >
                    {pageNum}
                  </button>
                );
              })}

              <button
                onClick={() => setCurrentPage(prev => Math.min(totalPages, prev + 1))}
                disabled={currentPage === totalPages}
                className="inline-flex items-center px-2 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-500 bg-white hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                </svg>
              </button>
              <button
                onClick={() => setCurrentPage(totalPages)}
                disabled={currentPage === totalPages}
                className="inline-flex items-center px-2 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-500 bg-white hover:bg-gray-50 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 5l7 7-7 7M5 5l7 7-7 7" />
                </svg>
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default InvoicePreviews;