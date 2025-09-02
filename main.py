"""
Main application entry point for UFlow Invoicing System.

This module initializes and configures the FastAPI application with:
- Database connections (local PostgreSQL and external database)
- Redis for caching and token storage
- QuickBooks OAuth2 integration
- LLM service for MCP formula interpretation
- Comprehensive middleware stack
- Health monitoring and metrics
- Structured logging and error handling
"""

import asyncio
import logging
import os
import signal
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

import redis.exceptions
import structlog
import uvicorn
from fastapi import FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    generate_latest,
)
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.sessions import SessionMiddleware

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.api.health import router as health_router
from app.api.quickbooks.oauth import router as quickbooks_oauth_router

# Import application modules
from app.config.settings import settings
from app.database.connection import (
    DatabaseConnectionError,
    ExternalDatabaseError,
    close_async_databases,
    close_databases,
    initialize_async_databases,
    initialize_databases,
)
from app.services.quickbooks import (
    QuickBooksClient,
    QuickBooksOAuthService,
    QuickBooksTokenManager,
)

# Import transaction processing modules
# Get structured logger
logger = structlog.get_logger(__name__)

# Import transaction processing modules
try:
    from app.api.transactions.processing import router as transactions_router
    from app.services.invoicing import InvoiceCalculationEngine
    from app.services.transactions import (
        BatchProcessingService,
        TransactionProcessor,
        TransactionReader,
        TransactionValidator,
    )

    TRANSACTION_PROCESSING_AVAILABLE = True
except ImportError as e:
    # Transaction processing services not yet implemented
    logger.warning(f"Transaction processing services not available: {e}")
    TRANSACTION_PROCESSING_AVAILABLE = False
    transactions_router = None
    TransactionReader = None
    TransactionValidator = None
    TransactionProcessor = None
    BatchProcessingService = None
    InvoiceCalculationEngine = None

# Cargar variables de entorno desde .env si existe
env_file = Path(".env")
if env_file.exists():
    from dotenv import load_dotenv

    load_dotenv(env_file)

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer(),
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

# Get structured logger
logger = structlog.get_logger(__name__)

# Import centralized metrics to avoid duplication
try:
    from app.monitoring.metrics import (
        ACTIVE_CONNECTIONS,
        DATABASE_CONNECTIONS,
        REDIS_CONNECTIONS,
        REQUEST_COUNT,
        REQUEST_DURATION,
    )

    METRICS_AVAILABLE = True
except ImportError:
    # Metrics module not available, disable metrics functionality
    logger.warning("Metrics module not available - metrics will be disabled")
    METRICS_AVAILABLE = False
    REQUEST_COUNT = None
    REQUEST_DURATION = None
    ACTIVE_CONNECTIONS = None
    DATABASE_CONNECTIONS = None
    REDIS_CONNECTIONS = None

# Global application state
app_state = {
    "startup_time": None,
    "shutdown_initiated": False,
    "healthy": False,
    "quickbooks_services": {
        "oauth_service": None,
        "token_manager": None,
        "client": None,
        "background_task": None,
    },
    "transaction_processing_services": {
        "reader": None,
        "validator": None,
        "processor": None,
        "batch_service": None,
        "calculation_engine": None,
        "background_task": None,
        "processing_enabled": False,
    },
}


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for structured request/response logging"""

    async def dispatch(self, request: Request, call_next):
        start_time = time.time()

        # Log request
        logger.info(
            "Request started",
            method=request.method,
            url=str(request.url),
            client_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            request_id=id(request),
        )

        try:
            response = await call_next(request)

            # Calculate duration
            duration = time.time() - start_time

            # Log response
            logger.info(
                "Request completed",
                method=request.method,
                url=str(request.url),
                status_code=response.status_code,
                duration_seconds=duration,
                request_id=id(request),
            )

            # Update metrics if available
            if METRICS_AVAILABLE and REQUEST_COUNT and REQUEST_DURATION:
                REQUEST_COUNT.labels(
                    method=request.method,
                    endpoint=request.url.path,
                    status_code=response.status_code,
                ).inc()

                REQUEST_DURATION.labels(
                    method=request.method, endpoint=request.url.path
                ).observe(duration)

            return response

        except Exception as e:
            duration = time.time() - start_time

            logger.error(
                "Request failed",
                method=request.method,
                url=str(request.url),
                error=str(e),
                duration_seconds=duration,
                request_id=id(request),
                exc_info=True,
            )

            # Update error metrics if available
            if METRICS_AVAILABLE and REQUEST_COUNT:
                REQUEST_COUNT.labels(
                    method=request.method, endpoint=request.url.path, status_code=500
                ).inc()

            raise


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Middleware to add security headers"""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        # Add security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        if settings.is_production():
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )

        return response


class DatabaseHealthMiddleware(BaseHTTPMiddleware):
    """Middleware to check database health before processing requests"""

    async def dispatch(self, request: Request, call_next):
        # Skip health check endpoints to avoid circular dependency
        if request.url.path.startswith("/health") or request.url.path.startswith(
            "/metrics"
        ):
            return await call_next(request)

        # Check if system is healthy
        if not app_state.get("healthy", False):
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={
                    "error": "Service temporarily unavailable",
                    "detail": "System is not healthy",
                    "timestamp": time.time(),
                },
            )

        return await call_next(request)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown events"""

    # Startup
    logger.info("Starting UFlow Invoicing System...")
    app_state["startup_time"] = time.time()

    try:
        # Initialize logging
        setup_logging()
        logger.info("Logging configured successfully")

        # Verify required dependencies early in startup
        logger.info("Verifying required dependencies...")
        dependency_results = await verify_required_dependencies()

        # Check for critical dependency failures
        critical_failures = []
        for component, status in dependency_results.items():
            if "error" in status or "missing" in status:
                critical_failures.append(f"{component}: {status}")

        if critical_failures:
            error_msg = f"Critical dependency verification failed: {'; '.join(critical_failures)}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)

        # Validate production configuration before service initialization
        if settings.is_production():
            logger.info("Validating production configuration...")
            config_results = await validate_production_configuration()

            # Check for critical configuration failures
            config_failures = []
            for component, status in config_results.items():
                if "error" in status or "issues" in status:
                    config_failures.append(f"{component}: {status}")

            if config_failures:
                error_msg = f"Production configuration validation failed: {'; '.join(config_failures)}"
                logger.error(error_msg)
                raise RuntimeError(error_msg)

        # Initialize databases
        logger.info("Initializing database connections...")
        initialize_databases()
        await initialize_async_databases()
        logger.info("Database connections initialized")

        # Initialize QuickBooks services
        await initialize_quickbooks_services()
        logger.info("QuickBooks services initialized")

        # Initialize transaction processing services
        await initialize_transaction_processing_services()
        logger.info("Transaction processing services initialized")

        # Start background tasks
        await start_background_tasks()
        logger.info("Background tasks started")

        # Validate external service configurations
        await validate_external_services()
        logger.info("External service configurations validated")

        # Update application state
        app_state["healthy"] = True

        logger.info(
            "Application startup completed successfully",
            startup_time_seconds=time.time() - app_state["startup_time"],
            environment=settings.app.environment,
            version=settings.app.app_version,
        )

        yield

    except (DatabaseConnectionError, ExternalDatabaseError) as e:
        logger.error("Database initialization failed during startup", error=str(e), exc_info=True)
        app_state["healthy"] = False
        raise
    except (ImportError, ModuleNotFoundError) as e:
        logger.error("Service module import failed during startup", error=str(e), exc_info=True)
        app_state["healthy"] = False
        raise
    except ValueError as e:
        logger.error("Configuration validation failed during startup", error=str(e), exc_info=True)
        app_state["healthy"] = False
        raise
    except Exception as e:
        logger.error("Unexpected error during application startup", error=str(e), exc_info=True)
        app_state["healthy"] = False
        raise

    finally:
        # Shutdown
        logger.info("Shutting down UFlow Invoicing System...")
        app_state["shutdown_initiated"] = True
        app_state["healthy"] = False

        try:
            # Stop background tasks
            await stop_background_tasks()
            logger.info("Background tasks stopped")

            # Cleanup transaction processing services
            await cleanup_transaction_processing_services()
            logger.info("Transaction processing services cleaned up")

            # Cleanup QuickBooks services
            await cleanup_quickbooks_services()
            logger.info("QuickBooks services cleaned up")

            # Close database connections
            logger.info("Closing database connections...")
            close_databases()
            await close_async_databases()
            logger.info("Database connections closed")

            logger.info("Application shutdown completed successfully")

        except Exception as e:
            logger.error(
                "Error during application shutdown", error=str(e), exc_info=True
            )


def setup_logging():
    """Configure application logging"""

    # Configure standard library logging
    logging.basicConfig(
        level=getattr(logging, settings.app.log_level.upper()),
        format=settings.app.log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("logs/application.log")
            if not settings.is_production()
            else logging.StreamHandler(),
        ],
    )

    # Set specific logger levels
    logging.getLogger("uvicorn").setLevel(logging.INFO)
    logging.getLogger("uvicorn.access").setLevel(logging.INFO)
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.is_debug() else logging.WARNING
    )
    logging.getLogger("redis").setLevel(logging.WARNING)

    logger.info("Logging configuration completed")


async def initialize_quickbooks_services():
    """Initialize QuickBooks services"""
    try:
        from app.database.connection import get_redis_client

        # Initialize token manager
        redis_client = get_redis_client()
        token_manager = QuickBooksTokenManager(redis_client=redis_client)
        app_state["quickbooks_services"]["token_manager"] = token_manager
        logger.info("QuickBooks token manager initialized")

        # Initialize OAuth service
        oauth_service = QuickBooksOAuthService(token_manager=token_manager)
        app_state["quickbooks_services"]["oauth_service"] = oauth_service
        logger.info("QuickBooks OAuth service initialized")

        # Initialize API client
        client = QuickBooksClient(token_manager=token_manager)
        app_state["quickbooks_services"]["client"] = client
        logger.info("QuickBooks API client initialized")

        # Verify Redis connectivity for token storage
        redis_client.ping()
        logger.info("Redis connectivity verified for QuickBooks token storage")

    except Exception as e:
        logger.error(
            "Failed to initialize QuickBooks services", error=str(e), exc_info=True
        )
        # Don't raise exception to allow app to start without QuickBooks
        logger.warning("Application will continue without QuickBooks integration")


async def initialize_transaction_processing_services():
    """Initialize transaction processing services"""
    if not TRANSACTION_PROCESSING_AVAILABLE:
        logger.warning(
            "Transaction processing services not available - skipping initialization"
        )
        return

    try:
        # Verify external database connectivity for transaction reading
        from app.database.connection import get_async_external_session

        async with get_async_external_session() as session:
            # Test external database connectivity
            await session.execute(text("SELECT 1"))
            logger.info(
                "External database connectivity verified for transaction processing"
            )

        # Initialize transaction reader
        reader = TransactionReader()
        app_state["transaction_processing_services"]["reader"] = reader
        logger.info("Transaction reader initialized")

        # Initialize transaction validator
        validator = TransactionValidator()
        app_state["transaction_processing_services"]["validator"] = validator
        logger.info("Transaction validator initialized")

        # Initialize invoice calculation engine
        calculation_engine = InvoiceCalculationEngine()
        app_state["transaction_processing_services"]["calculation_engine"] = (
            calculation_engine
        )
        logger.info("Invoice calculation engine initialized")

        # Initialize transaction processor
        processor = TransactionProcessor(
            reader=reader, validator=validator, calculation_engine=calculation_engine
        )
        app_state["transaction_processing_services"]["processor"] = processor
        logger.info("Transaction processor initialized")

        # Initialize batch processing service
        batch_service = BatchProcessingService(processor=processor)
        app_state["transaction_processing_services"]["batch_service"] = batch_service
        logger.info("Batch processing service initialized")

        # Validate transaction processing configuration
        await validate_transaction_processing_config()

        # Enable transaction processing
        app_state["transaction_processing_services"]["processing_enabled"] = True
        logger.info("Transaction processing services enabled")

    except Exception as e:
        logger.error(
            "Failed to initialize transaction processing services",
            error=str(e),
            exc_info=True,
        )
        # Don't raise exception to allow app to start without transaction processing
        logger.warning("Application will continue without transaction processing")
        app_state["transaction_processing_services"]["processing_enabled"] = False


async def validate_transaction_processing_config():
    """Validate transaction processing configuration"""
    try:
        # Check external database configuration
        if not settings.external_database.host:
            raise ValueError("External database configuration is incomplete")

        # Check processing configuration
        if settings.app.batch_size <= 0:
            raise ValueError("Batch size must be greater than 0")

        if settings.app.max_workers <= 0:
            raise ValueError("Max workers must be greater than 0")

        if settings.app.processing_timeout <= 0:
            raise ValueError("Processing timeout must be greater than 0")

        logger.info(
            "Transaction processing configuration validated",
            batch_size=settings.app.batch_size,
            max_workers=settings.app.max_workers,
            processing_timeout=settings.app.processing_timeout,
        )

    except Exception as e:
        logger.error(
            "Transaction processing configuration validation failed", error=str(e)
        )
        raise


async def start_background_tasks():
    """Start background tasks"""
    try:
        # Start QuickBooks token refresh task
        if app_state["quickbooks_services"]["token_manager"]:
            task = asyncio.create_task(quickbooks_token_refresh_task())
            app_state["quickbooks_services"]["background_task"] = task
            logger.info("QuickBooks token refresh background task started")

        # Start transaction processing background task
        if (
            app_state["transaction_processing_services"]["processing_enabled"]
            and app_state["transaction_processing_services"]["batch_service"]
        ):
            task = asyncio.create_task(transaction_processing_background_task())
            app_state["transaction_processing_services"]["background_task"] = task
            logger.info("Transaction processing background task started")

    except Exception as e:
        logger.error("Failed to start background tasks", error=str(e), exc_info=True)


async def stop_background_tasks():
    """Stop background tasks"""
    try:
        # Stop transaction processing background task
        task = app_state["transaction_processing_services"].get("background_task")
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            logger.info("Transaction processing background task stopped")

        # Stop QuickBooks token refresh task
        task = app_state["quickbooks_services"].get("background_task")
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            logger.info("QuickBooks token refresh background task stopped")

    except Exception as e:
        logger.error("Error stopping background tasks", error=str(e), exc_info=True)


async def cleanup_transaction_processing_services():
    """Cleanup transaction processing services"""
    try:
        # Disable processing to prevent new operations
        app_state["transaction_processing_services"]["processing_enabled"] = False

        # Wait for any running processing operations to complete
        processor = app_state["transaction_processing_services"].get("processor")
        if processor and hasattr(processor, "wait_for_completion"):
            await processor.wait_for_completion(timeout=30)
            logger.info("Transaction processor operations completed")

        # Close any open connections or resources
        batch_service = app_state["transaction_processing_services"].get(
            "batch_service"
        )
        if batch_service and hasattr(batch_service, "close"):
            await batch_service.close()
            logger.info("Batch processing service closed")

        # Clear service references
        app_state["transaction_processing_services"] = {
            "reader": None,
            "validator": None,
            "processor": None,
            "batch_service": None,
            "calculation_engine": None,
            "background_task": None,
            "processing_enabled": False,
        }

        logger.info("Transaction processing services cleaned up")

    except Exception as e:
        logger.error(
            "Error cleaning up transaction processing services",
            error=str(e),
            exc_info=True,
        )


async def cleanup_quickbooks_services():
    """Cleanup QuickBooks services"""
    try:
        # Close HTTP client connections
        client = app_state["quickbooks_services"].get("client")
        if client and hasattr(client, "close"):
            await client.close()
            logger.info("QuickBooks HTTP client connections closed")

        # Clear service references
        app_state["quickbooks_services"] = {
            "oauth_service": None,
            "token_manager": None,
            "client": None,
            "background_task": None,
        }

    except Exception as e:
        logger.error(
            "Error cleaning up QuickBooks services", error=str(e), exc_info=True
        )


async def quickbooks_token_refresh_task():
    """Background task to automatically refresh QuickBooks tokens"""
    logger.info("QuickBooks token refresh task started")

    while not app_state.get("shutdown_initiated", False):
        try:
            token_manager = app_state["quickbooks_services"].get("token_manager")

            if token_manager and settings.quickbooks.auto_refresh_enabled:
                # Check if token needs refresh (10 minutes before expiration)
                if await token_manager.needs_refresh():
                    logger.info(
                        "QuickBooks token needs refresh, attempting automatic refresh"
                    )

                    try:
                        await token_manager.refresh_access_token()
                        logger.info("QuickBooks token refreshed successfully")
                    except Exception as refresh_error:
                        logger.error(
                            "Failed to refresh QuickBooks token",
                            error=str(refresh_error),
                            exc_info=True,
                        )

            # Wait 5 minutes before next check
            await asyncio.sleep(300)

        except asyncio.CancelledError:
            logger.info("QuickBooks token refresh task cancelled")
            break
        except Exception as e:
            logger.error(
                "Error in QuickBooks token refresh task", error=str(e), exc_info=True
            )
            # Wait before retrying
            await asyncio.sleep(60)

    logger.info("QuickBooks token refresh task stopped")


async def transaction_processing_background_task():
    """Background task for automatic transaction processing"""
    logger.info("Transaction processing background task started")

    # Processing interval from settings (default 15 minutes)
    processing_interval = getattr(settings.app, "processing_interval_minutes", 15) * 60

    while not app_state.get("shutdown_initiated", False):
        try:
            # Check if processing is enabled
            if not app_state["transaction_processing_services"]["processing_enabled"]:
                logger.debug(
                    "Transaction processing is disabled, skipping batch processing"
                )
                await asyncio.sleep(60)  # Check again in 1 minute
                continue

            batch_service = app_state["transaction_processing_services"].get(
                "batch_service"
            )

            if batch_service:
                logger.info("Starting automatic transaction processing batch")

                try:
                    # Process all unprocessed transactions
                    result = await batch_service.process_all_unprocessed_async()

                    if result.get("success", False):
                        logger.info(
                            "Automatic transaction processing completed successfully",
                            total_processed=result.get("total_processed", 0),
                            success_count=result.get("success_count", 0),
                            failure_count=result.get("failure_count", 0),
                            duration_seconds=result.get("duration_seconds", 0),
                        )
                    else:
                        logger.warning(
                            "Automatic transaction processing completed with issues",
                            total_processed=result.get("total_processed", 0),
                            success_count=result.get("success_count", 0),
                            failure_count=result.get("failure_count", 0),
                            errors=result.get("errors", []),
                        )

                except Exception as processing_error:
                    logger.error(
                        "Error during automatic transaction processing",
                        error=str(processing_error),
                        exc_info=True,
                    )

            # Wait for next processing interval
            logger.debug(
                f"Waiting {processing_interval} seconds until next processing cycle"
            )
            await asyncio.sleep(processing_interval)

        except asyncio.CancelledError:
            logger.info("Transaction processing background task cancelled")
            break
        except Exception as e:
            logger.error(
                "Error in transaction processing background task",
                error=str(e),
                exc_info=True,
            )
            # Wait before retrying
            await asyncio.sleep(60)

    logger.info("Transaction processing background task stopped")


async def validate_external_services():
    """Validate external service configurations with comprehensive checks"""

    validation_results = {}

    # Validate QuickBooks configuration
    try:
        qb_config = settings.get_quickbooks_config()
        if not qb_config.get("client_id") or not qb_config.get("client_secret"):
            logger.warning(
                "QuickBooks configuration incomplete - some features may not work"
            )
            validation_results["quickbooks"] = "incomplete"
        else:
            validation_results["quickbooks"] = "configured"
            logger.info("QuickBooks configuration validated")

            # Check if QuickBooks services are initialized
            if app_state["quickbooks_services"]["token_manager"]:
                validation_results["quickbooks_services"] = "initialized"
            else:
                validation_results["quickbooks_services"] = "failed"

    except Exception as e:
        logger.error("QuickBooks configuration validation failed", error=str(e))
        validation_results["quickbooks"] = "error"

    # Validate LLM service configuration
    try:
        llm_config = settings.get_llm_config()
        if not llm_config.get("service_url"):
            logger.warning(
                "LLM service configuration incomplete - MCP interpretation may not work"
            )
            validation_results["llm_service"] = "incomplete"
        else:
            validation_results["llm_service"] = "configured"
            logger.info("LLM service configuration validated")
    except Exception as e:
        logger.error("LLM service configuration validation failed", error=str(e))
        validation_results["llm_service"] = "error"

    # Validate external database configuration
    try:
        if not settings.external_database.host:
            logger.warning(
                "External database configuration incomplete - transaction data access may not work"
            )
            validation_results["external_database"] = "incomplete"
        else:
            validation_results["external_database"] = "configured"
            logger.info("External database configuration validated")
    except Exception as e:
        logger.error("External database configuration validation failed", error=str(e))
        validation_results["external_database"] = "error"

    # Validate transaction processing configuration
    try:
        if not TRANSACTION_PROCESSING_AVAILABLE:
            logger.warning("Transaction processing services not available")
            validation_results["transaction_processing"] = "unavailable"
        elif not app_state["transaction_processing_services"]["processing_enabled"]:
            logger.warning("Transaction processing services disabled")
            validation_results["transaction_processing"] = "disabled"
        else:
            validation_results["transaction_processing"] = "enabled"
            logger.info("Transaction processing services validated")
    except Exception as e:
        logger.error("Transaction processing validation failed", error=str(e))
        validation_results["transaction_processing"] = "error"

    logger.info("External service validation completed", results=validation_results)


async def verify_required_dependencies():
    """Verify all required dependencies and system resources"""

    logger.info("Verifying required dependencies...")
    verification_results = {}

    # Check critical environment variables
    try:
        required_env_vars = [
            "UFLOW_DB_PASSWORD",
            "SECRET_KEY",
            "ENCRYPTION_KEY",
            "CORS_ORIGINS",
        ]

        missing_vars = []
        for var in required_env_vars:
            if not os.getenv(var):
                missing_vars.append(var)

        if missing_vars:
            verification_results["environment_variables"] = (
                f"missing: {', '.join(missing_vars)}"
            )
            logger.error(f"Missing required environment variables: {missing_vars}")
        else:
            verification_results["environment_variables"] = "all_present"
            logger.info("All required environment variables are present")

    except Exception as e:
        logger.error("Environment variable verification failed", error=str(e))
        verification_results["environment_variables"] = "error"

    # Check file system permissions
    try:
        required_dirs = ["logs", "backups"]
        missing_dirs = []

        for dir_name in required_dirs:
            dir_path = Path(dir_name)
            if not dir_path.exists():
                dir_path.mkdir(parents=True, exist_ok=True)
                logger.info(f"Created required directory: {dir_name}")

            if not os.access(dir_path, os.W_OK):
                missing_dirs.append(dir_name)

        if missing_dirs:
            verification_results["file_permissions"] = (
                f"no_write_access: {', '.join(missing_dirs)}"
            )
            logger.error(f"No write access to directories: {missing_dirs}")
        else:
            verification_results["file_permissions"] = "ok"
            logger.info("File system permissions verified")

    except Exception as e:
        logger.error("File system permission verification failed", error=str(e))
        verification_results["file_permissions"] = "error"

    # Check system resources
    try:
        import psutil

        # Check memory
        memory = psutil.virtual_memory()
        if memory.available < 512 * 1024 * 1024:  # 512MB
            verification_results["system_resources"] = "insufficient_memory"
            logger.warning("Available memory is less than 512MB")
        else:
            verification_results["system_resources"] = "ok"
            logger.info(
                f"System resources verified - Available memory: {memory.available / 1024 / 1024:.1f}MB"
            )

    except ImportError:
        logger.warning("psutil not available - skipping system resource checks")
        verification_results["system_resources"] = "psutil_not_available"
    except Exception as e:
        logger.error("System resource verification failed", error=str(e))
        verification_results["system_resources"] = "error"

    # Check network connectivity
    try:
        import socket

        # Test DNS resolution
        socket.gethostbyname("google.com")
        verification_results["network_connectivity"] = "ok"
        logger.info("Network connectivity verified")

    except Exception as e:
        logger.warning("Network connectivity check failed", error=str(e))
        verification_results["network_connectivity"] = "limited"

    logger.info("Dependency verification completed", results=verification_results)
    return verification_results


async def validate_production_configuration():
    """Validate production configuration requirements"""

    logger.info("Validating production configuration...")
    validation_results = {}

    # Validate settings production readiness
    try:
        validation_errors = settings.validate_production_readiness()
        if validation_errors:
            validation_results["settings_validation"] = (
                f"errors: {len(validation_errors)}"
            )
            for error in validation_errors:
                logger.error(f"Configuration validation error: {error}")
        else:
            validation_results["settings_validation"] = "passed"
            logger.info("Settings validation passed")

    except Exception as e:
        logger.error("Settings validation failed", error=str(e))
        validation_results["settings_validation"] = "error"

    # Validate security configurations
    try:
        security_issues = []

        # Check secret key strength
        if settings.security.secret_key and len(settings.security.secret_key) < 32:
            security_issues.append("Secret key too short")

        # Check encryption key
        if (
            settings.security.encryption_key
            and len(settings.security.encryption_key) != 32
        ):
            security_issues.append("Encryption key must be exactly 32 characters")

        # Check debug mode
        if settings.app.debug:
            security_issues.append("Debug mode should be disabled in production")

        if security_issues:
            validation_results["security_validation"] = (
                f"issues: {len(security_issues)}"
            )
            for issue in security_issues:
                logger.error(f"Security validation issue: {issue}")
        else:
            validation_results["security_validation"] = "passed"
            logger.info("Security validation passed")

    except Exception as e:
        logger.error("Security validation failed", error=str(e))
        validation_results["security_validation"] = "error"

    # Validate logging configuration
    try:
        if settings.app.log_level.upper() == "DEBUG":
            validation_results["logging_validation"] = "debug_level_in_production"
            logger.warning("Log level is set to DEBUG in production")
        else:
            validation_results["logging_validation"] = "passed"
            logger.info("Logging validation passed")

    except Exception as e:
        logger.error("Logging validation failed", error=str(e))
        validation_results["logging_validation"] = "error"

    logger.info(
        "Production configuration validation completed", results=validation_results
    )
    return validation_results


def create_application() -> FastAPI:
    """Create and configure the FastAPI application"""

    # Create FastAPI instance
    app = FastAPI(
        title=settings.app.app_name,
        description="Microservicio de facturación con integración QuickBooks, interpretación MCP usando vLLM, y arquitectura de doble base de datos",
        version=settings.app.app_version,
        docs_url=settings.app.docs_url if settings.is_debug() else None,
        redoc_url=settings.app.redoc_url if settings.is_debug() else None,
        openapi_url="/openapi.json" if settings.is_debug() else None,
        debug=settings.is_debug(),
        lifespan=lifespan,
    )

    # Add middleware stack (order matters!)

    # 1. Security headers (outermost)
    app.add_middleware(SecurityHeadersMiddleware)

    # 2. CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.security.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
        allow_headers=["Content-Type", "Authorization"],  # Only necessary headers
        expose_headers=["*"],
    )

    # 3. Trusted host middleware (production only)
    if settings.is_production():
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=["*"],  # Configure with actual allowed hosts in production
        )

    # 4. Session middleware
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.security.secret_key,
        max_age=settings.security.access_token_expire_minutes * 60,
    )

    # 5. GZip compression
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    # 6. Database health check middleware
    app.add_middleware(DatabaseHealthMiddleware)

    # 7. Logging middleware (innermost)
    app.add_middleware(LoggingMiddleware)

    # Configure Prometheus metrics if enabled
    if settings.monitoring.enable_metrics:
        instrumentator = Instrumentator()
        instrumentator.instrument(app).expose(app, endpoint="/metrics")
        logger.info("Prometheus metrics enabled at /metrics")

    # Include routers
    app.include_router(health_router, prefix=settings.app.api_prefix)

    # Include QuickBooks OAuth router
    app.include_router(
        quickbooks_oauth_router,
        prefix="/api/quickbooks",
        tags=["QuickBooks OAuth"],
        responses={
            401: {"description": "Unauthorized"},
            403: {"description": "Forbidden"},
            404: {"description": "Not found"},
            500: {"description": "Internal server error"},
            503: {"description": "Service unavailable"},
        },
    )

    # Include transaction processing router if available
    if TRANSACTION_PROCESSING_AVAILABLE and transactions_router:
        app.include_router(
            transactions_router,
            prefix="/api/transactions",
            tags=["Transaction Processing"],
            responses={
                401: {"description": "Unauthorized"},
                403: {"description": "Forbidden"},
                404: {"description": "Not found"},
                422: {"description": "Validation error"},
                500: {"description": "Internal server error"},
                503: {"description": "Service unavailable"},
            },
        )
        logger.info("Transaction processing router included")
    else:
        logger.warning(
            "Transaction processing router not available - endpoints will not be accessible"
        )

    # Add global exception handlers
    # Exception handlers temporarily disabled due to middleware registration issues
    # setup_exception_handlers(app)

    # Add custom endpoints
    setup_custom_endpoints(app)

    logger.info("FastAPI application created and configured")
    return app


def setup_exception_handlers(app: FastAPI):
    """Setup global exception handlers"""
    
    # Database exception handlers temporarily commented out to prevent AssertionError
    # TODO: Fix exception handler registration issue
    # @app.exception_handler(DatabaseConnectionError)
    async def database_connection_exception_handler(
        request: Request, exc: DatabaseConnectionError
    ):
        logger.error(
            "Database connection error",
            error=str(exc),
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "error": "Database connection error",
                "detail": "Unable to connect to database",
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(ExternalDatabaseError)
    async def external_database_exception_handler(
        request: Request, exc: ExternalDatabaseError
    ):
        logger.error(
            "External database error",
            error=str(exc),
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "error": "External database error",
                "detail": "Unable to access external transaction data",
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(redis.exceptions.RedisError)
    async def redis_exception_handler(
        request: Request, exc: redis.exceptions.RedisError
    ):
        logger.error(
            "Redis connection error",
            error=str(exc),
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "error": "Cache service error",
                "detail": "Unable to connect to cache service",
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
        logger.error(
            "Database operation error",
            error=str(exc),
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "Database operation failed",
                "detail": "An error occurred while processing your request",
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        logger.warning(
            "Request validation error",
            errors=exc.errors(),
            url=str(request.url),
            method=request.method,
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": "Validation error",
                "detail": exc.errors(),
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        logger.warning(
            "HTTP exception",
            status_code=exc.status_code,
            detail=exc.detail,
            url=str(request.url),
            method=request.method,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "HTTP error",
                "detail": exc.detail,
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )

    # Transaction processing exception handlers completely removed to fix syntax errors
    # TODO: Re-implement these handlers properly when transaction processing is ready

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        logger.error(
            "Unhandled exception",
            error=str(exc),
            error_type=type(exc).__name__,
            url=str(request.url),
            method=request.method,
            exc_info=True,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "Internal server error",
                "detail": "An unexpected error occurred",
                "timestamp": time.time(),
                "request_id": id(request),
            },
        )


def setup_custom_endpoints(app: FastAPI):
    """Setup custom application endpoints"""

    @app.get("/", include_in_schema=False)
    async def root():
        """Root endpoint with basic application information"""
        return {
            "name": settings.app.app_name,
            "version": settings.app.app_version,
            "environment": settings.app.environment,
            "status": "running" if app_state.get("healthy", False) else "starting",
            "docs_url": settings.app.docs_url if settings.is_debug() else None,
            "health_url": f"{settings.app.api_prefix}/health",
            "timestamp": time.time(),
        }

    @app.get("/info", include_in_schema=False)
    async def application_info():
        """Detailed application information"""
        uptime = time.time() - app_state.get("startup_time", time.time())

        return {
            "application": {
                "name": settings.app.app_name,
                "version": settings.app.app_version,
                "environment": settings.app.environment,
                "debug": settings.is_debug(),
                "uptime_seconds": uptime,
            },
            "configuration": {
                "api_prefix": settings.app.api_prefix,
                "docs_enabled": settings.is_debug(),
                "metrics_enabled": settings.monitoring.enable_metrics,
                "cors_origins": settings.security.cors_origins,
                "transaction_processing": {
                    "available": TRANSACTION_PROCESSING_AVAILABLE,
                    "enabled": app_state["transaction_processing_services"][
                        "processing_enabled"
                    ],
                    "batch_size": settings.app.batch_size,
                    "max_workers": settings.app.max_workers,
                    "processing_timeout": settings.app.processing_timeout,
                },
            },
            "services": {
                "local_database": bool(settings.database.host),
                "external_database": bool(settings.external_database.host),
                "redis": bool(settings.redis.host),
                "quickbooks": bool(settings.quickbooks.client_id),
                "quickbooks_services": bool(
                    app_state["quickbooks_services"]["token_manager"]
                ),
                "llm_service": bool(settings.llm.service_url),
                "transaction_processing": bool(
                    app_state["transaction_processing_services"]["processing_enabled"]
                ),
                "transaction_processing_available": TRANSACTION_PROCESSING_AVAILABLE,
            },
            "timestamp": time.time(),
        }

    if settings.monitoring.enable_metrics:

        @app.get("/metrics", include_in_schema=False)
        async def metrics():
            """Prometheus metrics endpoint"""
            return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def setup_signal_handlers():
    """Setup signal handlers for graceful shutdown"""

    def signal_handler(signum, frame):
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        app_state["shutdown_initiated"] = True
        app_state["healthy"] = False
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)


# Create the FastAPI application
app = create_application()

# Initialize rate limiter
limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"])
app.state.limiter = limiter
# Rate limiting exception handler commented out due to assertion error
# app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


def main():
    """Main entry point for running the application"""

    # Setup signal handlers
    setup_signal_handlers()

    # Configure uvicorn with environment-based port
    port = int(os.getenv("PORT", "8000"))
    
    uvicorn_config = {
        "app": "main:app",
        "host": os.getenv("HOST", "0.0.0.0"),
        "port": port,
        "reload": settings.is_debug(),
        "log_level": settings.app.log_level.lower(),
        "access_log": True,
        "use_colors": not settings.is_production(),
        "server_header": False,
        "date_header": False,
        "timeout_keep_alive": int(os.getenv("TIMEOUT_KEEP_ALIVE", "5")),
        "limit_concurrency": int(os.getenv("LIMIT_CONCURRENCY", "1000")),
        "backlog": int(os.getenv("BACKLOG", "2048")),
    }

    # Add SSL configuration for production
    if settings.is_production():
        # SSL configuration would go here
        pass

    logger.info(
        "Starting uvicorn server",
        config=uvicorn_config,
        environment=settings.app.environment,
    )

    # Run the application
    uvicorn.run(**uvicorn_config)


if __name__ == "__main__":
    main()
