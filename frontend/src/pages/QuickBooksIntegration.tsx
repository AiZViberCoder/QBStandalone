import React, { useState, useEffect } from 'react';
import {
  useQuickBooksIntegrationStatus,
  useQuickBooksOAuth,
  useQuickBooksSyncStatus,
  useQuickBooksConnectionTest,
  useQuickBooksSettings,
  useUpdateQuickBooksSettings,
  useQuickBooksData,
} from '../hooks/useQuickBooks';
import { formatQuickBooksError } from '../api/quickbooks';

// Icons (using simple SVG icons for now)
const CheckCircleIcon = () => (
  <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
    <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
  </svg>
);

const XCircleIcon = () => (
  <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
    <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
  </svg>
);

const ExclamationTriangleIcon = () => (
  <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
    <path fillRule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
  </svg>
);

const RefreshIcon = () => (
  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
  </svg>
);

const CogIcon = () => (
  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
  </svg>
);

const LinkIcon = () => (
  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
  </svg>
);

const UnlinkIcon = () => (
  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
  </svg>
);

const SyncIcon = () => (
  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
  </svg>
);

// Status Badge Component
interface StatusBadgeProps {
  status: 'healthy' | 'warning' | 'error';
  children: React.ReactNode;
}

const StatusBadge: React.FC<StatusBadgeProps> = ({ status, children }) => {
  const baseClasses = "inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium";
  const statusClasses = {
    healthy: "bg-green-100 text-green-800",
    warning: "bg-yellow-100 text-yellow-800",
    error: "bg-red-100 text-red-800",
  };

  return (
    <span className={`${baseClasses} ${statusClasses[status]}`}>
      {children}
    </span>
  );
};

// Connection Status Card Component
const ConnectionStatusCard: React.FC = () => {
  const { connectionStatus, companyInfo, isConnected, isHealthy, isLoading, refetch } = useQuickBooksIntegrationStatus();
  const { testConnection } = useQuickBooksConnectionTest();
  const [isTestingConnection, setIsTestingConnection] = useState(false);

  const handleTestConnection = async () => {
    setIsTestingConnection(true);
    try {
      await testConnection.mutateAsync();
    } finally {
      setIsTestingConnection(false);
    }
  };

  const getStatusIcon = () => {
    if (isLoading) return <RefreshIcon />;
    if (isConnected && isHealthy) return <CheckCircleIcon />;
    if (isConnected && !isHealthy) return <ExclamationTriangleIcon />;
    return <XCircleIcon />;
  };

  const getStatusColor = () => {
    if (isLoading) return "text-blue-500";
    if (isConnected && isHealthy) return "text-green-500";
    if (isConnected && !isHealthy) return "text-yellow-500";
    return "text-red-500";
  };

  const getHealthStatus = (): 'healthy' | 'warning' | 'error' => {
    if (!isConnected) return 'error';
    if (!isHealthy) return 'warning';
    return 'healthy';
  };

  return (
    <div className="bg-white shadow rounded-lg p-6">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-medium text-gray-900">Connection Status</h3>
        <div className="flex items-center space-x-2">
          <button
            onClick={handleTestConnection}
            disabled={isTestingConnection || !isConnected}
            className="inline-flex items-center px-3 py-1.5 border border-gray-300 shadow-sm text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <RefreshIcon />
            <span className="ml-1">Test</span>
          </button>
          <button
            onClick={refetch}
            disabled={isLoading}
            className="inline-flex items-center px-3 py-1.5 border border-gray-300 shadow-sm text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
          >
            <RefreshIcon />
            <span className="ml-1">Refresh</span>
          </button>
        </div>
      </div>

      <div className="space-y-4">
        {/* Connection Status */}
        <div className="flex items-center justify-between">
          <div className="flex items-center">
            <div className={`${getStatusColor()} mr-3`}>
              {getStatusIcon()}
            </div>
            <div>
              <p className="text-sm font-medium text-gray-900">
                {isConnected ? 'Connected' : 'Not Connected'}
              </p>
              <p className="text-sm text-gray-500">
                {isConnected ? 'QuickBooks integration is active' : 'No active QuickBooks connection'}
              </p>
            </div>
          </div>
          <StatusBadge status={getHealthStatus()}>
            {connectionStatus?.connection_health || 'Unknown'}
          </StatusBadge>
        </div>

        {/* Company Information */}
        {isConnected && companyInfo && (
          <div className="border-t pt-4">
            <h4 className="text-sm font-medium text-gray-900 mb-2">Company Information</h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
              <div>
                <span className="text-gray-500">Company Name:</span>
                <span className="ml-2 text-gray-900">{companyInfo.company_name}</span>
              </div>
              {companyInfo.legal_name && (
                <div>
                  <span className="text-gray-500">Legal Name:</span>
                  <span className="ml-2 text-gray-900">{companyInfo.legal_name}</span>
                </div>
              )}
              {companyInfo.currency && (
                <div>
                  <span className="text-gray-500">Currency:</span>
                  <span className="ml-2 text-gray-900">{companyInfo.currency}</span>
                </div>
              )}
              {connectionStatus?.realm_id && (
                <div>
                  <span className="text-gray-500">Company ID:</span>
                  <span className="ml-2 text-gray-900 font-mono text-xs">{connectionStatus.realm_id}</span>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Token Information */}
        {isConnected && connectionStatus && (
          <div className="border-t pt-4">
            <h4 className="text-sm font-medium text-gray-900 mb-2">Token Information</h4>
            <div className="space-y-2 text-sm">
              {connectionStatus.token_expires_at && (
                <div>
                  <span className="text-gray-500">Token Expires:</span>
                  <span className="ml-2 text-gray-900">
                    {new Date(connectionStatus.token_expires_at).toLocaleString()}
                  </span>
                </div>
              )}
              {connectionStatus.last_sync_at && (
                <div>
                  <span className="text-gray-500">Last Sync:</span>
                  <span className="ml-2 text-gray-900">
                    {new Date(connectionStatus.last_sync_at).toLocaleString()}
                  </span>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Error Information */}
        {connectionStatus?.error_message && (
          <div className="border-t pt-4">
            <div className="rounded-md bg-red-50 p-4">
              <div className="flex">
                <div className="flex-shrink-0">
                  <XCircleIcon />
                </div>
                <div className="ml-3">
                  <h3 className="text-sm font-medium text-red-800">Connection Error</h3>
                  <div className="mt-2 text-sm text-red-700">
                    <p>{connectionStatus.error_message}</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

// OAuth Management Card Component
const OAuthManagementCard: React.FC = () => {
  const { isConnected } = useQuickBooksIntegrationStatus();
  const {
    isOAuthInProgress,
    oauthError,
    startOAuthFlow,
    disconnect,
    clearError,
  } = useQuickBooksOAuth();

  const handleConnect = async () => {
    try {
      clearError();
      await startOAuthFlow();
    } catch (error) {
      console.error('OAuth flow failed:', error);
    }
  };

  const handleDisconnect = async () => {
    if (window.confirm('Are you sure you want to disconnect from QuickBooks? This will stop all synchronization.')) {
      try {
        await disconnect.mutateAsync();
      } catch (error) {
        console.error('Disconnect failed:', error);
      }
    }
  };

  return (
    <div className="bg-white shadow rounded-lg p-6">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-medium text-gray-900">QuickBooks Connection</h3>
      </div>

      <div className="space-y-4">
        {/* Connection Actions */}
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm font-medium text-gray-900">
              {isConnected ? 'Connected to QuickBooks' : 'Connect to QuickBooks'}
            </p>
            <p className="text-sm text-gray-500">
              {isConnected 
                ? 'Manage your QuickBooks connection and permissions'
                : 'Authorize access to sync invoices with QuickBooks'
              }
            </p>
          </div>
          <div className="flex space-x-3">
            {isConnected ? (
              <button
                onClick={handleDisconnect}
                disabled={disconnect.isPending}
                className="inline-flex items-center px-4 py-2 border border-red-300 shadow-sm text-sm font-medium rounded-md text-red-700 bg-white hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500 disabled:opacity-50"
              >
                <UnlinkIcon />
                <span className="ml-2">
                  {disconnect.isPending ? 'Disconnecting...' : 'Disconnect'}
                </span>
              </button>
            ) : (
              <button
                onClick={handleConnect}
                disabled={isOAuthInProgress}
                className="inline-flex items-center px-4 py-2 border border-transparent shadow-sm text-sm font-medium rounded-md text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
              >
                <LinkIcon />
                <span className="ml-2">
                  {isOAuthInProgress ? 'Connecting...' : 'Connect to QuickBooks'}
                </span>
              </button>
            )}
          </div>
        </div>

        {/* OAuth Error */}
        {oauthError && (
          <div className="rounded-md bg-red-50 p-4">
            <div className="flex">
              <div className="flex-shrink-0">
                <XCircleIcon />
              </div>
              <div className="ml-3">
                <h3 className="text-sm font-medium text-red-800">Connection Failed</h3>
                <div className="mt-2 text-sm text-red-700">
                  <p>{oauthError}</p>
                </div>
                <div className="mt-4">
                  <button
                    onClick={clearError}
                    className="text-sm font-medium text-red-800 hover:text-red-600"
                  >
                    Dismiss
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* OAuth Instructions */}
        {!isConnected && !isOAuthInProgress && (
          <div className="rounded-md bg-blue-50 p-4">
            <div className="flex">
              <div className="flex-shrink-0">
                <svg className="h-5 w-5 text-blue-400" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z" clipRule="evenodd" />
                </svg>
              </div>
              <div className="ml-3">
                <h3 className="text-sm font-medium text-blue-800">How to Connect</h3>
                <div className="mt-2 text-sm text-blue-700">
                  <ol className="list-decimal list-inside space-y-1">
                    <li>Click "Connect to QuickBooks" to start the authorization process</li>
                    <li>You'll be redirected to QuickBooks to sign in and grant permissions</li>
                    <li>After authorization, you'll be redirected back to complete the setup</li>
                    <li>Once connected, invoices can be automatically synced to QuickBooks</li>
                  </ol>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

// Sync Status Card Component
const SyncStatusCard: React.FC = () => {
  const { isConnected } = useQuickBooksIntegrationStatus();
  const { data: syncStatus, isLoading, refetch } = useQuickBooksSyncStatus({
    enabled: isConnected,
  });

  if (!isConnected) {
    return (
      <div className="bg-white shadow rounded-lg p-6">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Sync Status</h3>
        <div className="text-center py-8">
          <p className="text-gray-500">Connect to QuickBooks to view sync status</p>
        </div>
      </div>
    );
  }

  const getSyncHealthStatus = (): 'healthy' | 'warning' | 'error' => {
    if (!syncStatus) return 'error';
    if (syncStatus.sync_health === 'healthy') return 'healthy';
    if (syncStatus.sync_health === 'warning') return 'warning';
    return 'error';
  };

  return (
    <div className="bg-white shadow rounded-lg p-6">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-medium text-gray-900">Sync Status</h3>
        <button
          onClick={() => refetch()}
          disabled={isLoading}
          className="inline-flex items-center px-3 py-1.5 border border-gray-300 shadow-sm text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
        >
          <RefreshIcon />
          <span className="ml-1">Refresh</span>
        </button>
      </div>

      {isLoading ? (
        <div className="animate-pulse space-y-4">
          <div className="h-4 bg-gray-200 rounded w-3/4"></div>
          <div className="h-4 bg-gray-200 rounded w-1/2"></div>
          <div className="h-4 bg-gray-200 rounded w-2/3"></div>
        </div>
      ) : syncStatus ? (
        <div className="space-y-4">
          {/* Overall Sync Health */}
          <div className="flex items-center justify-between">
            <div className="flex items-center">
              <SyncIcon />
              <div className="ml-3">
                <p className="text-sm font-medium text-gray-900">Sync Health</p>
                <p className="text-sm text-gray-500">Overall synchronization status</p>
              </div>
            </div>
            <StatusBadge status={getSyncHealthStatus()}>
              {syncStatus.sync_health}
            </StatusBadge>
          </div>

          {/* Sync Statistics */}
          <div className="border-t pt-4">
            <h4 className="text-sm font-medium text-gray-900 mb-3">Sync Statistics</h4>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div className="text-center">
                <div className="text-2xl font-bold text-gray-900">{syncStatus.total_synced_invoices}</div>
                <div className="text-xs text-gray-500">Total Synced</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-green-600">{syncStatus.successful_syncs}</div>
                <div className="text-xs text-gray-500">Successful</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-red-600">{syncStatus.failed_syncs}</div>
                <div className="text-xs text-gray-500">Failed</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-yellow-600">{syncStatus.pending_syncs}</div>
                <div className="text-xs text-gray-500">Pending</div>
              </div>
            </div>
          </div>

          {/* Performance Metrics */}
          <div className="border-t pt-4">
            <h4 className="text-sm font-medium text-gray-900 mb-3">Performance</h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
              <div>
                <span className="text-gray-500">Error Rate:</span>
                <span className="ml-2 text-gray-900">{syncStatus.error_rate_percent.toFixed(1)}%</span>
              </div>
              <div>
                <span className="text-gray-500">Avg Sync Time:</span>
                <span className="ml-2 text-gray-900">{syncStatus.average_sync_time_ms}ms</span>
              </div>
              {syncStatus.last_sync_timestamp && (
                <div className="md:col-span-2">
                  <span className="text-gray-500">Last Sync:</span>
                  <span className="ml-2 text-gray-900">
                    {new Date(syncStatus.last_sync_timestamp).toLocaleString()}
                  </span>
                </div>
              )}
            </div>
          </div>
        </div>
      ) : (
        <div className="text-center py-8">
          <p className="text-gray-500">Unable to load sync status</p>
        </div>
      )}
    </div>
  );
};

// Integration Settings Card Component
const IntegrationSettingsCard: React.FC = () => {
  const { isConnected } = useQuickBooksIntegrationStatus();
  const { data: settings, isLoading } = useQuickBooksSettings({
    enabled: isConnected,
  });
  const updateSettings = useUpdateQuickBooksSettings();
  const [isEditing, setIsEditing] = useState(false);
  const [formData, setFormData] = useState(settings || {});

  useEffect(() => {
    if (settings) {
      setFormData(settings);
    }
  }, [settings]);

  const handleSave = async () => {
    try {
      await updateSettings.mutateAsync(formData);
      setIsEditing(false);
    } catch (error) {
      console.error('Failed to update settings:', error);
    }
  };

  const handleCancel = () => {
    setFormData(settings || {});
    setIsEditing(false);
  };

  if (!isConnected) {
    return (
      <div className="bg-white shadow rounded-lg p-6">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Integration Settings</h3>
        <div className="text-center py-8">
          <p className="text-gray-500">Connect to QuickBooks to configure settings</p>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white shadow rounded-lg p-6">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-medium text-gray-900">Integration Settings</h3>
        <div className="flex space-x-2">
          {isEditing ? (
            <>
              <button
                onClick={handleCancel}
                disabled={updateSettings.isPending}
                className="inline-flex items-center px-3 py-1.5 border border-gray-300 shadow-sm text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
              >
                Cancel
              </button>
              <button
                onClick={handleSave}
                disabled={updateSettings.isPending}
                className="inline-flex items-center px-3 py-1.5 border border-transparent shadow-sm text-sm font-medium rounded-md text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
              >
                {updateSettings.isPending ? 'Saving...' : 'Save'}
              </button>
            </>
          ) : (
            <button
              onClick={() => setIsEditing(true)}
              className="inline-flex items-center px-3 py-1.5 border border-gray-300 shadow-sm text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
            >
              <CogIcon />
              <span className="ml-1">Edit</span>
            </button>
          )}
        </div>
      </div>

      {isLoading ? (
        <div className="animate-pulse space-y-4">
          <div className="h-4 bg-gray-200 rounded w-3/4"></div>
          <div className="h-4 bg-gray-200 rounded w-1/2"></div>
          <div className="h-4 bg-gray-200 rounded w-2/3"></div>
        </div>
      ) : settings ? (
        <div className="space-y-6">
          {/* Auto Sync Settings */}
          <div>
            <h4 className="text-sm font-medium text-gray-900 mb-3">Automatic Sync</h4>
            <div className="space-y-3">
              <label className="flex items-center">
                <input
                  type="checkbox"
                  checked={formData.auto_sync_enabled || false}
                  onChange={(e) => setFormData({ ...formData, auto_sync_enabled: e.target.checked })}
                  disabled={!isEditing}
                  className="h-4 w-4 text-indigo-600 focus:ring-indigo-500 border-gray-300 rounded disabled:opacity-50"
                />
                <span className="ml-2 text-sm text-gray-900">Enable automatic sync</span>
              </label>
              <label className="flex items-center">
                <input
                  type="checkbox"
                  checked={formData.sync_on_approval || false}
                  onChange={(e) => setFormData({ ...formData, sync_on_approval: e.target.checked })}
                  disabled={!isEditing}
                  className="h-4 w-4 text-indigo-600 focus:ring-indigo-500 border-gray-300 rounded disabled:opacity-50"
                />
                <span className="ml-2 text-sm text-gray-900">Sync on invoice approval</span>
              </label>
            </div>
          </div>

          {/* Invoice Settings */}
          <div className="border-t pt-4">
            <h4 className="text-sm font-medium text-gray-900 mb-3">Invoice Settings</h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700">Default Terms</label>
                <input
                  type="text"
                  value={formData.invoice_settings?.default_terms || ''}
                  onChange={(e) => setFormData({
                    ...formData,
                    invoice_settings: {
                      ...formData.invoice_settings,
                      default_terms: e.target.value
                    }
                  })}
                  disabled={!isEditing}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm disabled:bg-gray-50 disabled:text-gray-500"
                  placeholder="Net 30"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700">Invoice Prefix</label>
                <input
                  type="text"
                  value={formData.invoice_settings?.invoice_prefix || ''}
                  onChange={(e) => setFormData({
                    ...formData,
                    invoice_settings: {
                      ...formData.invoice_settings,
                      invoice_prefix: e.target.value
                    }
                  })}
                  disabled={!isEditing}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm disabled:bg-gray-50 disabled:text-gray-500"
                  placeholder="INV-"
                />
              </div>
            </div>
            <div className="mt-3">
              <label className="flex items-center">
                <input
                  type="checkbox"
                  checked={formData.invoice_settings?.auto_send_invoice || false}
                  onChange={(e) => setFormData({
                    ...formData,
                    invoice_settings: {
                      ...formData.invoice_settings,
                      auto_send_invoice: e.target.checked
                    }
                  })}
                  disabled={!isEditing}
                  className="h-4 w-4 text-indigo-600 focus:ring-indigo-500 border-gray-300 rounded disabled:opacity-50"
                />
                <span className="ml-2 text-sm text-gray-900">Automatically send invoices</span>
              </label>
            </div>
          </div>

          {/* Tax Settings */}
          <div className="border-t pt-4">
            <h4 className="text-sm font-medium text-gray-900 mb-3">Tax Settings</h4>
            <div className="space-y-3">
              <div>
                <label className="block text-sm font-medium text-gray-700">Default Tax Code</label>
                <input
                  type="text"
                  value={formData.tax_settings?.default_tax_code || ''}
                  onChange={(e) => setFormData({
                    ...formData,
                    tax_settings: {
                      ...formData.tax_settings,
                      default_tax_code: e.target.value
                    }
                  })}
                  disabled={!isEditing}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm disabled:bg-gray-50 disabled:text-gray-500"
                  placeholder="TAX"
                />
              </div>
              <label className="flex items-center">
                <input
                  type="checkbox"
                  checked={formData.tax_settings?.auto_calculate_tax || false}
                  onChange={(e) => setFormData({
                    ...formData,
                    tax_settings: {
                      ...formData.tax_settings,
                      auto_calculate_tax: e.target.checked
                    }
                  })}
                  disabled={!isEditing}
                  className="h-4 w-4 text-indigo-600 focus:ring-indigo-500 border-gray-300 rounded disabled:opacity-50"
                />
                <span className="ml-2 text-sm text-gray-900">Auto-calculate tax</span>
              </label>
            </div>
          </div>
        </div>
      ) : (
        <div className="text-center py-8">
          <p className="text-gray-500">Unable to load settings</p>
        </div>
      )}
    </div>
  );
};

// QuickBooks Data Overview Card Component
const QuickBooksDataCard: React.FC = () => {
  const { isConnected } = useQuickBooksIntegrationStatus();
  const { customers, items, isLoading, refetchAll } = useQuickBooksData({
    customersEnabled: isConnected,
    itemsEnabled: isConnected,
    customersParams: { active_only: true, limit: 5 },
    itemsParams: { active_only: true, limit: 5 },
  });

  if (!isConnected) {
    return (
      <div className="bg-white shadow rounded-lg p-6">
        <h3 className="text-lg font-medium text-gray-900 mb-4">QuickBooks Data</h3>
        <div className="text-center py-8">
          <p className="text-gray-500">Connect to QuickBooks to view data</p>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white shadow rounded-lg p-6">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-medium text-gray-900">QuickBooks Data</h3>
        <button
          onClick={refetchAll}
          disabled={isLoading}
          className="inline-flex items-center px-3 py-1.5 border border-gray-300 shadow-sm text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50"
        >
          <RefreshIcon />
          <span className="ml-1">Refresh</span>
        </button>
      </div>

      <div className="space-y-6">
        {/* Customers */}
        <div>
          <h4 className="text-sm font-medium text-gray-900 mb-3">Recent Customers</h4>
          {customers.isLoading ? (
            <div className="animate-pulse space-y-2">
              <div className="h-4 bg-gray-200 rounded w-3/4"></div>
              <div className="h-4 bg-gray-200 rounded w-1/2"></div>
              <div className="h-4 bg-gray-200 rounded w-2/3"></div>
            </div>
          ) : customers.data?.customers?.length ? (
            <div className="space-y-2">
              {customers.data.customers.slice(0, 5).map((customer) => (
                <div key={customer.id} className="flex items-center justify-between py-2 border-b border-gray-100 last:border-b-0">
                  <div>
                    <p className="text-sm font-medium text-gray-900">{customer.name}</p>
                    {customer.company_name && (
                      <p className="text-xs text-gray-500">{customer.company_name}</p>
                    )}
                  </div>
                  <StatusBadge status={customer.active ? 'healthy' : 'error'}>
                    {customer.active ? 'Active' : 'Inactive'}
                  </StatusBadge>
                </div>
              ))}
              <div className="text-xs text-gray-500 text-center pt-2">
                Showing {Math.min(5, customers.data.customers.length)} of {customers.data.total_count} customers
              </div>
            </div>
          ) : (
            <p className="text-sm text-gray-500">No customers found</p>
          )}
        </div>

        {/* Items */}
        <div className="border-t pt-4">
          <h4 className="text-sm font-medium text-gray-900 mb-3">Recent Items</h4>
          {items.isLoading ? (
            <div className="animate-pulse space-y-2">
              <div className="h-4 bg-gray-200 rounded w-3/4"></div>
              <div className="h-4 bg-gray-200 rounded w-1/2"></div>
              <div className="h-4 bg-gray-200 rounded w-2/3"></div>
            </div>
          ) : items.data?.items?.length ? (
            <div className="space-y-2">
              {items.data.items.slice(0, 5).map((item) => (
                <div key={item.id} className="flex items-center justify-between py-2 border-b border-gray-100 last:border-b-0">
                  <div>
                    <p className="text-sm font-medium text-gray-900">{item.name}</p>
                    <div className="flex items-center space-x-2 text-xs text-gray-500">
                      <span>{item.type}</span>
                      {item.unit_price && (
                        <>
                          <span>•</span>
                          <span>${item.unit_price.toFixed(2)}</span>
                        </>
                      )}
                    </div>
                  </div>
                  <StatusBadge status={item.active ? 'healthy' : 'error'}>
                    {item.active ? 'Active' : 'Inactive'}
                  </StatusBadge>
                </div>
              ))}
              <div className="text-xs text-gray-500 text-center pt-2">
                Showing {Math.min(5, items.data.items.length)} of {items.data.total_count} items
              </div>
            </div>
          ) : (
            <p className="text-sm text-gray-500">No items found</p>
          )}
        </div>
      </div>
    </div>
  );
};

// Main QuickBooks Integration Page Component
const QuickBooksIntegration: React.FC = () => {
  const { isLoading, hasErrors, errors } = useQuickBooksIntegrationStatus();

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* Page Header */}
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900">QuickBooks Integration</h1>
        <p className="mt-2 text-gray-600">
          Manage your QuickBooks connection, sync settings, and monitor integration health.
        </p>
      </div>

      {/* Global Error Display */}
      {hasErrors && (
        <div className="mb-6 rounded-md bg-red-50 p-4">
          <div className="flex">
            <div className="flex-shrink-0">
              <XCircleIcon />
            </div>
            <div className="ml-3">
              <h3 className="text-sm font-medium text-red-800">Integration Errors</h3>
              <div className="mt-2 text-sm text-red-700">
                <ul className="list-disc list-inside space-y-1">
                  {errors.connection && <li>Connection: {formatQuickBooksError(errors.connection)}</li>}
                  {errors.sync && <li>Sync: {formatQuickBooksError(errors.sync)}</li>}
                  {errors.company && <li>Company: {formatQuickBooksError(errors.company)}</li>}
                </ul>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Loading State */}
      {isLoading && (
        <div className="mb-6 rounded-md bg-blue-50 p-4">
          <div className="flex">
            <div className="flex-shrink-0">
              <RefreshIcon />
            </div>
            <div className="ml-3">
              <h3 className="text-sm font-medium text-blue-800">Loading Integration Status</h3>
              <p className="mt-1 text-sm text-blue-700">
                Checking QuickBooks connection and retrieving integration data...
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left Column */}
        <div className="space-y-6">
          <ConnectionStatusCard />
          <OAuthManagementCard />
          <SyncStatusCard />
        </div>

        {/* Right Column */}
        <div className="space-y-6">
          <IntegrationSettingsCard />
          <QuickBooksDataCard />
        </div>
      </div>
    </div>
  );
};

export default QuickBooksIntegration;