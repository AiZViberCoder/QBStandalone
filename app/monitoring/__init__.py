"""
Monitoring module for UFlow Invoicing System.

This module provides centralized monitoring and metrics functionality including:
- Prometheus metrics definitions
- Application health monitoring
- Performance tracking
- System resource monitoring

The module follows best practices by keeping the __init__.py minimal and
exposing only the main interfaces needed by the application.
"""

from .metrics import (
    ACTIVE_CONNECTIONS,
    DATABASE_CONNECTIONS,
    REDIS_CONNECTIONS,
    REQUEST_COUNT,
    REQUEST_DURATION,
    get_all_metrics,
    reset_metrics,
)

__all__ = [
    "REQUEST_COUNT",
    "REQUEST_DURATION",
    "ACTIVE_CONNECTIONS",
    "DATABASE_CONNECTIONS",
    "REDIS_CONNECTIONS",
    "get_all_metrics",
    "reset_metrics",
]

__version__ = "1.0.0"
