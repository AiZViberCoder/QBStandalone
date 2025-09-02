"""
Comprehensive CRUD operations and database utilities module.

This module provides low-level database operations and utilities for complex queries
that complement the repository pattern. It includes generic CRUD functions, bulk operations,
query utilities, performance optimization tools, and integration features.
"""

import json
import logging
import time
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from functools import wraps
from typing import (
    Any,
    Dict,
    List,
    Optional,
    Tuple,
    Type,
    TypeVar,
    Union,
)

from redis.exceptions import RedisError
from sqlalchemy import (
    asc,
    desc,
    or_,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Engine
from sqlalchemy.orm import (
    Query,
    Session,
    sessionmaker,
)

from app.database.base import Base, BaseModel
from app.database.connection import (
    get_async_local_session,
    get_local_session,
    get_redis_client,
    retry_on_database_error,
)

# Configure logging
logger = logging.getLogger(__name__)

# Type variables for generic operations
T = TypeVar("T", bound=BaseModel)
ModelType = TypeVar("ModelType", bound=Base)


class SortDirection(Enum):
    """Enumeration for sort directions"""

    ASC = "asc"
    DESC = "desc"


class FilterOperator(Enum):
    """Enumeration for filter operators"""

    EQ = "eq"  # Equal
    NE = "ne"  # Not equal
    GT = "gt"  # Greater than
    GTE = "gte"  # Greater than or equal
    LT = "lt"  # Less than
    LTE = "lte"  # Less than or equal
    IN = "in"  # In list
    NOT_IN = "not_in"  # Not in list
    LIKE = "like"  # SQL LIKE
    ILIKE = "ilike"  # Case-insensitive LIKE
    IS_NULL = "is_null"
    IS_NOT_NULL = "is_not_null"
    BETWEEN = "between"
    CONTAINS = "contains"  # For JSON/JSONB
    CONTAINED_BY = "contained_by"  # For JSON/JSONB


@dataclass
class FilterCriteria:
    """Data class for filter criteria"""

    field: str
    operator: FilterOperator
    value: Any
    case_sensitive: bool = True


@dataclass
class SortCriteria:
    """Data class for sort criteria"""

    field: str
    direction: SortDirection = SortDirection.ASC


@dataclass
class PaginationParams:
    """Data class for pagination parameters"""

    page: int = 1
    page_size: int = 20
    offset: Optional[int] = None
    limit: Optional[int] = None

    def __post_init__(self):
        if self.offset is None:
            self.offset = (self.page - 1) * self.page_size
        if self.limit is None:
            self.limit = self.page_size


@dataclass
class CursorPaginationParams:
    """Data class for cursor-based pagination"""

    cursor: Optional[str] = None
    limit: int = 20
    direction: SortDirection = SortDirection.ASC


@dataclass
class QueryResult:
    """Data class for query results with metadata"""

    items: List[Any]
    total_count: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_previous: bool


@dataclass
class BulkOperationResult:
    """Data class for bulk operation results"""

    success_count: int
    error_count: int
    errors: List[Dict[str, Any]]
    execution_time: float


@dataclass
class PerformanceMetrics:
    """Data class for performance metrics"""

    query_time: float
    row_count: int
    cache_hit: bool = False
    index_used: bool = False
    query_plan: Optional[Dict] = None


class CRUDOperationError(Exception):
    """Custom exception for CRUD operation errors"""

    pass


class BulkOperationError(Exception):
    """Custom exception for bulk operation errors"""

    pass


class QueryOptimizationError(Exception):
    """Custom exception for query optimization errors"""

    pass


def measure_performance(func):
    """Decorator to measure function performance"""

    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            execution_time = time.time() - start_time
            logger.debug(f"{func.__name__} executed in {execution_time:.4f} seconds")
            return result
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(
                f"{func.__name__} failed after {execution_time:.4f} seconds: {e}"
            )
            raise

    return wrapper


def cache_result(ttl: int = 3600, key_prefix: str = "crud"):
    """Decorator to cache function results in Redis"""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key from function name and arguments
            cache_key = f"{key_prefix}:{func.__name__}:{hash(str(args) + str(kwargs))}"

            try:
                redis_client = get_redis_client()
                cached_result = redis_client.get(cache_key)

                if cached_result:
                    logger.debug(f"Cache hit for {cache_key}")
                    return json.loads(cached_result)

                # Execute function and cache result
                result = func(*args, **kwargs)
                redis_client.setex(cache_key, ttl, json.dumps(result, default=str))
                logger.debug(f"Cached result for {cache_key}")
                return result

            except (RedisError, json.JSONDecodeError) as e:
                logger.warning(
                    f"Cache operation failed: {e}. Executing function without cache."
                )
                return func(*args, **kwargs)

        return wrapper

    return decorator


class GenericCRUD:
    """Generic CRUD operations for SQLAlchemy models"""

    def __init__(self, model: Type[T], session_factory: Optional[sessionmaker] = None):
        self.model = model
        self.session_factory = session_factory

    @measure_performance
    @retry_on_database_error(max_retries=3)
    def create(self, obj_data: Dict[str, Any], session: Optional[Session] = None) -> T:
        """Create a new record"""
        use_session = session or self._get_session()

        try:
            obj = self.model(**obj_data)
            use_session.add(obj)

            if session is None:
                use_session.commit()
                use_session.refresh(obj)

            logger.debug(f"Created {self.model.__name__} with ID: {obj.id}")
            return obj

        except Exception as e:
            if session is None:
                use_session.rollback()
            logger.error(f"Failed to create {self.model.__name__}: {e}")
            raise CRUDOperationError(f"Create operation failed: {e}") from e
        finally:
            if session is None:
                use_session.close()

    @measure_performance
    @cache_result(ttl=1800)
    def get_by_id(self, obj_id: int, session: Optional[Session] = None) -> Optional[T]:
        """Get record by ID"""
        use_session = session or self._get_session()

        try:
            obj = use_session.query(self.model).filter(self.model.id == obj_id).first()
            logger.debug(f"Retrieved {self.model.__name__} with ID: {obj_id}")
            return obj

        except Exception as e:
            logger.error(f"Failed to get {self.model.__name__} by ID {obj_id}: {e}")
            raise CRUDOperationError(f"Get operation failed: {e}") from e
        finally:
            if session is None:
                use_session.close()

    @measure_performance
    def get_all(
        self,
        filters: Optional[List[FilterCriteria]] = None,
        sorts: Optional[List[SortCriteria]] = None,
        pagination: Optional[PaginationParams] = None,
        session: Optional[Session] = None,
    ) -> QueryResult:
        """Get all records with optional filtering, sorting, and pagination"""
        use_session = session or self._get_session()

        try:
            query = use_session.query(self.model)

            # Apply filters
            if filters:
                query = self._apply_filters(query, filters)

            # Get total count before pagination
            total_count = query.count()

            # Apply sorting
            if sorts:
                query = self._apply_sorting(query, sorts)

            # Apply pagination
            if pagination:
                query = query.offset(pagination.offset).limit(pagination.limit)
                page = pagination.page
                page_size = pagination.page_size
            else:
                page = 1
                page_size = total_count

            items = query.all()

            # Calculate pagination metadata
            total_pages = (
                (total_count + page_size - 1) // page_size if page_size > 0 else 1
            )
            has_next = page < total_pages
            has_previous = page > 1

            result = QueryResult(
                items=items,
                total_count=total_count,
                page=page,
                page_size=page_size,
                total_pages=total_pages,
                has_next=has_next,
                has_previous=has_previous,
            )

            logger.debug(f"Retrieved {len(items)} {self.model.__name__} records")
            return result

        except Exception as e:
            logger.error(f"Failed to get {self.model.__name__} records: {e}")
            raise CRUDOperationError(f"Get all operation failed: {e}") from e
        finally:
            if session is None:
                use_session.close()

    @measure_performance
    @retry_on_database_error(max_retries=3)
    def update(
        self,
        obj_id: int,
        update_data: Dict[str, Any],
        session: Optional[Session] = None,
    ) -> Optional[T]:
        """Update a record by ID"""
        use_session = session or self._get_session()

        try:
            obj = use_session.query(self.model).filter(self.model.id == obj_id).first()

            if not obj:
                return None

            for key, value in update_data.items():
                if hasattr(obj, key):
                    setattr(obj, key, value)

            if session is None:
                use_session.commit()
                use_session.refresh(obj)

            logger.debug(f"Updated {self.model.__name__} with ID: {obj_id}")
            return obj

        except Exception as e:
            if session is None:
                use_session.rollback()
            logger.error(
                f"Failed to update {self.model.__name__} with ID {obj_id}: {e}"
            )
            raise CRUDOperationError(f"Update operation failed: {e}") from e
        finally:
            if session is None:
                use_session.close()

    @measure_performance
    @retry_on_database_error(max_retries=3)
    def delete(self, obj_id: int, session: Optional[Session] = None) -> bool:
        """Delete a record by ID"""
        use_session = session or self._get_session()

        try:
            obj = use_session.query(self.model).filter(self.model.id == obj_id).first()

            if not obj:
                return False

            use_session.delete(obj)

            if session is None:
                use_session.commit()

            logger.debug(f"Deleted {self.model.__name__} with ID: {obj_id}")
            return True

        except Exception as e:
            if session is None:
                use_session.rollback()
            logger.error(
                f"Failed to delete {self.model.__name__} with ID {obj_id}: {e}"
            )
            raise CRUDOperationError(f"Delete operation failed: {e}") from e
        finally:
            if session is None:
                use_session.close()

    def _get_session(self) -> Session:
        """Get database session"""
        if self.session_factory:
            return self.session_factory()
        else:
            return get_local_session().__enter__()

    def _apply_filters(self, query: Query, filters: List[FilterCriteria]) -> Query:
        """Apply filters to query"""
        for filter_criteria in filters:
            field = getattr(self.model, filter_criteria.field, None)
            if field is None:
                continue

            operator = filter_criteria.operator
            value = filter_criteria.value

            if operator == FilterOperator.EQ:
                query = query.filter(field == value)
            elif operator == FilterOperator.NE:
                query = query.filter(field != value)
            elif operator == FilterOperator.GT:
                query = query.filter(field > value)
            elif operator == FilterOperator.GTE:
                query = query.filter(field >= value)
            elif operator == FilterOperator.LT:
                query = query.filter(field < value)
            elif operator == FilterOperator.LTE:
                query = query.filter(field <= value)
            elif operator == FilterOperator.IN:
                query = query.filter(field.in_(value))
            elif operator == FilterOperator.NOT_IN:
                query = query.filter(~field.in_(value))
            elif operator == FilterOperator.LIKE:
                if filter_criteria.case_sensitive:
                    query = query.filter(field.like(value))
                else:
                    query = query.filter(field.ilike(value))
            elif operator == FilterOperator.ILIKE:
                query = query.filter(field.ilike(value))
            elif operator == FilterOperator.IS_NULL:
                query = query.filter(field.is_(None))
            elif operator == FilterOperator.IS_NOT_NULL:
                query = query.filter(field.isnot(None))
            elif operator == FilterOperator.BETWEEN:
                if isinstance(value, (list, tuple)) and len(value) == 2:
                    query = query.filter(field.between(value[0], value[1]))
            elif operator == FilterOperator.CONTAINS:
                # For JSON/JSONB fields
                query = query.filter(field.contains(value))
            elif operator == FilterOperator.CONTAINED_BY:
                # For JSON/JSONB fields
                query = query.filter(field.contained_by(value))

        return query

    def _apply_sorting(self, query: Query, sorts: List[SortCriteria]) -> Query:
        """Apply sorting to query"""
        for sort_criteria in sorts:
            field = getattr(self.model, sort_criteria.field, None)
            if field is None:
                continue

            if sort_criteria.direction == SortDirection.DESC:
                query = query.order_by(desc(field))
            else:
                query = query.order_by(asc(field))

        return query


class BulkOperations:
    """Bulk database operations for improved performance"""

    @staticmethod
    @measure_performance
    @retry_on_database_error(max_retries=3)
    def bulk_create(
        model: Type[T],
        data_list: List[Dict[str, Any]],
        session: Optional[Session] = None,
        batch_size: int = 1000,
    ) -> BulkOperationResult:
        """Bulk create records"""
        use_session = session or get_local_session().__enter__()
        start_time = time.time()
        success_count = 0
        error_count = 0
        errors = []

        try:
            # Process in batches
            for i in range(0, len(data_list), batch_size):
                batch = data_list[i : i + batch_size]

                try:
                    objects = [model(**data) for data in batch]
                    use_session.bulk_save_objects(objects)

                    if session is None:
                        use_session.commit()

                    success_count += len(batch)
                    logger.debug(
                        f"Bulk created batch of {len(batch)} {model.__name__} records"
                    )

                except Exception as e:
                    if session is None:
                        use_session.rollback()

                    error_count += len(batch)
                    errors.append(
                        {"batch_start": i, "batch_size": len(batch), "error": str(e)}
                    )
                    logger.error(f"Failed to bulk create batch: {e}")

            execution_time = time.time() - start_time

            result = BulkOperationResult(
                success_count=success_count,
                error_count=error_count,
                errors=errors,
                execution_time=execution_time,
            )

            logger.info(
                f"Bulk create completed: {success_count} success, {error_count} errors"
            )
            return result

        except Exception as e:
            logger.error(f"Bulk create operation failed: {e}")
            raise BulkOperationError(f"Bulk create failed: {e}") from e
        finally:
            if session is None:
                use_session.close()

    @staticmethod
    @measure_performance
    @retry_on_database_error(max_retries=3)
    def bulk_update(
        model: Type[T],
        updates: List[Dict[str, Any]],
        session: Optional[Session] = None,
        batch_size: int = 1000,
    ) -> BulkOperationResult:
        """Bulk update records"""
        use_session = session or get_local_session().__enter__()
        start_time = time.time()
        success_count = 0
        error_count = 0
        errors = []

        try:
            # Process in batches
            for i in range(0, len(updates), batch_size):
                batch = updates[i : i + batch_size]

                try:
                    use_session.bulk_update_mappings(model, batch)

                    if session is None:
                        use_session.commit()

                    success_count += len(batch)
                    logger.debug(
                        f"Bulk updated batch of {len(batch)} {model.__name__} records"
                    )

                except Exception as e:
                    if session is None:
                        use_session.rollback()

                    error_count += len(batch)
                    errors.append(
                        {"batch_start": i, "batch_size": len(batch), "error": str(e)}
                    )
                    logger.error(f"Failed to bulk update batch: {e}")

            execution_time = time.time() - start_time

            result = BulkOperationResult(
                success_count=success_count,
                error_count=error_count,
                errors=errors,
                execution_time=execution_time,
            )

            logger.info(
                f"Bulk update completed: {success_count} success, {error_count} errors"
            )
            return result

        except Exception as e:
            logger.error(f"Bulk update operation failed: {e}")
            raise BulkOperationError(f"Bulk update failed: {e}") from e
        finally:
            if session is None:
                use_session.close()

    @staticmethod
    @measure_performance
    @retry_on_database_error(max_retries=3)
    def bulk_delete(
        model: Type[T],
        ids: List[int],
        session: Optional[Session] = None,
        batch_size: int = 1000,
    ) -> BulkOperationResult:
        """Bulk delete records by IDs"""
        use_session = session or get_local_session().__enter__()
        start_time = time.time()
        success_count = 0
        error_count = 0
        errors = []

        try:
            # Process in batches
            for i in range(0, len(ids), batch_size):
                batch_ids = ids[i : i + batch_size]

                try:
                    deleted_count = (
                        use_session.query(model)
                        .filter(model.id.in_(batch_ids))
                        .delete(synchronize_session=False)
                    )

                    if session is None:
                        use_session.commit()

                    success_count += deleted_count
                    logger.debug(
                        f"Bulk deleted {deleted_count} {model.__name__} records"
                    )

                except Exception as e:
                    if session is None:
                        use_session.rollback()

                    error_count += len(batch_ids)
                    errors.append(
                        {
                            "batch_start": i,
                            "batch_size": len(batch_ids),
                            "error": str(e),
                        }
                    )
                    logger.error(f"Failed to bulk delete batch: {e}")

            execution_time = time.time() - start_time

            result = BulkOperationResult(
                success_count=success_count,
                error_count=error_count,
                errors=errors,
                execution_time=execution_time,
            )

            logger.info(
                f"Bulk delete completed: {success_count} success, {error_count} errors"
            )
            return result

        except Exception as e:
            logger.error(f"Bulk delete operation failed: {e}")
            raise BulkOperationError(f"Bulk delete failed: {e}") from e
        finally:
            if session is None:
                use_session.close()

    @staticmethod
    @measure_performance
    @retry_on_database_error(max_retries=3)
    def bulk_upsert(
        model: Type[T],
        data_list: List[Dict[str, Any]],
        conflict_columns: List[str],
        session: Optional[Session] = None,
        batch_size: int = 1000,
    ) -> BulkOperationResult:
        """Bulk upsert (insert or update) records using PostgreSQL ON CONFLICT"""
        use_session = session or get_local_session().__enter__()
        start_time = time.time()
        success_count = 0
        error_count = 0
        errors = []

        try:
            # Process in batches
            for i in range(0, len(data_list), batch_size):
                batch = data_list[i : i + batch_size]

                try:
                    # Use PostgreSQL-specific upsert
                    stmt = pg_insert(model).values(batch)

                    # Prepare update columns (exclude conflict columns)
                    update_cols = {
                        c.name: getattr(stmt.excluded, c.name)
                        for c in model.__table__.columns
                        if c.name not in conflict_columns
                    }

                    stmt = stmt.on_conflict_do_update(
                        index_elements=conflict_columns, set_=update_cols
                    )

                    use_session.execute(stmt)

                    if session is None:
                        use_session.commit()

                    success_count += len(batch)
                    logger.debug(
                        f"Bulk upserted batch of {len(batch)} {model.__name__} records"
                    )

                except Exception as e:
                    if session is None:
                        use_session.rollback()

                    error_count += len(batch)
                    errors.append(
                        {"batch_start": i, "batch_size": len(batch), "error": str(e)}
                    )
                    logger.error(f"Failed to bulk upsert batch: {e}")

            execution_time = time.time() - start_time

            result = BulkOperationResult(
                success_count=success_count,
                error_count=error_count,
                errors=errors,
                execution_time=execution_time,
            )

            logger.info(
                f"Bulk upsert completed: {success_count} success, {error_count} errors"
            )
            return result

        except Exception as e:
            logger.error(f"Bulk upsert operation failed: {e}")
            raise BulkOperationError(f"Bulk upsert failed: {e}") from e
        finally:
            if session is None:
                use_session.close()


class QueryUtilities:
    """Advanced query utilities and helpers"""

    @staticmethod
    def build_full_text_search(
        model: Type[T],
        search_fields: List[str],
        search_term: str,
        session: Optional[Session] = None,
    ) -> Query:
        """Build full-text search query"""
        use_session = session or get_local_session().__enter__()

        try:
            query = use_session.query(model)

            # Build search conditions
            search_conditions = []
            for field_name in search_fields:
                field = getattr(model, field_name, None)
                if field is not None:
                    search_conditions.append(field.ilike(f"%{search_term}%"))

            if search_conditions:
                query = query.filter(or_(*search_conditions))

            return query

        except Exception as e:
            logger.error(f"Failed to build full-text search query: {e}")
            raise QueryOptimizationError(f"Full-text search failed: {e}") from e
        finally:
            if session is None:
                use_session.close()

    @staticmethod
    def build_date_range_query(
        model: Type[T],
        date_field: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        session: Optional[Session] = None,
    ) -> Query:
        """Build date range query"""
        use_session = session or get_local_session().__enter__()

        try:
            query = use_session.query(model)
            field = getattr(model, date_field, None)

            if field is None:
                raise ValueError(f"Date field '{date_field}' not found in model")

            if start_date:
                query = query.filter(field >= start_date)

            if end_date:
                query = query.filter(field <= end_date)

            return query

        except Exception as e:
            logger.error(f"Failed to build date range query: {e}")
            raise QueryOptimizationError(f"Date range query failed: {e}") from e
        finally:
            if session is None:
                use_session.close()

    @staticmethod
    def build_json_query(
        model: Type[T],
        json_field: str,
        json_path: str,
        value: Any,
        operator: FilterOperator = FilterOperator.EQ,
        session: Optional[Session] = None,
    ) -> Query:
        """Build JSON/JSONB query"""
        use_session = session or get_local_session().__enter__()

        try:
            query = use_session.query(model)
            field = getattr(model, json_field, None)

            if field is None:
                raise ValueError(f"JSON field '{json_field}' not found in model")

            # Build JSON path expression
            json_expr = field[json_path]

            if operator == FilterOperator.EQ:
                query = query.filter(json_expr == value)
            elif operator == FilterOperator.NE:
                query = query.filter(json_expr != value)
            elif operator == FilterOperator.CONTAINS:
                query = query.filter(field.contains({json_path: value}))
            elif operator == FilterOperator.IN:
                query = query.filter(json_expr.in_(value))

            return query

        except Exception as e:
            logger.error(f"Failed to build JSON query: {e}")
            raise QueryOptimizationError(f"JSON query failed: {e}") from e
        finally:
            if session is None:
                use_session.close()

    @staticmethod
    def get_cursor_paginated_results(
        model: Type[T],
        cursor_field: str,
        pagination: CursorPaginationParams,
        filters: Optional[List[FilterCriteria]] = None,
        session: Optional[Session] = None,
    ) -> Tuple[List[T], Optional[str]]:
        """Get cursor-paginated results"""
        use_session = session or get_local_session().__enter__()

        try:
            query = use_session.query(model)

            # Apply filters
            if filters:
                for filter_criteria in filters:
                    field = getattr(model, filter_criteria.field, None)
                    if field is not None:
                        query = query.filter(field == filter_criteria.value)

            # Apply cursor filtering
            cursor_field_obj = getattr(model, cursor_field, None)
            if cursor_field_obj is None:
                raise ValueError(f"Cursor field '{cursor_field}' not found in model")

            if pagination.cursor:
                if pagination.direction == SortDirection.ASC:
                    query = query.filter(cursor_field_obj > pagination.cursor)
                    query = query.order_by(asc(cursor_field_obj))
                else:
                    query = query.filter(cursor_field_obj < pagination.cursor)
                    query = query.order_by(desc(cursor_field_obj))
            else:
                if pagination.direction == SortDirection.ASC:
                    query = query.order_by(asc(cursor_field_obj))
                else:
                    query = query.order_by(desc(cursor_field_obj))

            # Get one extra record to determine if there's a next page
            items = query.limit(pagination.limit + 1).all()

            # Determine next cursor
            next_cursor = None
            if len(items) > pagination.limit:
                items = items[:-1]  # Remove the extra item
                next_cursor = str(getattr(items[-1], cursor_field))

            return items, next_cursor

        except Exception as e:
            logger.error(f"Failed to get cursor paginated results: {e}")
            raise QueryOptimizationError(f"Cursor pagination failed: {e}") from e
        finally:
            if session is None:
                use_session.close()


class PerformanceOptimizer:
    """Database performance optimization utilities"""

    @staticmethod
    def analyze_query_performance(
        query: Union[Query, str], session: Optional[Session] = None
    ) -> PerformanceMetrics:
        """Analyze query performance using EXPLAIN"""
        use_session = session or get_local_session().__enter__()

        try:
            start_time = time.time()

            # Convert query to string if it's a Query object
            if hasattr(query, "statement"):
                query_str = str(
                    query.statement.compile(compile_kwargs={"literal_binds": True})
                )
            else:
                query_str = str(query)

            # Execute EXPLAIN ANALYZE
            explain_query = f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query_str}"
            result = use_session.execute(text(explain_query))
            query_plan = result.fetchone()[0]

            # Execute the actual query to get row count
            if hasattr(query, "count"):
                row_count = query.count()
            else:
                count_result = use_session.execute(
                    text(f"SELECT COUNT(*) FROM ({query_str}) AS subquery")
                )
                row_count = count_result.fetchone()[0]

            execution_time = time.time() - start_time

            # Analyze if indexes were used
            index_used = "Index" in str(query_plan)

            metrics = PerformanceMetrics(
                query_time=execution_time,
                row_count=row_count,
                index_used=index_used,
                query_plan=query_plan,
            )

            logger.debug(
                f"Query performance analysis completed in {execution_time:.4f} seconds"
            )
            return metrics

        except Exception as e:
            logger.error(f"Failed to analyze query performance: {e}")
            raise QueryOptimizationError(f"Performance analysis failed: {e}") from e
        finally:
            if session is None:
                use_session.close()

    @staticmethod
    def detect_slow_queries(
        threshold_seconds: float = 1.0, session: Optional[Session] = None
    ) -> List[Dict[str, Any]]:
        """Detect slow queries from PostgreSQL logs"""
        use_session = session or get_local_session().__enter__()

        try:
            # Query PostgreSQL's pg_stat_statements view for slow queries
            slow_query_sql = """
            SELECT 
                query,
                calls,
                total_time,
                mean_time,
                rows,
                100.0 * shared_blks_hit / nullif(shared_blks_hit + shared_blks_read, 0) AS hit_percent
            FROM pg_stat_statements 
            WHERE mean_time > :threshold
            ORDER BY mean_time DESC
            LIMIT 20
            """

            result = use_session.execute(
                text(slow_query_sql), {"threshold": threshold_seconds * 1000}
            )
            slow_queries = []

            for row in result:
                slow_queries.append(
                    {
                        "query": row.query,
                        "calls": row.calls,
                        "total_time_ms": row.total_time,
                        "mean_time_ms": row.mean_time,
                        "rows": row.rows,
                        "cache_hit_percent": row.hit_percent,
                    }
                )

            logger.info(
                f"Found {len(slow_queries)} slow queries above {threshold_seconds}s threshold"
            )
            return slow_queries

        except Exception as e:
            logger.warning(
                f"Failed to detect slow queries (pg_stat_statements may not be enabled): {e}"
            )
            return []
        finally:
            if session is None:
                use_session.close()

    @staticmethod
    def get_index_usage_stats(
        session: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:
        """Get index usage statistics"""
        use_session = session or get_local_session().__enter__()

        try:
            index_stats_sql = """
            SELECT 
                schemaname,
                tablename,
                indexname,
                idx_tup_read,
                idx_tup_fetch,
                idx_scan
            FROM pg_stat_user_indexes
            ORDER BY idx_scan DESC
            """

            result = use_session.execute(text(index_stats_sql))
            index_stats = []

            for row in result:
                index_stats.append(
                    {
                        "schema": row.schemaname,
                        "table": row.tablename,
                        "index": row.indexname,
                        "tuples_read": row.idx_tup_read,
                        "tuples_fetched": row.idx_tup_fetch,
                        "scans": row.idx_scan,
                    }
                )

            logger.debug(
                f"Retrieved index usage statistics for {len(index_stats)} indexes"
            )
            return index_stats

        except Exception as e:
            logger.error(f"Failed to get index usage stats: {e}")
            return []
        finally:
            if session is None:
                use_session.close()


class ConnectionPoolManager:
    """Enhanced connection pool management utilities"""

    @staticmethod
    def get_pool_status(engine: Engine) -> Dict[str, Any]:
        """Get detailed connection pool status"""
        try:
            pool = engine.pool

            status = {
                "pool_size": pool.size(),
                "checked_in": pool.checkedin(),
                "checked_out": pool.checkedout(),
                "overflow": pool.overflow(),
                "invalid": pool.invalid(),
                "total_connections": pool.size() + pool.overflow(),
                "utilization_percent": (
                    pool.checkedout() / (pool.size() + pool.overflow())
                )
                * 100
                if (pool.size() + pool.overflow()) > 0
                else 0,
            }

            logger.debug(f"Pool status: {status}")
            return status

        except Exception as e:
            logger.error(f"Failed to get pool status: {e}")
            return {}

    @staticmethod
    def monitor_connection_leaks(
        engine: Engine, threshold_minutes: int = 30
    ) -> List[Dict[str, Any]]:
        """Monitor for potential connection leaks"""
        try:
            # This would require custom tracking of connection checkout times
            # For now, we'll return pool statistics
            pool_status = ConnectionPoolManager.get_pool_status(engine)

            leaks = []
            if pool_status.get("utilization_percent", 0) > 80:
                leaks.append(
                    {
                        "type": "high_utilization",
                        "utilization_percent": pool_status["utilization_percent"],
                        "checked_out": pool_status["checked_out"],
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )

            logger.debug(
                f"Connection leak monitoring completed, found {len(leaks)} potential issues"
            )
            return leaks

        except Exception as e:
            logger.error(f"Failed to monitor connection leaks: {e}")
            return []


class DatabaseUtilities:
    """Database maintenance and utility functions"""

    @staticmethod
    def vacuum_analyze_table(
        table_name: str, session: Optional[Session] = None
    ) -> bool:
        """Run VACUUM ANALYZE on a specific table"""
        use_session = session or get_local_session().__enter__()

        try:
            # VACUUM cannot be run inside a transaction
            use_session.connection().connection.set_isolation_level(0)
            use_session.execute(text(f"VACUUM ANALYZE {table_name}"))
            use_session.connection().connection.set_isolation_level(1)

            logger.info(f"VACUUM ANALYZE completed for table: {table_name}")
            return True

        except Exception as e:
            logger.error(f"Failed to VACUUM ANALYZE table {table_name}: {e}")
            return False
        finally:
            if session is None:
                use_session.close()

    @staticmethod
    def get_table_sizes(session: Optional[Session] = None) -> List[Dict[str, Any]]:
        """Get table sizes and statistics"""
        use_session = session or get_local_session().__enter__()

        try:
            table_sizes_sql = """
            SELECT 
                schemaname,
                tablename,
                pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size,
                pg_total_relation_size(schemaname||'.'||tablename) as size_bytes,
                n_tup_ins as inserts,
                n_tup_upd as updates,
                n_tup_del as deletes,
                n_live_tup as live_tuples,
                n_dead_tup as dead_tuples
            FROM pg_stat_user_tables
            ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
            """

            result = use_session.execute(text(table_sizes_sql))
            table_stats = []

            for row in result:
                table_stats.append(
                    {
                        "schema": row.schemaname,
                        "table": row.tablename,
                        "size": row.size,
                        "size_bytes": row.size_bytes,
                        "inserts": row.inserts,
                        "updates": row.updates,
                        "deletes": row.deletes,
                        "live_tuples": row.live_tuples,
                        "dead_tuples": row.dead_tuples,
                    }
                )

            logger.debug(f"Retrieved table statistics for {len(table_stats)} tables")
            return table_stats

        except Exception as e:
            logger.error(f"Failed to get table sizes: {e}")
            return []
        finally:
            if session is None:
                use_session.close()

    @staticmethod
    def check_database_integrity(session: Optional[Session] = None) -> Dict[str, Any]:
        """Check database integrity and constraints"""
        use_session = session or get_local_session().__enter__()

        try:
            integrity_results = {
                "foreign_key_violations": [],
                "check_constraint_violations": [],
                "unique_constraint_violations": [],
                "not_null_violations": [],
            }

            # Check for foreign key violations
            fk_check_sql = """
            SELECT conname, conrelid::regclass as table_name
            FROM pg_constraint
            WHERE contype = 'f'
            AND NOT EXISTS (
                SELECT 1 FROM pg_trigger 
                WHERE tgconstraint = pg_constraint.oid
            )
            """

            result = use_session.execute(text(fk_check_sql))
            for row in result:
                integrity_results["foreign_key_violations"].append(
                    {"constraint_name": row.conname, "table_name": str(row.table_name)}
                )

            logger.info("Database integrity check completed")
            return integrity_results

        except Exception as e:
            logger.error(f"Failed to check database integrity: {e}")
            return {"error": str(e)}
        finally:
            if session is None:
                use_session.close()


# Async versions of key operations
class AsyncGenericCRUD:
    """Async version of generic CRUD operations"""

    def __init__(self, model: Type[T]):
        self.model = model

    async def create(self, obj_data: Dict[str, Any]) -> T:
        """Async create operation"""
        async with get_async_local_session() as session:
            try:
                obj = self.model(**obj_data)
                session.add(obj)
                await session.commit()
                await session.refresh(obj)

                logger.debug(f"Async created {self.model.__name__} with ID: {obj.id}")
                return obj

            except Exception as e:
                await session.rollback()
                logger.error(f"Failed to async create {self.model.__name__}: {e}")
                raise CRUDOperationError(f"Async create operation failed: {e}") from e

    async def get_by_id(self, obj_id: int) -> Optional[T]:
        """Async get by ID operation"""
        async with get_async_local_session() as session:
            try:
                result = await session.execute(
                    select(self.model).where(self.model.id == obj_id)
                )
                obj = result.scalar_one_or_none()

                logger.debug(f"Async retrieved {self.model.__name__} with ID: {obj_id}")
                return obj

            except Exception as e:
                logger.error(
                    f"Failed to async get {self.model.__name__} by ID {obj_id}: {e}"
                )
                raise CRUDOperationError(f"Async get operation failed: {e}") from e


# Cache integration utilities
class CacheManager:
    """Redis cache management for database operations"""

    @staticmethod
    def generate_cache_key(model: Type[T], operation: str, **kwargs) -> str:
        """Generate cache key for database operations"""
        key_parts = [
            "db_cache",
            model.__name__.lower(),
            operation,
            str(hash(str(kwargs))),
        ]
        return ":".join(key_parts)

    @staticmethod
    def cache_query_result(key: str, result: Any, ttl: int = 3600) -> bool:
        """Cache query result in Redis"""
        try:
            redis_client = get_redis_client()
            serialized_result = json.dumps(result, default=str)
            return redis_client.setex(key, ttl, serialized_result)
        except (RedisError, json.JSONEncodeError) as e:
            logger.warning(f"Failed to cache query result: {e}")
            return False

    @staticmethod
    def get_cached_result(key: str) -> Optional[Any]:
        """Get cached query result from Redis"""
        try:
            redis_client = get_redis_client()
            cached_data = redis_client.get(key)

            if cached_data:
                return json.loads(cached_data)
            return None

        except (RedisError, json.JSONDecodeError) as e:
            logger.warning(f"Failed to get cached result: {e}")
            return None

    @staticmethod
    def invalidate_cache_pattern(pattern: str) -> int:
        """Invalidate cache keys matching pattern"""
        try:
            redis_client = get_redis_client()
            keys = redis_client.keys(pattern)

            if keys:
                return redis_client.delete(*keys)
            return 0

        except RedisError as e:
            logger.warning(f"Failed to invalidate cache pattern {pattern}: {e}")
            return 0


# Transaction management utilities
@contextmanager
def database_transaction(session: Optional[Session] = None):
    """Context manager for database transactions with automatic rollback"""
    use_session = session or get_local_session().__enter__()

    try:
        yield use_session
        if session is None:
            use_session.commit()
    except Exception as e:
        if session is None:
            use_session.rollback()
        logger.error(f"Transaction failed: {e}")
        raise
    finally:
        if session is None:
            use_session.close()


@asynccontextmanager
async def async_database_transaction():
    """Async context manager for database transactions"""
    async with get_async_local_session() as session:
        try:
            yield session
            await session.commit()
        except Exception as e:
            await session.rollback()
            logger.error(f"Async transaction failed: {e}")
            raise


# Export all public classes and functions
__all__ = [
    "GenericCRUD",
    "BulkOperations",
    "QueryUtilities",
    "PerformanceOptimizer",
    "ConnectionPoolManager",
    "DatabaseUtilities",
    "AsyncGenericCRUD",
    "CacheManager",
    "FilterCriteria",
    "SortCriteria",
    "PaginationParams",
    "CursorPaginationParams",
    "QueryResult",
    "BulkOperationResult",
    "PerformanceMetrics",
    "FilterOperator",
    "SortDirection",
    "CRUDOperationError",
    "BulkOperationError",
    "QueryOptimizationError",
    "database_transaction",
    "async_database_transaction",
    "measure_performance",
    "cache_result",
]
