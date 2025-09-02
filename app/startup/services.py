"""
Services initialization module - Extracted from main.py God Object
Handles QuickBooks and transaction processing services initialization
"""

from typing import Any, Dict

import structlog

logger = structlog.get_logger(__name__)

# Global app state for services
app_services_state = {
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


async def initialize_quickbooks_services() -> Dict[str, Any]:
    """Initialize QuickBooks services"""
    try:
        from app.database.connection import get_redis_client
        from app.services.quickbooks import (
            QuickBooksClient,
            QuickBooksOAuthService,
            QuickBooksTokenManager,
        )

        # Initialize token manager
        redis_client = get_redis_client()
        token_manager = QuickBooksTokenManager(redis_client=redis_client)
        app_services_state["quickbooks_services"]["token_manager"] = token_manager
        logger.info("QuickBooks token manager initialized")

        # Initialize OAuth service
        oauth_service = QuickBooksOAuthService(token_manager=token_manager)
        app_services_state["quickbooks_services"]["oauth_service"] = oauth_service
        logger.info("QuickBooks OAuth service initialized")

        # Initialize API client
        client = QuickBooksClient(token_manager=token_manager)
        app_services_state["quickbooks_services"]["client"] = client
        logger.info("QuickBooks API client initialized")

        # Verify Redis connectivity for token storage
        redis_client.ping()
        logger.info("Redis connectivity verified for QuickBooks token storage")

        return {
            "success": True,
            "services": ["token_manager", "oauth_service", "client"],
        }

    except Exception as e:
        logger.error(f"Failed to initialize QuickBooks services: {e}", exc_info=True)
        # Don't raise exception to allow app to start without QuickBooks
        logger.warning("Application will continue without QuickBooks integration")
        return {"success": False, "error": str(e)}


async def initialize_transaction_processing_services() -> Dict[str, Any]:
    """Initialize transaction processing services"""
    try:
        from sqlalchemy import text

        # Verify external database connectivity
        from app.database.connection import get_async_external_session
        from app.services.invoicing import InvoiceCalculationEngine
        from app.services.transactions import (
            BatchProcessingService,
            TransactionProcessor,
            TransactionReader,
            TransactionValidator,
        )

        async with get_async_external_session() as session:
            await session.execute(text("SELECT 1"))
            logger.info(
                "External database connectivity verified for transaction processing"
            )

        # Initialize services
        reader = TransactionReader()
        app_services_state["transaction_processing_services"]["reader"] = reader

        validator = TransactionValidator()
        app_services_state["transaction_processing_services"]["validator"] = validator

        calculation_engine = InvoiceCalculationEngine()
        app_services_state["transaction_processing_services"]["calculation_engine"] = (
            calculation_engine
        )

        processor = TransactionProcessor(
            reader=reader, validator=validator, calculation_engine=calculation_engine
        )
        app_services_state["transaction_processing_services"]["processor"] = processor

        batch_service = BatchProcessingService(processor=processor)
        app_services_state["transaction_processing_services"]["batch_service"] = (
            batch_service
        )

        # Enable processing
        app_services_state["transaction_processing_services"]["processing_enabled"] = (
            True
        )

        logger.info("Transaction processing services initialized and enabled")
        return {
            "success": True,
            "services": ["reader", "validator", "processor", "batch_service"],
        }

    except Exception as e:
        logger.error(
            f"Failed to initialize transaction processing services: {e}", exc_info=True
        )
        app_services_state["transaction_processing_services"]["processing_enabled"] = (
            False
        )
        logger.warning("Application will continue without transaction processing")
        return {"success": False, "error": str(e)}


async def cleanup_quickbooks_services():
    """Cleanup QuickBooks services"""
    try:
        client = app_services_state["quickbooks_services"].get("client")
        if client and hasattr(client, "close"):
            await client.close()
            logger.info("QuickBooks HTTP client connections closed")

        # Clear service references
        app_services_state["quickbooks_services"] = {
            "oauth_service": None,
            "token_manager": None,
            "client": None,
            "background_task": None,
        }

        logger.info("QuickBooks services cleaned up")

    except Exception as e:
        logger.error(f"Error cleaning up QuickBooks services: {e}", exc_info=True)


async def cleanup_transaction_processing_services():
    """Cleanup transaction processing services"""
    try:
        # Disable processing
        app_services_state["transaction_processing_services"]["processing_enabled"] = (
            False
        )

        # Wait for any running operations
        processor = app_services_state["transaction_processing_services"].get(
            "processor"
        )
        if processor and hasattr(processor, "wait_for_completion"):
            await processor.wait_for_completion(timeout=30)

        batch_service = app_services_state["transaction_processing_services"].get(
            "batch_service"
        )
        if batch_service and hasattr(batch_service, "close"):
            await batch_service.close()

        # Clear service references
        app_services_state["transaction_processing_services"] = {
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
            f"Error cleaning up transaction processing services: {e}", exc_info=True
        )


def get_services_state() -> Dict[str, Any]:
    """Get current services state"""
    return app_services_state.copy()
