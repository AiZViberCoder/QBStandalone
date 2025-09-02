"""
Circuit breaker implementation for external services
Prevents cascading failures when external services are down
"""

import asyncio
import time
from dataclasses import dataclass
from enum import Enum
from functools import wraps
from typing import Any, Callable, Dict, Optional

import structlog

logger = structlog.get_logger(__name__)


class CircuitState(Enum):
    """Circuit breaker states"""

    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Circuit breaker is open, rejecting calls
    HALF_OPEN = "half_open"  # Testing if service is back


@dataclass
class CircuitBreakerConfig:
    """Circuit breaker configuration"""

    failure_threshold: int = 5  # Failures before opening
    success_threshold: int = 2  # Successes to close from half-open
    timeout: float = 60.0  # Time to wait before half-open (seconds)
    expected_exception: type = Exception  # Exception type to count as failure


class CircuitBreakerError(Exception):
    """Circuit breaker is open"""

    pass


class CircuitBreaker:
    """Circuit breaker implementation"""

    def __init__(self, config: CircuitBreakerConfig):
        self.config = config
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: Optional[float] = None
        self.name = "unknown"

    def __call__(self, func: Callable) -> Callable:
        """Decorator interface"""
        self.name = func.__name__

        if asyncio.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                return await self._call_async(func, *args, **kwargs)

            return async_wrapper
        else:

            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                return self._call_sync(func, *args, **kwargs)

            return sync_wrapper

    async def _call_async(self, func: Callable, *args, **kwargs) -> Any:
        """Async call with circuit breaker logic"""
        if self.state == CircuitState.OPEN:
            if self._should_attempt_reset():
                self.state = CircuitState.HALF_OPEN
                logger.info(f"Circuit breaker {self.name} moved to HALF_OPEN")
            else:
                logger.warning(f"Circuit breaker {self.name} is OPEN, rejecting call")
                raise CircuitBreakerError(f"Circuit breaker {self.name} is open")

        try:
            result = await func(*args, **kwargs)
            self._on_success()
            return result

        except self.config.expected_exception:
            self._on_failure()
            raise

    def _call_sync(self, func: Callable, *args, **kwargs) -> Any:
        """Sync call with circuit breaker logic"""
        if self.state == CircuitState.OPEN:
            if self._should_attempt_reset():
                self.state = CircuitState.HALF_OPEN
                logger.info(f"Circuit breaker {self.name} moved to HALF_OPEN")
            else:
                logger.warning(f"Circuit breaker {self.name} is OPEN, rejecting call")
                raise CircuitBreakerError(f"Circuit breaker {self.name} is open")

        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result

        except self.config.expected_exception:
            self._on_failure()
            raise

    def _should_attempt_reset(self) -> bool:
        """Check if we should attempt to reset the circuit breaker"""
        if self.last_failure_time is None:
            return True

        return time.time() - self.last_failure_time >= self.config.timeout

    def _on_success(self):
        """Handle successful call"""
        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.config.success_threshold:
                self._reset()
                logger.info(f"Circuit breaker {self.name} CLOSED after recovery")
        elif self.state == CircuitState.CLOSED:
            # Reset failure count on success
            self.failure_count = 0

    def _on_failure(self):
        """Handle failed call"""
        self.failure_count += 1
        self.last_failure_time = time.time()

        if self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.OPEN
            logger.warning(
                f"Circuit breaker {self.name} OPENED from HALF_OPEN after failure"
            )

        elif self.failure_count >= self.config.failure_threshold:
            self.state = CircuitState.OPEN
            logger.warning(
                f"Circuit breaker {self.name} OPENED after {self.failure_count} failures"
            )

    def _reset(self):
        """Reset circuit breaker to closed state"""
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = None

    def get_state(self) -> Dict[str, Any]:
        """Get current circuit breaker state"""
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "last_failure_time": self.last_failure_time,
            "config": {
                "failure_threshold": self.config.failure_threshold,
                "success_threshold": self.config.success_threshold,
                "timeout": self.config.timeout,
            },
        }


# Pre-configured circuit breakers for common services
QUICKBOOKS_CIRCUIT_BREAKER = CircuitBreaker(
    CircuitBreakerConfig(
        failure_threshold=3,
        success_threshold=2,
        timeout=30.0,
    )
)

EXTERNAL_DB_CIRCUIT_BREAKER = CircuitBreaker(
    CircuitBreakerConfig(
        failure_threshold=5,
        success_threshold=3,
        timeout=60.0,
    )
)

LLM_SERVICE_CIRCUIT_BREAKER = CircuitBreaker(
    CircuitBreakerConfig(
        failure_threshold=3,
        success_threshold=2,
        timeout=45.0,
    )
)

# Registry of all circuit breakers
CIRCUIT_BREAKERS: Dict[str, CircuitBreaker] = {
    "quickbooks": QUICKBOOKS_CIRCUIT_BREAKER,
    "external_db": EXTERNAL_DB_CIRCUIT_BREAKER,
    "llm_service": LLM_SERVICE_CIRCUIT_BREAKER,
}


def get_circuit_breaker_status() -> Dict[str, Any]:
    """Get status of all circuit breakers"""
    return {name: cb.get_state() for name, cb in CIRCUIT_BREAKERS.items()}
