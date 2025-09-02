import React, { useState, useEffect, useMemo } from 'react';
import { 
  CheckCircleIcon, 
  XCircleIcon, 
  ClockIcon, 
  FunnelIcon,
  ChevronDownIcon,
  ChevronUpIcon,
  ExclamationTriangleIcon,
  UserGroupIcon,
  CalendarIcon,
  CurrencyDollarIcon,
  DocumentTextIcon,
  ArrowPathIcon
} from '@heroicons/react/24/outline';
import { CheckCircleIcon as CheckCircleIconSolid } from '@heroicons/react/24/solid';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';

import { 
  getAllPendingApprovals, 
  approveStep, 
  rejectStep,
  bulkApproveInvoices 
} from '../api/invoicing';
import { 
  PendingApprovalResponse, 
  PendingApprovalListResponse,
  ApprovalLevel,
  ApprovalActionRequest 
} from '../api/types';
import LoadingSpinner from '../components/common/LoadingSpinner';
import StatusBadge from '../components/common/StatusBadge';

interface GroupedApprovals {
  [key: string]: {
    level: ApprovalLevel;
    role: string;
    approvals: PendingApprovalResponse[];
    totalAmount: number;
    count: number;
  };
}

interface FilterState {
  role: string;
  level: ApprovalLevel | '';
  priority: 'all' | 'high' | 'medium' | 'low';
  amountRange: 'all' | 'under_1k' | '1k_10k' | 'over_10k';
  dateRange: 'all' | 'today' | 'week' | 'month';
}

interface BulkActionState {
  selectedApprovals: Set<string>;
  isPerformingBulkAction: boolean;
  bulkActionType: 'approve' | 'reject' | null;
}

const PendingApprovals: React.FC = () => {
  const queryClient = useQueryClient();
  const [currentUser] = useState('current_user'); // This would come from auth context
  const [currentUserRole] = useState('manager'); // This would come from auth context
  
  // State management
  const [filters, setFilters] = useState<FilterState>({
    role: '',
    level: '',
    priority: 'all',
    amountRange: 'all',
    dateRange: 'all'
  });
  
  const [bulkAction, setBulkAction] = useState<BulkActionState>({
    selectedApprovals: new Set(),
    isPerformingBulkAction: false,
    bulkActionType: null
  });
  
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set());
  const [showFilters, setShowFilters] = useState(false);
  const [sortBy, setSortBy] = useState<'date' | 'amount' | 'priority'>('date');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');

  // Fetch pending approvals
  const { 
    data: pendingApprovalsData, 
    isLoading, 
    error, 
    refetch 
  } = useQuery<PendingApprovalListResponse>({
    queryKey: ['pendingApprovals'],
    queryFn: getAllPendingApprovals,
    refetchInterval: 30000, // Refresh every 30 seconds
    staleTime: 10000 // Consider data stale after 10 seconds
  });

  // Mutations for approval actions
  const approveMutation = useMutation({
    mutationFn: ({ previewId, request }: { previewId: string; request: ApprovalActionRequest }) =>
      approveStep(previewId, request),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pendingApprovals'] });
      setBulkAction(prev => ({ ...prev, selectedApprovals: new Set() }));
    }
  });

  const rejectMutation = useMutation({
    mutationFn: ({ previewId, request }: { previewId: string; request: ApprovalActionRequest }) =>
      rejectStep(previewId, request),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pendingApprovals'] });
      setBulkAction(prev => ({ ...prev, selectedApprovals: new Set() }));
    }
  });

  const bulkApproveMutation = useMutation({
    mutationFn: bulkApproveInvoices,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pendingApprovals'] });
      setBulkAction(prev => ({ 
        ...prev, 
        selectedApprovals: new Set(),
        isPerformingBulkAction: false,
        bulkActionType: null
      }));
    }
  });

  // Helper functions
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

  const getPriorityLevel = (approval: PendingApprovalResponse): 'high' | 'medium' | 'low' => {
    const daysSinceSubmitted = Math.floor(
      (Date.now() - new Date(approval.submitted_at).getTime()) / (1000 * 60 * 60 * 24)
    );
    
    if (approval.total_amount > 10000 || daysSinceSubmitted > 7) return 'high';
    if (approval.total_amount > 1000 || daysSinceSubmitted > 3) return 'medium';
    return 'low';
  };

  const getPriorityColor = (priority: 'high' | 'medium' | 'low') => {
    switch (priority) {
      case 'high': return 'text-red-600 bg-red-50 border-red-200';
      case 'medium': return 'text-yellow-600 bg-yellow-50 border-yellow-200';
      case 'low': return 'text-green-600 bg-green-50 border-green-200';
    }
  };

  const canUserApprove = (approval: PendingApprovalResponse) => {
    // Check if current user can approve this specific approval
    // This would typically check against the current_level and user's role
    return true; // Simplified for now
  };

  // Filter and group approvals
  const filteredAndGroupedApprovals = useMemo(() => {
    if (!pendingApprovalsData?.pending_approvals) return {};

    let filtered = pendingApprovalsData.pending_approvals;

    // Apply filters
    if (filters.role) {
      filtered = filtered.filter(approval => 
        approval.current_level.toLowerCase().includes(filters.role.toLowerCase())
      );
    }

    if (filters.level) {
      filtered = filtered.filter(approval => approval.current_level === filters.level);
    }

    if (filters.priority !== 'all') {
      filtered = filtered.filter(approval => getPriorityLevel(approval) === filters.priority);
    }

    if (filters.amountRange !== 'all') {
      filtered = filtered.filter(approval => {
        switch (filters.amountRange) {
          case 'under_1k': return approval.total_amount < 1000;
          case '1k_10k': return approval.total_amount >= 1000 && approval.total_amount <= 10000;
          case 'over_10k': return approval.total_amount > 10000;
          default: return true;
        }
      });
    }

    if (filters.dateRange !== 'all') {
      const now = new Date();
      filtered = filtered.filter(approval => {
        const submittedDate = new Date(approval.submitted_at);
        switch (filters.dateRange) {
          case 'today':
            return submittedDate.toDateString() === now.toDateString();
          case 'week':
            const weekAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000);
            return submittedDate >= weekAgo;
          case 'month':
            const monthAgo = new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000);
            return submittedDate >= monthAgo;
          default:
            return true;
        }
      });
    }

    // Sort filtered results
    filtered.sort((a, b) => {
      let comparison = 0;
      switch (sortBy) {
        case 'date':
          comparison = new Date(a.submitted_at).getTime() - new Date(b.submitted_at).getTime();
          break;
        case 'amount':
          comparison = a.total_amount - b.total_amount;
          break;
        case 'priority':
          const priorityOrder = { high: 3, medium: 2, low: 1 };
          comparison = priorityOrder[getPriorityLevel(a)] - priorityOrder[getPriorityLevel(b)];
          break;
      }
      return sortOrder === 'desc' ? -comparison : comparison;
    });

    // Group by level and role
    const grouped: GroupedApprovals = {};
    filtered.forEach(approval => {
      const key = `${approval.current_level}_${approval.current_step}`;
      if (!grouped[key]) {
        grouped[key] = {
          level: approval.current_level,
          role: approval.current_level, // Simplified - would map to actual role
          approvals: [],
          totalAmount: 0,
          count: 0
        };
      }
      grouped[key].approvals.push(approval);
      grouped[key].totalAmount += approval.total_amount;
      grouped[key].count += 1;
    });

    return grouped;
  }, [pendingApprovalsData, filters, sortBy, sortOrder]);

  // Bulk action handlers
  const handleSelectAll = (groupKey: string, checked: boolean) => {
    const group = filteredAndGroupedApprovals[groupKey];
    if (!group) return;

    setBulkAction(prev => {
      const newSelected = new Set(prev.selectedApprovals);
      group.approvals.forEach(approval => {
        if (checked && canUserApprove(approval)) {
          newSelected.add(approval.preview_id);
        } else {
          newSelected.delete(approval.preview_id);
        }
      });
      return { ...prev, selectedApprovals: newSelected };
    });
  };

  const handleSelectApproval = (previewId: string, checked: boolean) => {
    setBulkAction(prev => {
      const newSelected = new Set(prev.selectedApprovals);
      if (checked) {
        newSelected.add(previewId);
      } else {
        newSelected.delete(previewId);
      }
      return { ...prev, selectedApprovals: newSelected };
    });
  };

  const handleBulkAction = async (actionType: 'approve' | 'reject') => {
    if (bulkAction.selectedApprovals.size === 0) return;

    setBulkAction(prev => ({ 
      ...prev, 
      isPerformingBulkAction: true, 
      bulkActionType: actionType 
    }));

    const approvals = Array.from(bulkAction.selectedApprovals).map(previewId => ({
      previewId,
      approvedBy: currentUser,
      approverRole: currentUserRole,
      notes: `Bulk ${actionType} action`
    }));

    try {
      if (actionType === 'approve') {
        await bulkApproveMutation.mutateAsync(approvals);
      } else {
        // For bulk reject, we'd need to implement a similar bulk reject function
        // For now, process individually
        for (const approval of approvals) {
          await rejectMutation.mutateAsync({
            previewId: approval.previewId,
            request: {
              approved_by: approval.approvedBy,
              approver_role: approval.approverRole,
              notes: approval.notes
            }
          });
        }
      }
    } catch (error) {
      console.error(`Bulk ${actionType} failed:`, error);
    }
  };

  const handleSingleAction = async (
    previewId: string, 
    actionType: 'approve' | 'reject',
    notes?: string
  ) => {
    const request: ApprovalActionRequest = {
      approved_by: currentUser,
      approver_role: currentUserRole,
      notes
    };

    try {
      if (actionType === 'approve') {
        await approveMutation.mutateAsync({ previewId, request });
      } else {
        await rejectMutation.mutateAsync({ previewId, request });
      }
    } catch (error) {
      console.error(`${actionType} failed:`, error);
    }
  };

  const toggleGroup = (groupKey: string) => {
    setExpandedGroups(prev => {
      const newExpanded = new Set(prev);
      if (newExpanded.has(groupKey)) {
        newExpanded.delete(groupKey);
      } else {
        newExpanded.add(groupKey);
      }
      return newExpanded;
    });
  };

  // Auto-expand groups on initial load
  useEffect(() => {
    if (Object.keys(filteredAndGroupedApprovals).length > 0 && expandedGroups.size === 0) {
      setExpandedGroups(new Set(Object.keys(filteredAndGroupedApprovals)));
    }
  }, [filteredAndGroupedApprovals]);

  if (isLoading) {
    return (
      <div className="flex justify-center items-center h-64">
        <LoadingSpinner size="large" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-6">
        <div className="flex items-center">
          <ExclamationTriangleIcon className="h-6 w-6 text-red-600 mr-3" />
          <div>
            <h3 className="text-sm font-medium text-red-800">Error Loading Pending Approvals</h3>
            <p className="text-sm text-red-700 mt-1">
              {error instanceof Error ? error.message : 'An unexpected error occurred'}
            </p>
          </div>
        </div>
        <button
          onClick={() => refetch()}
          className="mt-4 inline-flex items-center px-3 py-2 border border-red-300 text-sm font-medium rounded-md text-red-700 bg-red-50 hover:bg-red-100"
        >
          <ArrowPathIcon className="h-4 w-4 mr-2" />
          Retry
        </button>
      </div>
    );
  }

  const totalPendingCount = pendingApprovalsData?.total_count || 0;
  const filteredCount = Object.values(filteredAndGroupedApprovals).reduce(
    (sum, group) => sum + group.count, 0
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white border border-gray-200 rounded-lg p-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Pending Approvals</h1>
            <p className="mt-1 text-sm text-gray-500">
              {filteredCount} of {totalPendingCount} invoices awaiting approval
            </p>
          </div>
          <div className="flex items-center space-x-3">
            <button
              onClick={() => refetch()}
              disabled={isLoading}
              className="inline-flex items-center px-3 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 disabled:opacity-50"
            >
              <ArrowPathIcon className={`h-4 w-4 mr-2 ${isLoading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
            <button
              onClick={() => setShowFilters(!showFilters)}
              className="inline-flex items-center px-3 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
            >
              <FunnelIcon className="h-4 w-4 mr-2" />
              Filters
            </button>
          </div>
        </div>

        {/* Bulk Actions */}
        {bulkAction.selectedApprovals.size > 0 && (
          <div className="mt-4 p-4 bg-blue-50 border border-blue-200 rounded-lg">
            <div className="flex items-center justify-between">
              <div className="flex items-center">
                <CheckCircleIconSolid className="h-5 w-5 text-blue-600 mr-2" />
                <span className="text-sm font-medium text-blue-900">
                  {bulkAction.selectedApprovals.size} invoice{bulkAction.selectedApprovals.size !== 1 ? 's' : ''} selected
                </span>
              </div>
              <div className="flex space-x-2">
                <button
                  onClick={() => handleBulkAction('approve')}
                  disabled={bulkAction.isPerformingBulkAction}
                  className="inline-flex items-center px-3 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-green-600 hover:bg-green-700 disabled:opacity-50"
                >
                  <CheckCircleIcon className="h-4 w-4 mr-2" />
                  Bulk Approve
                </button>
                <button
                  onClick={() => handleBulkAction('reject')}
                  disabled={bulkAction.isPerformingBulkAction}
                  className="inline-flex items-center px-3 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-red-600 hover:bg-red-700 disabled:opacity-50"
                >
                  <XCircleIcon className="h-4 w-4 mr-2" />
                  Bulk Reject
                </button>
                <button
                  onClick={() => setBulkAction(prev => ({ ...prev, selectedApprovals: new Set() }))}
                  className="inline-flex items-center px-3 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                >
                  Clear Selection
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Filters Panel */}
      {showFilters && (
        <div className="bg-white border border-gray-200 rounded-lg p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-4">Filter Options</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">Role</label>
              <select
                value={filters.role}
                onChange={(e) => setFilters(prev => ({ ...prev, role: e.target.value }))}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <option value="">All Roles</option>
                <option value="manager">Manager</option>
                <option value="director">Director</option>
                <option value="executive">Executive</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">Level</label>
              <select
                value={filters.level}
                onChange={(e) => setFilters(prev => ({ ...prev, level: e.target.value as ApprovalLevel | '' }))}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <option value="">All Levels</option>
                <option value="LEVEL_1">Level 1</option>
                <option value="LEVEL_2">Level 2</option>
                <option value="LEVEL_3">Level 3</option>
                <option value="MANAGER">Manager</option>
                <option value="DIRECTOR">Director</option>
                <option value="EXECUTIVE">Executive</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">Priority</label>
              <select
                value={filters.priority}
                onChange={(e) => setFilters(prev => ({ ...prev, priority: e.target.value as FilterState['priority'] }))}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <option value="all">All Priorities</option>
                <option value="high">High Priority</option>
                <option value="medium">Medium Priority</option>
                <option value="low">Low Priority</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">Amount Range</label>
              <select
                value={filters.amountRange}
                onChange={(e) => setFilters(prev => ({ ...prev, amountRange: e.target.value as FilterState['amountRange'] }))}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <option value="all">All Amounts</option>
                <option value="under_1k">Under $1,000</option>
                <option value="1k_10k">$1,000 - $10,000</option>
                <option value="over_10k">Over $10,000</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">Date Range</label>
              <select
                value={filters.dateRange}
                onChange={(e) => setFilters(prev => ({ ...prev, dateRange: e.target.value as FilterState['dateRange'] }))}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <option value="all">All Dates</option>
                <option value="today">Today</option>
                <option value="week">This Week</option>
                <option value="month">This Month</option>
              </select>
            </div>
          </div>
          <div className="mt-4 flex items-center justify-between">
            <div className="flex items-center space-x-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Sort By</label>
                <select
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
                  className="px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="date">Date Submitted</option>
                  <option value="amount">Amount</option>
                  <option value="priority">Priority</option>
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Order</label>
                <select
                  value={sortOrder}
                  onChange={(e) => setSortOrder(e.target.value as typeof sortOrder)}
                  className="px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="desc">Descending</option>
                  <option value="asc">Ascending</option>
                </select>
              </div>
            </div>
            <button
              onClick={() => setFilters({
                role: '',
                level: '',
                priority: 'all',
                amountRange: 'all',
                dateRange: 'all'
              })}
              className="px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
            >
              Clear Filters
            </button>
          </div>
        </div>
      )}

      {/* Grouped Approvals */}
      {Object.keys(filteredAndGroupedApprovals).length === 0 ? (
        <div className="bg-gray-50 border border-gray-200 rounded-lg p-12">
          <div className="text-center">
            <ClockIcon className="mx-auto h-12 w-12 text-gray-400" />
            <h3 className="mt-2 text-sm font-medium text-gray-900">No Pending Approvals</h3>
            <p className="mt-1 text-sm text-gray-500">
              {totalPendingCount === 0 
                ? "There are no invoices awaiting approval at this time."
                : "No approvals match your current filter criteria."
              }
            </p>
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          {Object.entries(filteredAndGroupedApprovals).map(([groupKey, group]) => {
            const isExpanded = expandedGroups.has(groupKey);
            const selectedInGroup = group.approvals.filter(approval => 
              bulkAction.selectedApprovals.has(approval.preview_id)
            ).length;
            const canApproveInGroup = group.approvals.filter(canUserApprove).length;

            return (
              <div key={groupKey} className="bg-white border border-gray-200 rounded-lg overflow-hidden">
                {/* Group Header */}
                <div className="bg-gray-50 px-6 py-4 border-b border-gray-200">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-4">
                      <button
                        onClick={() => toggleGroup(groupKey)}
                        className="flex items-center text-sm font-medium text-gray-900 hover:text-gray-700"
                      >
                        {isExpanded ? (
                          <ChevronUpIcon className="h-5 w-5 mr-2" />
                        ) : (
                          <ChevronDownIcon className="h-5 w-5 mr-2" />
                        )}
                        {group.level} - Step {group.approvals[0]?.current_step}
                      </button>
                      <div className="flex items-center space-x-4 text-sm text-gray-500">
                        <span className="flex items-center">
                          <DocumentTextIcon className="h-4 w-4 mr-1" />
                          {group.count} invoice{group.count !== 1 ? 's' : ''}
                        </span>
                        <span className="flex items-center">
                          <CurrencyDollarIcon className="h-4 w-4 mr-1" />
                          {formatCurrency(group.totalAmount)}
                        </span>
                        <span className="flex items-center">
                          <UserGroupIcon className="h-4 w-4 mr-1" />
                          {group.role}
                        </span>
                      </div>
                    </div>
                    <div className="flex items-center space-x-3">
                      {canApproveInGroup > 0 && (
                        <div className="flex items-center space-x-2">
                          <input
                            type="checkbox"
                            checked={selectedInGroup === canApproveInGroup && canApproveInGroup > 0}
                            onChange={(e) => handleSelectAll(groupKey, e.target.checked)}
                            className="h-4 w-4 text-indigo-600 focus:ring-indigo-500 border-gray-300 rounded"
                          />
                          <span className="text-sm text-gray-500">
                            Select All ({canApproveInGroup})
                          </span>
                        </div>
                      )}
                      <StatusBadge 
                        status={group.level.toLowerCase()} 
                        variant="approval" 
                      />
                    </div>
                  </div>
                </div>

                {/* Group Content */}
                {isExpanded && (
                  <div className="divide-y divide-gray-200">
                    {group.approvals.map((approval) => {
                      const priority = getPriorityLevel(approval);
                      const isSelected = bulkAction.selectedApprovals.has(approval.preview_id);
                      const canApprove = canUserApprove(approval);

                      return (
                        <div key={approval.preview_id} className="p-6 hover:bg-gray-50">
                          <div className="flex items-center justify-between">
                            <div className="flex items-center space-x-4">
                              {canApprove && (
                                <input
                                  type="checkbox"
                                  checked={isSelected}
                                  onChange={(e) => handleSelectApproval(approval.preview_id, e.target.checked)}
                                  className="h-4 w-4 text-indigo-600 focus:ring-indigo-500 border-gray-300 rounded"
                                />
                              )}
                              <div className="flex-1">
                                <div className="flex items-center space-x-3">
                                  <Link
                                    to={`/invoice-previews/${approval.preview_id}`}
                                    className="text-sm font-medium text-indigo-600 hover:text-indigo-500"
                                  >
                                    {approval.invoice_number}
                                  </Link>
                                  <div className={`px-2 py-1 rounded-full text-xs font-medium border ${getPriorityColor(priority)}`}>
                                    {priority.charAt(0).toUpperCase() + priority.slice(1)} Priority
                                  </div>
                                </div>
                                <div className="mt-1 flex items-center space-x-4 text-sm text-gray-500">
                                  <span>Client: {approval.client_id}</span>
                                  <span className="flex items-center">
                                    <CurrencyDollarIcon className="h-4 w-4 mr-1" />
                                    {formatCurrency(approval.total_amount, approval.currency)}
                                  </span>
                                  <span className="flex items-center">
                                    <CalendarIcon className="h-4 w-4 mr-1" />
                                    Due: {formatDate(approval.due_date)}
                                  </span>
                                </div>
                                <div className="mt-1 text-xs text-gray-400">
                                  Submitted by {approval.submitted_by} on {formatDateTime(approval.submitted_at)}
                                </div>
                              </div>
                            </div>
                            
                            {canApprove && (
                              <div className="flex items-center space-x-2">
                                <button
                                  onClick={() => handleSingleAction(approval.preview_id, 'approve')}
                                  disabled={approveMutation.isPending || rejectMutation.isPending}
                                  className="inline-flex items-center px-3 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-green-600 hover:bg-green-700 disabled:opacity-50"
                                >
                                  <CheckCircleIcon className="h-4 w-4 mr-1" />
                                  Approve
                                </button>
                                <button
                                  onClick={() => handleSingleAction(approval.preview_id, 'reject')}
                                  disabled={approveMutation.isPending || rejectMutation.isPending}
                                  className="inline-flex items-center px-3 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-red-600 hover:bg-red-700 disabled:opacity-50"
                                >
                                  <XCircleIcon className="h-4 w-4 mr-1" />
                                  Reject
                                </button>
                                <Link
                                  to={`/invoice-previews/${approval.preview_id}`}
                                  className="inline-flex items-center px-3 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                                >
                                  <DocumentTextIcon className="h-4 w-4 mr-1" />
                                  Review
                                </Link>
                              </div>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default PendingApprovals;