import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useCallback, useState } from 'react';
import {
  getConnectionStatus,
  testConnection,
  initiateOAuth,
  handleOAuthCallback,
  refreshAccessToken,
  disconnectQuickBooks,
  syncInvoiceToQuickBooks,
  getInvoiceSyncHistory,
  getSyncStatus,
  retrySyncInvoice,
  getQuickBooksCustomers,
  getQuickBooksItems,
  getCompanyInfo,
  getIntegrationSettings,
  updateIntegrationSettings,
  handleOAuthWindow,
  formatQuickBooksError,
} from '../api/quickbooks';
import type {
  QuickBooksConnectionStatus,
  QuickBooksTokenResponse,
  QuickBooksOAuthRequest,
  QuickBooksCallbackRequest,
  QuickBooksInvoiceData,
  QuickBooksSyncResponse,
} from '../api/types';

// ============================================================================
// Query Keys for React Query
// ============================================================================

export const quickBooksKeys = {
  all: ['quickbooks'] as const,
  connection: () => [...quickBooksKeys.all, 'connection'] as const,
  connectionStatus: () => [...quickBooksKeys.connection(), 'status'] as const,
  connectionTest: () => [...quickBooksKeys.connection(), 'test'] as const,
  sync: () => [...quickBooksKeys.all, 'sync'] as const,
  syncStatus: () => [...quickBooksKeys.sync(), 'status'] as const,
  syncHistory: (previewId: string) => [...quickBooksKeys.sync(), 'history', previewId] as const,
  data: () => [...quickBooksKeys.all, 'data'] as const,
  customers: (params?: any) => [...quickBooksKeys.data(), 'customers', params] as const,
  items: (params?: any) => [...quickBooksKeys.data(), 'items', params] as const,
  company: () => [...quickBooksKeys.data(), 'company'] as const,
  settings: () => [...quickBooksKeys.all, 'settings'] as const,
};

// ============================================================================
// Connection Status Hooks
// ============================================================================

/**
 * Hook to get QuickBooks connection status
 * Returns connection health, company info, and token status
 */
export const useQuickBooksConnectionStatus = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: quickBooksKeys.connectionStatus(),
    queryFn: getConnectionStatus,
    refetchInterval: options?.refetchInterval || 30000, // Refetch every 30 seconds
    enabled: options?.enabled ?? true,
    staleTime: 10000, // Consider data stale after 10 seconds
    retry: (failureCount, error: any) => {
      // Don't retry if it's an authentication error
      if (error?.response?.status === 401 || error?.response?.status === 403) {
        return false;
      }
      return failureCount < 3;
    },
  });
};

/**
 * Hook to test QuickBooks connection
 * Performs a test API call to verify connection health
 */
export const useQuickBooksConnectionTest = () => {
  return useMutation({
    mutationFn: testConnection,
    onError: (error) => {
      console.error('QuickBooks connection test failed:', formatQuickBooksError(error));
    },
  });
};

// ============================================================================
// OAuth Flow Hooks
// ============================================================================

/**
 * Hook for managing QuickBooks OAuth flow
 * Provides functions to initiate OAuth and handle the complete flow
 */
export const useQuickBooksOAuth = () => {
  const queryClient = useQueryClient();
  const [isOAuthInProgress, setIsOAuthInProgress] = useState(false);
  const [oauthError, setOauthError] = useState<string | null>(null);

  const initiateOAuthMutation = useMutation({
    mutationFn: (request?: QuickBooksOAuthRequest) => initiateOAuth(request),
    onError: (error) => {
      setOauthError(formatQuickBooksError(error));
      setIsOAuthInProgress(false);
    },
  });

  const handleCallbackMutation = useMutation({
    mutationFn: (request: QuickBooksCallbackRequest) => handleOAuthCallback(request),
    onSuccess: (tokens) => {
      // Invalidate connection status to refetch with new tokens
      queryClient.invalidateQueries({ queryKey: quickBooksKeys.connection() });
      queryClient.invalidateQueries({ queryKey: quickBooksKeys.settings() });
      setIsOAuthInProgress(false);
      setOauthError(null);
    },
    onError: (error) => {
      setOauthError(formatQuickBooksError(error));
      setIsOAuthInProgress(false);
    },
  });

  const refreshTokenMutation = useMutation({
    mutationFn: refreshAccessToken,
    onSuccess: () => {
      // Invalidate connection status to refetch with new tokens
      queryClient.invalidateQueries({ queryKey: quickBooksKeys.connection() });
    },
    onError: (error) => {
      console.error('Token refresh failed:', formatQuickBooksError(error));
    },
  });

  const disconnectMutation = useMutation({
    mutationFn: disconnectQuickBooks,
    onSuccess: () => {
      // Invalidate all QuickBooks queries after disconnect
      queryClient.invalidateQueries({ queryKey: quickBooksKeys.all });
    },
    onError: (error) => {
      console.error('Disconnect failed:', formatQuickBooksError(error));
    },
  });

  /**
   * Start the OAuth flow with popup window
   */
  const startOAuthFlow = useCallback(
    async (request?: QuickBooksOAuthRequest) => {
      try {
        setIsOAuthInProgress(true);
        setOauthError(null);

        const oauthResponse = await initiateOAuthMutation.mutateAsync(request);

        return new Promise<QuickBooksTokenResponse>((resolve, reject) => {
          handleOAuthWindow(
            oauthResponse.authorization_url,
            (tokens) => {
              resolve(tokens);
            },
            (error) => {
              setOauthError(error);
              setIsOAuthInProgress(false);
              reject(new Error(error));
            },
            () => {
              setIsOAuthInProgress(false);
              reject(new Error('OAuth flow was cancelled'));
            }
          );
        });
      } catch (error) {
        setIsOAuthInProgress(false);
        throw error;
      }
    },
    [initiateOAuthMutation]
  );

  return {
    // State
    isOAuthInProgress,
    oauthError,
    
    // Mutations
    initiateOAuth: initiateOAuthMutation,
    handleCallback: handleCallbackMutation,
    refreshToken: refreshTokenMutation,
    disconnect: disconnectMutation,
    
    // Helper functions
    startOAuthFlow,
    clearError: () => setOauthError(null),
  };
};

// ============================================================================
// Sync Operations Hooks
// ============================================================================

/**
 * Hook to get overall sync status
 * Returns summary of sync operations and health
 */
export const useQuickBooksSyncStatus = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: quickBooksKeys.syncStatus(),
    queryFn: getSyncStatus,
    refetchInterval: options?.refetchInterval || 60000, // Refetch every minute
    enabled: options?.enabled ?? true,
    staleTime: 30000, // Consider data stale after 30 seconds
  });
};

/**
 * Hook to get sync history for a specific invoice
 */
export const useInvoiceSyncHistory = (previewId: string, enabled = true) => {
  return useQuery({
    queryKey: quickBooksKeys.syncHistory(previewId),
    queryFn: () => getInvoiceSyncHistory(previewId),
    enabled: enabled && !!previewId,
    staleTime: 30000,
  });
};

/**
 * Hook to sync invoice to QuickBooks
 */
export const useSyncInvoiceToQuickBooks = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ previewId, invoiceData }: {
      previewId: string;
      invoiceData?: Partial<QuickBooksInvoiceData>;
    }) => syncInvoiceToQuickBooks(previewId, invoiceData),
    onSuccess: (data, variables) => {
      // Invalidate sync status and history
      queryClient.invalidateQueries({ queryKey: quickBooksKeys.syncStatus() });
      queryClient.invalidateQueries({ 
        queryKey: quickBooksKeys.syncHistory(variables.previewId) 
      });
    },
    onError: (error) => {
      console.error('Invoice sync failed:', formatQuickBooksError(error));
    },
  });
};

/**
 * Hook to retry failed sync
 */
export const useRetrySyncInvoice = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (previewId: string) => retrySyncInvoice(previewId),
    onSuccess: (data, previewId) => {
      // Invalidate sync status and history
      queryClient.invalidateQueries({ queryKey: quickBooksKeys.syncStatus() });
      queryClient.invalidateQueries({ 
        queryKey: quickBooksKeys.syncHistory(previewId) 
      });
    },
    onError: (error) => {
      console.error('Sync retry failed:', formatQuickBooksError(error));
    },
  });
};

// ============================================================================
// QuickBooks Data Hooks
// ============================================================================

/**
 * Hook to get QuickBooks customers
 */
export const useQuickBooksCustomers = (params?: {
  active_only?: boolean;
  limit?: number;
  offset?: number;
}, options?: {
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: quickBooksKeys.customers(params),
    queryFn: () => getQuickBooksCustomers(params),
    enabled: options?.enabled ?? true,
    staleTime: 5 * 60 * 1000, // 5 minutes
    retry: (failureCount, error: any) => {
      // Don't retry if not connected to QuickBooks
      if (error?.response?.status === 401 || error?.response?.status === 403) {
        return false;
      }
      return failureCount < 2;
    },
  });
};

/**
 * Hook to get QuickBooks items
 */
export const useQuickBooksItems = (params?: {
  active_only?: boolean;
  type?: 'Service' | 'Inventory' | 'NonInventory';
  limit?: number;
  offset?: number;
}, options?: {
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: quickBooksKeys.items(params),
    queryFn: () => getQuickBooksItems(params),
    enabled: options?.enabled ?? true,
    staleTime: 5 * 60 * 1000, // 5 minutes
    retry: (failureCount, error: any) => {
      // Don't retry if not connected to QuickBooks
      if (error?.response?.status === 401 || error?.response?.status === 403) {
        return false;
      }
      return failureCount < 2;
    },
  });
};

/**
 * Hook to get QuickBooks company information
 */
export const useQuickBooksCompanyInfo = (options?: {
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: quickBooksKeys.company(),
    queryFn: getCompanyInfo,
    enabled: options?.enabled ?? true,
    staleTime: 10 * 60 * 1000, // 10 minutes
    retry: (failureCount, error: any) => {
      // Don't retry if not connected to QuickBooks
      if (error?.response?.status === 401 || error?.response?.status === 403) {
        return false;
      }
      return failureCount < 2;
    },
  });
};

// ============================================================================
// Settings Hooks
// ============================================================================

/**
 * Hook to get QuickBooks integration settings
 */
export const useQuickBooksSettings = (options?: {
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: quickBooksKeys.settings(),
    queryFn: getIntegrationSettings,
    enabled: options?.enabled ?? true,
    staleTime: 2 * 60 * 1000, // 2 minutes
  });
};

/**
 * Hook to update QuickBooks integration settings
 */
export const useUpdateQuickBooksSettings = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: updateIntegrationSettings,
    onSuccess: () => {
      // Invalidate settings to refetch updated values
      queryClient.invalidateQueries({ queryKey: quickBooksKeys.settings() });
    },
    onError: (error) => {
      console.error('Settings update failed:', formatQuickBooksError(error));
    },
  });
};

// ============================================================================
// Composite Hooks
// ============================================================================

/**
 * Hook that provides complete QuickBooks integration status
 * Combines connection status, sync status, and company info
 */
export const useQuickBooksIntegrationStatus = () => {
  const connectionStatus = useQuickBooksConnectionStatus();
  const syncStatus = useQuickBooksSyncStatus({
    enabled: connectionStatus.data?.is_connected ?? false,
  });
  const companyInfo = useQuickBooksCompanyInfo({
    enabled: connectionStatus.data?.is_connected ?? false,
  });

  const isConnected = connectionStatus.data?.is_connected ?? false;
  const isHealthy = connectionStatus.data?.connection_health === 'healthy';
  const hasErrors = connectionStatus.isError || syncStatus.isError || companyInfo.isError;
  
  return {
    // Connection data
    connectionStatus: connectionStatus.data,
    syncStatus: syncStatus.data,
    companyInfo: companyInfo.data,
    
    // Loading states
    isLoading: connectionStatus.isLoading || 
               (isConnected && (syncStatus.isLoading || companyInfo.isLoading)),
    
    // Status flags
    isConnected,
    isHealthy,
    hasErrors,
    
    // Error information
    errors: {
      connection: connectionStatus.error,
      sync: syncStatus.error,
      company: companyInfo.error,
    },
    
    // Refetch functions
    refetch: () => {
      connectionStatus.refetch();
      if (isConnected) {
        syncStatus.refetch();
        companyInfo.refetch();
      }
    },
  };
};

/**
 * Hook for managing QuickBooks data operations
 * Provides customers, items, and related operations
 */
export const useQuickBooksData = (options?: {
  customersEnabled?: boolean;
  itemsEnabled?: boolean;
  customersParams?: Parameters<typeof useQuickBooksCustomers>[0];
  itemsParams?: Parameters<typeof useQuickBooksItems>[0];
}) => {
  const customers = useQuickBooksCustomers(
    options?.customersParams,
    { enabled: options?.customersEnabled ?? true }
  );
  
  const items = useQuickBooksItems(
    options?.itemsParams,
    { enabled: options?.itemsEnabled ?? true }
  );

  return {
    customers: {
      data: customers.data,
      isLoading: customers.isLoading,
      error: customers.error,
      refetch: customers.refetch,
    },
    items: {
      data: items.data,
      isLoading: items.isLoading,
      error: items.error,
      refetch: items.refetch,
    },
    isLoading: customers.isLoading || items.isLoading,
    hasErrors: customers.isError || items.isError,
    refetchAll: () => {
      customers.refetch();
      items.refetch();
    },
  };
};

/**
 * Hook for complete invoice sync management
 * Combines sync operations with history tracking
 */
export const useInvoiceSyncManagement = (previewId?: string) => {
  const syncHistory = useInvoiceSyncHistory(previewId || '', !!previewId);
  const syncInvoice = useSyncInvoiceToQuickBooks();
  const retrySync = useRetrySyncInvoice();

  const lastSyncAttempt = syncHistory.data?.sync_attempts?.[0];
  const hasSuccessfulSync = syncHistory.data?.last_successful_sync;
  const hasPendingSync = lastSyncAttempt?.status === 'pending';
  const hasFailedSync = lastSyncAttempt?.status === 'failed';

  return {
    // History data
    syncHistory: syncHistory.data,
    lastSyncAttempt,
    hasSuccessfulSync,
    hasPendingSync,
    hasFailedSync,
    
    // Loading states
    isLoadingHistory: syncHistory.isLoading,
    isSyncing: syncInvoice.isPending,
    isRetrying: retrySync.isPending,
    
    // Operations
    syncInvoice: (invoiceData?: Partial<QuickBooksInvoiceData>) => {
      if (!previewId) {
        throw new Error('Preview ID is required for sync operation');
      }
      return syncInvoice.mutate({ previewId, invoiceData });
    },
    
    retrySync: () => {
      if (!previewId) {
        throw new Error('Preview ID is required for retry operation');
      }
      return retrySync.mutate(previewId);
    },
    
    // Utility functions
    canSync: !!previewId && !hasPendingSync && !syncInvoice.isPending,
    canRetry: !!previewId && hasFailedSync && !retrySync.isPending,
    
    // Refetch
    refetchHistory: syncHistory.refetch,
  };
};

// ============================================================================
// Export all hooks
// ============================================================================

export default {
  // Connection
  useQuickBooksConnectionStatus,
  useQuickBooksConnectionTest,
  
  // OAuth
  useQuickBooksOAuth,
  
  // Sync
  useQuickBooksSyncStatus,
  useInvoiceSyncHistory,
  useSyncInvoiceToQuickBooks,
  useRetrySyncInvoice,
  
  // Data
  useQuickBooksCustomers,
  useQuickBooksItems,
  useQuickBooksCompanyInfo,
  
  // Settings
  useQuickBooksSettings,
  useUpdateQuickBooksSettings,
  
  // Composite
  useQuickBooksIntegrationStatus,
  useQuickBooksData,
  useInvoiceSyncManagement,
};