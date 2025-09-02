import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  getHealthStatus,
  getDetailedHealth,
  ping,
  getDatabaseHealth,
  getExternalDatabaseHealth,
  testDatabaseConnection,
  getRedisHealth,
  testRedisConnection,
  getExternalServicesHealth,
  getQuickBooksHealth,
  testQuickBooksConnection,
  getLLMServiceHealth,
  getSystemMetrics,
  getReadinessStatus,
  getLivenessStatus,
  getTransactionProcessingHealth,
  getInvoiceCalculationHealth,
  getApprovalWorkflowHealth,
  isSystemHealthy,
  getHealthSummary,
  performComprehensiveHealthCheck,
  startHealthMonitoring,
  subscribeToHealthUpdates
} from '../api/health';
import type {
  HealthStatus,
  DatabaseHealth,
  RedisHealth,
  ExternalServiceHealth,
  DetailedHealthResponse
} from '../api/types';

// ============================================================================
// Query Keys for React Query
// ============================================================================

export const healthQueryKeys = {
  all: ['health'] as const,
  status: () => [...healthQueryKeys.all, 'status'] as const,
  detailed: () => [...healthQueryKeys.all, 'detailed'] as const,
  ping: () => [...healthQueryKeys.all, 'ping'] as const,
  database: () => [...healthQueryKeys.all, 'database'] as const,
  databaseExternal: () => [...healthQueryKeys.all, 'database', 'external'] as const,
  redis: () => [...healthQueryKeys.all, 'redis'] as const,
  external: () => [...healthQueryKeys.all, 'external'] as const,
  quickbooks: () => [...healthQueryKeys.all, 'external', 'quickbooks'] as const,
  llm: () => [...healthQueryKeys.all, 'external', 'llm'] as const,
  metrics: () => [...healthQueryKeys.all, 'metrics'] as const,
  readiness: () => [...healthQueryKeys.all, 'readiness'] as const,
  liveness: () => [...healthQueryKeys.all, 'liveness'] as const,
  services: () => [...healthQueryKeys.all, 'services'] as const,
  transactionProcessing: () => [...healthQueryKeys.services(), 'transaction-processing'] as const,
  invoiceCalculation: () => [...healthQueryKeys.services(), 'invoice-calculation'] as const,
  approvalWorkflow: () => [...healthQueryKeys.services(), 'approval-workflow'] as const,
  summary: () => [...healthQueryKeys.all, 'summary'] as const,
  comprehensive: () => [...healthQueryKeys.all, 'comprehensive'] as const,
};

// ============================================================================
// Basic Health Hooks
// ============================================================================

/**
 * Hook for basic health status monitoring
 * Provides overall system health with automatic refresh
 */
export const useHealthStatus = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
  onError?: (error: Error) => void;
  onSuccess?: (data: HealthStatus) => void;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.status(),
    queryFn: getHealthStatus,
    refetchInterval: options?.refetchInterval ?? 30000, // 30 seconds default
    enabled: options?.enabled ?? true,
    onError: options?.onError,
    onSuccess: options?.onSuccess,
    retry: 3,
    retryDelay: (attemptIndex) => Math.min(1000 * 2 ** attemptIndex, 30000),
    staleTime: 10000, // Consider data stale after 10 seconds
    cacheTime: 5 * 60 * 1000, // Keep in cache for 5 minutes
  });
};

/**
 * Hook for detailed health status with all subsystems
 * Provides comprehensive health information for monitoring dashboards
 */
export const useDetailedHealth = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
  onError?: (error: Error) => void;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.detailed(),
    queryFn: getDetailedHealth,
    refetchInterval: options?.refetchInterval ?? 60000, // 1 minute default
    enabled: options?.enabled ?? true,
    onError: options?.onError,
    retry: 2,
    staleTime: 30000, // Consider data stale after 30 seconds
    cacheTime: 5 * 60 * 1000,
  });
};

/**
 * Hook for simple ping health check
 * Lightweight check for basic connectivity
 */
export const usePing = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.ping(),
    queryFn: ping,
    refetchInterval: options?.refetchInterval ?? 15000, // 15 seconds default
    enabled: options?.enabled ?? true,
    retry: 1,
    staleTime: 5000,
    cacheTime: 2 * 60 * 1000,
  });
};

// ============================================================================
// Database Health Hooks
// ============================================================================

/**
 * Hook for local database health monitoring
 * Monitors PostgreSQL connectivity and performance
 */
export const useDatabaseHealth = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
  onError?: (error: Error) => void;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.database(),
    queryFn: getDatabaseHealth,
    refetchInterval: options?.refetchInterval ?? 45000, // 45 seconds default
    enabled: options?.enabled ?? true,
    onError: options?.onError,
    retry: 2,
    staleTime: 20000,
    cacheTime: 5 * 60 * 1000,
  });
};

/**
 * Hook for external database health monitoring
 * Monitors external database connectivity for transaction data
 */
export const useExternalDatabaseHealth = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.databaseExternal(),
    queryFn: getExternalDatabaseHealth,
    refetchInterval: options?.refetchInterval ?? 60000, // 1 minute default
    enabled: options?.enabled ?? true,
    retry: 2,
    staleTime: 30000,
    cacheTime: 5 * 60 * 1000,
  });
};

/**
 * Hook for testing database connections
 * Provides mutation for on-demand database connectivity testing
 */
export const useTestDatabaseConnection = () => {
  return useMutation({
    mutationFn: testDatabaseConnection,
    onSuccess: (data) => {
      console.log('Database connection test completed:', data);
    },
    onError: (error) => {
      console.error('Database connection test failed:', error);
    },
  });
};

// ============================================================================
// Redis Health Hooks
// ============================================================================

/**
 * Hook for Redis health monitoring
 * Monitors Redis cache connectivity and performance
 */
export const useRedisHealth = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
  onError?: (error: Error) => void;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.redis(),
    queryFn: getRedisHealth,
    refetchInterval: options?.refetchInterval ?? 45000, // 45 seconds default
    enabled: options?.enabled ?? true,
    onError: options?.onError,
    retry: 2,
    staleTime: 20000,
    cacheTime: 5 * 60 * 1000,
  });
};

/**
 * Hook for testing Redis connection
 * Provides mutation for on-demand Redis connectivity testing
 */
export const useTestRedisConnection = () => {
  return useMutation({
    mutationFn: testRedisConnection,
    onSuccess: (data) => {
      console.log('Redis connection test completed:', data);
    },
    onError: (error) => {
      console.error('Redis connection test failed:', error);
    },
  });
};

// ============================================================================
// External Services Health Hooks
// ============================================================================

/**
 * Hook for external services health monitoring
 * Monitors QuickBooks, LLM service, and other external integrations
 */
export const useExternalServicesHealth = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.external(),
    queryFn: getExternalServicesHealth,
    refetchInterval: options?.refetchInterval ?? 60000, // 1 minute default
    enabled: options?.enabled ?? true,
    retry: 2,
    staleTime: 30000,
    cacheTime: 5 * 60 * 1000,
  });
};

/**
 * Hook for QuickBooks health monitoring
 * Monitors QuickBooks API connectivity and authentication
 */
export const useQuickBooksHealth = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
  onError?: (error: Error) => void;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.quickbooks(),
    queryFn: getQuickBooksHealth,
    refetchInterval: options?.refetchInterval ?? 120000, // 2 minutes default
    enabled: options?.enabled ?? true,
    onError: options?.onError,
    retry: 1,
    staleTime: 60000,
    cacheTime: 10 * 60 * 1000,
  });
};

/**
 * Hook for testing QuickBooks connection
 * Provides mutation for on-demand QuickBooks connectivity testing
 */
export const useTestQuickBooksConnection = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: testQuickBooksConnection,
    onSuccess: (data) => {
      console.log('QuickBooks connection test completed:', data);
      // Invalidate QuickBooks health queries to refresh status
      queryClient.invalidateQueries({ queryKey: healthQueryKeys.quickbooks() });
      queryClient.invalidateQueries({ queryKey: healthQueryKeys.external() });
    },
    onError: (error) => {
      console.error('QuickBooks connection test failed:', error);
    },
  });
};

/**
 * Hook for LLM service health monitoring
 * Monitors LLM service connectivity for MCP formula interpretation
 */
export const useLLMServiceHealth = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.llm(),
    queryFn: getLLMServiceHealth,
    refetchInterval: options?.refetchInterval ?? 120000, // 2 minutes default
    enabled: options?.enabled ?? true,
    retry: 1,
    staleTime: 60000,
    cacheTime: 10 * 60 * 1000,
  });
};

// ============================================================================
// System Metrics and Performance Hooks
// ============================================================================

/**
 * Hook for system performance metrics
 * Provides request counts, error rates, and response times
 */
export const useSystemMetrics = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.metrics(),
    queryFn: getSystemMetrics,
    refetchInterval: options?.refetchInterval ?? 30000, // 30 seconds default
    enabled: options?.enabled ?? true,
    retry: 2,
    staleTime: 15000,
    cacheTime: 5 * 60 * 1000,
  });
};

/**
 * Hook for application readiness status
 * Used for Kubernetes readiness probes and traffic routing decisions
 */
export const useReadinessStatus = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.readiness(),
    queryFn: getReadinessStatus,
    refetchInterval: options?.refetchInterval ?? 20000, // 20 seconds default
    enabled: options?.enabled ?? true,
    retry: 1,
    staleTime: 10000,
    cacheTime: 3 * 60 * 1000,
  });
};

/**
 * Hook for application liveness status
 * Used for Kubernetes liveness probes and restart decisions
 */
export const useLivenessStatus = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.liveness(),
    queryFn: getLivenessStatus,
    refetchInterval: options?.refetchInterval ?? 15000, // 15 seconds default
    enabled: options?.enabled ?? true,
    retry: 1,
    staleTime: 5000,
    cacheTime: 2 * 60 * 1000,
  });
};

// ============================================================================
// Service-Specific Health Hooks
// ============================================================================

/**
 * Hook for transaction processing service health
 * Monitors processing status, queue sizes, and performance
 */
export const useTransactionProcessingHealth = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.transactionProcessing(),
    queryFn: getTransactionProcessingHealth,
    refetchInterval: options?.refetchInterval ?? 45000, // 45 seconds default
    enabled: options?.enabled ?? true,
    retry: 2,
    staleTime: 20000,
    cacheTime: 5 * 60 * 1000,
  });
};

/**
 * Hook for invoice calculation engine health
 * Monitors calculation service status and performance
 */
export const useInvoiceCalculationHealth = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.invoiceCalculation(),
    queryFn: getInvoiceCalculationHealth,
    refetchInterval: options?.refetchInterval ?? 60000, // 1 minute default
    enabled: options?.enabled ?? true,
    retry: 2,
    staleTime: 30000,
    cacheTime: 5 * 60 * 1000,
  });
};

/**
 * Hook for approval workflow service health
 * Monitors workflow status and processing metrics
 */
export const useApprovalWorkflowHealth = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.approvalWorkflow(),
    queryFn: getApprovalWorkflowHealth,
    refetchInterval: options?.refetchInterval ?? 60000, // 1 minute default
    enabled: options?.enabled ?? true,
    retry: 2,
    staleTime: 30000,
    cacheTime: 5 * 60 * 1000,
  });
};

// ============================================================================
// Utility Hooks
// ============================================================================

/**
 * Hook for checking if system is healthy overall
 * Simple boolean check for system health status
 */
export const useIsSystemHealthy = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
}) => {
  return useQuery({
    queryKey: [...healthQueryKeys.status(), 'is-healthy'],
    queryFn: isSystemHealthy,
    refetchInterval: options?.refetchInterval ?? 30000, // 30 seconds default
    enabled: options?.enabled ?? true,
    retry: 2,
    staleTime: 15000,
    cacheTime: 3 * 60 * 1000,
  });
};

/**
 * Hook for health summary dashboard data
 * Provides aggregated health information for monitoring dashboards
 */
export const useHealthSummary = (options?: {
  refetchInterval?: number;
  enabled?: boolean;
  onError?: (error: Error) => void;
}) => {
  return useQuery({
    queryKey: healthQueryKeys.summary(),
    queryFn: getHealthSummary,
    refetchInterval: options?.refetchInterval ?? 45000, // 45 seconds default
    enabled: options?.enabled ?? true,
    onError: options?.onError,
    retry: 2,
    staleTime: 20000,
    cacheTime: 5 * 60 * 1000,
  });
};

/**
 * Hook for comprehensive health check
 * Provides mutation for on-demand comprehensive system diagnostics
 */
export const useComprehensiveHealthCheck = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: performComprehensiveHealthCheck,
    onSuccess: (data) => {
      console.log('Comprehensive health check completed:', data);
      // Invalidate all health queries to refresh with latest data
      queryClient.invalidateQueries({ queryKey: healthQueryKeys.all });
    },
    onError: (error) => {
      console.error('Comprehensive health check failed:', error);
    },
  });
};

// ============================================================================
// Real-time Health Monitoring Hooks
// ============================================================================

/**
 * Hook for real-time health monitoring with periodic checks
 * Provides continuous health monitoring with customizable intervals
 */
export const useHealthMonitoring = (options?: {
  enabled?: boolean;
  intervalMs?: number;
  onHealthUpdate?: (health: HealthStatus) => void;
  onError?: (error: Error) => void;
}) => {
  const [isMonitoring, setIsMonitoring] = useState(false);
  const [currentHealth, setCurrentHealth] = useState<HealthStatus | null>(null);
  const [lastError, setLastError] = useState<Error | null>(null);
  const stopMonitoringRef = useRef<(() => void) | null>(null);

  const startMonitoring = useCallback(() => {
    if (isMonitoring || !options?.enabled) return;

    setIsMonitoring(true);
    setLastError(null);

    const stopFn = startHealthMonitoring(
      (health) => {
        setCurrentHealth(health);
        options?.onHealthUpdate?.(health);
      },
      (error) => {
        setLastError(error);
        options?.onError?.(error);
      },
      options?.intervalMs ?? 30000
    );

    stopMonitoringRef.current = stopFn;
  }, [isMonitoring, options]);

  const stopMonitoring = useCallback(() => {
    if (!isMonitoring) return;

    setIsMonitoring(false);
    if (stopMonitoringRef.current) {
      stopMonitoringRef.current();
      stopMonitoringRef.current = null;
    }
  }, [isMonitoring]);

  // Auto-start monitoring if enabled
  useEffect(() => {
    if (options?.enabled && !isMonitoring) {
      startMonitoring();
    } else if (!options?.enabled && isMonitoring) {
      stopMonitoring();
    }
  }, [options?.enabled, isMonitoring, startMonitoring, stopMonitoring]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (stopMonitoringRef.current) {
        stopMonitoringRef.current();
      }
    };
  }, []);

  return {
    isMonitoring,
    currentHealth,
    lastError,
    startMonitoring,
    stopMonitoring,
  };
};

/**
 * Hook for Server-Sent Events health updates
 * Provides real-time health updates via SSE connection
 */
export const useHealthUpdatesSubscription = (options?: {
  enabled?: boolean;
  onHealthUpdate?: (health: HealthStatus) => void;
  onError?: (error: Event) => void;
  onConnectionChange?: (connected: boolean) => void;
}) => {
  const [isConnected, setIsConnected] = useState(false);
  const [currentHealth, setCurrentHealth] = useState<HealthStatus | null>(null);
  const [lastError, setLastError] = useState<Event | null>(null);
  const eventSourceRef = useRef<EventSource | null>(null);

  const connect = useCallback(() => {
    if (eventSourceRef.current || !options?.enabled) return;

    const eventSource = subscribeToHealthUpdates(
      (health) => {
        setCurrentHealth(health);
        options?.onHealthUpdate?.(health);
      },
      (error) => {
        setLastError(error);
        setIsConnected(false);
        options?.onError?.(error);
        options?.onConnectionChange?.(false);
      }
    );

    if (eventSource) {
      eventSourceRef.current = eventSource;
      setIsConnected(true);
      setLastError(null);
      options?.onConnectionChange?.(true);

      eventSource.onopen = () => {
        setIsConnected(true);
        options?.onConnectionChange?.(true);
      };
    }
  }, [options]);

  const disconnect = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
      setIsConnected(false);
      options?.onConnectionChange?.(false);
    }
  }, [options]);

  // Auto-connect if enabled
  useEffect(() => {
    if (options?.enabled && !eventSourceRef.current) {
      connect();
    } else if (!options?.enabled && eventSourceRef.current) {
      disconnect();
    }
  }, [options?.enabled, connect, disconnect]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      disconnect();
    };
  }, [disconnect]);

  return {
    isConnected,
    currentHealth,
    lastError,
    connect,
    disconnect,
  };
};

// ============================================================================
// Composite Health Hooks
// ============================================================================

/**
 * Hook that combines multiple health checks for dashboard overview
 * Provides a comprehensive view of system health for main dashboard
 */
export const useDashboardHealth = (options?: {
  enabled?: boolean;
  refetchInterval?: number;
}) => {
  const healthStatus = useHealthStatus({
    enabled: options?.enabled,
    refetchInterval: options?.refetchInterval ?? 30000,
  });

  const databaseHealth = useDatabaseHealth({
    enabled: options?.enabled,
    refetchInterval: options?.refetchInterval ?? 45000,
  });

  const redisHealth = useRedisHealth({
    enabled: options?.enabled,
    refetchInterval: options?.refetchInterval ?? 45000,
  });

  const quickbooksHealth = useQuickBooksHealth({
    enabled: options?.enabled,
    refetchInterval: options?.refetchInterval ?? 120000,
  });

  const systemMetrics = useSystemMetrics({
    enabled: options?.enabled,
    refetchInterval: options?.refetchInterval ?? 30000,
  });

  // Aggregate loading state
  const isLoading = healthStatus.isLoading || 
                   databaseHealth.isLoading || 
                   redisHealth.isLoading || 
                   quickbooksHealth.isLoading || 
                   systemMetrics.isLoading;

  // Aggregate error state
  const hasError = healthStatus.isError || 
                  databaseHealth.isError || 
                  redisHealth.isError || 
                  quickbooksHealth.isError || 
                  systemMetrics.isError;

  // Determine overall system status
  const getOverallStatus = (): 'healthy' | 'degraded' | 'unhealthy' => {
    if (hasError || healthStatus.data?.status === 'unhealthy') {
      return 'unhealthy';
    }

    if (healthStatus.data?.status === 'degraded' ||
        databaseHealth.data?.status === 'degraded' ||
        redisHealth.data?.status === 'degraded' ||
        quickbooksHealth.data?.status === 'degraded') {
      return 'degraded';
    }

    return 'healthy';
  };

  return {
    // Individual health data
    healthStatus: healthStatus.data,
    databaseHealth: databaseHealth.data,
    redisHealth: redisHealth.data,
    quickbooksHealth: quickbooksHealth.data,
    systemMetrics: systemMetrics.data,

    // Aggregate states
    isLoading,
    hasError,
    overallStatus: getOverallStatus(),

    // Individual query states for detailed error handling
    queries: {
      healthStatus,
      databaseHealth,
      redisHealth,
      quickbooksHealth,
      systemMetrics,
    },

    // Refresh functions
    refetchAll: () => {
      healthStatus.refetch();
      databaseHealth.refetch();
      redisHealth.refetch();
      quickbooksHealth.refetch();
      systemMetrics.refetch();
    },
  };
};

/**
 * Hook for critical system health monitoring
 * Focuses on essential systems that must be healthy for operation
 */
export const useCriticalSystemHealth = (options?: {
  enabled?: boolean;
  onCriticalFailure?: (failedSystems: string[]) => void;
}) => {
  const healthStatus = useHealthStatus({ enabled: options?.enabled });
  const databaseHealth = useDatabaseHealth({ enabled: options?.enabled });
  const livenessStatus = useLivenessStatus({ enabled: options?.enabled });
  const readinessStatus = useReadinessStatus({ enabled: options?.enabled });

  // Check for critical failures
  useEffect(() => {
    const failedSystems: string[] = [];

    if (healthStatus.data?.status === 'unhealthy') {
      failedSystems.push('Application Health');
    }

    if (databaseHealth.data?.status === 'unhealthy') {
      failedSystems.push('Database');
    }

    if (livenessStatus.data && !livenessStatus.data.alive) {
      failedSystems.push('Application Liveness');
    }

    if (readinessStatus.data && !readinessStatus.data.ready) {
      failedSystems.push('Application Readiness');
    }

    if (failedSystems.length > 0) {
      options?.onCriticalFailure?.(failedSystems);
    }
  }, [
    healthStatus.data,
    databaseHealth.data,
    livenessStatus.data,
    readinessStatus.data,
    options?.onCriticalFailure,
  ]);

  const isCriticallyHealthy = 
    healthStatus.data?.status !== 'unhealthy' &&
    databaseHealth.data?.status !== 'unhealthy' &&
    livenessStatus.data?.alive !== false &&
    readinessStatus.data?.ready !== false;

  return {
    isCriticallyHealthy,
    healthStatus: healthStatus.data,
    databaseHealth: databaseHealth.data,
    livenessStatus: livenessStatus.data,
    readinessStatus: readinessStatus.data,
    isLoading: healthStatus.isLoading || databaseHealth.isLoading || 
               livenessStatus.isLoading || readinessStatus.isLoading,
    hasError: healthStatus.isError || databaseHealth.isError || 
              livenessStatus.isError || readinessStatus.isError,
  };
};

// ============================================================================
// Export all hooks
// ============================================================================

export default {
  // Basic health hooks
  useHealthStatus,
  useDetailedHealth,
  usePing,

  // Database health hooks
  useDatabaseHealth,
  useExternalDatabaseHealth,
  useTestDatabaseConnection,

  // Redis health hooks
  useRedisHealth,
  useTestRedisConnection,

  // External services health hooks
  useExternalServicesHealth,
  useQuickBooksHealth,
  useTestQuickBooksConnection,
  useLLMServiceHealth,

  // System metrics hooks
  useSystemMetrics,
  useReadinessStatus,
  useLivenessStatus,

  // Service-specific health hooks
  useTransactionProcessingHealth,
  useInvoiceCalculationHealth,
  useApprovalWorkflowHealth,

  // Utility hooks
  useIsSystemHealthy,
  useHealthSummary,
  useComprehensiveHealthCheck,

  // Real-time monitoring hooks
  useHealthMonitoring,
  useHealthUpdatesSubscription,

  // Composite hooks
  useDashboardHealth,
  useCriticalSystemHealth,

  // Query keys for external use
  healthQueryKeys,
};