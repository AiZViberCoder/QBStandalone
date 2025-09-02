import axios, { AxiosInstance, AxiosRequestConfig, AxiosResponse, AxiosError } from 'axios';

// Environment configuration
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
const API_TIMEOUT = parseInt(import.meta.env.VITE_API_TIMEOUT || '30000');
const MAX_RETRIES = parseInt(import.meta.env.VITE_MAX_RETRIES || '3');
const RETRY_DELAY = parseInt(import.meta.env.VITE_RETRY_DELAY || '1000');

// Request/Response logging configuration
const ENABLE_REQUEST_LOGGING = import.meta.env.VITE_ENABLE_REQUEST_LOGGING === 'true';
const ENABLE_RESPONSE_LOGGING = import.meta.env.VITE_ENABLE_RESPONSE_LOGGING === 'true';

// Authentication token storage keys
const ACCESS_TOKEN_KEY = 'qb_access_token';
const REFRESH_TOKEN_KEY = 'qb_refresh_token';

// Request retry configuration
interface RetryConfig {
  retries: number;
  retryDelay: number;
  retryCondition: (error: AxiosError) => boolean;
}

// Enhanced request config with retry support
interface EnhancedAxiosRequestConfig extends AxiosRequestConfig {
  _retry?: RetryConfig;
  _retryCount?: number;
}

// Response interceptor types
interface ApiErrorResponse {
  error: string;
  detail: string | any;
  timestamp: number;
  request_id?: string;
}

// Create the main Axios client instance
const createApiClient = (): AxiosInstance => {
  const client = axios.create({
    baseURL: API_BASE_URL,
    timeout: API_TIMEOUT,
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    },
    // Enable credentials for CORS requests
    withCredentials: true,
  });

  // Request interceptor for authentication and logging
  client.interceptors.request.use(
    (config: EnhancedAxiosRequestConfig) => {
      // Add authentication token if available
      const token = localStorage.getItem(ACCESS_TOKEN_KEY);
      if (token) {
        config.headers = config.headers || {};
        config.headers.Authorization = `Bearer ${token}`;
      }

      // Add request ID for tracking
      const requestId = `req_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
      config.headers = config.headers || {};
      config.headers['X-Request-ID'] = requestId;

      // Add retry configuration if not present
      if (!config._retry) {
        config._retry = {
          retries: MAX_RETRIES,
          retryDelay: RETRY_DELAY,
          retryCondition: (error: AxiosError) => {
            // Retry on network errors, timeouts, and 5xx server errors
            return (
              !error.response ||
              error.code === 'ECONNABORTED' ||
              error.code === 'NETWORK_ERROR' ||
              (error.response.status >= 500 && error.response.status < 600)
            );
          },
        };
      }

      // Initialize retry count
      if (config._retryCount === undefined) {
        config._retryCount = 0;
      }

      // Request logging
      if (ENABLE_REQUEST_LOGGING) {
        console.group(`🚀 API Request: ${config.method?.toUpperCase()} ${config.url}`);
        console.log('Request ID:', requestId);
        console.log('URL:', `${config.baseURL}${config.url}`);
        console.log('Headers:', config.headers);
        if (config.data) {
          console.log('Data:', config.data);
        }
        if (config.params) {
          console.log('Params:', config.params);
        }
        console.groupEnd();
      }

      return config;
    },
    (error) => {
      console.error('❌ Request interceptor error:', error);
      return Promise.reject(error);
    }
  );

  // Response interceptor for error handling, logging, and retry logic
  client.interceptors.response.use(
    (response: AxiosResponse) => {
      // Response logging
      if (ENABLE_RESPONSE_LOGGING) {
        const requestId = response.config.headers?.['X-Request-ID'];
        console.group(`✅ API Response: ${response.status} ${response.config.method?.toUpperCase()} ${response.config.url}`);
        console.log('Request ID:', requestId);
        console.log('Status:', response.status);
        console.log('Headers:', response.headers);
        console.log('Data:', response.data);
        console.groupEnd();
      }

      return response;
    },
    async (error: AxiosError) => {
      const config = error.config as EnhancedAxiosRequestConfig;
      const requestId = config?.headers?.['X-Request-ID'];

      // Error logging
      console.group(`❌ API Error: ${error.response?.status || 'Network'} ${config?.method?.toUpperCase()} ${config?.url}`);
      console.log('Request ID:', requestId);
      console.log('Error:', error.message);
      if (error.response) {
        console.log('Status:', error.response.status);
        console.log('Headers:', error.response.headers);
        console.log('Data:', error.response.data);
      }
      console.groupEnd();

      // Handle authentication errors
      if (error.response?.status === 401) {
        await handleAuthenticationError();
        return Promise.reject(error);
      }

      // Handle retry logic
      if (config && config._retry && config._retryCount !== undefined) {
        const { retries, retryDelay, retryCondition } = config._retry;
        
        if (config._retryCount < retries && retryCondition(error)) {
          config._retryCount++;
          
          console.warn(`🔄 Retrying request (${config._retryCount}/${retries}) in ${retryDelay}ms...`);
          
          // Wait before retrying
          await new Promise(resolve => setTimeout(resolve, retryDelay * config._retryCount));
          
          // Retry the request
          return client(config);
        }
      }

      // Transform error for consistent error handling
      const transformedError = transformApiError(error);
      return Promise.reject(transformedError);
    }
  );

  return client;
};

// Handle authentication errors (token refresh, logout, etc.)
const handleAuthenticationError = async (): Promise<void> => {
  try {
    const refreshToken = localStorage.getItem(REFRESH_TOKEN_KEY);
    
    if (refreshToken) {
      // Attempt to refresh the access token
      const response = await axios.post(`${API_BASE_URL}/api/auth/refresh`, {
        refresh_token: refreshToken,
      });
      
      if (response.data.access_token) {
        localStorage.setItem(ACCESS_TOKEN_KEY, response.data.access_token);
        console.log('✅ Access token refreshed successfully');
        return;
      }
    }
  } catch (refreshError) {
    console.error('❌ Token refresh failed:', refreshError);
  }
  
  // Clear tokens and redirect to login
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
  
  // Dispatch custom event for authentication failure
  window.dispatchEvent(new CustomEvent('auth:logout', {
    detail: { reason: 'token_expired' }
  }));
};

// Transform API errors to a consistent format
const transformApiError = (error: AxiosError): Error & { 
  status?: number; 
  data?: ApiErrorResponse; 
  requestId?: string;
} => {
  const requestId = (error.config as any)?.headers?.['X-Request-ID'];
  
  if (error.response) {
    // Server responded with error status
    const apiError = new Error(
      error.response.data?.detail || 
      error.response.data?.error || 
      `HTTP ${error.response.status}: ${error.response.statusText}`
    ) as any;
    
    apiError.status = error.response.status;
    apiError.data = error.response.data;
    apiError.requestId = requestId;
    
    return apiError;
  } else if (error.request) {
    // Network error or no response
    const networkError = new Error(
      error.code === 'ECONNABORTED' 
        ? 'Request timeout - please check your connection and try again'
        : 'Network error - please check your connection and try again'
    ) as any;
    
    networkError.status = 0;
    networkError.requestId = requestId;
    
    return networkError;
  } else {
    // Request setup error
    const setupError = new Error(`Request setup error: ${error.message}`) as any;
    setupError.requestId = requestId;
    
    return setupError;
  }
};

// Create and export the configured client instance
export const apiClient = createApiClient();

// Export utility functions for token management
export const setAuthToken = (token: string): void => {
  localStorage.setItem(ACCESS_TOKEN_KEY, token);
};

export const setRefreshToken = (token: string): void => {
  localStorage.setItem(REFRESH_TOKEN_KEY, token);
};

export const getAuthToken = (): string | null => {
  return localStorage.getItem(ACCESS_TOKEN_KEY);
};

export const getRefreshToken = (): string | null => {
  return localStorage.getItem(REFRESH_TOKEN_KEY);
};

export const clearAuthTokens = (): void => {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
};

export const isAuthenticated = (): boolean => {
  return !!getAuthToken();
};

// Export types for use in other modules
export type { ApiErrorResponse, EnhancedAxiosRequestConfig };

// Export the base URL for use in other modules
export { API_BASE_URL };

// Default export
export default apiClient;