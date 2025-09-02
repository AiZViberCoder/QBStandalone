"""
Centralized Prometheus metrics definitions for the UFlow Invoicing System.

This module defines all Prometheus metrics in one place to prevent duplication errors
and provide a single source of truth for application monitoring.
"""

import time
from typing import Optional

from prometheus_client import Counter, Gauge, Histogram, Info

# Application information metric
APP_INFO = Info(
    "uflow_app_info", "Application information", ["version", "environment", "name"]
)

# Request metrics
REQUEST_COUNT = Counter(
    "uflow_http_requests_total",
    "Total number of HTTP requests",
    ["method", "endpoint", "status_code"],
)

REQUEST_DURATION = Histogram(
    "uflow_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"],
    buckets=(
        0.005,
        0.01,
        0.025,
        0.05,
        0.075,
        0.1,
        0.25,
        0.5,
        0.75,
        1.0,
        2.5,
        5.0,
        7.5,
        10.0,
    ),
)

REQUEST_SIZE = Histogram(
    "uflow_http_request_size_bytes",
    "HTTP request size in bytes",
    ["method", "endpoint"],
    buckets=(64, 256, 1024, 4096, 16384, 65536, 262144, 1048576),
)

RESPONSE_SIZE = Histogram(
    "uflow_http_response_size_bytes",
    "HTTP response size in bytes",
    ["method", "endpoint"],
    buckets=(64, 256, 1024, 4096, 16384, 65536, 262144, 1048576),
)

# Connection metrics
ACTIVE_CONNECTIONS = Gauge(
    "uflow_active_connections", "Number of active HTTP connections"
)

DATABASE_CONNECTIONS = Gauge(
    "uflow_database_connections",
    "Number of active database connections",
    ["database_type", "status"],
)

REDIS_CONNECTIONS = Gauge(
    "uflow_redis_connections", "Number of active Redis connections", ["status"]
)

# Database operation metrics
DATABASE_OPERATIONS = Counter(
    "uflow_database_operations_total",
    "Total number of database operations",
    ["operation_type", "table", "status"],
)

DATABASE_OPERATION_DURATION = Histogram(
    "uflow_database_operation_duration_seconds",
    "Database operation duration in seconds",
    ["operation_type", "table"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

# QuickBooks integration metrics
QUICKBOOKS_API_REQUESTS = Counter(
    "uflow_quickbooks_api_requests_total",
    "Total number of QuickBooks API requests",
    ["endpoint", "status_code"],
)

QUICKBOOKS_API_DURATION = Histogram(
    "uflow_quickbooks_api_duration_seconds",
    "QuickBooks API request duration in seconds",
    ["endpoint"],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0),
)

QUICKBOOKS_TOKEN_OPERATIONS = Counter(
    "uflow_quickbooks_token_operations_total",
    "Total number of QuickBooks token operations",
    ["operation_type", "status"],
)

QUICKBOOKS_OAUTH_FLOWS = Counter(
    "uflow_quickbooks_oauth_flows_total",
    "Total number of QuickBooks OAuth flows",
    ["flow_type", "status"],
)

# Transaction processing metrics
TRANSACTION_PROCESSING_OPERATIONS = Counter(
    "uflow_transaction_processing_operations_total",
    "Total number of transaction processing operations",
    ["operation_type", "status"],
)

TRANSACTION_PROCESSING_DURATION = Histogram(
    "uflow_transaction_processing_duration_seconds",
    "Transaction processing operation duration in seconds",
    ["operation_type"],
    buckets=(0.1, 0.5, 1.0, 5.0, 10.0, 30.0, 60.0, 300.0, 600.0),
)

TRANSACTIONS_PROCESSED = Counter(
    "uflow_transactions_processed_total",
    "Total number of transactions processed",
    ["source", "status"],
)

BATCH_PROCESSING_OPERATIONS = Counter(
    "uflow_batch_processing_operations_total",
    "Total number of batch processing operations",
    ["status"],
)

BATCH_SIZE = Histogram(
    "uflow_batch_size",
    "Size of transaction batches processed",
    buckets=(1, 5, 10, 25, 50, 100, 250, 500, 1000),
)

# Invoice processing metrics
INVOICE_OPERATIONS = Counter(
    "uflow_invoice_operations_total",
    "Total number of invoice operations",
    ["operation_type", "status"],
)

INVOICE_PROCESSING_DURATION = Histogram(
    "uflow_invoice_processing_duration_seconds",
    "Invoice processing operation duration in seconds",
    ["operation_type"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

INVOICE_PREVIEWS_CREATED = Counter(
    "uflow_invoice_previews_created_total",
    "Total number of invoice previews created",
    ["status"],
)

INVOICE_APPROVALS = Counter(
    "uflow_invoice_approvals_total",
    "Total number of invoice approval operations",
    ["approval_type", "status"],
)

INVOICE_GENERATIONS = Counter(
    "uflow_invoice_generations_total", "Total number of invoice generations", ["status"]
)

# LLM service metrics
LLM_REQUESTS = Counter(
    "uflow_llm_requests_total",
    "Total number of LLM service requests",
    ["request_type", "status"],
)

LLM_REQUEST_DURATION = Histogram(
    "uflow_llm_request_duration_seconds",
    "LLM service request duration in seconds",
    ["request_type"],
    buckets=(0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0, 120.0),
)

MCP_INTERPRETATIONS = Counter(
    "uflow_mcp_interpretations_total",
    "Total number of MCP formula interpretations",
    ["status"],
)

# Cache metrics
CACHE_OPERATIONS = Counter(
    "uflow_cache_operations_total",
    "Total number of cache operations",
    ["operation_type", "status"],
)

CACHE_HIT_RATIO = Gauge(
    "uflow_cache_hit_ratio", "Cache hit ratio (0-1)", ["cache_type"]
)

# Error metrics
ERROR_COUNT = Counter(
    "uflow_errors_total", "Total number of errors", ["error_type", "component"]
)

# Health metrics
HEALTH_CHECK_DURATION = Histogram(
    "uflow_health_check_duration_seconds",
    "Health check duration in seconds",
    ["check_type"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)

COMPONENT_HEALTH = Gauge(
    "uflow_component_health",
    "Component health status (1=healthy, 0=unhealthy)",
    ["component"],
)

# System metrics
MEMORY_USAGE = Gauge("uflow_memory_usage_bytes", "Memory usage in bytes", ["type"])

CPU_USAGE = Gauge("uflow_cpu_usage_percent", "CPU usage percentage")

DISK_USAGE = Gauge(
    "uflow_disk_usage_bytes", "Disk usage in bytes", ["mount_point", "type"]
)

# Application startup metrics
STARTUP_DURATION = Gauge(
    "uflow_startup_duration_seconds", "Application startup duration in seconds"
)

STARTUP_TIMESTAMP = Gauge("uflow_startup_timestamp", "Application startup timestamp")

# Background task metrics
BACKGROUND_TASK_OPERATIONS = Counter(
    "uflow_background_task_operations_total",
    "Total number of background task operations",
    ["task_type", "status"],
)

BACKGROUND_TASK_DURATION = Histogram(
    "uflow_background_task_duration_seconds",
    "Background task duration in seconds",
    ["task_type"],
    buckets=(1.0, 5.0, 10.0, 30.0, 60.0, 300.0, 600.0, 1800.0, 3600.0),
)


# Utility functions for common metric operations
def record_request_metrics(
    method: str,
    endpoint: str,
    status_code: int,
    duration: float,
    request_size: Optional[int] = None,
    response_size: Optional[int] = None,
):
    """Record HTTP request metrics"""
    REQUEST_COUNT.labels(
        method=method, endpoint=endpoint, status_code=status_code
    ).inc()
    REQUEST_DURATION.labels(method=method, endpoint=endpoint).observe(duration)

    if request_size is not None:
        REQUEST_SIZE.labels(method=method, endpoint=endpoint).observe(request_size)

    if response_size is not None:
        RESPONSE_SIZE.labels(method=method, endpoint=endpoint).observe(response_size)


def record_database_operation(
    operation_type: str, table: str, duration: float, status: str = "success"
):
    """Record database operation metrics"""
    DATABASE_OPERATIONS.labels(
        operation_type=operation_type, table=table, status=status
    ).inc()
    DATABASE_OPERATION_DURATION.labels(
        operation_type=operation_type, table=table
    ).observe(duration)


def record_quickbooks_api_call(endpoint: str, status_code: int, duration: float):
    """Record QuickBooks API call metrics"""
    QUICKBOOKS_API_REQUESTS.labels(endpoint=endpoint, status_code=status_code).inc()
    QUICKBOOKS_API_DURATION.labels(endpoint=endpoint).observe(duration)


def record_transaction_processing(
    operation_type: str, duration: float, status: str = "success"
):
    """Record transaction processing metrics"""
    TRANSACTION_PROCESSING_OPERATIONS.labels(
        operation_type=operation_type, status=status
    ).inc()
    TRANSACTION_PROCESSING_DURATION.labels(operation_type=operation_type).observe(
        duration
    )


def record_invoice_operation(
    operation_type: str, duration: float, status: str = "success"
):
    """Record invoice operation metrics"""
    INVOICE_OPERATIONS.labels(operation_type=operation_type, status=status).inc()
    INVOICE_PROCESSING_DURATION.labels(operation_type=operation_type).observe(duration)


def record_llm_request(request_type: str, duration: float, status: str = "success"):
    """Record LLM service request metrics"""
    LLM_REQUESTS.labels(request_type=request_type, status=status).inc()
    LLM_REQUEST_DURATION.labels(request_type=request_type).observe(duration)


def record_cache_operation(operation_type: str, status: str = "success"):
    """Record cache operation metrics"""
    CACHE_OPERATIONS.labels(operation_type=operation_type, status=status).inc()


def record_error(error_type: str, component: str):
    """Record error metrics"""
    ERROR_COUNT.labels(error_type=error_type, component=component).inc()


def record_health_check(check_type: str, duration: float):
    """Record health check metrics"""
    HEALTH_CHECK_DURATION.labels(check_type=check_type).observe(duration)


def set_component_health(component: str, healthy: bool):
    """Set component health status"""
    COMPONENT_HEALTH.labels(component=component).set(1 if healthy else 0)


def record_background_task(task_type: str, duration: float, status: str = "success"):
    """Record background task metrics"""
    BACKGROUND_TASK_OPERATIONS.labels(task_type=task_type, status=status).inc()
    BACKGROUND_TASK_DURATION.labels(task_type=task_type).observe(duration)


def initialize_app_info(version: str, environment: str, name: str):
    """Initialize application information metric"""
    APP_INFO.info({"version": version, "environment": environment, "name": name})


def record_startup_metrics(startup_duration: float):
    """Record application startup metrics"""
    STARTUP_DURATION.set(startup_duration)
    STARTUP_TIMESTAMP.set(time.time())


def update_connection_metrics(
    active_http: int,
    db_local_active: int,
    db_local_idle: int,
    db_external_active: int,
    db_external_idle: int,
    redis_active: int,
    redis_idle: int,
):
    """Update connection metrics"""
    ACTIVE_CONNECTIONS.set(active_http)

    DATABASE_CONNECTIONS.labels(database_type="local", status="active").set(
        db_local_active
    )
    DATABASE_CONNECTIONS.labels(database_type="local", status="idle").set(db_local_idle)
    DATABASE_CONNECTIONS.labels(database_type="external", status="active").set(
        db_external_active
    )
    DATABASE_CONNECTIONS.labels(database_type="external", status="idle").set(
        db_external_idle
    )

    REDIS_CONNECTIONS.labels(status="active").set(redis_active)
    REDIS_CONNECTIONS.labels(status="idle").set(redis_idle)


def update_system_metrics(
    memory_used: int,
    memory_available: int,
    cpu_percent: float,
    disk_used: int,
    disk_available: int,
    mount_point: str = "/",
):
    """Update system resource metrics"""
    MEMORY_USAGE.labels(type="used").set(memory_used)
    MEMORY_USAGE.labels(type="available").set(memory_available)
    CPU_USAGE.set(cpu_percent)
    DISK_USAGE.labels(mount_point=mount_point, type="used").set(disk_used)
    DISK_USAGE.labels(mount_point=mount_point, type="available").set(disk_available)


# Export all metrics for easy importing
__all__ = [
    # Core metrics
    "REQUEST_COUNT",
    "REQUEST_DURATION",
    "ACTIVE_CONNECTIONS",
    "DATABASE_CONNECTIONS",
    "REDIS_CONNECTIONS",
    # Application metrics
    "APP_INFO",
    "REQUEST_SIZE",
    "RESPONSE_SIZE",
    "DATABASE_OPERATIONS",
    "DATABASE_OPERATION_DURATION",
    "ERROR_COUNT",
    "HEALTH_CHECK_DURATION",
    "COMPONENT_HEALTH",
    "MEMORY_USAGE",
    "CPU_USAGE",
    "DISK_USAGE",
    "STARTUP_DURATION",
    "STARTUP_TIMESTAMP",
    # QuickBooks metrics
    "QUICKBOOKS_API_REQUESTS",
    "QUICKBOOKS_API_DURATION",
    "QUICKBOOKS_TOKEN_OPERATIONS",
    "QUICKBOOKS_OAUTH_FLOWS",
    # Transaction processing metrics
    "TRANSACTION_PROCESSING_OPERATIONS",
    "TRANSACTION_PROCESSING_DURATION",
    "TRANSACTIONS_PROCESSED",
    "BATCH_PROCESSING_OPERATIONS",
    "BATCH_SIZE",
    # Invoice metrics
    "INVOICE_OPERATIONS",
    "INVOICE_PROCESSING_DURATION",
    "INVOICE_PREVIEWS_CREATED",
    "INVOICE_APPROVALS",
    "INVOICE_GENERATIONS",
    # LLM metrics
    "LLM_REQUESTS",
    "LLM_REQUEST_DURATION",
    "MCP_INTERPRETATIONS",
    # Cache metrics
    "CACHE_OPERATIONS",
    "CACHE_HIT_RATIO",
    # Background task metrics
    "BACKGROUND_TASK_OPERATIONS",
    "BACKGROUND_TASK_DURATION",
    # Utility functions
    "record_request_metrics",
    "record_database_operation",
    "record_quickbooks_api_call",
    "record_transaction_processing",
    "record_invoice_operation",
    "record_llm_request",
    "record_cache_operation",
    "record_error",
    "record_health_check",
    "set_component_health",
    "record_background_task",
    "initialize_app_info",
    "record_startup_metrics",
    "update_connection_metrics",
    "update_system_metrics",
]
