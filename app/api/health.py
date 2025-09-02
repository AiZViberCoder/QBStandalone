"""
Health check endpoints for monitoring system status.

This module provides comprehensive health check endpoints to monitor:
- Database connectivity (both local and external)
- Redis connection status
- Overall system health and performance metrics
- Individual service status checks

All health checks return standardized response formats with detailed
status information for monitoring and alerting systems.
"""

import logging
import platform
import time
from typing import Any, Dict, Optional

import psutil
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.config.settings import settings
from app.database.connection import (
    DatabaseConnectionError,
    ExternalDatabaseError,
    check_external_database_health,
    check_local_database_health,
    check_redis_health,
    get_database_status,
)

# QuickBooks service imports (will be available after services are implemented)
try:
    from app.services.quickbooks.client import QuickBooksClient
    from app.services.quickbooks.oauth_service import QuickBooksOAuthService
    from app.services.quickbooks.token_manager import QuickBooksTokenManager

    QUICKBOOKS_AVAILABLE = True
except ImportError:
    # QuickBooks services not yet implemented
    QUICKBOOKS_AVAILABLE = False
    QuickBooksTokenManager = None
    QuickBooksClient = None
    QuickBooksOAuthService = None

# Transaction processing service imports (will be available after services are implemented)
try:
    from app.services.invoicing.calculation_engine import InvoiceCalculationEngine
    from app.services.transactions.batch_service import BatchProcessingService
    from app.services.transactions.processor import TransactionProcessor
    from app.services.transactions.reader import TransactionReader
    from app.services.transactions.validator import TransactionValidator

    TRANSACTION_PROCESSING_AVAILABLE = True
except ImportError:
    # Transaction processing services not yet implemented
    TRANSACTION_PROCESSING_AVAILABLE = False
    TransactionReader = None
    TransactionValidator = None
    TransactionProcessor = None
    BatchProcessingService = None
    InvoiceCalculationEngine = None

# Configure logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/health", tags=["health"])


class HealthStatus(BaseModel):
    """Standard health status response model"""

    status: str = Field(
        ..., description="Overall health status: healthy, degraded, or unhealthy"
    )
    timestamp: float = Field(..., description="Unix timestamp of the health check")
    response_time_ms: float = Field(..., description="Response time in milliseconds")
    version: str = Field(..., description="Application version")
    environment: str = Field(..., description="Current environment")


class DatabaseHealthStatus(BaseModel):
    """Database-specific health status model"""

    status: str = Field(..., description="Database health status")
    database: str = Field(..., description="Database identifier")
    connection: str = Field(..., description="Connection status")
    query_result: Optional[int] = Field(None, description="Test query result")
    pool_status: Optional[Dict[str, Any]] = Field(
        None, description="Connection pool status"
    )
    error: Optional[str] = Field(None, description="Error message if unhealthy")
    timestamp: float = Field(..., description="Unix timestamp of the check")


class RedisHealthStatus(BaseModel):
    """Redis-specific health status model"""

    status: str = Field(..., description="Redis health status")
    service: str = Field(..., description="Service identifier")
    connection: str = Field(..., description="Connection status")
    test_result: Optional[str] = Field(None, description="Test operation result")
    connected_clients: Optional[int] = Field(
        None, description="Number of connected clients"
    )
    used_memory: Optional[str] = Field(None, description="Memory usage")
    error: Optional[str] = Field(None, description="Error message if unhealthy")
    timestamp: float = Field(..., description="Unix timestamp of the check")


class QuickBooksHealthStatus(BaseModel):
    """QuickBooks-specific health status model"""

    status: str = Field(..., description="QuickBooks health status")
    service: str = Field(..., description="Service identifier")
    token_status: str = Field(..., description="OAuth token status")
    api_connectivity: str = Field(..., description="API connectivity status")
    rate_limit_status: str = Field(..., description="Rate limit status")
    remaining_requests: Optional[int] = Field(
        None, description="Remaining requests in current window"
    )
    token_expires_at: Optional[float] = Field(
        None, description="Token expiration timestamp"
    )
    last_successful_request: Optional[float] = Field(
        None, description="Last successful API request timestamp"
    )
    company_id: Optional[str] = Field(
        None, description="Connected QuickBooks company ID"
    )
    environment: str = Field(
        ..., description="QuickBooks environment (sandbox/production)"
    )
    error: Optional[str] = Field(None, description="Error message if unhealthy")
    timestamp: float = Field(..., description="Unix timestamp of the check")


class TransactionProcessingHealthStatus(BaseModel):
    """Transaction processing-specific health status model"""

    status: str = Field(..., description="Transaction processing health status")
    service: str = Field(..., description="Service identifier")
    external_db_connectivity: str = Field(
        ..., description="External database connectivity status"
    )
    processing_queue_status: str = Field(..., description="Processing queue status")
    unprocessed_count: Optional[int] = Field(
        None, description="Number of unprocessed transactions"
    )
    recent_processing_rate: Optional[float] = Field(
        None, description="Recent processing rate (transactions/minute)"
    )
    last_successful_processing: Optional[float] = Field(
        None, description="Last successful processing timestamp"
    )
    processing_errors_count: Optional[int] = Field(
        None, description="Recent processing errors count"
    )
    average_processing_time: Optional[float] = Field(
        None, description="Average processing time in seconds"
    )
    services_available: bool = Field(
        ..., description="Whether transaction processing services are available"
    )
    configuration_valid: bool = Field(
        ..., description="Whether transaction processing configuration is valid"
    )
    error: Optional[str] = Field(None, description="Error message if unhealthy")
    timestamp: float = Field(..., description="Unix timestamp of the check")


class SystemHealthStatus(BaseModel):
    """System-level health status model"""

    status: str = Field(..., description="Overall system health status")
    services: Dict[str, Any] = Field(..., description="Individual service statuses")
    system_info: Dict[str, Any] = Field(..., description="System information")
    performance_metrics: Dict[str, Any] = Field(..., description="Performance metrics")
    timestamp: float = Field(..., description="Unix timestamp of the check")


class DetailedHealthResponse(BaseModel):
    """Comprehensive health check response"""

    overall_status: str = Field(..., description="Overall system health")
    local_database: DatabaseHealthStatus
    external_database: DatabaseHealthStatus
    redis: RedisHealthStatus
    quickbooks: Optional[QuickBooksHealthStatus] = Field(
        None, description="QuickBooks service health"
    )
    transaction_processing: Optional[TransactionProcessingHealthStatus] = Field(
        None, description="Transaction processing health"
    )
    system_metrics: Dict[str, Any] = Field(
        ..., description="System performance metrics"
    )
    response_time_ms: float = Field(..., description="Total response time")
    timestamp: float = Field(..., description="Unix timestamp")


def get_system_metrics() -> Dict[str, Any]:
    """Get system performance metrics"""
    try:
        # CPU metrics - NON-BLOCKING VERSION (no interval to avoid blocking)
        cpu_percent = psutil.cpu_percent(interval=0)  # Non-blocking call
        cpu_count = psutil.cpu_count()
        cpu_freq = psutil.cpu_freq()

        # Memory metrics
        memory = psutil.virtual_memory()
        swap = psutil.swap_memory()

        # Disk metrics
        disk = psutil.disk_usage("/")

        # Network metrics (basic)
        network = psutil.net_io_counters()

        # Process metrics
        process = psutil.Process()
        process_memory = process.memory_info()
        process_cpu = process.cpu_percent()

        return {
            "cpu": {
                "percent": cpu_percent,
                "count": cpu_count,
                "frequency_mhz": cpu_freq.current if cpu_freq else None,
            },
            "memory": {
                "total_gb": round(memory.total / (1024**3), 2),
                "available_gb": round(memory.available / (1024**3), 2),
                "percent_used": memory.percent,
                "swap_total_gb": round(swap.total / (1024**3), 2),
                "swap_used_gb": round(swap.used / (1024**3), 2),
                "swap_percent": swap.percent,
            },
            "disk": {
                "total_gb": round(disk.total / (1024**3), 2),
                "used_gb": round(disk.used / (1024**3), 2),
                "free_gb": round(disk.free / (1024**3), 2),
                "percent_used": round((disk.used / disk.total) * 100, 2),
            },
            "network": {
                "bytes_sent": network.bytes_sent,
                "bytes_recv": network.bytes_recv,
                "packets_sent": network.packets_sent,
                "packets_recv": network.packets_recv,
            },
            "process": {
                "memory_mb": round(process_memory.rss / (1024**2), 2),
                "cpu_percent": process_cpu,
                "pid": process.pid,
                "threads": process.num_threads(),
            },
            "platform": {
                "system": platform.system(),
                "release": platform.release(),
                "version": platform.version(),
                "machine": platform.machine(),
                "processor": platform.processor(),
            },
        }
    except Exception as e:
        logger.error(f"Error getting system metrics: {e}")
        return {"error": str(e), "timestamp": time.time()}


async def check_quickbooks_token_status() -> Dict[str, Any]:
    """Check QuickBooks token validity and status"""
    if not QUICKBOOKS_AVAILABLE or not settings.quickbooks.health_check_enabled:
        return {
            "status": "disabled",
            "service": "quickbooks_token",
            "token_status": "unavailable",
            "error": "QuickBooks services not available or disabled",
            "timestamp": time.time(),
        }

    try:
        # This will be implemented when token manager is available
        token_manager = QuickBooksTokenManager()

        # Check if tokens exist
        has_tokens = await token_manager.token_exists()
        if not has_tokens:
            return {
                "status": "degraded",
                "service": "quickbooks_token",
                "token_status": "missing",
                "error": "No QuickBooks tokens found",
                "timestamp": time.time(),
            }

        # Check token validity
        access_token = await token_manager.get_access_token()
        if not access_token:
            return {
                "status": "degraded",
                "service": "quickbooks_token",
                "token_status": "invalid",
                "error": "Access token is invalid or expired",
                "timestamp": time.time(),
            }

        # Check if token needs refresh
        needs_refresh = await token_manager.needs_refresh()
        token_status = "needs_refresh" if needs_refresh else "valid"

        return {
            "status": "healthy",
            "service": "quickbooks_token",
            "token_status": token_status,
            "timestamp": time.time(),
        }

    except Exception as e:
        logger.error(f"QuickBooks token status check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "quickbooks_token",
            "token_status": "error",
            "error": str(e),
            "timestamp": time.time(),
        }


async def check_quickbooks_rate_limit() -> Dict[str, Any]:
    """Check QuickBooks API rate limit status"""
    if not QUICKBOOKS_AVAILABLE or not settings.quickbooks.health_check_enabled:
        return {
            "status": "disabled",
            "service": "quickbooks_rate_limit",
            "rate_limit_status": "unavailable",
            "error": "QuickBooks services not available or disabled",
            "timestamp": time.time(),
        }

    try:
        # This will be implemented when client is available
        client = QuickBooksClient()

        # Check current rate limit status
        rate_limit_info = await client.get_rate_limit_status()

        remaining = rate_limit_info.get("remaining_requests", 0)
        window_reset = rate_limit_info.get("window_reset", 0)

        # Determine status based on remaining requests
        if remaining > 20:
            status = "healthy"
        elif remaining > 5:
            status = "degraded"
        else:
            status = "unhealthy"

        return {
            "status": status,
            "service": "quickbooks_rate_limit",
            "rate_limit_status": "active",
            "remaining_requests": remaining,
            "window_reset": window_reset,
            "timestamp": time.time(),
        }

    except Exception as e:
        logger.error(f"QuickBooks rate limit check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "quickbooks_rate_limit",
            "rate_limit_status": "error",
            "error": str(e),
            "timestamp": time.time(),
        }


async def check_quickbooks_api_connectivity() -> Dict[str, Any]:
    """Check QuickBooks API connectivity with minimal impact"""
    if not QUICKBOOKS_AVAILABLE or not settings.quickbooks.health_check_enabled:
        return {
            "status": "disabled",
            "service": "quickbooks_api",
            "api_connectivity": "unavailable",
            "error": "QuickBooks services not available or disabled",
            "timestamp": time.time(),
        }

    try:
        # This will be implemented when client is available
        client = QuickBooksClient()

        # Perform minimal API test (e.g., company info endpoint)
        api_response = await client.test_connectivity()

        if api_response.get("success", False):
            return {
                "status": "healthy",
                "service": "quickbooks_api",
                "api_connectivity": "connected",
                "company_id": api_response.get("company_id"),
                "last_successful_request": time.time(),
                "timestamp": time.time(),
            }
        else:
            return {
                "status": "degraded",
                "service": "quickbooks_api",
                "api_connectivity": "failed",
                "error": api_response.get("error", "API test failed"),
                "timestamp": time.time(),
            }

    except Exception as e:
        logger.error(f"QuickBooks API connectivity check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "quickbooks_api",
            "api_connectivity": "error",
            "error": str(e),
            "timestamp": time.time(),
        }


async def check_transaction_processing_external_db() -> Dict[str, Any]:
    """Check external database connectivity for transaction processing"""
    try:
        # Use existing external database health check
        external_db_status = check_external_database_health()

        # Additional transaction-specific checks
        if external_db_status.get("status") == "healthy":
            # Test transaction table access
            try:
                from app.database.connection import execute_external_query

                execute_external_query(
                    "SELECT COUNT(*) FROM dbo.rulepolicyexecutions WHERE processed = false LIMIT 1"
                )
                return {
                    "status": "healthy",
                    "service": "transaction_external_db",
                    "connectivity": "connected",
                    "table_access": "ok",
                    "timestamp": time.time(),
                }
            except Exception as e:
                logger.warning(f"Transaction table access check failed: {e}")
                return {
                    "status": "degraded",
                    "service": "transaction_external_db",
                    "connectivity": "connected",
                    "table_access": "limited",
                    "error": f"Table access error: {str(e)}",
                    "timestamp": time.time(),
                }
        else:
            return {
                "status": "unhealthy",
                "service": "transaction_external_db",
                "connectivity": "failed",
                "error": external_db_status.get("error", "External database unhealthy"),
                "timestamp": time.time(),
            }

    except Exception as e:
        logger.error(f"Transaction external database check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "transaction_external_db",
            "connectivity": "error",
            "error": str(e),
            "timestamp": time.time(),
        }


async def check_processing_queue_status() -> Dict[str, Any]:
    """Check transaction processing queue status"""
    if not TRANSACTION_PROCESSING_AVAILABLE:
        return {
            "status": "disabled",
            "service": "processing_queue",
            "queue_status": "unavailable",
            "error": "Transaction processing services not available",
            "timestamp": time.time(),
        }

    try:
        # Check unprocessed transaction count
        from app.database.connection import execute_external_query

        result = execute_external_query(
            "SELECT COUNT(*) as unprocessed_count FROM dbo.rulepolicyexecutions WHERE processed = false"
        )
        unprocessed_count = result[0][0] if result else 0

        # Determine queue status based on count
        if unprocessed_count == 0:
            queue_status = "empty"
            status = "healthy"
        elif unprocessed_count < 1000:
            queue_status = "normal"
            status = "healthy"
        elif unprocessed_count < 10000:
            queue_status = "high"
            status = "degraded"
        else:
            queue_status = "critical"
            status = "unhealthy"

        return {
            "status": status,
            "service": "processing_queue",
            "queue_status": queue_status,
            "unprocessed_count": unprocessed_count,
            "timestamp": time.time(),
        }

    except Exception as e:
        logger.error(f"Processing queue status check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "processing_queue",
            "queue_status": "error",
            "error": str(e),
            "timestamp": time.time(),
        }


async def check_recent_processing_performance() -> Dict[str, Any]:
    """Check recent transaction processing performance"""
    if not TRANSACTION_PROCESSING_AVAILABLE:
        return {
            "status": "disabled",
            "service": "processing_performance",
            "performance_status": "unavailable",
            "error": "Transaction processing services not available",
            "timestamp": time.time(),
        }

    try:
        # Check recent processing activity (last 24 hours)
        from app.database.connection import execute_local_query

        # Get recent processing statistics
        recent_stats = execute_local_query("""
            SELECT 
                COUNT(*) as total_processed,
                COUNT(CASE WHEN status = 'completed' THEN 1 END) as successful,
                COUNT(CASE WHEN status = 'failed' THEN 1 END) as failed,
                AVG(EXTRACT(EPOCH FROM (updated_at - created_at))) as avg_duration,
                MAX(updated_at) as last_processing
            FROM processing_logs 
            WHERE created_at >= NOW() - INTERVAL '24 hours'
        """)

        if recent_stats:
            stats = recent_stats[0]
            total_processed = stats[0] or 0
            successful = stats[1] or 0
            failed = stats[2] or 0
            avg_duration = stats[3] or 0
            last_processing = stats[4]

            # Calculate success rate
            success_rate = (
                (successful / total_processed) if total_processed > 0 else 1.0
            )

            # Determine performance status
            if total_processed == 0:
                performance_status = "no_activity"
                status = "degraded"
            elif success_rate >= 0.95 and avg_duration < 30:
                performance_status = "excellent"
                status = "healthy"
            elif success_rate >= 0.90 and avg_duration < 60:
                performance_status = "good"
                status = "healthy"
            elif success_rate >= 0.80:
                performance_status = "degraded"
                status = "degraded"
            else:
                performance_status = "poor"
                status = "unhealthy"

            return {
                "status": status,
                "service": "processing_performance",
                "performance_status": performance_status,
                "total_processed_24h": total_processed,
                "success_rate": round(success_rate, 3),
                "failed_count_24h": failed,
                "avg_processing_time": round(avg_duration, 2),
                "last_processing": last_processing.timestamp()
                if last_processing
                else None,
                "timestamp": time.time(),
            }
        else:
            return {
                "status": "degraded",
                "service": "processing_performance",
                "performance_status": "no_data",
                "error": "No processing statistics available",
                "timestamp": time.time(),
            }

    except Exception as e:
        logger.error(f"Processing performance check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "processing_performance",
            "performance_status": "error",
            "error": str(e),
            "timestamp": time.time(),
        }


async def check_transaction_processing_health() -> Dict[str, Any]:
    """Comprehensive transaction processing health check"""
    if not TRANSACTION_PROCESSING_AVAILABLE:
        return {
            "status": "disabled",
            "service": "transaction_processing",
            "external_db_connectivity": "unavailable",
            "processing_queue_status": "unavailable",
            "services_available": False,
            "configuration_valid": False,
            "error": "Transaction processing services not available",
            "timestamp": time.time(),
        }

    try:
        # Run all transaction processing health checks
        external_db_check = await check_transaction_processing_external_db()
        queue_check = await check_processing_queue_status()
        performance_check = await check_recent_processing_performance()

        # Check configuration validity
        config_valid = all(
            [
                bool(settings.external_database.host),
                bool(settings.app.batch_size),
                bool(settings.app.max_workers),
                settings.app.batch_size > 0,
                settings.app.max_workers > 0,
            ]
        )

        # Determine overall transaction processing status
        statuses = [
            external_db_check.get("status", "unknown"),
            queue_check.get("status", "unknown"),
            performance_check.get("status", "unknown"),
        ]

        if all(status == "healthy" for status in statuses) and config_valid:
            overall_status = "healthy"
        elif any(status == "unhealthy" for status in statuses) or not config_valid:
            overall_status = "unhealthy"
        else:
            overall_status = "degraded"

        # Collect errors
        errors = []
        for check in [external_db_check, queue_check, performance_check]:
            if check.get("error"):
                errors.append(check["error"])

        if not config_valid:
            errors.append("Invalid transaction processing configuration")

        return {
            "status": overall_status,
            "service": "transaction_processing",
            "external_db_connectivity": external_db_check.get(
                "connectivity", "unknown"
            ),
            "processing_queue_status": queue_check.get("queue_status", "unknown"),
            "unprocessed_count": queue_check.get("unprocessed_count"),
            "recent_processing_rate": performance_check.get("success_rate"),
            "last_successful_processing": performance_check.get("last_processing"),
            "processing_errors_count": performance_check.get("failed_count_24h"),
            "average_processing_time": performance_check.get("avg_processing_time"),
            "services_available": TRANSACTION_PROCESSING_AVAILABLE,
            "configuration_valid": config_valid,
            "error": "; ".join(errors) if errors else None,
            "timestamp": time.time(),
        }

    except Exception as e:
        logger.error(f"Transaction processing comprehensive health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "transaction_processing",
            "external_db_connectivity": "error",
            "processing_queue_status": "error",
            "services_available": TRANSACTION_PROCESSING_AVAILABLE,
            "configuration_valid": False,
            "error": str(e),
            "timestamp": time.time(),
        }


async def check_quickbooks_health() -> Dict[str, Any]:
    """Comprehensive QuickBooks health check"""
    if not QUICKBOOKS_AVAILABLE or not settings.quickbooks.health_check_enabled:
        return {
            "status": "disabled",
            "service": "quickbooks",
            "token_status": "unavailable",
            "api_connectivity": "unavailable",
            "rate_limit_status": "unavailable",
            "environment": settings.quickbooks.environment,
            "error": "QuickBooks services not available or disabled",
            "timestamp": time.time(),
        }

    try:
        # Run all QuickBooks health checks
        token_status = await check_quickbooks_token_status()
        rate_limit_status = await check_quickbooks_rate_limit()
        api_status = await check_quickbooks_api_connectivity()

        # Determine overall QuickBooks status
        statuses = [
            token_status.get("status", "unknown"),
            rate_limit_status.get("status", "unknown"),
            api_status.get("status", "unknown"),
        ]

        if all(status == "healthy" for status in statuses):
            overall_status = "healthy"
        elif any(status == "unhealthy" for status in statuses):
            overall_status = "unhealthy"
        else:
            overall_status = "degraded"

        # Collect errors
        errors = []
        for check in [token_status, rate_limit_status, api_status]:
            if check.get("error"):
                errors.append(check["error"])

        return {
            "status": overall_status,
            "service": "quickbooks",
            "token_status": token_status.get("token_status", "unknown"),
            "api_connectivity": api_status.get("api_connectivity", "unknown"),
            "rate_limit_status": rate_limit_status.get("rate_limit_status", "unknown"),
            "remaining_requests": rate_limit_status.get("remaining_requests"),
            "token_expires_at": token_status.get("token_expires_at"),
            "last_successful_request": api_status.get("last_successful_request"),
            "company_id": api_status.get("company_id"),
            "environment": settings.quickbooks.environment,
            "error": "; ".join(errors) if errors else None,
            "timestamp": time.time(),
        }

    except Exception as e:
        logger.error(f"QuickBooks comprehensive health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "quickbooks",
            "token_status": "error",
            "api_connectivity": "error",
            "rate_limit_status": "error",
            "environment": settings.quickbooks.environment,
            "error": str(e),
            "timestamp": time.time(),
        }


def determine_overall_status(services: Dict[str, Any]) -> str:
    """Determine overall system status based on individual service statuses"""
    statuses = []

    # Check database statuses
    if "local_database" in services:
        statuses.append(services["local_database"].get("status", "unknown"))

    if "external_database" in services:
        statuses.append(services["external_database"].get("status", "unknown"))

    if "redis" in services:
        statuses.append(services["redis"].get("status", "unknown"))

    # Check QuickBooks status (optional service)
    if "quickbooks" in services:
        qb_status = services["quickbooks"].get("status", "unknown")
        # QuickBooks is optional, so degraded QB doesn't make system unhealthy
        if qb_status == "unhealthy":
            statuses.append("degraded")  # Treat QB issues as degraded, not unhealthy
        else:
            statuses.append(qb_status)

    # Check transaction processing status (optional service)
    if "transaction_processing" in services:
        tp_status = services["transaction_processing"].get("status", "unknown")
        # Transaction processing is optional, so degraded TP doesn't make system unhealthy
        if tp_status == "unhealthy":
            statuses.append("degraded")  # Treat TP issues as degraded, not unhealthy
        else:
            statuses.append(tp_status)

    # Determine overall status
    if all(status == "healthy" for status in statuses):
        return "healthy"
    elif any(status == "unhealthy" for status in statuses):
        return "unhealthy"
    else:
        return "degraded"


@router.get("/", response_model=HealthStatus, summary="Basic health check")
async def health_check() -> HealthStatus:
    """
    Basic health check endpoint that returns minimal system status.

    This is a lightweight endpoint suitable for load balancer health checks
    and basic monitoring systems.

    Returns:
        HealthStatus: Basic health information including status, timestamp, and version
    """
    start_time = time.time()

    try:
        # Perform basic checks
        response_time_ms = (time.time() - start_time) * 1000

        return HealthStatus(
            status="healthy",
            timestamp=time.time(),
            response_time_ms=response_time_ms,
            version=settings.app.app_version,
            environment=settings.app.environment,
        )

    except Exception as e:
        logger.error(f"Basic health check failed: {e}")
        response_time_ms = (time.time() - start_time) * 1000

        return HealthStatus(
            status="unhealthy",
            timestamp=time.time(),
            response_time_ms=response_time_ms,
            version=settings.app.app_version,
            environment=settings.app.environment,
        )


@router.get("/ready", summary="Readiness probe")
async def readiness_check() -> JSONResponse:
    """
    Kubernetes-style readiness probe that checks if the application is ready to serve traffic.

    This endpoint performs quick checks on critical dependencies to determine
    if the application can handle requests.

    Returns:
        JSONResponse: HTTP 200 if ready, HTTP 503 if not ready
    """
    start_time = time.time()

    try:
        # Check critical services
        local_db_status = check_local_database_health()
        redis_status = check_redis_health()

        # Determine readiness
        is_ready = (
            local_db_status.get("status") == "healthy"
            and redis_status.get("status") == "healthy"
        )

        response_time_ms = (time.time() - start_time) * 1000

        if is_ready:
            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={
                    "status": "ready",
                    "timestamp": time.time(),
                    "response_time_ms": response_time_ms,
                },
            )
        else:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={
                    "status": "not_ready",
                    "timestamp": time.time(),
                    "response_time_ms": response_time_ms,
                    "local_database": local_db_status.get("status"),
                    "redis": redis_status.get("status"),
                },
            )

    except Exception as e:
        logger.error(f"Readiness check failed: {e}")
        response_time_ms = (time.time() - start_time) * 1000

        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "not_ready",
                "error": str(e),
                "timestamp": time.time(),
                "response_time_ms": response_time_ms,
            },
        )


@router.get("/live", summary="Liveness probe")
async def liveness_check() -> JSONResponse:
    """
    Kubernetes-style liveness probe that checks if the application is alive.

    This is a minimal check that only verifies the application process is running
    and can respond to requests.

    Returns:
        JSONResponse: HTTP 200 if alive, HTTP 503 if not alive
    """
    try:
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "status": "alive",
                "timestamp": time.time(),
                "pid": psutil.Process().pid,
            },
        )

    except Exception as e:
        logger.error(f"Liveness check failed: {e}")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not_alive", "error": str(e), "timestamp": time.time()},
        )


@router.get(
    "/database",
    response_model=Dict[str, DatabaseHealthStatus],
    summary="Database health check",
)
async def database_health() -> Dict[str, DatabaseHealthStatus]:
    """
    Check the health of all database connections.

    This endpoint tests connectivity to both the local PostgreSQL database
    (for policies and rules) and the external database (for transactions).

    Returns:
        Dict[str, DatabaseHealthStatus]: Health status for each database
    """
    try:
        # Check local database
        local_status = check_local_database_health()
        local_health = DatabaseHealthStatus(
            status=local_status.get("status", "unknown"),
            database=local_status.get("database", "local"),
            connection=local_status.get("connection", "unknown"),
            query_result=local_status.get("query_result"),
            pool_status=local_status.get("pool_status"),
            error=local_status.get("error"),
            timestamp=local_status.get("timestamp", time.time()),
        )

        # Check external database
        external_status = check_external_database_health()
        external_health = DatabaseHealthStatus(
            status=external_status.get("status", "unknown"),
            database=external_status.get("database", "external"),
            connection=external_status.get("connection", "unknown"),
            query_result=external_status.get("query_result"),
            pool_status=external_status.get("pool_status"),
            error=external_status.get("error"),
            timestamp=external_status.get("timestamp", time.time()),
        )

        return {"local": local_health, "external": external_health}

    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database health check failed: {str(e)}",
        )


@router.get(
    "/database/local",
    response_model=DatabaseHealthStatus,
    summary="Local database health",
)
async def local_database_health() -> DatabaseHealthStatus:
    """
    Check the health of the local PostgreSQL database.

    This endpoint specifically tests the connection to the local database
    that stores policies, rules, and application configuration.

    Returns:
        DatabaseHealthStatus: Health status of the local database
    """
    try:
        status_data = check_local_database_health()

        return DatabaseHealthStatus(
            status=status_data.get("status", "unknown"),
            database=status_data.get("database", "local"),
            connection=status_data.get("connection", "unknown"),
            query_result=status_data.get("query_result"),
            pool_status=status_data.get("pool_status"),
            error=status_data.get("error"),
            timestamp=status_data.get("timestamp", time.time()),
        )

    except DatabaseConnectionError as e:
        logger.error(f"Local database health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Local database is unhealthy: {str(e)}",
        )
    except Exception as e:
        logger.error(f"Unexpected error in local database health check: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Health check failed: {str(e)}",
        )


@router.get(
    "/database/external",
    response_model=DatabaseHealthStatus,
    summary="External database health",
)
async def external_database_health() -> DatabaseHealthStatus:
    """
    Check the health of the external database connection.

    This endpoint tests the read-only connection to the external database
    that contains transaction data.

    Returns:
        DatabaseHealthStatus: Health status of the external database
    """
    try:
        status_data = check_external_database_health()

        return DatabaseHealthStatus(
            status=status_data.get("status", "unknown"),
            database=status_data.get("database", "external"),
            connection=status_data.get("connection", "unknown"),
            query_result=status_data.get("query_result"),
            pool_status=status_data.get("pool_status"),
            error=status_data.get("error"),
            timestamp=status_data.get("timestamp", time.time()),
        )

    except ExternalDatabaseError as e:
        logger.error(f"External database health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"External database is unhealthy: {str(e)}",
        )
    except Exception as e:
        logger.error(f"Unexpected error in external database health check: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Health check failed: {str(e)}",
        )


@router.get("/redis", response_model=RedisHealthStatus, summary="Redis health check")
async def redis_health() -> RedisHealthStatus:
    """
    Check the health of the Redis connection.

    This endpoint tests the Redis connection used for caching,
    session storage, and token management.

    Returns:
        RedisHealthStatus: Health status of Redis
    """
    try:
        status_data = check_redis_health()

        return RedisHealthStatus(
            status=status_data.get("status", "unknown"),
            service=status_data.get("service", "redis"),
            connection=status_data.get("connection", "unknown"),
            test_result=status_data.get("test_result"),
            connected_clients=status_data.get("connected_clients"),
            used_memory=status_data.get("used_memory"),
            error=status_data.get("error"),
            timestamp=status_data.get("timestamp", time.time()),
        )

    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Redis is unhealthy: {str(e)}",
        ) from e


@router.get(
    "/quickbooks",
    response_model=QuickBooksHealthStatus,
    summary="QuickBooks health check",
)
async def quickbooks_health() -> QuickBooksHealthStatus:
    """
    Check the health of QuickBooks OAuth2 and API integration.

    This endpoint tests:
    - OAuth token validity and expiration
    - API connectivity with minimal impact
    - Rate limit status and remaining quota
    - Overall QuickBooks service health

    Returns:
        QuickBooksHealthStatus: Health status of QuickBooks integration
    """
    try:
        status_data = await check_quickbooks_health()

        return QuickBooksHealthStatus(
            status=status_data.get("status", "unknown"),
            service=status_data.get("service", "quickbooks"),
            token_status=status_data.get("token_status", "unknown"),
            api_connectivity=status_data.get("api_connectivity", "unknown"),
            rate_limit_status=status_data.get("rate_limit_status", "unknown"),
            remaining_requests=status_data.get("remaining_requests"),
            token_expires_at=status_data.get("token_expires_at"),
            last_successful_request=status_data.get("last_successful_request"),
            company_id=status_data.get("company_id"),
            environment=status_data.get("environment", settings.quickbooks.environment),
            error=status_data.get("error"),
            timestamp=status_data.get("timestamp", time.time()),
        )

    except Exception as e:
        logger.error(f"QuickBooks health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"QuickBooks is unhealthy: {str(e)}",
        )


@router.get("/quickbooks/token", summary="QuickBooks token health")
async def quickbooks_token_health() -> Dict[str, Any]:
    """
    Check the health of QuickBooks OAuth tokens.

    This endpoint specifically tests:
    - Token existence and validity
    - Token expiration status
    - Need for token refresh

    Returns:
        Dict[str, Any]: Token-specific health information
    """
    try:
        return await check_quickbooks_token_status()

    except Exception as e:
        logger.error(f"QuickBooks token health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Token health check failed: {str(e)}",
        )


@router.get("/quickbooks/api", summary="QuickBooks API connectivity")
async def quickbooks_api_health() -> Dict[str, Any]:
    """
    Check QuickBooks API connectivity.

    This endpoint tests:
    - API endpoint accessibility
    - Authentication with current tokens
    - Basic API functionality

    Returns:
        Dict[str, Any]: API connectivity status
    """
    try:
        return await check_quickbooks_api_connectivity()

    except Exception as e:
        logger.error(f"QuickBooks API health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"API health check failed: {str(e)}",
        )


@router.get("/quickbooks/rate-limit", summary="QuickBooks rate limit status")
async def quickbooks_rate_limit_health() -> Dict[str, Any]:
    """
    Check QuickBooks API rate limit status.

    This endpoint provides:
    - Current rate limit status
    - Remaining requests in current window
    - Rate limit window reset time

    Returns:
        Dict[str, Any]: Rate limit status information
    """
    try:
        return await check_quickbooks_rate_limit()

    except Exception as e:
        logger.error(f"QuickBooks rate limit check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Rate limit check failed: {str(e)}",
        )


@router.get(
    "/transactions",
    response_model=TransactionProcessingHealthStatus,
    summary="Transaction processing health check",
)
async def transaction_processing_health() -> TransactionProcessingHealthStatus:
    """
    Check the health of transaction processing system.

    This endpoint tests:
    - External database connectivity for transaction reading
    - Processing queue status and unprocessed transaction counts
    - Recent processing performance and success rates
    - Service availability and configuration validity

    Returns:
        TransactionProcessingHealthStatus: Health status of transaction processing system
    """
    try:
        status_data = await check_transaction_processing_health()

        return TransactionProcessingHealthStatus(
            status=status_data.get("status", "unknown"),
            service=status_data.get("service", "transaction_processing"),
            external_db_connectivity=status_data.get(
                "external_db_connectivity", "unknown"
            ),
            processing_queue_status=status_data.get(
                "processing_queue_status", "unknown"
            ),
            unprocessed_count=status_data.get("unprocessed_count"),
            recent_processing_rate=status_data.get("recent_processing_rate"),
            last_successful_processing=status_data.get("last_successful_processing"),
            processing_errors_count=status_data.get("processing_errors_count"),
            average_processing_time=status_data.get("average_processing_time"),
            services_available=status_data.get("services_available", False),
            configuration_valid=status_data.get("configuration_valid", False),
            error=status_data.get("error"),
            timestamp=status_data.get("timestamp", time.time()),
        )

    except Exception as e:
        logger.error(f"Transaction processing health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Transaction processing is unhealthy: {str(e)}",
        )


@router.get(
    "/transactions/external-db", summary="Transaction external database connectivity"
)
async def transaction_external_db_health() -> Dict[str, Any]:
    """
    Check external database connectivity for transaction processing.

    This endpoint specifically tests:
    - External database connection status
    - Transaction table accessibility
    - Read permissions for transaction data

    Returns:
        Dict[str, Any]: External database connectivity status for transactions
    """
    try:
        return await check_transaction_processing_external_db()

    except Exception as e:
        logger.error(f"Transaction external database health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"External database health check failed: {str(e)}",
        )


@router.get(
    "/transactions/processing", summary="Transaction processing queue and performance"
)
async def transaction_processing_status() -> Dict[str, Any]:
    """
    Check transaction processing queue and performance status.

    This endpoint provides:
    - Processing queue status and unprocessed transaction counts
    - Recent processing performance metrics
    - Processing success rates and error counts
    - Average processing times

    Returns:
        Dict[str, Any]: Processing queue and performance status
    """
    try:
        # Get both queue and performance status
        queue_status = await check_processing_queue_status()
        performance_status = await check_recent_processing_performance()

        # Combine the results
        combined_status = {
            "queue": queue_status,
            "performance": performance_status,
            "timestamp": time.time(),
        }

        # Determine overall processing status
        queue_health = queue_status.get("status", "unknown")
        performance_health = performance_status.get("status", "unknown")

        if queue_health == "healthy" and performance_health == "healthy":
            combined_status["overall_status"] = "healthy"
        elif queue_health == "unhealthy" or performance_health == "unhealthy":
            combined_status["overall_status"] = "unhealthy"
        else:
            combined_status["overall_status"] = "degraded"

        return combined_status

    except Exception as e:
        logger.error(f"Transaction processing status check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Processing status check failed: {str(e)}",
        )


@router.get(
    "/detailed",
    response_model=DetailedHealthResponse,
    summary="Comprehensive health check",
)
async def detailed_health() -> DetailedHealthResponse:
    """
    Comprehensive health check that includes all services and system metrics.

    This endpoint provides detailed information about:
    - Database connectivity (local and external)
    - Redis connection status
    - Transaction processing system health
    - QuickBooks integration status
    - System performance metrics
    - Overall system health assessment

    Returns:
        DetailedHealthResponse: Comprehensive health status information
    """
    start_time = time.time()

    try:
        # Get all service statuses
        local_db_status = check_local_database_health()
        external_db_status = check_external_database_health()
        redis_status = check_redis_health()

        # Get QuickBooks status if available
        quickbooks_status = None
        if QUICKBOOKS_AVAILABLE and settings.quickbooks.health_check_enabled:
            try:
                quickbooks_status = await check_quickbooks_health()
            except Exception as e:
                logger.warning(
                    f"QuickBooks health check failed in detailed health: {e}"
                )
                quickbooks_status = {
                    "status": "unhealthy",
                    "service": "quickbooks",
                    "error": str(e),
                    "timestamp": time.time(),
                }

        # Get transaction processing status if available
        transaction_processing_status = None
        try:
            transaction_processing_status = await check_transaction_processing_health()
        except Exception as e:
            logger.warning(
                f"Transaction processing health check failed in detailed health: {e}"
            )
            transaction_processing_status = {
                "status": "unhealthy",
                "service": "transaction_processing",
                "error": str(e),
                "timestamp": time.time(),
            }

        # Get system metrics
        system_metrics = get_system_metrics()

        # Create response models
        local_db_health = DatabaseHealthStatus(
            status=local_db_status.get("status", "unknown"),
            database=local_db_status.get("database", "local"),
            connection=local_db_status.get("connection", "unknown"),
            query_result=local_db_status.get("query_result"),
            pool_status=local_db_status.get("pool_status"),
            error=local_db_status.get("error"),
            timestamp=local_db_status.get("timestamp", time.time()),
        )

        external_db_health = DatabaseHealthStatus(
            status=external_db_status.get("status", "unknown"),
            database=external_db_status.get("database", "external"),
            connection=external_db_status.get("connection", "unknown"),
            query_result=external_db_status.get("query_result"),
            pool_status=external_db_status.get("pool_status"),
            error=external_db_status.get("error"),
            timestamp=external_db_status.get("timestamp", time.time()),
        )

        redis_health = RedisHealthStatus(
            status=redis_status.get("status", "unknown"),
            service=redis_status.get("service", "redis"),
            connection=redis_status.get("connection", "unknown"),
            test_result=redis_status.get("test_result"),
            connected_clients=redis_status.get("connected_clients"),
            used_memory=redis_status.get("used_memory"),
            error=redis_status.get("error"),
            timestamp=redis_status.get("timestamp", time.time()),
        )

        # Create QuickBooks health model if available
        quickbooks_health = None
        if quickbooks_status:
            quickbooks_health = QuickBooksHealthStatus(
                status=quickbooks_status.get("status", "unknown"),
                service=quickbooks_status.get("service", "quickbooks"),
                token_status=quickbooks_status.get("token_status", "unknown"),
                api_connectivity=quickbooks_status.get("api_connectivity", "unknown"),
                rate_limit_status=quickbooks_status.get("rate_limit_status", "unknown"),
                remaining_requests=quickbooks_status.get("remaining_requests"),
                token_expires_at=quickbooks_status.get("token_expires_at"),
                last_successful_request=quickbooks_status.get(
                    "last_successful_request"
                ),
                company_id=quickbooks_status.get("company_id"),
                environment=quickbooks_status.get(
                    "environment", settings.quickbooks.environment
                ),
                error=quickbooks_status.get("error"),
                timestamp=quickbooks_status.get("timestamp", time.time()),
            )

        # Create transaction processing health model if available
        transaction_processing_health = None
        if transaction_processing_status:
            transaction_processing_health = TransactionProcessingHealthStatus(
                status=transaction_processing_status.get("status", "unknown"),
                service=transaction_processing_status.get(
                    "service", "transaction_processing"
                ),
                external_db_connectivity=transaction_processing_status.get(
                    "external_db_connectivity", "unknown"
                ),
                processing_queue_status=transaction_processing_status.get(
                    "processing_queue_status", "unknown"
                ),
                unprocessed_count=transaction_processing_status.get(
                    "unprocessed_count"
                ),
                recent_processing_rate=transaction_processing_status.get(
                    "recent_processing_rate"
                ),
                last_successful_processing=transaction_processing_status.get(
                    "last_successful_processing"
                ),
                processing_errors_count=transaction_processing_status.get(
                    "processing_errors_count"
                ),
                average_processing_time=transaction_processing_status.get(
                    "average_processing_time"
                ),
                services_available=transaction_processing_status.get(
                    "services_available", False
                ),
                configuration_valid=transaction_processing_status.get(
                    "configuration_valid", False
                ),
                error=transaction_processing_status.get("error"),
                timestamp=transaction_processing_status.get("timestamp", time.time()),
            )

        # Determine overall status
        services = {
            "local_database": local_db_status,
            "external_database": external_db_status,
            "redis": redis_status,
        }
        if quickbooks_status:
            services["quickbooks"] = quickbooks_status
        if transaction_processing_status:
            services["transaction_processing"] = transaction_processing_status
        overall_status = determine_overall_status(services)

        response_time_ms = (time.time() - start_time) * 1000

        return DetailedHealthResponse(
            overall_status=overall_status,
            local_database=local_db_health,
            external_database=external_db_health,
            redis=redis_health,
            quickbooks=quickbooks_health,
            transaction_processing=transaction_processing_health,
            system_metrics=system_metrics,
            response_time_ms=response_time_ms,
            timestamp=time.time(),
        )

    except Exception as e:
        logger.error(f"Detailed health check failed: {e}")
        response_time_ms = (time.time() - start_time) * 1000

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": str(e),
                "response_time_ms": response_time_ms,
                "timestamp": time.time(),
            },
        )


@router.get("/system", summary="System metrics")
async def system_health() -> Dict[str, Any]:
    """
    Get system performance metrics and resource usage.

    This endpoint provides detailed information about:
    - CPU usage and specifications
    - Memory usage (RAM and swap)
    - Disk usage
    - Network statistics
    - Process information
    - Platform details

    Returns:
        Dict[str, Any]: System performance metrics and information
    """
    try:
        metrics = get_system_metrics()

        # Add application-specific metrics
        metrics["application"] = {
            "name": settings.app.app_name,
            "version": settings.app.app_version,
            "environment": settings.app.environment,
            "debug_mode": settings.is_debug(),
            "uptime_seconds": time.time() - psutil.boot_time(),
        }

        # Add configuration status
        metrics["configuration"] = {
            "database_configured": bool(settings.database.host),
            "external_database_configured": bool(settings.external_database.host),
            "redis_configured": bool(settings.redis.host),
            "quickbooks_configured": bool(settings.quickbooks.client_id),
            "quickbooks_health_enabled": settings.quickbooks.health_check_enabled,
            "quickbooks_services_available": QUICKBOOKS_AVAILABLE,
            "transaction_processing_services_available": TRANSACTION_PROCESSING_AVAILABLE,
            "transaction_processing_configured": bool(
                settings.external_database.host and settings.app.batch_size
            ),
            "llm_configured": bool(settings.llm.service_url),
        }

        return metrics

    except Exception as e:
        logger.error(f"System health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"System health check failed: {str(e)}",
        )


@router.get("/status", summary="Overall system status")
async def system_status() -> Dict[str, Any]:
    """
    Get overall system status with summary information.

    This endpoint provides a high-level overview of system health
    suitable for dashboards and monitoring systems.

    Returns:
        Dict[str, Any]: Overall system status and summary
    """
    start_time = time.time()

    try:
        # Get service statuses
        database_status = get_database_status()

        # Get QuickBooks status if available
        quickbooks_summary = "unknown"
        if QUICKBOOKS_AVAILABLE and settings.quickbooks.health_check_enabled:
            try:
                qb_status = await check_quickbooks_health()
                quickbooks_summary = qb_status.get("status", "unknown")
            except Exception as e:
                logger.warning(f"QuickBooks status check failed in system status: {e}")
                quickbooks_summary = "error"
        elif not settings.quickbooks.health_check_enabled:
            quickbooks_summary = "disabled"
        else:
            quickbooks_summary = "unavailable"

        # Get transaction processing status if available
        transaction_processing_summary = "unknown"
        try:
            tp_status = await check_transaction_processing_health()
            transaction_processing_summary = tp_status.get("status", "unknown")
        except Exception as e:
            logger.warning(
                f"Transaction processing status check failed in system status: {e}"
            )
            if TRANSACTION_PROCESSING_AVAILABLE:
                transaction_processing_summary = "error"
            else:
                transaction_processing_summary = "unavailable"

        # Determine overall status
        services_for_status = {
            "local_database": database_status.get("local_database", {}),
            "external_database": database_status.get("external_database", {}),
            "redis": database_status.get("redis", {}),
        }
        if quickbooks_summary not in ["disabled", "unavailable"]:
            services_for_status["quickbooks"] = {"status": quickbooks_summary}
        if transaction_processing_summary not in ["unavailable"]:
            services_for_status["transaction_processing"] = {
                "status": transaction_processing_summary
            }

        overall_status = determine_overall_status(services_for_status)

        # Get basic system info
        memory = psutil.virtual_memory()
        cpu_percent = psutil.cpu_percent(interval=1)

        response_time_ms = (time.time() - start_time) * 1000

        return {
            "overall_status": overall_status,
            "services": {
                "local_database": database_status.get("local_database", {}).get(
                    "status", "unknown"
                ),
                "external_database": database_status.get("external_database", {}).get(
                    "status", "unknown"
                ),
                "redis": database_status.get("redis", {}).get("status", "unknown"),
                "quickbooks": quickbooks_summary,
                "transaction_processing": transaction_processing_summary,
            },
            "system_summary": {
                "cpu_percent": cpu_percent,
                "memory_percent": memory.percent,
                "memory_available_gb": round(memory.available / (1024**3), 2),
            },
            "application": {
                "name": settings.app.app_name,
                "version": settings.app.app_version,
                "environment": settings.app.environment,
            },
            "response_time_ms": response_time_ms,
            "timestamp": time.time(),
        }

    except Exception as e:
        logger.error(f"System status check failed: {e}")
        response_time_ms = (time.time() - start_time) * 1000

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": str(e),
                "response_time_ms": response_time_ms,
                "timestamp": time.time(),
            },
        ) from e


# Health check dependency for other endpoints
async def verify_system_health() -> bool:
    """
    Dependency function to verify system health before processing requests.

    This can be used as a FastAPI dependency to ensure the system is healthy
    before allowing certain operations to proceed.

    Returns:
        bool: True if system is healthy, raises HTTPException if not
    """
    try:
        # Quick health checks
        local_db_status = check_local_database_health()
        redis_status = check_redis_health()

        if (
            local_db_status.get("status") != "healthy"
            or redis_status.get("status") != "healthy"
        ):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="System is not healthy - critical services are unavailable",
            )

        return True

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Health verification failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to verify system health",
        ) from e
