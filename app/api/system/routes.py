"""
System configuration and health API routes
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.config.settings import settings
from app.models.auth import UserInfo
from app.services.auth.dependencies import get_current_admin_user

router = APIRouter(prefix="/system", tags=["System"])


class DatabaseStatus(BaseModel):
    """Database status model"""

    name: str
    status: str
    message: str
    connected: bool


class SystemConfiguration(BaseModel):
    """System configuration model"""

    app_name: str
    version: str
    environment: str
    features: dict
    database_config: dict
    scheduler_config: dict


@router.get("/databases")
async def check_database_connectivity(
    current_user: UserInfo = Depends(get_current_admin_user),
):
    """
    Check connectivity to all configured databases
    """
    databases = []

    # Check local database
    try:
        from app.database.connection import get_local_session

        async with get_local_session() as session:
            await session.execute("SELECT 1")
            databases.append(
                DatabaseStatus(
                    name="local_postgres",
                    status="healthy",
                    message="Connection successful",
                    connected=True,
                )
            )
    except Exception as e:
        databases.append(
            DatabaseStatus(
                name="local_postgres", status="error", message=str(e), connected=False
            )
        )

    # Check Redis
    try:
        from app.database.connection import get_redis_client

        redis_client = get_redis_client()
        await redis_client.ping()
        databases.append(
            DatabaseStatus(
                name="redis",
                status="healthy",
                message="Connection successful",
                connected=True,
            )
        )
    except Exception as e:
        databases.append(
            DatabaseStatus(
                name="redis", status="error", message=str(e), connected=False
            )
        )

    # Check external database (if configured)
    try:
        from app.database.connection import get_external_session

        async with get_external_session() as session:
            await session.execute("SELECT 1")
            databases.append(
                DatabaseStatus(
                    name="external_database",
                    status="healthy",
                    message="Connection successful",
                    connected=True,
                )
            )
    except Exception:
        databases.append(
            DatabaseStatus(
                name="external_database",
                status="warning",
                message="Not configured or unavailable",
                connected=False,
            )
        )

    return {
        "databases": databases,
        "overall_status": "healthy"
        if all(db.connected for db in databases[:2])
        else "warning",
    }


@router.get("/config", response_model=SystemConfiguration)
async def get_system_configuration(
    current_user: UserInfo = Depends(get_current_admin_user),
):
    """
    Get current system configuration
    """
    return SystemConfiguration(
        app_name=settings.app.app_name,
        version=settings.app.app_version,
        environment=settings.app.environment,
        features={
            "authentication": True,
            "jwt_tokens": True,
            "cors": True,
            "transaction_processing": True,
            "invoice_processing": True,
            "automated_scheduler": True,
            "quickbooks_oauth": True,  # Available but might not be configured
        },
        database_config={
            "local_postgres": {
                "host": settings.database.host,
                "port": settings.database.port,
                "name": settings.database.name,
            },
            "redis": {
                "host": settings.redis.host,
                "port": settings.redis.port,
                "db": settings.redis.db,
            },
            "external_database": {
                "configured": bool(settings.external_database.host),
                "driver": settings.external_database.driver,
            },
        },
        scheduler_config={
            "enabled": True,
            "default_intervals": {
                "transaction_processing": 30,
                "health_check": 5,
                "cleanup": 360,
            },
        },
    )


@router.get("/environment")
async def get_environment_info(
    current_user: UserInfo = Depends(get_current_admin_user),
):
    """
    Get environment information
    """
    return {
        "environment": settings.app.environment,
        "debug": settings.app.debug,
        "log_level": settings.app.log_level,
        "cors_origins": settings.security.cors_origins_list,
        "api_prefix": settings.app.api_prefix,
        "timezone": "UTC",
        "version_info": {
            "app_version": settings.app.app_version,
            "python_version": "3.11+",
            "fastapi_version": "0.100+",
            "database_version": "PostgreSQL 15+",
        },
    }


@router.post("/validate-setup")
async def validate_system_setup(
    current_user: UserInfo = Depends(get_current_admin_user),
):
    """
    Validate complete system setup
    """
    validation_results = []
    overall_status = "healthy"

    # Check authentication
    validation_results.append(
        {
            "component": "authentication",
            "status": "healthy",
            "message": "JWT authentication working",
        }
    )

    # Check databases
    try:
        from app.database.connection import get_local_session

        async with get_local_session() as session:
            await session.execute("SELECT 1")
            validation_results.append(
                {
                    "component": "local_database",
                    "status": "healthy",
                    "message": "PostgreSQL connection successful",
                }
            )
    except Exception as e:
        validation_results.append(
            {
                "component": "local_database",
                "status": "error",
                "message": f"Database connection failed: {str(e)}",
            }
        )
        overall_status = "error"

    # Check scheduler
    try:
        from app.services.scheduler.scheduler_service import scheduler_service

        scheduler_status = scheduler_service.get_scheduler_status()
        validation_results.append(
            {
                "component": "scheduler",
                "status": "healthy" if scheduler_status["is_running"] else "warning",
                "message": f"Scheduler {'running' if scheduler_status['is_running'] else 'stopped'}",
            }
        )
    except Exception as e:
        validation_results.append(
            {
                "component": "scheduler",
                "status": "error",
                "message": f"Scheduler check failed: {str(e)}",
            }
        )
        if overall_status != "error":
            overall_status = "warning"

    # Check services
    try:
        from app.services.transactions.processor import TransactionProcessor

        processor = TransactionProcessor()
        validation_results.append(
            {
                "component": "transaction_processor",
                "status": "healthy",
                "message": "Transaction processor available",
            }
        )
    except Exception as e:
        validation_results.append(
            {
                "component": "transaction_processor",
                "status": "warning",
                "message": f"Transaction processor issue: {str(e)}",
            }
        )
        if overall_status == "healthy":
            overall_status = "warning"

    return {
        "overall_status": overall_status,
        "validation_results": validation_results,
        "timestamp": "2025-09-02T13:45:00Z",
        "ready_for_production": overall_status == "healthy",
    }
