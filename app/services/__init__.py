"""
Services package for QBStandalone application.

This package contains business logic services for QuickBooks integration
and other application services.
"""

# Service-level constants
SERVICE_VERSION = "1.0.0"
DEFAULT_TIMEOUT = 30
MAX_RETRY_ATTEMPTS = 3

# QuickBooks service imports will be available once implemented
try:
    from .quickbooks import (
        QuickBooksClient,
        QuickBooksOAuthService,
        QuickBooksTokenManager,
        QuickBooksTypes,
    )

    QUICKBOOKS_SERVICES_AVAILABLE = True
except ImportError:
    # Services not yet implemented, will be available after implementation
    QUICKBOOKS_SERVICES_AVAILABLE = False
    QuickBooksOAuthService = None
    QuickBooksTokenManager = None
    QuickBooksClient = None
    QuickBooksTypes = None

# vLLM service imports
try:
    from .vllm import (
        FormulaInterpreter,
        FormulaValidator,
        PolicyParser,
        TemplateVersioningService,
        VLLMClient,
    )

    VLLM_SERVICES_AVAILABLE = True
except ImportError:
    # Services not yet implemented, will be available after implementation
    VLLM_SERVICES_AVAILABLE = False
    VLLMClient = None
    FormulaInterpreter = None
    PolicyParser = None
    FormulaValidator = None
    TemplateVersioningService = None

# MCP service imports
try:
    from .mcp import (
        FormulaInterpretationHandler,
        FormulaValidationHandler,
        MCPClient,
        MCPServer,
        MCPServerConfig,
        PolicyParsingHandler,
        TemplateVersioningHandler,
    )

    MCP_SERVICES_AVAILABLE = True
except ImportError:
    # MCP services not yet implemented, will be available after implementation
    MCP_SERVICES_AVAILABLE = False
    MCPServer = None
    MCPClient = None
    MCPServerConfig = None
    FormulaInterpretationHandler = None
    PolicyParsingHandler = None
    FormulaValidationHandler = None
    TemplateVersioningHandler = None

# Export main service classes for easy access
__all__ = [
    "QuickBooksOAuthService",
    "QuickBooksTokenManager",
    "QuickBooksClient",
    "QuickBooksTypes",
    "VLLMClient",
    "FormulaInterpreter",
    "PolicyParser",
    "FormulaValidator",
    "TemplateVersioningService",
    "MCPServer",
    "MCPClient",
    "MCPServerConfig",
    "FormulaInterpretationHandler",
    "PolicyParsingHandler",
    "FormulaValidationHandler",
    "TemplateVersioningHandler",
    "SERVICE_VERSION",
    "DEFAULT_TIMEOUT",
    "MAX_RETRY_ATTEMPTS",
    "QUICKBOOKS_SERVICES_AVAILABLE",
    "VLLM_SERVICES_AVAILABLE",
    "MCP_SERVICES_AVAILABLE",
]


# Service configuration
class ServiceConfig:
    """Configuration class for services package."""

    # Default service timeouts
    DEFAULT_HTTP_TIMEOUT = DEFAULT_TIMEOUT
    DEFAULT_REDIS_TIMEOUT = 5

    # Retry configuration
    MAX_RETRIES = MAX_RETRY_ATTEMPTS
    RETRY_BACKOFF_FACTOR = 2

    # QuickBooks specific configuration
    QB_TOKEN_REFRESH_THRESHOLD = 600  # 10 minutes in seconds
    QB_RATE_LIMIT_WINDOW = 60  # 1 minute in seconds
    QB_MAX_REQUESTS_PER_MINUTE = 100

    @classmethod
    def get_service_info(cls) -> dict:
        """Get information about available services."""
        return {
            "version": SERVICE_VERSION,
            "quickbooks_available": QUICKBOOKS_SERVICES_AVAILABLE,
            "vllm_available": VLLM_SERVICES_AVAILABLE,
            "mcp_available": MCP_SERVICES_AVAILABLE,
            "default_timeout": cls.DEFAULT_HTTP_TIMEOUT,
            "max_retries": cls.MAX_RETRIES,
        }


# Service registry for dependency injection
_service_registry = {}


def register_service(name: str, service_instance):
    """Register a service instance in the service registry."""
    _service_registry[name] = service_instance


def get_service(name: str):
    """Get a service instance from the registry."""
    return _service_registry.get(name)


def list_services() -> list:
    """List all registered services."""
    return list(_service_registry.keys())


def clear_registry():
    """Clear the service registry (useful for testing)."""
    _service_registry.clear()
