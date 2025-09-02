"""
Database initialization module - Extracted from main.py God Object
Handles all database startup, connection initialization and cleanup
"""

from typing import Any, Dict

import structlog

from app.database.connection import (
    DatabaseConnectionError,
    ExternalDatabaseError,
    close_async_databases,
    close_databases,
    initialize_async_databases,
    initialize_databases,
)

logger = structlog.get_logger(__name__)


async def initialize_all_databases() -> Dict[str, Any]:
    """Initialize all database connections"""
    logger.info("Initializing database connections...")
    status = {"success": True, "databases": {}}

    try:
        # Initialize sync databases
        initialize_databases()
        status["databases"]["sync"] = "initialized"
        logger.info("Sync database connections initialized")

        # Initialize async databases
        await initialize_async_databases()
        status["databases"]["async"] = "initialized"
        logger.info("Async database connections initialized")

        logger.info("All database connections initialized successfully")
        return status

    except DatabaseConnectionError as e:
        logger.error(f"Local database initialization failed: {e}")
        status["success"] = False
        status["error"] = f"Local database error: {e}"
        raise

    except ExternalDatabaseError as e:
        logger.error(f"External database initialization failed: {e}")
        status["success"] = False
        status["error"] = f"External database error: {e}"
        raise

    except Exception as e:
        logger.error(f"Database initialization failed: {e}", exc_info=True)
        status["success"] = False
        status["error"] = f"Unexpected error: {e}"
        raise


async def cleanup_all_databases():
    """Cleanup all database connections"""
    logger.info("Cleaning up database connections...")

    try:
        # Close async databases first
        await close_async_databases()
        logger.info("Async database connections closed")

        # Close sync databases
        close_databases()
        logger.info("Sync database connections closed")

        logger.info("All database connections closed successfully")

    except Exception as e:
        logger.error(f"Error during database cleanup: {e}", exc_info=True)
        # Don't raise here as we're in cleanup phase
