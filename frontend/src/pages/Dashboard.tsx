import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  FaPlus,
  FaClipboardList,
  FaCheckCircle,
  FaExclamationTriangle,
  FaTimesCircle,
  FaQuickbooks,
  FaServer,
  FaDatabase,
  FaChartLine,
  FaUsers,
  FaDollarSign,
  FaClock,
  FaArrowRight,
  FaRefresh
} from 'react-icons/fa';

// Import API functions and types
import { getHealthSummary, isSystemHealthy } from '../api/health';
import { listInvoicePreviews, getAllPendingApprovals } from '../api/invoicing';
import { getQuickBooksConnectionStatus } from '../api/quickbooks';
import {
  InvoicePreviewResponse,
  PendingApprovalResponse,
  QuickBooksConnectionStatus,
  HealthStatus
} from '../api/types';

// ============================================================================
// Types and Interfaces
// ============================================================================

interface DashboardMetric {
  id: string;
  label: string;
  value: string | number;
  status: 'healthy' | 'warning' | 'critical';
  icon: React.ReactNode;
  description?: string;
  trend?: 'up' | 'down' | 'stable';
}

interface QuickAction {
  id: string;
  label: string;
  description: string;
  icon: React.ReactNode;
  href: string;
  color: string;
}

interface SystemOverview {
  totalInvoices: number;
  pendingApprovals: number;
  recentActivity: number;
  systemHealth: 'healthy' | 'warning' | 'critical';
  quickbooksConnected: boolean;
}

// ============================================================================
// Dashboard Component
// ============================================================================

const Dashboard: React.FC = () => {
  // State management
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastRefresh, setLastRefresh] = useState<Date>(new Date());
  
  // Data state
  const [systemOverview, setSystemOverview] = useState<SystemOverview>({
    totalInvoices: 0,
    pendingApprovals: 0,
    recentActivity: 0,
    systemHealth: 'healthy',
    quickbooksConnected: false
  });
  
  const [recentInvoices, setRecentInvoices] = useState<InvoicePreviewResponse[]>([]);
  const [pendingApprovals, setPendingApprovals] = useState<PendingApprovalResponse[]>([]);
  const [quickbooksStatus, setQuickbooksStatus] = useState<QuickBooksConnectionStatus | null>(null);
  const [healthMetrics, setHealthMetrics] = useState<DashboardMetric[]>([]);

  // ============================================================================
  // Data Fetching Functions
  // ============================================================================

  const fetchDashboardData = async () => {
    try {
      setIsLoading(true);
      setError(null);

      // Fetch all data in parallel
      const [
        invoicesResponse,
        pendingApprovalsResponse,
        quickbooksResponse,
        healthResponse,
        systemHealthy
      ] = await Promise.allSettled([
        listInvoicePreviews({ page: 1, page_size: 5 }),
        getAllPendingApprovals(),
        getQuickBooksConnectionStatus(),
        getHealthSummary(),
        isSystemHealthy()
      ]);

      // Process invoice previews
      if (invoicesResponse.status === 'fulfilled') {
        setRecentInvoices(invoicesResponse.value.previews);
        setSystemOverview(prev => ({
          ...prev,
          totalInvoices: invoicesResponse.value.total_count,
          recentActivity: invoicesResponse.value.previews.length
        }));
      }

      // Process pending approvals
      if (pendingApprovalsResponse.status === 'fulfilled') {
        setPendingApprovals(pendingApprovalsResponse.value.pending_approvals.slice(0, 5));
        setSystemOverview(prev => ({
          ...prev,
          pendingApprovals: pendingApprovalsResponse.value.total_count
        }));
      }

      // Process QuickBooks status
      if (quickbooksResponse.status === 'fulfilled') {
        setQuickbooksStatus(quickbooksResponse.value);
        setSystemOverview(prev => ({
          ...prev,
          quickbooksConnected: quickbooksResponse.value.is_connected
        }));
      }

      // Process health metrics
      if (healthResponse.status === 'fulfilled' && systemHealthy.status === 'fulfilled') {
        const health = healthResponse.value;
        const isHealthy = systemHealthy.value;
        
        setSystemOverview(prev => ({
          ...prev,
          systemHealth: isHealthy ? 'healthy' : health.overall_status === 'degraded' ? 'warning' : 'critical'
        }));

        // Create health metrics
        const metrics: DashboardMetric[] = [
          {
            id: 'system_health',
            label: 'System Health',
            value: health.overall_status.toUpperCase(),
            status: isHealthy ? 'healthy' : health.overall_status === 'degraded' ? 'warning' : 'critical',
            icon: <FaServer />,
            description: `Uptime: ${Math.floor(health.metrics.uptime_seconds / 3600)}h`
          },
          {
            id: 'database',
            label: 'Database',
            value: health.systems.database.toUpperCase(),
            status: health.systems.database === 'healthy' ? 'healthy' : 
                   health.systems.database === 'degraded' ? 'warning' : 'critical',
            icon: <FaDatabase />,
            description: `Response: ${health.metrics.response_time_ms}ms`
          },
          {
            id: 'error_rate',
            label: 'Error Rate',
            value: `${health.metrics.error_rate_percent.toFixed(1)}%`,
            status: health.metrics.error_rate_percent < 1 ? 'healthy' : 
                   health.metrics.error_rate_percent < 5 ? 'warning' : 'critical',
            icon: <FaExclamationTriangle />,
            description: 'Last 24 hours'
          },
          {
            id: 'quickbooks',
            label: 'QuickBooks',
            value: health.systems.quickbooks.toUpperCase(),
            status: health.systems.quickbooks === 'healthy' ? 'healthy' : 
                   health.systems.quickbooks === 'degraded' ? 'warning' : 'critical',
            icon: <FaQuickbooks />,
            description: quickbooksStatus?.company_name || 'Not connected'
          }
        ];
        
        setHealthMetrics(metrics);
      }

      setLastRefresh(new Date());
    } catch (err) {
      console.error('Failed to fetch dashboard data:', err);
      setError(err instanceof Error ? err.message : 'Failed to load dashboard data');
    } finally {
      setIsLoading(false);
    }
  };

  // ============================================================================
  // Effects
  // ============================================================================

  useEffect(() => {
    fetchDashboardData();
    
    // Set up auto-refresh every 5 minutes
    const interval = setInterval(fetchDashboardData, 5 * 60 * 1000);
    
    return () => clearInterval(interval);
  }, []);

  // ============================================================================
  // Quick Actions Configuration
  // ============================================================================

  const quickActions: QuickAction[] = [
    {
      id: 'create_invoice',
      label: 'Create Invoice Preview',
      description: 'Start a new invoice from transactions',
      icon: <FaPlus />,
      href: '/invoices/create',
      color: 'bg-blue-500 hover:bg-blue-600'
    },
    {
      id: 'view_invoices',
      label: 'View All Invoices',
      description: 'Browse and manage invoice previews',
      icon: <FaClipboardList />,
      href: '/invoices',
      color: 'bg-green-500 hover:bg-green-600'
    },
    {
      id: 'pending_approvals',
      label: 'Pending Approvals',
      description: `${systemOverview.pendingApprovals} invoices awaiting approval`,
      icon: <FaClock />,
      href: '/approvals',
      color: 'bg-orange-500 hover:bg-orange-600'
    },
    {
      id: 'quickbooks_integration',
      label: 'QuickBooks Integration',
      description: quickbooksStatus?.is_connected ? 'Manage connection' : 'Connect to QuickBooks',
      icon: <FaQuickbooks />,
      href: '/quickbooks',
      color: 'bg-purple-500 hover:bg-purple-600'
    }
  ];

  // ============================================================================
  // Helper Functions
  // ============================================================================

  const getStatusColor = (status: 'healthy' | 'warning' | 'critical') => {
    switch (status) {
      case 'healthy':
        return 'text-green-600 bg-green-100';
      case 'warning':
        return 'text-yellow-600 bg-yellow-100';
      case 'critical':
        return 'text-red-600 bg-red-100';
      default:
        return 'text-gray-600 bg-gray-100';
    }
  };

  const getStatusIcon = (status: 'healthy' | 'warning' | 'critical') => {
    switch (status) {
      case 'healthy':
        return <FaCheckCircle className="text-green-500" />;
      case 'warning':
        return <FaExclamationTriangle className="text-yellow-500" />;
      case 'critical':
        return <FaTimesCircle className="text-red-500" />;
      default:
        return <FaServer className="text-gray-500" />;
    }
  };

  const formatCurrency = (amount: number, currency: string = 'USD') => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: currency
    }).format(amount);
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric'
    });
  };

  // ============================================================================
  // Render Functions
  // ============================================================================

  const renderMetricCard = (metric: DashboardMetric) => (
    <div key={metric.id} className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className={`p-3 rounded-full ${getStatusColor(metric.status)}`}>
            {metric.icon}
          </div>
          <div>
            <h3 className="text-sm font-medium text-gray-500">{metric.label}</h3>
            <p className="text-2xl font-bold text-gray-900">{metric.value}</p>
            {metric.description && (
              <p className="text-xs text-gray-400">{metric.description}</p>
            )}
          </div>
        </div>
        <div className="flex items-center">
          {getStatusIcon(metric.status)}
        </div>
      </div>
    </div>
  );

  const renderQuickActionCard = (action: QuickAction) => (
    <Link
      key={action.id}
      to={action.href}
      className={`${action.color} text-white rounded-lg p-6 shadow-md hover:shadow-lg transition-all duration-200 transform hover:scale-105`}
    >
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className="text-2xl">{action.icon}</div>
          <div>
            <h3 className="text-lg font-semibold">{action.label}</h3>
            <p className="text-sm opacity-90">{action.description}</p>
          </div>
        </div>
        <FaArrowRight className="text-xl opacity-75" />
      </div>
    </Link>
  );

  const renderRecentInvoiceRow = (invoice: InvoicePreviewResponse) => (
    <tr key={invoice.preview_id} className="hover:bg-gray-50">
      <td className="px-6 py-4 whitespace-nowrap">
        <Link
          to={`/invoices/${invoice.preview_id}`}
          className="text-blue-600 hover:text-blue-800 font-medium"
        >
          {invoice.invoice_number}
        </Link>
      </td>
      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
        {invoice.client_id}
      </td>
      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
        {formatCurrency(invoice.total_amount, invoice.currency)}
      </td>
      <td className="px-6 py-4 whitespace-nowrap">
        <span className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${
          invoice.status === 'APPROVED' ? 'bg-green-100 text-green-800' :
          invoice.status === 'PENDING_APPROVAL' ? 'bg-yellow-100 text-yellow-800' :
          invoice.status === 'REJECTED' ? 'bg-red-100 text-red-800' :
          'bg-gray-100 text-gray-800'
        }`}>
          {invoice.status.replace('_', ' ')}
        </span>
      </td>
      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
        {formatDate(invoice.created_at)}
      </td>
    </tr>
  );

  const renderPendingApprovalRow = (approval: PendingApprovalResponse) => (
    <tr key={approval.preview_id} className="hover:bg-gray-50">
      <td className="px-6 py-4 whitespace-nowrap">
        <Link
          to={`/invoices/${approval.preview_id}`}
          className="text-blue-600 hover:text-blue-800 font-medium"
        >
          {approval.invoice_number}
        </Link>
      </td>
      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
        {approval.client_id}
      </td>
      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
        {formatCurrency(approval.total_amount, approval.currency)}
      </td>
      <td className="px-6 py-4 whitespace-nowrap">
        <span className="inline-flex px-2 py-1 text-xs font-semibold rounded-full bg-blue-100 text-blue-800">
          {approval.current_level.replace('_', ' ')}
        </span>
      </td>
      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
        {formatDate(approval.submitted_at)}
      </td>
    </tr>
  );

  // ============================================================================
  // Main Render
  // ============================================================================

  if (error) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="bg-white rounded-lg shadow-md p-8 max-w-md w-full">
          <div className="flex items-center space-x-3 text-red-600 mb-4">
            <FaTimesCircle className="text-2xl" />
            <h2 className="text-xl font-semibold">Error Loading Dashboard</h2>
          </div>
          <p className="text-gray-600 mb-6">{error}</p>
          <button
            onClick={fetchDashboardData}
            className="w-full bg-blue-500 text-white py-2 px-4 rounded-lg hover:bg-blue-600 transition-colors duration-200 flex items-center justify-center space-x-2"
          >
            <FaRefresh />
            <span>Retry</span>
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
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
              <p className="text-sm text-gray-500">
                Last updated: {lastRefresh.toLocaleTimeString()}
              </p>
            </div>
            <button
              onClick={fetchDashboardData}
              disabled={isLoading}
              className="bg-blue-500 text-white px-4 py-2 rounded-lg hover:bg-blue-600 transition-colors duration-200 flex items-center space-x-2 disabled:opacity-50"
            >
              <FaRefresh className={isLoading ? 'animate-spin' : ''} />
              <span>Refresh</span>
            </button>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* System Overview Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          <div className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
            <div className="flex items-center space-x-3">
              <div className="p-3 rounded-full bg-blue-100 text-blue-600">
                <FaClipboardList />
              </div>
              <div>
                <h3 className="text-sm font-medium text-gray-500">Total Invoices</h3>
                <p className="text-2xl font-bold text-gray-900">{systemOverview.totalInvoices}</p>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
            <div className="flex items-center space-x-3">
              <div className="p-3 rounded-full bg-orange-100 text-orange-600">
                <FaClock />
              </div>
              <div>
                <h3 className="text-sm font-medium text-gray-500">Pending Approvals</h3>
                <p className="text-2xl font-bold text-gray-900">{systemOverview.pendingApprovals}</p>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
            <div className="flex items-center space-x-3">
              <div className={`p-3 rounded-full ${
                systemOverview.quickbooksConnected ? 'bg-green-100 text-green-600' : 'bg-red-100 text-red-600'
              }`}>
                <FaQuickbooks />
              </div>
              <div>
                <h3 className="text-sm font-medium text-gray-500">QuickBooks</h3>
                <p className="text-lg font-bold text-gray-900">
                  {systemOverview.quickbooksConnected ? 'Connected' : 'Disconnected'}
                </p>
              </div>
            </div>
          </div>

          <div className="bg-white rounded-lg shadow-md p-6 border border-gray-200">
            <div className="flex items-center space-x-3">
              <div className={`p-3 rounded-full ${getStatusColor(systemOverview.systemHealth)}`}>
                {getStatusIcon(systemOverview.systemHealth)}
              </div>
              <div>
                <h3 className="text-sm font-medium text-gray-500">System Health</h3>
                <p className="text-lg font-bold text-gray-900 capitalize">
                  {systemOverview.systemHealth}
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Health Metrics */}
        <div className="mb-8">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">System Metrics</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {healthMetrics.map(renderMetricCard)}
          </div>
        </div>

        {/* Quick Actions */}
        <div className="mb-8">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">Quick Actions</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {quickActions.map(renderQuickActionCard)}
          </div>
        </div>

        {/* Recent Activity */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          {/* Recent Invoice Previews */}
          <div className="bg-white rounded-lg shadow-md border border-gray-200">
            <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
              <h3 className="text-lg font-semibold text-gray-900">Recent Invoice Previews</h3>
              <Link
                to="/invoices"
                className="text-blue-600 hover:text-blue-800 text-sm font-medium flex items-center space-x-1"
              >
                <span>View All</span>
                <FaArrowRight className="text-xs" />
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Invoice #
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Client
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Amount
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Status
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Created
                    </th>
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-gray-200">
                  {isLoading ? (
                    <tr>
                      <td colSpan={5} className="px-6 py-8 text-center text-gray-500">
                        <div className="flex items-center justify-center space-x-2">
                          <FaRefresh className="animate-spin" />
                          <span>Loading...</span>
                        </div>
                      </td>
                    </tr>
                  ) : recentInvoices.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-6 py-8 text-center text-gray-500">
                        No recent invoice previews
                      </td>
                    </tr>
                  ) : (
                    recentInvoices.map(renderRecentInvoiceRow)
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Pending Approvals */}
          <div className="bg-white rounded-lg shadow-md border border-gray-200">
            <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
              <h3 className="text-lg font-semibold text-gray-900">Pending Approvals</h3>
              <Link
                to="/approvals"
                className="text-blue-600 hover:text-blue-800 text-sm font-medium flex items-center space-x-1"
              >
                <span>View All</span>
                <FaArrowRight className="text-xs" />
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Invoice #
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Client
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Amount
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Level
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Submitted
                    </th>
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-gray-200">
                  {isLoading ? (
                    <tr>
                      <td colSpan={5} className="px-6 py-8 text-center text-gray-500">
                        <div className="flex items-center justify-center space-x-2">
                          <FaRefresh className="animate-spin" />
                          <span>Loading...</span>
                        </div>
                      </td>
                    </tr>
                  ) : pendingApprovals.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-6 py-8 text-center text-gray-500">
                        No pending approvals
                      </td>
                    </tr>
                  ) : (
                    pendingApprovals.map(renderPendingApprovalRow)
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* QuickBooks Status */}
        {quickbooksStatus && (
          <div className="mt-8">
            <div className="bg-white rounded-lg shadow-md border border-gray-200 p-6">
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-3">
                  <div className={`p-3 rounded-full ${
                    quickbooksStatus.is_connected ? 'bg-green-100 text-green-600' : 'bg-red-100 text-red-600'
                  }`}>
                    <FaQuickbooks className="text-xl" />
                  </div>
                  <div>
                    <h3 className="text-lg font-semibold text-gray-900">QuickBooks Integration</h3>
                    <p className="text-sm text-gray-500">
                      {quickbooksStatus.is_connected 
                        ? `Connected to ${quickbooksStatus.company_name || 'QuickBooks'}`
                        : 'Not connected to QuickBooks'
                      }
                    </p>
                    {quickbooksStatus.last_sync_at && (
                      <p className="text-xs text-gray-400">
                        Last sync: {formatDate(quickbooksStatus.last_sync_at)}
                      </p>
                    )}
                  </div>
                </div>
                <Link
                  to="/quickbooks"
                  className="bg-purple-500 text-white px-4 py-2 rounded-lg hover:bg-purple-600 transition-colors duration-200 flex items-center space-x-2"
                >
                  <FaQuickbooks />
                  <span>{quickbooksStatus.is_connected ? 'Manage' : 'Connect'}</span>
                </Link>
              </div>
              {quickbooksStatus.error_message && (
                <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-lg">
                  <p className="text-sm text-red-600">{quickbooksStatus.error_message}</p>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default Dashboard;