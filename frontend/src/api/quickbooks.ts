import { apiClient } from './client';
import type {
  QuickBooksOAuthRequest,
  QuickBooksOAuthResponse,
  QuickBooksCallbackRequest,
  QuickBooksTokenResponse,
  QuickBooksConnectionStatus,
  QuickBooksInvoiceData,
  QuickBooksSyncResponse,
  ApiResponse
} from './types';

// ============================================================================
// QuickBooks OAuth Integration API Functions
// ============================================================================

/**
 * Initiate QuickBooks OAuth flow
 * Generates authorization URL for user to grant access
 */
export const initiateOAuth = async (
  request: QuickBooksOAuthRequest = {}
): Promise<QuickBooksOAuthResponse> => {
  const response = await apiClient.post<ApiResponse<QuickBooksOAuthResponse>>(
    '/api/quickbooks/oauth/initiate',
    request
  );
  return response.data.data;
};

/**
 * Handle OAuth callback from QuickBooks
 * Exchanges authorization code for access and refresh tokens
 */
export const handleOAuthCallback = async (
  request: QuickBooksCallbackRequest
): Promise<QuickBooksTokenResponse> => {
  const response = await apiClient.post<ApiResponse<QuickBooksTokenResponse>>(
    '/api/quickbooks/oauth/callback',
    request
  );
  return response.data.data;
};

/**
 * Get current QuickBooks connection status
 * Returns connection health, company info, and token status
 */
export const getConnectionStatus = async (): Promise<QuickBooksConnectionStatus> => {
  const response = await apiClient.get<ApiResponse<QuickBooksConnectionStatus>>(
    '/api/quickbooks/connection/status'
  );
  return response.data.data;
};

/**
 * Refresh QuickBooks access token
 * Uses stored refresh token to get new access token
 */
export const refreshAccessToken = async (): Promise<QuickBooksTokenResponse> => {
  const response = await apiClient.post<ApiResponse<QuickBooksTokenResponse>>(
    '/api/quickbooks/oauth/refresh'
  );
  return response.data.data;
};

/**
 * Disconnect from QuickBooks
 * Revokes tokens and clears connection
 */
export const disconnectQuickBooks = async (): Promise<{ success: boolean; message: string }> => {
  const response = await apiClient.post<ApiResponse<{ success: boolean; message: string }>>(
    '/api/quickbooks/connection/disconnect'
  );
  return response.data.data;
};

/**
 * Test QuickBooks connection
 * Performs a test API call to verify connection health
 */
export const testConnection = async (): Promise<{
  success: boolean;
  company_name?: string;
  response_time_ms: number;
  error?: string;
}> => {
  const response = await apiClient.get<ApiResponse<{
    success: boolean;
    company_name?: string;
    response_time_ms: number;
    error?: string;
  }>>('/api/quickbooks/connection/test');
  return response.data.data;
};

// ============================================================================
// QuickBooks Data Synchronization
// ============================================================================

/**
 * Sync invoice to QuickBooks
 * Sends invoice data to QuickBooks and returns sync status
 */
export const syncInvoiceToQuickBooks = async (
  previewId: string,
  invoiceData?: Partial<QuickBooksInvoiceData>
): Promise<QuickBooksSyncResponse> => {
  const response = await apiClient.post<ApiResponse<QuickBooksSyncResponse>>(
    `/api/quickbooks/sync/invoice/${previewId}`,
    invoiceData || {}
  );
  return response.data.data;
};

/**
 * Get QuickBooks customers
 * Fetches customer list from QuickBooks for client mapping
 */
export const getQuickBooksCustomers = async (params?: {
  active_only?: boolean;
  limit?: number;
  offset?: number;
}): Promise<{
  customers: Array<{
    id: string;
    name: string;
    company_name?: string;
    email?: string;
    active: boolean;
  }>;
  total_count: number;
}> => {
  const response = await apiClient.get<ApiResponse<{
    customers: Array<{
      id: string;
      name: string;
      company_name?: string;
      email?: string;
      active: boolean;
    }>;
    total_count: number;
  }>>('/api/quickbooks/customers', { params });
  return response.data.data;
};

/**
 * Get QuickBooks items
 * Fetches item list from QuickBooks for line item mapping
 */
export const getQuickBooksItems = async (params?: {
  active_only?: boolean;
  type?: 'Service' | 'Inventory' | 'NonInventory';
  limit?: number;
  offset?: number;
}): Promise<{
  items: Array<{
    id: string;
    name: string;
    description?: string;
    unit_price?: number;
    type: string;
    active: boolean;
  }>;
  total_count: number;
}> => {
  const response = await apiClient.get<ApiResponse<{
    items: Array<{
      id: string;
      name: string;
      description?: string;
      unit_price?: number;
      type: string;
      active: boolean;
    }>;
    total_count: number;
  }>>('/api/quickbooks/items', { params });
  return response.data.data;
};

/**
 * Get QuickBooks company information
 * Fetches company details from QuickBooks
 */
export const getCompanyInfo = async (): Promise<{
  company_name: string;
  legal_name?: string;
  address?: {
    line1?: string;
    line2?: string;
    city?: string;
    state?: string;
    postal_code?: string;
    country?: string;
  };
  phone?: string;
  email?: string;
  website?: string;
  fiscal_year_start_month?: number;
  currency?: string;
}> => {
  const response = await apiClient.get<ApiResponse<{
    company_name: string;
    legal_name?: string;
    address?: {
      line1?: string;
      line2?: string;
      city?: string;
      state?: string;
      postal_code?: string;
      country?: string;
    };
    phone?: string;
    email?: string;
    website?: string;
    fiscal_year_start_month?: number;
    currency?: string;
  }>>('/api/quickbooks/company');
  return response.data.data;
};

// ============================================================================
// QuickBooks Sync History and Status
// ============================================================================

/**
 * Get sync history for an invoice
 * Returns history of sync attempts for a specific invoice
 */
export const getInvoiceSyncHistory = async (previewId: string): Promise<{
  preview_id: string;
  sync_attempts: Array<{
    attempt_id: string;
    status: 'success' | 'failed' | 'pending';
    quickbooks_invoice_id?: string;
    quickbooks_invoice_number?: string;
    error_message?: string;
    sync_timestamp: string;
    duration_ms?: number;
  }>;
  total_attempts: number;
  last_successful_sync?: string;
}> => {
  const response = await apiClient.get<ApiResponse<{
    preview_id: string;
    sync_attempts: Array<{
      attempt_id: string;
      status: 'success' | 'failed' | 'pending';
      quickbooks_invoice_id?: string;
      quickbooks_invoice_number?: string;
      error_message?: string;
      sync_timestamp: string;
      duration_ms?: number;
    }>;
    total_attempts: number;
    last_successful_sync?: string;
  }>>(`/api/quickbooks/sync/history/${previewId}`);
  return response.data.data;
};

/**
 * Get overall sync status
 * Returns summary of sync operations and health
 */
export const getSyncStatus = async (): Promise<{
  total_synced_invoices: number;
  successful_syncs: number;
  failed_syncs: number;
  pending_syncs: number;
  last_sync_timestamp?: string;
  sync_health: 'healthy' | 'warning' | 'error';
  error_rate_percent: number;
  average_sync_time_ms: number;
}> => {
  const response = await apiClient.get<ApiResponse<{
    total_synced_invoices: number;
    successful_syncs: number;
    failed_syncs: number;
    pending_syncs: number;
    last_sync_timestamp?: string;
    sync_health: 'healthy' | 'warning' | 'error';
    error_rate_percent: number;
    average_sync_time_ms: number;
  }>>('/api/quickbooks/sync/status');
  return response.data.data;
};

/**
 * Retry failed sync
 * Retries a previously failed sync operation
 */
export const retrySyncInvoice = async (previewId: string): Promise<QuickBooksSyncResponse> => {
  const response = await apiClient.post<ApiResponse<QuickBooksSyncResponse>>(
    `/api/quickbooks/sync/retry/${previewId}`
  );
  return response.data.data;
};

// ============================================================================
// QuickBooks Configuration and Settings
// ============================================================================

/**
 * Get QuickBooks integration settings
 * Returns current configuration for QuickBooks integration
 */
export const getIntegrationSettings = async (): Promise<{
  auto_sync_enabled: boolean;
  sync_on_approval: boolean;
  default_customer_id?: string;
  default_item_mapping: {
    [key: string]: string;
  };
  tax_settings: {
    default_tax_code?: string;
    auto_calculate_tax: boolean;
  };
  invoice_settings: {
    default_terms?: string;
    auto_send_invoice: boolean;
    invoice_prefix?: string;
  };
}> => {
  const response = await apiClient.get<ApiResponse<{
    auto_sync_enabled: boolean;
    sync_on_approval: boolean;
    default_customer_id?: string;
    default_item_mapping: {
      [key: string]: string;
    };
    tax_settings: {
      default_tax_code?: string;
      auto_calculate_tax: boolean;
    };
    invoice_settings: {
      default_terms?: string;
      auto_send_invoice: boolean;
      invoice_prefix?: string;
    };
  }>>('/api/quickbooks/settings');
  return response.data.data;
};

/**
 * Update QuickBooks integration settings
 * Updates configuration for QuickBooks integration
 */
export const updateIntegrationSettings = async (settings: {
  auto_sync_enabled?: boolean;
  sync_on_approval?: boolean;
  default_customer_id?: string;
  default_item_mapping?: {
    [key: string]: string;
  };
  tax_settings?: {
    default_tax_code?: string;
    auto_calculate_tax?: boolean;
  };
  invoice_settings?: {
    default_terms?: string;
    auto_send_invoice?: boolean;
    invoice_prefix?: string;
  };
}): Promise<{ success: boolean; message: string }> => {
  const response = await apiClient.put<ApiResponse<{ success: boolean; message: string }>>(
    '/api/quickbooks/settings',
    settings
  );
  return response.data.data;
};

// ============================================================================
// Utility Functions
// ============================================================================

/**
 * Generate QuickBooks OAuth URL
 * Helper function to generate OAuth URL with proper parameters
 */
export const generateOAuthUrl = (
  clientId: string,
  redirectUri: string,
  state?: string,
  scope: string = 'com.intuit.quickbooks.accounting'
): string => {
  const params = new URLSearchParams({
    client_id: clientId,
    scope,
    redirect_uri: redirectUri,
    response_type: 'code',
    access_type: 'offline',
    ...(state && { state })
  });

  return `https://appcenter.intuit.com/connect/oauth2?${params.toString()}`;
};

/**
 * Parse OAuth callback URL
 * Helper function to extract parameters from OAuth callback URL
 */
export const parseOAuthCallback = (url: string): {
  code?: string;
  state?: string;
  realm_id?: string;
  error?: string;
  error_description?: string;
} => {
  try {
    const urlObj = new URL(url);
    const params = urlObj.searchParams;

    return {
      code: params.get('code') || undefined,
      state: params.get('state') || undefined,
      realm_id: params.get('realmId') || undefined,
      error: params.get('error') || undefined,
      error_description: params.get('error_description') || undefined,
    };
  } catch (error) {
    console.error('Error parsing OAuth callback URL:', error);
    return {};
  }
};

/**
 * Check if QuickBooks tokens are expired
 * Helper function to check token expiration
 */
export const areTokensExpired = (tokenResponse: QuickBooksTokenResponse): boolean => {
  if (!tokenResponse.expires_in) return false;
  
  // Assuming the token response includes a timestamp or we store when it was received
  const expirationTime = Date.now() + (tokenResponse.expires_in * 1000);
  const bufferTime = 5 * 60 * 1000; // 5 minutes buffer
  
  return Date.now() >= (expirationTime - bufferTime);
};

/**
 * Format QuickBooks error
 * Helper function to format QuickBooks API errors for display
 */
export const formatQuickBooksError = (error: any): string => {
  if (error?.response?.data?.Fault?.Error) {
    const qbError = error.response.data.Fault.Error[0];
    return `QuickBooks Error ${qbError.code}: ${qbError.Detail}`;
  }
  
  if (error?.response?.data?.error_description) {
    return `OAuth Error: ${error.response.data.error_description}`;
  }
  
  if (error?.message) {
    return error.message;
  }
  
  return 'An unknown QuickBooks error occurred';
};

// ============================================================================
// Event Handlers for OAuth Flow
// ============================================================================

/**
 * Handle OAuth window events
 * Helper for managing OAuth popup window communication
 */
export const handleOAuthWindow = (
  authUrl: string,
  onSuccess: (tokens: QuickBooksTokenResponse) => void,
  onError: (error: string) => void,
  onCancel?: () => void
): void => {
  const popup = window.open(
    authUrl,
    'quickbooks-oauth',
    'width=600,height=700,scrollbars=yes,resizable=yes'
  );

  if (!popup) {
    onError('Failed to open OAuth popup window. Please check your popup blocker settings.');
    return;
  }

  // Poll for popup closure or message
  const pollTimer = setInterval(() => {
    try {
      if (popup.closed) {
        clearInterval(pollTimer);
        if (onCancel) {
          onCancel();
        }
        return;
      }

      // Check if popup has navigated to callback URL
      const currentUrl = popup.location.href;
      if (currentUrl.includes('/quickbooks/callback')) {
        const callbackParams = parseOAuthCallback(currentUrl);
        
        if (callbackParams.error) {
          clearInterval(pollTimer);
          popup.close();
          onError(callbackParams.error_description || callbackParams.error);
          return;
        }

        if (callbackParams.code && callbackParams.realm_id) {
          clearInterval(pollTimer);
          popup.close();
          
          // Handle the callback
          handleOAuthCallback({
            code: callbackParams.code,
            state: callbackParams.state || '',
            realm_id: callbackParams.realm_id
          })
            .then(onSuccess)
            .catch((error) => onError(formatQuickBooksError(error)));
        }
      }
    } catch (error) {
      // Cross-origin error - popup is still on QuickBooks domain
      // Continue polling
    }
  }, 1000);

  // Cleanup after 10 minutes
  setTimeout(() => {
    clearInterval(pollTimer);
    if (!popup.closed) {
      popup.close();
      onError('OAuth flow timed out');
    }
  }, 10 * 60 * 1000);
};

// Export all functions as default object for easier importing
export default {
  // OAuth Flow
  initiateOAuth,
  handleOAuthCallback,
  refreshAccessToken,
  disconnectQuickBooks,
  
  // Connection Management
  getConnectionStatus,
  testConnection,
  
  // Data Synchronization
  syncInvoiceToQuickBooks,
  getInvoiceSyncHistory,
  getSyncStatus,
  retrySyncInvoice,
  
  // QuickBooks Data
  getQuickBooksCustomers,
  getQuickBooksItems,
  getCompanyInfo,
  
  // Settings
  getIntegrationSettings,
  updateIntegrationSettings,
  
  // Utilities
  generateOAuthUrl,
  parseOAuthCallback,
  areTokensExpired,
  formatQuickBooksError,
  handleOAuthWindow,
};