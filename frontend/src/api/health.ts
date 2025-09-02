import { apiClient } from './client';
import type {
  HealthStatus,
  DatabaseHealth,
  RedisHealth,
  ExternalServiceHealth,
  DetailedHealthResponse,
  ApiResponse
} from './types';

/**
 * Health Check API Functions
 * 
 * These functions interface with the backend health endpoints to monitor:
 * - Overall system status
 * - Database connectivity (local PostgreSQL)
 * - Redis cache connectivity
 * - External database connectivity
 * - QuickBooks service health
 * - Service uptime and metrics
 */

// ============================================================================
// Basic Health Checks
// ============================================================================

/**
 * Get basic health status of the application
 * Returns overall system health with minimal details
 */
export const getHealthStatus = async (): Promise<HealthStatus> => {
  const response = await apiClient.get<ApiResponse<HealthStatus>>('/health');
  return response.data.data;
};

/**
 * Get detailed health status including all subsystems
 * Returns comprehensive health information for monitoring dashboards
 */
export const getDetailedHealth = async (): Promise<DetailedHealthResponse> => {
  const response = await apiClient.get<ApiResponse<DetailedHealthResponse>>('/health/detailed');
  return response.data.data;
};

/**
 * Simple health check endpoint for load balancers and monitoring tools
 * Returns 200 OK if service is running, throws error otherwise
 */
export const ping = async (): Promise<{ status: string; timestamp: number }> => {
  const response = await apiClient.get<{ status: string; timestamp: number }>('/health/ping');
  return response.data;
};

// ============================================================================
// Database Health Checks
// ============================================================================

/**
 * Check local database (PostgreSQL) connectivity and performance
 * Returns connection pool status, active connections, and response time
 */
export const getDatabaseHealth = async (): Promise<DatabaseHealth> => {
  const response = await apiClient.get<ApiResponse<DatabaseHealth>>('/health/database');
  return response.data.data;
};

/**
 * Check external database connectivity for transaction data access
 * Returns connection status and response time for external database
 */
export const getExternalDatabaseHealth = async (): Promise<DatabaseHealth> => {
  const response = await apiClient.get<ApiResponse<DatabaseHealth>>('/health/database/external');
  return response.data.data;
};

/**
 * Test database connectivity with a simple query
 * Useful for troubleshooting database connection issues
 */
export const testDatabaseConnection = async (): Promise<{
  local_database: { connected: boolean; response_time_ms: number; error?: string };
  external_database: { connected: boolean; response_time_ms: number; error?: string };
}> => {
  const response = await apiClient.post('/health/database/test');
  return response.data;
};

// ============================================================================
// Redis Health Checks
// ============================================================================

/**
 * Check Redis cache connectivity and performance
 * Returns connection count, memory usage, and response time
 */
export const getRedisHealth = async (): Promise<RedisHealth> => {
  const response = await apiClient.get<ApiResponse<RedisHealth>>('/health/redis');
  return response.data.data;
};

/**
 * Test Redis connectivity with ping command
 * Useful for troubleshooting Redis connection issues
 */
export const testRedisConnection = async (): Promise<{
  connected: boolean;
  response_time_ms: number;
  memory_info?: {
    used_memory: number;
    used_memory_human: string;
    max_memory: number;
  };
  error?: string;
}> => {
  const response = await apiClient.post('/health/redis/test');
  return response.data;
};

// ============================================================================
// External Service Health Checks
// ============================================================================

/**
 * Check health of external services (QuickBooks, LLM service, etc.)
 * Returns status and error rates for external integrations
 */
export const getExternalServicesHealth = async (): Promise<ExternalServiceHealth> => {
  const response = await apiClient.get<ApiResponse<ExternalServiceHealth>>('/health/external');
  return response.data.data;
};

/**
 * Check QuickBooks API connectivity and authentication status
 * Returns connection status and last successful API call timestamp
 */
export const getQuickBooksHealth = async (): Promise<{
  status: 'healthy' | 'degraded' | 'unhealthy';
  is_connected: boolean;
  token_valid: boolean;
  last_successful_call?: string;
  error_rate_percent: number;
  response_time_ms?: number;
  error_message?: string;
}> => {
  const response = await apiClient.get('/health/external/quickbooks');
  return response.data;
};

/**
 * Test QuickBooks API connectivity with a simple API call
 * Useful for troubleshooting QuickBooks integration issues
 */
export const testQuickBooksConnection = async (): Promise<{
  success: boolean;
  response_time_ms: number;
  company_info?: {
    company_name: string;
    realm_id: string;
  };
  error?: string;
}> => {
  const response = await apiClient.post('/health/external/quickbooks/test');
  return response.data;
};

/**
 * Check LLM service connectivity for MCP formula interpretation
 * Returns service status and response time
 */
export const getLLMServiceHealth = async (): Promise<{
  status: 'healthy' | 'degraded' | 'unhealthy';
  service_url: string;
  last_successful_call?: string;
  response_time_ms?: number;
  error_message?: string;
}> => {
  const response = await apiClient.get('/health/external/llm');
  return response.data;
};

// ============================================================================
// System Metrics and Performance
// ============================================================================

/**
 * Get system performance metrics
 * Returns request counts, error rates, and response times
 */
export const getSystemMetrics = async (): Promise<{
  total_requests: number;
  error_rate_percent: number;
  average_response_time_ms: number;
  requests_per_minute: number;
  active_connections: number;
  uptime_seconds: number;
  memory_usage?: {
    used_mb: number;
    available_mb: number;
    usage_percent: number;
  };
}> => {
  const response = await apiClient.get('/health/metrics');
  return response.data;
};

/**
 * Get application readiness status
 * Used by Kubernetes readiness probes to determine if app can receive traffic
 */
export const getReadinessStatus = async (): Promise<{
  ready: boolean;
  checks: {
    database: boolean;
    redis: boolean;
    external_database: boolean;
    services_initialized: boolean;
  };
  timestamp: number;
}> => {
  const response = await apiClient.get('/health/ready');
  return response.data;
};

/**
 * Get application liveness status
 * Used by Kubernetes liveness probes to determine if app should be restarted
 */
export const getLivenessStatus = async (): Promise<{
  alive: boolean;
  uptime_seconds: number;
  timestamp: number;
}> => {
  const response = await apiClient.get('/health/live');
  return response.data;
};

// ============================================================================
// Service-Specific Health Checks
// ============================================================================

/**
 * Check transaction processing service health
 * Returns processing status, queue sizes, and performance metrics
 */
export const getTransactionProcessingHealth = async (): Promise<{
  status: 'healthy' | 'degraded' | 'unhealthy';
  processing_enabled: boolean;
  services_available: boolean;
  queue_size?: number;
  processing_rate?: number;
  last_processing_time?: string;
  error_message?: string;
}> => {
  const response = await apiClient.get('/health/services/transaction-processing');
  return response.data;
};

/**
 * Check invoice calculation engine health
 * Returns calculation service status and performance metrics
 */
export const getInvoiceCalculationHealth = async (): Promise<{
  status: 'healthy' | 'degraded' | 'unhealthy';
  engine_initialized: boolean;
  calculations_processed: number;
  average_calculation_time_ms: number;
  error_rate_percent: number;
  last_calculation_time?: string;
}> => {
  const response = await apiClient.get('/health/services/invoice-calculation');
  return response.data;
};

/**
 * Check approval workflow service health
 * Returns workflow status and processing metrics
 */
export const getApprovalWorkflowHealth = async (): Promise<{
  status: 'healthy' | 'degraded' | 'unhealthy';
  active_workflows: number;
  pending_approvals: number;
  average_approval_time_hours: number;
  escalations_count: number;
  last_workflow_activity?: string;
}> => {
  const response = await apiClient.get('/health/services/approval-workflow');
  return response.data;
};

// ============================================================================
// Utility Functions
// ============================================================================

/**
 * Check if the system is healthy overall
 * Returns true if all critical systems are operational
 */
export const isSystemHealthy = async (): Promise<boolean> => {
  try {
    const health = await getHealthStatus();
    return health.status === 'healthy';
  } catch (error) {
    console.error('Failed to check system health:', error);
    return false;
  }
};

/**
 * Get a summary of all health checks for dashboard display
 * Returns aggregated health information for monitoring dashboards
 */
export const getHealthSummary = async (): Promise<{
  overall_status: 'healthy' | 'degraded' | 'unhealthy';
  systems: {
    database: 'healthy' | 'degraded' | 'unhealthy';
    redis: 'healthy' | 'degraded' | 'unhealthy';
    external_database: 'healthy' | 'degraded' | 'unhealthy';
    quickbooks: 'healthy' | 'degraded' | 'unhealthy';
    transaction_processing: 'healthy' | 'degraded' | 'unhealthy';
  };
  metrics: {
    uptime_seconds: number;
    error_rate_percent: number;
    response_time_ms: number;
  };
  last_check: string;
}> => {
  const response = await apiClient.get('/health/summary');
  return response.data;
};

/**
 * Perform a comprehensive health check of all systems
 * Useful for troubleshooting and system diagnostics
 */
export const performComprehensiveHealthCheck = async (): Promise<{
  timestamp: string;
  overall_status: 'healthy' | 'degraded' | 'unhealthy';
  checks: {
    basic_health: HealthStatus;
    database: DatabaseHealth;
    redis: RedisHealth;
    external_services: ExternalServiceHealth;
    system_metrics: any;
    readiness: any;
    liveness: any;
  };
  recommendations?: string[];
  warnings?: string[];
  errors?: string[];
}> => {
  try {
    const [
      basicHealth,
      databaseHealth,
      redisHealth,
      externalServices,
      systemMetrics,
      readiness,
      liveness
    ] = await Promise.allSettled([
      getHealthStatus(),
      getDatabaseHealth(),
      getRedisHealth(),
      getExternalServicesHealth(),
      getSystemMetrics(),
      getReadinessStatus(),
      getLivenessStatus()
    ]);

    // Process results and determine overall status
    const checks = {
      basic_health: basicHealth.status === 'fulfilled' ? basicHealth.value : null,
      database: databaseHealth.status === 'fulfilled' ? databaseHealth.value : null,
      redis: redisHealth.status === 'fulfilled' ? redisHealth.value : null,
      external_services: externalServices.status === 'fulfilled' ? externalServices.value : null,
      system_metrics: systemMetrics.status === 'fulfilled' ? systemMetrics.value : null,
      readiness: readiness.status === 'fulfilled' ? readiness.value : null,
      liveness: liveness.status === 'fulfilled' ? liveness.value : null
    };

    // Determine overall status based on individual checks
    let overallStatus: 'healthy' | 'degraded' | 'unhealthy' = 'healthy';
    const warnings: string[] = [];
    const errors: string[] = [];
    const recommendations: string[] = [];

    // Check for critical failures
    if (basicHealth.status === 'rejected' || liveness.status === 'rejected') {
      overallStatus = 'unhealthy';
      errors.push('Critical system failure detected');
    }

    // Check for degraded performance
    if (databaseHealth.status === 'rejected') {
      overallStatus = overallStatus === 'healthy' ? 'degraded' : overallStatus;
      warnings.push('Database connectivity issues detected');
      recommendations.push('Check database connection and performance');
    }

    if (redisHealth.status === 'rejected') {
      overallStatus = overallStatus === 'healthy' ? 'degraded' : overallStatus;
      warnings.push('Redis connectivity issues detected');
      recommendations.push('Check Redis connection and memory usage');
    }

    if (externalServices.status === 'rejected') {
      warnings.push('External service connectivity issues detected');
      recommendations.push('Check QuickBooks and LLM service connections');
    }

    return {
      timestamp: new Date().toISOString(),
      overall_status: overallStatus,
      checks,
      recommendations: recommendations.length > 0 ? recommendations : undefined,
      warnings: warnings.length > 0 ? warnings : undefined,
      errors: errors.length > 0 ? errors : undefined
    };

  } catch (error) {
    console.error('Comprehensive health check failed:', error);
    throw new Error(`Failed to perform comprehensive health check: ${error}`);
  }
};

// ============================================================================
// Real-time Health Monitoring
// ============================================================================

/**
 * Start real-time health monitoring with periodic checks
 * Returns a function to stop monitoring
 */
export const startHealthMonitoring = (
  onHealthUpdate: (health: HealthStatus) => void,
  onError: (error: Error) => void,
  intervalMs: number = 30000 // 30 seconds default
): (() => void) => {
  let isMonitoring = true;
  let timeoutId: NodeJS.Timeout;

  const performCheck = async () => {
    if (!isMonitoring) return;

    try {
      const health = await getHealthStatus();
      onHealthUpdate(health);
    } catch (error) {
      onError(error as Error);
    }

    if (isMonitoring) {
      timeoutId = setTimeout(performCheck, intervalMs);
    }
  };

  // Start monitoring
  performCheck();

  // Return stop function
  return () => {
    isMonitoring = false;
    if (timeoutId) {
      clearTimeout(timeoutId);
    }
  };
};

/**
 * Create a health check subscription using Server-Sent Events (if supported)
 * Returns an EventSource for real-time health updates
 */
export const subscribeToHealthUpdates = (
  onHealthUpdate: (health: HealthStatus) => void,
  onError: (error: Event) => void
): EventSource | null => {
  try {
    const eventSource = new EventSource(`${apiClient.defaults.baseURL}/health/stream`);
    
    eventSource.onmessage = (event) => {
      try {
        const health = JSON.parse(event.data) as HealthStatus;
        onHealthUpdate(health);
      } catch (parseError) {
        console.error('Failed to parse health update:', parseError);
      }
    };

    eventSource.onerror = onError;

    return eventSource;
  } catch (error) {
    console.error('Failed to create health subscription:', error);
    return null;
  }
};

// Export all functions as default object for convenience
export default {
  // Basic health checks
  getHealthStatus,
  getDetailedHealth,
  ping,
  
  // Database health
  getDatabaseHealth,
  getExternalDatabaseHealth,
  testDatabaseConnection,
  
  // Redis health
  getRedisHealth,
  testRedisConnection,
  
  // External services
  getExternalServicesHealth,
  getQuickBooksHealth,
  testQuickBooksConnection,
  getLLMServiceHealth,
  
  // System metrics
  getSystemMetrics,
  getReadinessStatus,
  getLivenessStatus,
  
  // Service-specific health
  getTransactionProcessingHealth,
  getInvoiceCalculationHealth,
  getApprovalWorkflowHealth,
  
  // Utility functions
  isSystemHealthy,
  getHealthSummary,
  performComprehensiveHealthCheck,
  
  // Real-time monitoring
  startHealthMonitoring,
  subscribeToHealthUpdates
};