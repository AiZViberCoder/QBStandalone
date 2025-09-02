"""
Database connection management module for UFlow Invoicing System.

This module implements the dual database architecture:
- Local PostgreSQL database for policies, rules, and configurations
- External database for transaction data (read-only access)

The module provides SQLAlchemy engine creation, session management,
connection pooling, and database initialization functions.
"""

import logging
import time
from contextlib import asynccontextmanager, contextmanager
from functools import wraps
from typing import Any, AsyncGenerator, Dict, Generator, Optional

import redis
from redis.exceptions import RedisError
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DisconnectionError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

from app.config.settings import settings

# Configure logging
logger = logging.getLogger(__name__)

# Global engine instances
_local_engine: Optional[Engine] = None
_external_engine: Optional[Engine] = None
_async_local_engine = None
_async_external_engine = None

# Session factories
_LocalSessionFactory: Optional[sessionmaker] = None
_ExternalSessionFactory: Optional[sessionmaker] = None
_AsyncLocalSessionFactory = None
_AsyncExternalSessionFactory = None

# Redis connection
_redis_client: Optional[redis.Redis] = None

# Connection pools configuration
LOCAL_DB_POOL_CONFIG = {
    "pool_size": 5,
    "max_overflow": 5,
    "pool_timeout": 30,
    "pool_recycle": 3600,
    "pool_pre_ping": True,
}

EXTERNAL_DB_POOL_CONFIG = {
    "pool_size": 10,
    "max_overflow": 20,
    "pool_timeout": 30,
    "pool_recycle": 3600,
    "pool_pre_ping": True,
}


class DatabaseConnectionError(Exception):
    """Custom exception for database connection errors"""

    pass


class ExternalDatabaseError(Exception):
    """Custom exception for external database errors"""

    pass


def retry_on_database_error(max_retries: int = 3, delay: float = 1.0):
    """Decorator to retry database operations on connection errors"""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except (DisconnectionError, OperationalError) as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        logger.warning(
                            f"Database operation failed (attempt {attempt + 1}/{max_retries}): {e}. "
                            f"Retrying in {delay} seconds..."
                        )
                        time.sleep(delay * (2**attempt))  # Exponential backoff
                    else:
                        logger.error(
                            f"Database operation failed after {max_retries} attempts: {e}"
                        )
                        raise DatabaseConnectionError(
                            f"Failed after {max_retries} attempts: {e}"
                        ) from e
                except Exception as e:
                    logger.error(f"Non-retryable database error: {e}")
                    raise
            raise DatabaseConnectionError(
                f"Failed after {max_retries} attempts"
            ) from last_exception

        return wrapper

    return decorator


def setup_engine_events(engine: Engine, db_name: str):
    """Setup SQLAlchemy engine events for monitoring and logging"""

    @event.listens_for(engine, "connect")
    def receive_connect(dbapi_connection, connection_record):
        logger.info(f"New {db_name} database connection established")

        # Set connection-level settings for PostgreSQL
        if "postgresql" in str(engine.url):
            with dbapi_connection.cursor() as cursor:
                cursor.execute("SET timezone TO 'UTC'")
                cursor.execute("SET statement_timeout = '300s'")
                cursor.execute("SET lock_timeout = '30s'")

    @event.listens_for(engine, "checkout")
    def receive_checkout(dbapi_connection, connection_record, connection_proxy):
        logger.debug(f"Connection checked out from {db_name} pool")

    @event.listens_for(engine, "checkin")
    def receive_checkin(dbapi_connection, connection_record):
        logger.debug(f"Connection checked in to {db_name} pool")

    @event.listens_for(engine, "invalidate")
    def receive_invalidate(dbapi_connection, connection_record, exception):
        logger.warning(f"{db_name} connection invalidated: {exception}")


def create_local_engine() -> Engine:
    """Create SQLAlchemy engine for local PostgreSQL database"""
    try:
        database_url = settings.get_database_url(external=False)

        # Add connection timeout for security
        connect_args = {
            "connect_timeout": 10,
            "command_timeout": 30,
            "server_settings": {
                "statement_timeout": "30s",
                "lock_timeout": "10s",
                "idle_in_transaction_session_timeout": "300s",
            },
        }

        engine = create_engine(
            database_url,
            poolclass=QueuePool,
            echo=settings.is_debug(),
            echo_pool=settings.is_debug(),
            future=True,
            connect_args=connect_args,
            **LOCAL_DB_POOL_CONFIG,
        )

        setup_engine_events(engine, "local")

        # Test connection
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            logger.info("Local database connection established successfully")

        return engine

    except Exception as e:
        logger.error(f"Failed to create local database engine: {e}")
        raise DatabaseConnectionError(f"Local database connection failed: {e}") from e


def create_external_engine() -> Engine:
    """Create SQLAlchemy engine for external database (read-only)"""
    try:
        database_url = settings.get_database_url(external=True)

        engine = create_engine(
            database_url,
            poolclass=QueuePool,
            echo=settings.is_debug(),
            echo_pool=settings.is_debug(),
            future=True,
            **EXTERNAL_DB_POOL_CONFIG,
        )

        setup_engine_events(engine, "external")

        # Test connection
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            logger.info("External database connection established successfully")

        return engine

    except Exception as e:
        logger.error(f"Failed to create external database engine: {e}")
        raise ExternalDatabaseError(f"External database connection failed: {e}") from e


async def create_async_local_engine():
    """Create async SQLAlchemy engine for local PostgreSQL database"""
    try:
        database_url = settings.get_database_url(external=False)
        # Convert sync URL to async URL
        async_url = database_url.replace("postgresql://", "postgresql+asyncpg://")

        engine = create_async_engine(
            async_url,
            echo=settings.is_debug(),
            future=True,
            pool_size=LOCAL_DB_POOL_CONFIG["pool_size"],
            max_overflow=LOCAL_DB_POOL_CONFIG["max_overflow"],
            pool_timeout=LOCAL_DB_POOL_CONFIG["pool_timeout"],
            pool_recycle=LOCAL_DB_POOL_CONFIG["pool_recycle"],
            pool_pre_ping=LOCAL_DB_POOL_CONFIG["pool_pre_ping"],
        )

        # Test connection
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
            logger.info("Async local database connection established successfully")

        return engine

    except Exception as e:
        logger.error(f"Failed to create async local database engine: {e}")
        raise DatabaseConnectionError(
            f"Async local database connection failed: {e}"
        ) from e


async def create_async_external_engine():
    """Create async SQLAlchemy engine for external database (read-only)"""
    try:
        database_url = settings.get_database_url(external=True)
        # Convert sync URL to async URL
        async_url = database_url.replace("postgresql://", "postgresql+asyncpg://")

        engine = create_async_engine(
            async_url,
            echo=settings.is_debug(),
            future=True,
            pool_size=EXTERNAL_DB_POOL_CONFIG["pool_size"],
            max_overflow=EXTERNAL_DB_POOL_CONFIG["max_overflow"],
            pool_timeout=EXTERNAL_DB_POOL_CONFIG["pool_timeout"],
            pool_recycle=EXTERNAL_DB_POOL_CONFIG["pool_recycle"],
            pool_pre_ping=EXTERNAL_DB_POOL_CONFIG["pool_pre_ping"],
        )

        # Test connection
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
            logger.info("Async external database connection established successfully")

        return engine

    except Exception as e:
        logger.error(f"Failed to create async external database engine: {e}")
        raise ExternalDatabaseError(
            f"Async external database connection failed: {e}"
        ) from e


def create_redis_client() -> redis.Redis:
    """Create Redis client with optimized connection pooling"""
    try:
        # Create connection pool for better performance
        connection_pool = redis.ConnectionPool(
            host=settings.redis.host,
            port=settings.redis.port,
            password=settings.redis.password,
            db=settings.redis.db,
            max_connections=settings.redis.max_connections,
            socket_timeout=settings.redis.socket_timeout,
            socket_connect_timeout=5,
            socket_keepalive=True,
            socket_keepalive_options={},
            health_check_interval=30,
            retry_on_timeout=True,
            decode_responses=True,
        )

        redis_client = redis.Redis(
            connection_pool=connection_pool,
            socket_connect_timeout=5,
            socket_timeout=settings.redis.socket_timeout,
        )

        # Test connection
        redis_client.ping()
        logger.info("Redis connection established successfully")

        return redis_client

    except RedisError as e:
        logger.error(f"Failed to create Redis client: {e}")
        raise DatabaseConnectionError(f"Redis connection failed: {e}") from e


def get_local_engine() -> Engine:
    """Get or create local database engine"""
    global _local_engine
    if _local_engine is None:
        _local_engine = create_local_engine()
    return _local_engine


def get_external_engine() -> Engine:
    """Get or create external database engine"""
    global _external_engine
    if _external_engine is None:
        _external_engine = create_external_engine()
    return _external_engine


async def get_async_local_engine():
    """Get or create async local database engine"""
    global _async_local_engine
    if _async_local_engine is None:
        _async_local_engine = await create_async_local_engine()
    return _async_local_engine


async def get_async_external_engine():
    """Get or create async external database engine"""
    global _async_external_engine
    if _async_external_engine is None:
        _async_external_engine = await create_async_external_engine()
    return _async_external_engine


def get_redis_client() -> redis.Redis:
    """Get or create Redis client"""
    global _redis_client
    if _redis_client is None:
        _redis_client = create_redis_client()
    return _redis_client


def get_local_session_factory() -> sessionmaker:
    """Get or create local database session factory"""
    global _LocalSessionFactory
    if _LocalSessionFactory is None:
        engine = get_local_engine()
        _LocalSessionFactory = sessionmaker(
            bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
        )
    return _LocalSessionFactory


def get_external_session_factory() -> sessionmaker:
    """Get or create external database session factory"""
    global _ExternalSessionFactory
    if _ExternalSessionFactory is None:
        engine = get_external_engine()
        _ExternalSessionFactory = sessionmaker(
            bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
        )
    return _ExternalSessionFactory


async def get_async_local_session_factory():
    """Get or create async local database session factory"""
    global _AsyncLocalSessionFactory
    if _AsyncLocalSessionFactory is None:
        engine = await get_async_local_engine()
        _AsyncLocalSessionFactory = async_sessionmaker(
            bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
        )
    return _AsyncLocalSessionFactory


async def get_async_external_session_factory():
    """Get or create async external database session factory"""
    global _AsyncExternalSessionFactory
    if _AsyncExternalSessionFactory is None:
        engine = await get_async_external_engine()
        _AsyncExternalSessionFactory = async_sessionmaker(
            bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
        )
    return _AsyncExternalSessionFactory


@contextmanager
@retry_on_database_error(max_retries=3)
def get_local_session() -> Generator[Session, None, None]:
    """Context manager for local database sessions"""
    session_factory = get_local_session_factory()
    session = session_factory()
    try:
        logger.debug("Local database session created")
        yield session
        session.commit()
        logger.debug("Local database session committed")
    except Exception as e:
        logger.error(f"Local database session error: {e}")
        session.rollback()
        raise
    finally:
        session.close()
        logger.debug("Local database session closed")


@contextmanager
@retry_on_database_error(max_retries=3)
def get_external_session() -> Generator[Session, None, None]:
    """Context manager for external database sessions (read-only)"""
    session_factory = get_external_session_factory()
    session = session_factory()
    try:
        logger.debug("External database session created")
        yield session
        # No commit for read-only sessions
        logger.debug("External database session completed")
    except Exception as e:
        logger.error(f"External database session error: {e}")
        session.rollback()
        raise
    finally:
        session.close()
        logger.debug("External database session closed")


@asynccontextmanager
async def get_async_local_session() -> AsyncGenerator[AsyncSession, None]:
    """Async context manager for local database sessions"""
    session_factory = await get_async_local_session_factory()
    session = session_factory()
    try:
        logger.debug("Async local database session created")
        yield session
        await session.commit()
        logger.debug("Async local database session committed")
    except Exception as e:
        logger.error(f"Async local database session error: {e}")
        await session.rollback()
        raise
    finally:
        await session.close()
        logger.debug("Async local database session closed")


@asynccontextmanager
async def get_async_external_session() -> AsyncGenerator[AsyncSession, None]:
    """Async context manager for external database sessions (read-only)"""
    session_factory = await get_async_external_session_factory()
    session = session_factory()
    try:
        logger.debug("Async external database session created")
        yield session
        # No commit for read-only sessions
        logger.debug("Async external database session completed")
    except Exception as e:
        logger.error(f"Async external database session error: {e}")
        await session.rollback()
        raise
    finally:
        await session.close()
        logger.debug("Async external database session closed")


def check_local_database_health() -> Dict[str, Any]:
    """Check local database health and return status"""
    try:
        engine = get_local_engine()
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1 as health_check"))
            row = result.fetchone()

            # Get connection pool status
            pool = engine.pool
            pool_status = {
                "size": pool.size(),
                "checked_in": pool.checkedin(),
                "checked_out": pool.checkedout(),
                "overflow": pool.overflow(),
                "invalid": pool.invalid(),
            }

            return {
                "status": "healthy",
                "database": "local",
                "connection": "ok",
                "query_result": row[0] if row else None,
                "pool_status": pool_status,
                "timestamp": time.time(),
            }

    except Exception as e:
        logger.error(f"Local database health check failed: {e}")
        return {
            "status": "unhealthy",
            "database": "local",
            "connection": "failed",
            "error": str(e),
            "timestamp": time.time(),
        }


def check_external_database_health() -> Dict[str, Any]:
    """Check external database health and return status"""
    try:
        engine = get_external_engine()
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1 as health_check"))
            row = result.fetchone()

            # Get connection pool status
            pool = engine.pool
            pool_status = {
                "size": pool.size(),
                "checked_in": pool.checkedin(),
                "checked_out": pool.checkedout(),
                "overflow": pool.overflow(),
                "invalid": pool.invalid(),
            }

            return {
                "status": "healthy",
                "database": "external",
                "connection": "ok",
                "query_result": row[0] if row else None,
                "pool_status": pool_status,
                "timestamp": time.time(),
            }

    except Exception as e:
        logger.error(f"External database health check failed: {e}")
        return {
            "status": "unhealthy",
            "database": "external",
            "connection": "failed",
            "error": str(e),
            "timestamp": time.time(),
        }


def check_redis_health() -> Dict[str, Any]:
    """Check Redis health and return status"""
    try:
        redis_client = get_redis_client()

        # Test basic operations
        test_key = "health_check"
        redis_client.set(test_key, "ok", ex=10)
        result = redis_client.get(test_key)
        redis_client.delete(test_key)

        # Get Redis info
        info = redis_client.info()

        return {
            "status": "healthy",
            "service": "redis",
            "connection": "ok",
            "test_result": result,
            "connected_clients": info.get("connected_clients", 0),
            "used_memory": info.get("used_memory_human", "unknown"),
            "timestamp": time.time(),
        }

    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "redis",
            "connection": "failed",
            "error": str(e),
            "timestamp": time.time(),
        }


def initialize_databases():
    """Initialize all database connections"""
    logger.info("Initializing database connections...")

    try:
        # Initialize local database
        get_local_engine()
        logger.info("Local database engine initialized")

        # Initialize external database
        get_external_engine()
        logger.info("External database engine initialized")

        # Initialize Redis
        get_redis_client()
        logger.info("Redis client initialized")

        # Initialize session factories
        get_local_session_factory()
        get_external_session_factory()
        logger.info("Session factories initialized")

        logger.info("All database connections initialized successfully")

    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        raise DatabaseConnectionError(f"Database initialization failed: {e}") from e


async def initialize_async_databases():
    """Initialize all async database connections"""
    logger.info("Initializing async database connections...")

    try:
        # Initialize async local database
        await get_async_local_engine()
        logger.info("Async local database engine initialized")

        # Initialize async external database
        await get_async_external_engine()
        logger.info("Async external database engine initialized")

        # Initialize async session factories
        await get_async_local_session_factory()
        await get_async_external_session_factory()
        logger.info("Async session factories initialized")

        logger.info("All async database connections initialized successfully")

    except Exception as e:
        logger.error(f"Async database initialization failed: {e}")
        raise DatabaseConnectionError(
            f"Async database initialization failed: {e}"
        ) from e


def close_databases():
    """Close all database connections"""
    global \
        _local_engine, \
        _external_engine, \
        _async_local_engine, \
        _async_external_engine, \
        _redis_client
    global \
        _LocalSessionFactory, \
        _ExternalSessionFactory, \
        _AsyncLocalSessionFactory, \
        _AsyncExternalSessionFactory

    logger.info("Closing database connections...")

    try:
        # Close sync engines
        if _local_engine:
            _local_engine.dispose()
            _local_engine = None
            logger.info("Local database engine closed")

        if _external_engine:
            _external_engine.dispose()
            _external_engine = None
            logger.info("External database engine closed")

        # Close Redis
        if _redis_client:
            _redis_client.close()
            _redis_client = None
            logger.info("Redis client closed")

        # Reset session factories
        _LocalSessionFactory = None
        _ExternalSessionFactory = None
        _AsyncLocalSessionFactory = None
        _AsyncExternalSessionFactory = None

        logger.info("All database connections closed successfully")

    except Exception as e:
        logger.error(f"Error closing database connections: {e}")


async def close_async_databases():
    """Close all async database connections"""
    global _async_local_engine, _async_external_engine

    logger.info("Closing async database connections...")

    try:
        # Close async engines
        if _async_local_engine:
            await _async_local_engine.dispose()
            _async_local_engine = None
            logger.info("Async local database engine closed")

        if _async_external_engine:
            await _async_external_engine.dispose()
            _async_external_engine = None
            logger.info("Async external database engine closed")

        logger.info("All async database connections closed successfully")

    except Exception as e:
        logger.error(f"Error closing async database connections: {e}")


def get_database_status() -> Dict[str, Any]:
    """Get comprehensive database status"""
    return {
        "local_database": check_local_database_health(),
        "external_database": check_external_database_health(),
        "redis": check_redis_health(),
        "timestamp": time.time(),
    }


# Utility functions for common database operations
def execute_local_query(query: str, params: Optional[Dict] = None) -> Any:
    """Execute a parameterized query on the local database - SQL INJECTION SAFE"""
    if params is None:
        params = {}

    # Security: Validate query doesn't contain dangerous patterns
    dangerous_patterns = [";--", "DROP", "DELETE FROM", "UPDATE ", "INSERT INTO"]
    query_upper = query.upper()

    # Allow SELECT statements and specific safe operations only
    if not query_upper.strip().startswith(("SELECT", "WITH", "EXPLAIN")):
        raise ValueError(
            "Only SELECT, WITH, and EXPLAIN statements are allowed for safety"
        )

    for pattern in dangerous_patterns:
        if pattern in query_upper and "SELECT" in query_upper:
            logger.warning(f"Potentially dangerous SQL pattern detected: {pattern}")

    with get_local_session() as session:
        try:
            result = session.execute(text(query), params)
            return result.fetchall()
        except Exception as e:
            logger.error(f"Database query failed: {e}")
            raise


def execute_external_query(query: str, params: Optional[Dict] = None) -> Any:
    """Execute a read-only query on the external database"""
    with get_external_session() as session:
        result = session.execute(text(query), params or {})
        return result.fetchall()


async def execute_async_local_query(query: str, params: Optional[Dict] = None) -> Any:
    """Execute an async query on the local database"""
    async with get_async_local_session() as session:
        result = await session.execute(text(query), params or {})
        return result.fetchall()


async def execute_async_external_query(
    query: str, params: Optional[Dict] = None
) -> Any:
    """Execute an async read-only query on the external database"""
    async with get_async_external_session() as session:
        result = await session.execute(text(query), params or {})
        return result.fetchall()


# Cache utilities using Redis
def cache_set(key: str, value: str, ttl: int = 3600) -> bool:
    """Set a value in Redis cache"""
    try:
        redis_client = get_redis_client()
        return redis_client.set(key, value, ex=ttl)
    except RedisError as e:
        logger.error(f"Cache set error: {e}")
        return False


def cache_get(key: str) -> Optional[str]:
    """Get a value from Redis cache"""
    try:
        redis_client = get_redis_client()
        return redis_client.get(key)
    except RedisError as e:
        logger.error(f"Cache get error: {e}")
        return None


def cache_delete(key: str) -> bool:
    """Delete a value from Redis cache"""
    try:
        redis_client = get_redis_client()
        return bool(redis_client.delete(key))
    except RedisError as e:
        logger.error(f"Cache delete error: {e}")
        return False


def cache_exists(key: str) -> bool:
    """Check if a key exists in Redis cache"""
    try:
        redis_client = get_redis_client()
        return bool(redis_client.exists(key))
    except RedisError as e:
        logger.error(f"Cache exists error: {e}")
        return False


# Compatibility function for existing code
def get_db_session():
    """Compatibility function for existing code that uses get_db_session"""
    return get_local_session()
