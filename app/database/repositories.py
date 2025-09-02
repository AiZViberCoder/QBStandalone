"""
Repository pattern implementation for all models.

This module provides a comprehensive repository layer that centralizes database operations
and provides a clean interface for the application layer. It includes base repository
functionality and model-specific repositories with business logic.
"""

import json
import logging
from abc import ABC
from contextlib import asynccontextmanager, contextmanager
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import (
    Any,
    AsyncGenerator,
    Dict,
    Generic,
    List,
    Optional,
    Tuple,
    Type,
    TypeVar,
)

from redis.exceptions import RedisError
from sqlalchemy import and_, asc, desc, func, or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.base import BaseModel
from app.database.connection import (
    cache_delete,
    cache_get,
    cache_set,
    get_async_external_session,
    get_async_local_session,
    get_external_session,
    get_local_session,
    retry_on_database_error,
)
from app.models.client_policies import ClientPolicy
from app.models.external_transactions import ExternalTransaction, ProcessingLog
from app.models.interpreted_rules import InterpretedRule
from app.models.invoice_previews import InvoicePreview, InvoiceStatus
from app.models.policy_templates import PolicyTemplate

# Configure logging
logger = logging.getLogger(__name__)

# Type variable for generic repository
ModelType = TypeVar("ModelType", bound=BaseModel)


class RepositoryError(Exception):
    """Base exception for repository operations"""

    pass


class ValidationError(RepositoryError):
    """Exception for validation errors"""

    pass


class NotFoundError(RepositoryError):
    """Exception for when requested entity is not found"""

    pass


class PaginationParams:
    """Parameters for pagination"""

    def __init__(self, page: int = 1, per_page: int = 20, max_per_page: int = 100):
        self.page = max(1, page)
        self.per_page = min(max(1, per_page), max_per_page)
        self.offset = (self.page - 1) * self.per_page

    def to_dict(self) -> Dict[str, int]:
        return {"page": self.page, "per_page": self.per_page, "offset": self.offset}


class FilterParams:
    """Parameters for filtering queries"""

    def __init__(
        self,
        filters: Optional[Dict[str, Any]] = None,
        search: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_order: str = "asc",
    ):
        self.filters = filters or {}
        self.search = search
        self.sort_by = sort_by
        self.sort_order = sort_order.lower() if sort_order else "asc"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "filters": self.filters,
            "search": self.search,
            "sort_by": self.sort_by,
            "sort_order": self.sort_order,
        }


class QueryResult:
    """Result container for paginated queries"""

    def __init__(self, items: List[Any], total: int, pagination: PaginationParams):
        self.items = items
        self.total = total
        self.pagination = pagination
        self.has_next = (pagination.page * pagination.per_page) < total
        self.has_prev = pagination.page > 1
        self.total_pages = (total + pagination.per_page - 1) // pagination.per_page

    def to_dict(self) -> Dict[str, Any]:
        return {
            "items": [
                item.to_dict() if hasattr(item, "to_dict") else item
                for item in self.items
            ],
            "total": self.total,
            "has_next": self.has_next,
            "has_prev": self.has_prev,
            "total_pages": self.total_pages,
            "pagination": self.pagination.to_dict(),
        }


class BaseRepository(Generic[ModelType], ABC):
    """
    Base repository class providing common CRUD operations.

    This abstract base class provides standard database operations that can be
    inherited by model-specific repositories. It includes session management,
    error handling, caching, and transaction support.
    """

    def __init__(self, model_class: Type[ModelType], use_external_db: bool = False):
        self.model_class = model_class
        self.use_external_db = use_external_db
        self.cache_prefix = f"{model_class.__name__.lower()}"
        self.cache_ttl = 3600  # 1 hour default

    @contextmanager
    def get_session(self):
        """Get database session based on configuration"""
        if self.use_external_db:
            with get_external_session() as session:
                yield session
        else:
            with get_local_session() as session:
                yield session

    def _get_cache_key(self, key: str) -> str:
        """Generate cache key with prefix"""
        return f"{self.cache_prefix}:{key}"

    def _cache_set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in cache"""
        try:
            cache_key = self._get_cache_key(key)
            json_value = json.dumps(value, default=str)
            return cache_set(cache_key, json_value, ttl or self.cache_ttl)
        except (RedisError, TypeError, ValueError) as e:
            logger.warning(f"Cache set failed for key {key}: {e}")
            return False

    def _cache_get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        try:
            cache_key = self._get_cache_key(key)
            cached_value = cache_get(cache_key)
            if cached_value:
                return json.loads(cached_value)
            return None
        except (RedisError, TypeError, ValueError) as e:
            logger.warning(f"Cache get failed for key {key}: {e}")
            return None

    def _cache_delete(self, key: str) -> bool:
        """Delete value from cache"""
        try:
            cache_key = self._get_cache_key(key)
            return cache_delete(cache_key)
        except RedisError as e:
            logger.warning(f"Cache delete failed for key {key}: {e}")
            return False

    def _apply_filters(self, query, filters: FilterParams):
        """Apply filters to query"""
        if not filters.filters:
            return query

        for field, value in filters.filters.items():
            if hasattr(self.model_class, field):
                column = getattr(self.model_class, field)
                if isinstance(value, dict):
                    # Handle complex filters like range, in, etc.
                    if "in" in value:
                        query = query.filter(column.in_(value["in"]))
                    elif "range" in value:
                        range_val = value["range"]
                        if "start" in range_val:
                            query = query.filter(column >= range_val["start"])
                        if "end" in range_val:
                            query = query.filter(column <= range_val["end"])
                    elif "like" in value:
                        query = query.filter(column.like(f"%{value['like']}%"))
                else:
                    query = query.filter(column == value)

        return query

    def _apply_search(self, query, search: str):
        """Apply text search to query - to be overridden by subclasses"""
        return query

    def _apply_sorting(self, query, filters: FilterParams):
        """Apply sorting to query"""
        if not filters.sort_by or not hasattr(self.model_class, filters.sort_by):
            return query

        column = getattr(self.model_class, filters.sort_by)
        if filters.sort_order == "desc":
            return query.order_by(desc(column))
        else:
            return query.order_by(asc(column))

    def create(self, **kwargs) -> ModelType:
        """Create a new entity"""
        try:
            with self.get_session() as session:
                entity = self.model_class(**kwargs)
                session.add(entity)
                session.flush()  # Get the ID without committing
                session.refresh(entity)

                # Cache the new entity
                self._cache_set(f"id:{entity.id}", entity.to_dict())

                logger.info(f"Created {self.model_class.__name__} with ID {entity.id}")
                return entity

        except IntegrityError as e:
            logger.error(f"Integrity error creating {self.model_class.__name__}: {e}")
            raise ValidationError(f"Data integrity violation: {e}")
        except SQLAlchemyError as e:
            logger.error(f"Database error creating {self.model_class.__name__}: {e}")
            raise RepositoryError(f"Failed to create entity: {e}") from e

    def get_by_id(self, entity_id: int) -> Optional[ModelType]:
        """Get entity by ID"""
        # Try cache first
        cached = self._cache_get(f"id:{entity_id}")
        if cached:
            logger.debug(f"Cache hit for {self.model_class.__name__} ID {entity_id}")
            # Note: This returns dict, not model instance. In production,
            # you might want to reconstruct the model instance
            return cached

        try:
            with self.get_session() as session:
                entity = (
                    session.query(self.model_class)
                    .filter(self.model_class.id == entity_id)
                    .first()
                )

                if entity:
                    # Cache the entity
                    self._cache_set(f"id:{entity_id}", entity.to_dict())
                    logger.debug(
                        f"Found {self.model_class.__name__} with ID {entity_id}"
                    )
                else:
                    logger.debug(
                        f"No {self.model_class.__name__} found with ID {entity_id}"
                    )

                return entity

        except SQLAlchemyError as e:
            logger.error(
                f"Database error getting {self.model_class.__name__} by ID {entity_id}: {e}"
            )
            raise RepositoryError(f"Failed to get entity: {e}")

    def get_all(
        self,
        filters: Optional[FilterParams] = None,
        pagination: Optional[PaginationParams] = None,
    ) -> QueryResult:
        """Get all entities with optional filtering and pagination"""
        try:
            with self.get_session() as session:
                query = session.query(self.model_class)

                # Apply filters
                if filters:
                    query = self._apply_filters(query, filters)
                    if filters.search:
                        query = self._apply_search(query, filters.search)
                    query = self._apply_sorting(query, filters)

                # Get total count before pagination
                total = query.count()

                # Apply pagination
                if pagination:
                    query = query.offset(pagination.offset).limit(pagination.per_page)

                entities = query.all()

                logger.debug(
                    f"Retrieved {len(entities)} {self.model_class.__name__} entities"
                )

                return QueryResult(
                    items=entities,
                    total=total,
                    pagination=pagination or PaginationParams(),
                )

        except SQLAlchemyError as e:
            logger.error(f"Database error getting all {self.model_class.__name__}: {e}")
            raise RepositoryError(f"Failed to get entities: {e}")

    def update(self, entity_id: int, **kwargs) -> Optional[ModelType]:
        """Update entity by ID"""
        try:
            with self.get_session() as session:
                entity = (
                    session.query(self.model_class)
                    .filter(self.model_class.id == entity_id)
                    .first()
                )

                if not entity:
                    logger.warning(
                        f"No {self.model_class.__name__} found with ID {entity_id} for update"
                    )
                    return None

                # Update fields
                for key, value in kwargs.items():
                    if hasattr(entity, key):
                        setattr(entity, key, value)

                session.flush()
                session.refresh(entity)

                # Update cache
                self._cache_set(f"id:{entity_id}", entity.to_dict())

                logger.info(f"Updated {self.model_class.__name__} with ID {entity_id}")
                return entity

        except IntegrityError as e:
            logger.error(
                f"Integrity error updating {self.model_class.__name__} ID {entity_id}: {e}"
            )
            raise ValidationError(f"Data integrity violation: {e}")
        except SQLAlchemyError as e:
            logger.error(
                f"Database error updating {self.model_class.__name__} ID {entity_id}: {e}"
            )
            raise RepositoryError(f"Failed to update entity: {e}")

    def delete(self, entity_id: int) -> bool:
        """Delete entity by ID"""
        try:
            with self.get_session() as session:
                entity = (
                    session.query(self.model_class)
                    .filter(self.model_class.id == entity_id)
                    .first()
                )

                if not entity:
                    logger.warning(
                        f"No {self.model_class.__name__} found with ID {entity_id} for deletion"
                    )
                    return False

                session.delete(entity)
                session.flush()

                # Remove from cache
                self._cache_delete(f"id:{entity_id}")

                logger.info(f"Deleted {self.model_class.__name__} with ID {entity_id}")
                return True

        except SQLAlchemyError as e:
            logger.error(
                f"Database error deleting {self.model_class.__name__} ID {entity_id}: {e}"
            )
            raise RepositoryError(f"Failed to delete entity: {e}")

    def bulk_create(self, entities_data: List[Dict[str, Any]]) -> List[ModelType]:
        """Create multiple entities in bulk"""
        try:
            with self.get_session() as session:
                entities = [self.model_class(**data) for data in entities_data]
                session.add_all(entities)
                session.flush()

                # Refresh all entities to get IDs
                for entity in entities:
                    session.refresh(entity)
                    # Cache each entity
                    self._cache_set(f"id:{entity.id}", entity.to_dict())

                logger.info(
                    f"Bulk created {len(entities)} {self.model_class.__name__} entities"
                )
                return entities

        except IntegrityError as e:
            logger.error(
                f"Integrity error in bulk create {self.model_class.__name__}: {e}"
            )
            raise ValidationError(f"Data integrity violation: {e}") from e
        except SQLAlchemyError as e:
            logger.error(
                f"Database error in bulk create {self.model_class.__name__}: {e}"
            )
            raise RepositoryError(f"Failed to bulk create entities: {e}")

    def bulk_update(self, updates: List[Dict[str, Any]]) -> int:
        """Update multiple entities in bulk"""
        try:
            with self.get_session() as session:
                updated_count = 0

                for update_data in updates:
                    entity_id = update_data.pop("id", None)
                    if not entity_id:
                        continue

                    result = (
                        session.query(self.model_class)
                        .filter(self.model_class.id == entity_id)
                        .update(update_data)
                    )

                    if result:
                        updated_count += result
                        # Remove from cache to force refresh
                        self._cache_delete(f"id:{entity_id}")

                session.flush()

                logger.info(
                    f"Bulk updated {updated_count} {self.model_class.__name__} entities"
                )
                return updated_count

        except IntegrityError as e:
            logger.error(
                f"Integrity error in bulk update {self.model_class.__name__}: {e}"
            )
            raise ValidationError(f"Data integrity violation: {e}")
        except SQLAlchemyError as e:
            logger.error(
                f"Database error in bulk update {self.model_class.__name__}: {e}"
            )
            raise RepositoryError(f"Failed to bulk update entities: {e}")

    def bulk_delete(self, entity_ids: List[int]) -> int:
        """Delete multiple entities in bulk"""
        try:
            with self.get_session() as session:
                deleted_count = (
                    session.query(self.model_class)
                    .filter(self.model_class.id.in_(entity_ids))
                    .delete(synchronize_session=False)
                )

                session.flush()

                # Remove from cache
                for entity_id in entity_ids:
                    self._cache_delete(f"id:{entity_id}")

                logger.info(
                    f"Bulk deleted {deleted_count} {self.model_class.__name__} entities"
                )
                return deleted_count

        except SQLAlchemyError as e:
            logger.error(
                f"Database error in bulk delete {self.model_class.__name__}: {e}"
            )
            raise RepositoryError(f"Failed to bulk delete entities: {e}")

    def count(self, filters: Optional[FilterParams] = None) -> int:
        """Count entities with optional filtering"""
        try:
            with self.get_session() as session:
                query = session.query(self.model_class)

                if filters:
                    query = self._apply_filters(query, filters)
                    if filters.search:
                        query = self._apply_search(query, filters.search)

                count = query.count()
                logger.debug(f"Counted {count} {self.model_class.__name__} entities")
                return count

        except SQLAlchemyError as e:
            logger.error(f"Database error counting {self.model_class.__name__}: {e}")
            raise RepositoryError(f"Failed to count entities: {e}")

    def exists(self, entity_id: int) -> bool:
        """Check if entity exists by ID"""
        try:
            with self.get_session() as session:
                exists = session.query(
                    session.query(self.model_class)
                    .filter(self.model_class.id == entity_id)
                    .exists()
                ).scalar()

                logger.debug(
                    f"{self.model_class.__name__} ID {entity_id} exists: {exists}"
                )
                return exists

        except SQLAlchemyError as e:
            logger.error(
                f"Database error checking existence of {self.model_class.__name__} ID {entity_id}: {e}"
            )
            raise RepositoryError(f"Failed to check entity existence: {e}")


class ClientPolicyRepository(BaseRepository[ClientPolicy]):
    """Repository for ClientPolicy model with business logic"""

    def __init__(self):
        super().__init__(ClientPolicy)
        self.cache_ttl = 1800  # 30 minutes for policies

    def _apply_search(self, query, search: str):
        """Apply text search to policy text and client_id"""
        search_term = f"%{search}%"
        return query.filter(
            or_(
                ClientPolicy.client_id.like(search_term),
                ClientPolicy.policy_text.like(search_term),
            )
        )

    def get_by_client_id(self, client_id: str) -> Optional[ClientPolicy]:
        """Get policy by client ID"""
        # Try cache first
        cached = self._cache_get(f"client:{client_id}")
        if cached:
            return cached

        try:
            with self.get_session() as session:
                policy = (
                    session.query(ClientPolicy)
                    .filter(ClientPolicy.client_id == client_id)
                    .first()
                )

                if policy:
                    self._cache_set(f"client:{client_id}", policy.to_dict())

                return policy

        except SQLAlchemyError as e:
            logger.error(f"Database error getting policy for client {client_id}: {e}")
            raise RepositoryError(f"Failed to get policy: {e}")

    def get_active_policy_for_client(self, client_id: str) -> Optional[ClientPolicy]:
        """Get active policy for client"""
        try:
            with self.get_session() as session:
                policy = (
                    session.query(ClientPolicy)
                    .filter(
                        and_(
                            ClientPolicy.client_id == client_id,
                            ClientPolicy.active == True,
                        )
                    )
                    .first()
                )

                return policy

        except SQLAlchemyError as e:
            logger.error(
                f"Database error getting active policy for client {client_id}: {e}"
            )
            raise RepositoryError(f"Failed to get active policy: {e}")

    def get_policy_versions_for_client(self, client_id: str) -> List[ClientPolicy]:
        """Get all policy versions for client"""
        try:
            with self.get_session() as session:
                policies = (
                    session.query(ClientPolicy)
                    .filter(ClientPolicy.client_id == client_id)
                    .order_by(desc(ClientPolicy.version))
                    .all()
                )

                return policies

        except SQLAlchemyError as e:
            logger.error(
                f"Database error getting policy versions for client {client_id}: {e}"
            )
            raise RepositoryError(f"Failed to get policy versions: {e}")

    def create_new_version(
        self, client_id: str, policy_text: str, factors_json: Dict[str, Any]
    ) -> ClientPolicy:
        """Create a new version of a policy"""
        try:
            with self.get_session() as session:
                # Get current policy to determine next version
                current_policy = (
                    session.query(ClientPolicy)
                    .filter(ClientPolicy.client_id == client_id)
                    .order_by(desc(ClientPolicy.version))
                    .first()
                )

                next_version = (current_policy.version + 1) if current_policy else 1

                # Deactivate current policy if it exists
                if current_policy and current_policy.active:
                    current_policy.deactivate()

                # Create new policy version
                new_policy = ClientPolicy(
                    client_id=client_id,
                    policy_text=policy_text,
                    factors_json=factors_json,
                    version=next_version,
                    active=True,
                )

                session.add(new_policy)
                session.flush()
                session.refresh(new_policy)

                # Update cache
                self._cache_delete(f"client:{client_id}")
                self._cache_set(f"id:{new_policy.id}", new_policy.to_dict())

                logger.info(
                    f"Created new policy version {next_version} for client {client_id}"
                )
                return new_policy

        except SQLAlchemyError as e:
            logger.error(
                f"Database error creating new policy version for client {client_id}: {e}"
            )
            raise RepositoryError(f"Failed to create new policy version: {e}")

    def activate_policy(self, policy_id: int) -> bool:
        """Activate a policy and deactivate others for the same client"""
        try:
            with self.get_session() as session:
                policy = (
                    session.query(ClientPolicy)
                    .filter(ClientPolicy.id == policy_id)
                    .first()
                )

                if not policy:
                    return False

                # Deactivate all other policies for this client
                session.query(ClientPolicy).filter(
                    and_(
                        ClientPolicy.client_id == policy.client_id,
                        ClientPolicy.id != policy_id,
                    )
                ).update({"active": False})

                # Activate the target policy
                policy.activate()
                session.flush()

                # Clear cache for this client
                self._cache_delete(f"client:{policy.client_id}")
                self._cache_set(f"id:{policy_id}", policy.to_dict())

                logger.info(
                    f"Activated policy {policy_id} for client {policy.client_id}"
                )
                return True

        except SQLAlchemyError as e:
            logger.error(f"Database error activating policy {policy_id}: {e}")
            raise RepositoryError(f"Failed to activate policy: {e}")

    def deactivate_policy(self, policy_id: int) -> bool:
        """Deactivate a policy"""
        try:
            with self.get_session() as session:
                policy = (
                    session.query(ClientPolicy)
                    .filter(ClientPolicy.id == policy_id)
                    .first()
                )

                if not policy:
                    return False

                policy.deactivate()
                session.flush()

                # Update cache
                self._cache_delete(f"client:{policy.client_id}")
                self._cache_set(f"id:{policy_id}", policy.to_dict())

                logger.info(
                    f"Deactivated policy {policy_id} for client {policy.client_id}"
                )
                return True

        except SQLAlchemyError as e:
            logger.error(f"Database error deactivating policy {policy_id}: {e}")
            raise RepositoryError(f"Failed to deactivate policy: {e}")

    def get_policies_needing_interpretation(self) -> List[ClientPolicy]:
        """Get policies that need rule interpretation"""
        try:
            with self.get_session() as session:
                # Get active policies that don't have validated interpreted rules
                policies = (
                    session.query(ClientPolicy)
                    .options(
                        joinedload(ClientPolicy.interpreted_rules)
                    )  # Eager load interpreted rules
                    .filter(ClientPolicy.active == True)
                    .all()
                )

                # Filter policies that need interpretation
                needing_interpretation = []
                for policy in policies:
                    if not policy.has_valid_interpreted_rules():
                        needing_interpretation.append(policy)

                logger.info(
                    f"Found {len(needing_interpretation)} policies needing interpretation"
                )
                return needing_interpretation

        except SQLAlchemyError as e:
            logger.error(f"Database error getting policies needing interpretation: {e}")
            raise RepositoryError(f"Failed to get policies needing interpretation: {e}")

    @retry_on_database_error(max_retries=3)
    async def get_active_policies_for_clients_async(
        self, client_ids: List[str]
    ) -> Dict[str, ClientPolicy]:
        """Get active policies for multiple clients efficiently"""
        try:
            async with get_async_local_session() as session:
                query = session.query(ClientPolicy).filter(
                    and_(
                        ClientPolicy.client_id.in_(client_ids),
                        ClientPolicy.active == True,
                    )
                )

                policies = await query.all()

                # Create mapping of client_id to policy
                client_policies = {policy.client_id: policy for policy in policies}

                logger.debug(
                    f"Retrieved active policies for {len(client_policies)} clients"
                )
                return client_policies

        except SQLAlchemyError as e:
            logger.error(f"Error getting active policies for clients: {e}")
            raise RepositoryError(f"Failed to get active policies for clients: {e}")


class InterpretedRuleRepository(BaseRepository[InterpretedRule]):
    """Repository for InterpretedRule model with business logic"""

    def __init__(self):
        super().__init__(InterpretedRule)
        self.cache_ttl = 1800  # 30 minutes for rules

    def _apply_search(self, query, search: str):
        """Apply text search to client_id and validation_status"""
        search_term = f"%{search}%"
        return query.filter(
            or_(
                InterpretedRule.client_id.like(search_term),
                InterpretedRule.validation_status.like(search_term),
            )
        )

    def get_latest_for_client(self, client_id: str) -> Optional[InterpretedRule]:
        """Get latest interpreted rule for client"""
        try:
            with self.get_session() as session:
                rule = (
                    session.query(InterpretedRule)
                    .filter(InterpretedRule.client_id == client_id)
                    .order_by(
                        desc(InterpretedRule.policy_version),
                        desc(InterpretedRule.last_interpreted),
                    )
                    .first()
                )

                return rule

        except SQLAlchemyError as e:
            logger.error(
                f"Database error getting latest rule for client {client_id}: {e}"
            )
            raise RepositoryError(f"Failed to get latest rule: {e}")

    def get_validated_rules_for_client(
        self, client_id: str
    ) -> Optional[InterpretedRule]:
        """Get latest validated rule for client"""
        try:
            with self.get_session() as session:
                rule = (
                    session.query(InterpretedRule)
                    .filter(
                        and_(
                            InterpretedRule.client_id == client_id,
                            InterpretedRule.validation_status == "validated",
                        )
                    )
                    .order_by(
                        desc(InterpretedRule.policy_version),
                        desc(InterpretedRule.last_interpreted),
                    )
                    .first()
                )

                return rule

        except SQLAlchemyError as e:
            logger.error(
                f"Database error getting validated rule for client {client_id}: {e}"
            )
            raise RepositoryError(f"Failed to get validated rule: {e}")

    def get_rules_by_policy_version(
        self, client_id: str, policy_version: int
    ) -> List[InterpretedRule]:
        """Get rules for specific policy version"""
        try:
            with self.get_session() as session:
                rules = (
                    session.query(InterpretedRule)
                    .filter(
                        and_(
                            InterpretedRule.client_id == client_id,
                            InterpretedRule.policy_version == policy_version,
                        )
                    )
                    .order_by(desc(InterpretedRule.last_interpreted))
                    .all()
                )

                return rules

        except SQLAlchemyError as e:
            logger.error(
                f"Database error getting rules for client {client_id} version {policy_version}: {e}"
            )
            raise RepositoryError(f"Failed to get rules by policy version: {e}")

    def get_pending_validation(self) -> List[InterpretedRule]:
        """Get all rules pending validation"""
        try:
            with self.get_session() as session:
                rules = (
                    session.query(InterpretedRule)
                    .filter(InterpretedRule.validation_status == "pending")
                    .order_by(InterpretedRule.last_interpreted.asc())
                    .all()
                )

                return rules

        except SQLAlchemyError as e:
            logger.error(f"Database error getting pending validation rules: {e}")
            raise RepositoryError(f"Failed to get pending validation rules: {e}")

    def get_low_confidence_rules(self, threshold: float = 0.7) -> List[InterpretedRule]:
        """Get rules with low confidence scores"""
        try:
            with self.get_session() as session:
                rules = (
                    session.query(InterpretedRule)
                    .filter(InterpretedRule.confidence_score < threshold)
                    .order_by(InterpretedRule.confidence_score.asc())
                    .all()
                )

                return rules

        except SQLAlchemyError as e:
            logger.error(f"Database error getting low confidence rules: {e}")
            raise RepositoryError(f"Failed to get low confidence rules: {e}")

    @retry_on_database_error(max_retries=3)
    async def get_validated_rules_for_clients_async(
        self, client_ids: List[str]
    ) -> Dict[str, InterpretedRule]:
        """Get validated rules for multiple clients efficiently"""
        try:
            async with get_async_local_session() as session:
                query = (
                    session.query(InterpretedRule)
                    .options(
                        joinedload(InterpretedRule.client_policy)
                    )  # Eager load client policy
                    .filter(
                        and_(
                            InterpretedRule.client_id.in_(client_ids),
                            InterpretedRule.validation_status == "validated",
                        )
                    )
                    .order_by(
                        InterpretedRule.client_id,
                        InterpretedRule.policy_version.desc(),
                        InterpretedRule.last_interpreted.desc(),
                    )
                )

                rules = await query.all()

                # Group by client_id and take the latest for each
                client_rules = {}
                for rule in rules:
                    if rule.client_id not in client_rules:
                        client_rules[rule.client_id] = rule

                logger.debug(
                    f"Retrieved validated rules for {len(client_rules)} clients"
                )
                return client_rules

        except SQLAlchemyError as e:
            logger.error(f"Error getting validated rules for clients: {e}")
            raise RepositoryError(f"Failed to get validated rules for clients: {e}")

    def create_interpreted_rule(
        self,
        client_id: str,
        policy_version: int,
        parsed_rules: Dict[str, Any],
        confidence_score: float,
    ) -> InterpretedRule:
        """Create new interpreted rule"""
        try:
            with self.get_session() as session:
                rule = InterpretedRule(
                    client_id=client_id,
                    policy_version=policy_version,
                    parsed_rules=parsed_rules,
                    confidence_score=Decimal(str(confidence_score)),
                    validation_status="pending",
                )

                session.add(rule)
                session.flush()
                session.refresh(rule)

                # Cache the rule
                self._cache_set(f"id:{rule.id}", rule.to_dict())

                logger.info(
                    f"Created interpreted rule for client {client_id} version {policy_version}"
                )
                return rule

        except SQLAlchemyError as e:
            logger.error(f"Database error creating interpreted rule: {e}")
            raise RepositoryError(f"Failed to create interpreted rule: {e}")

    def validate_rule(self, rule_id: int, is_valid: bool) -> bool:
        """Validate or reject an interpreted rule"""
        try:
            with self.get_session() as session:
                rule = (
                    session.query(InterpretedRule)
                    .filter(InterpretedRule.id == rule_id)
                    .first()
                )

                if not rule:
                    return False

                if is_valid:
                    rule.mark_as_validated()
                else:
                    rule.mark_as_failed()

                session.flush()

                # Update cache
                self._cache_set(f"id:{rule_id}", rule.to_dict())

                status = "validated" if is_valid else "failed"
                logger.info(f"Marked rule {rule_id} as {status}")
                return True

        except SQLAlchemyError as e:
            logger.error(f"Database error validating rule {rule_id}: {e}")
            raise RepositoryError(f"Failed to validate rule: {e}")

    def update_confidence_score(self, rule_id: int, new_score: float) -> bool:
        """Update confidence score for a rule"""
        try:
            with self.get_session() as session:
                rule = (
                    session.query(InterpretedRule)
                    .filter(InterpretedRule.id == rule_id)
                    .first()
                )

                if not rule:
                    return False

                rule.update_confidence_score(new_score)
                session.flush()

                # Update cache
                self._cache_set(f"id:{rule_id}", rule.to_dict())

                logger.info(
                    f"Updated confidence score for rule {rule_id} to {new_score}"
                )
                return True

        except (SQLAlchemyError, ValueError) as e:
            logger.error(f"Error updating confidence score for rule {rule_id}: {e}")
            raise RepositoryError(f"Failed to update confidence score: {e}")


class PolicyTemplateRepository(BaseRepository[PolicyTemplate]):
    """Repository for PolicyTemplate model with business logic"""

    def __init__(self):
        super().__init__(PolicyTemplate)
        self.cache_ttl = 3600  # 1 hour for templates

    def _apply_search(self, query, search: str):
        """Apply text search to template fields"""
        search_term = f"%{search}%"
        return query.filter(
            or_(
                PolicyTemplate.template_id.like(search_term),
                PolicyTemplate.policy_text.like(search_term),
                PolicyTemplate.description.like(search_term),
                PolicyTemplate.category.like(search_term),
            )
        )

    def get_by_template_id(self, template_id: str) -> Optional[PolicyTemplate]:
        """Get template by template_id"""
        # Try cache first
        cached = self._cache_get(f"template:{template_id}")
        if cached:
            return cached

        try:
            with self.get_session() as session:
                template = (
                    session.query(PolicyTemplate)
                    .filter(PolicyTemplate.template_id == template_id)
                    .first()
                )

                if template:
                    self._cache_set(f"template:{template_id}", template.to_dict())

                return template

        except SQLAlchemyError as e:
            logger.error(f"Database error getting template {template_id}: {e}")
            raise RepositoryError(f"Failed to get template: {e}")

    def get_by_category(self, category: str) -> List[PolicyTemplate]:
        """Get templates by category"""
        try:
            with self.get_session() as session:
                templates = (
                    session.query(PolicyTemplate)
                    .filter(PolicyTemplate.category == category)
                    .order_by(PolicyTemplate.template_id)
                    .all()
                )

                return templates

        except SQLAlchemyError as e:
            logger.error(
                f"Database error getting templates by category {category}: {e}"
            )
            raise RepositoryError(f"Failed to get templates by category: {e}")

    def get_all_categories(self) -> List[str]:
        """Get all unique categories"""
        try:
            with self.get_session() as session:
                result = (
                    session.query(PolicyTemplate.category)
                    .distinct()
                    .filter(PolicyTemplate.category.isnot(None))
                    .all()
                )

                categories = [row[0] for row in result]
                return sorted(categories)

        except SQLAlchemyError as e:
            logger.error(f"Database error getting template categories: {e}")
            raise RepositoryError(f"Failed to get template categories: {e}")

    def create_template(
        self,
        template_id: str,
        policy_text: str,
        factors_json: Dict[str, Any],
        description: str = None,
        category: str = None,
    ) -> PolicyTemplate:
        """Create new policy template"""
        try:
            with self.get_session() as session:
                template = PolicyTemplate(
                    template_id=template_id,
                    policy_text=policy_text,
                    factors_json=factors_json,
                    description=description,
                    category=category,
                )

                session.add(template)
                session.flush()
                session.refresh(template)

                # Cache the template
                self._cache_set(f"template:{template_id}", template.to_dict())
                self._cache_set(f"id:{template.id}", template.to_dict())

                logger.info(f"Created policy template {template_id}")
                return template

        except IntegrityError as e:
            logger.error(f"Template {template_id} already exists: {e}")
            raise ValidationError(f"Template {template_id} already exists")
        except SQLAlchemyError as e:
            logger.error(f"Database error creating template {template_id}: {e}")
            raise RepositoryError(f"Failed to create template: {e}") from e

    def update_template(self, template_id: str, **kwargs) -> Optional[PolicyTemplate]:
        """Update template by template_id"""
        try:
            with self.get_session() as session:
                template = (
                    session.query(PolicyTemplate)
                    .filter(PolicyTemplate.template_id == template_id)
                    .first()
                )

                if not template:
                    return None

                # Update fields
                for key, value in kwargs.items():
                    if hasattr(template, key):
                        setattr(template, key, value)

                session.flush()
                session.refresh(template)

                # Update cache
                self._cache_set(f"template:{template_id}", template.to_dict())
                self._cache_set(f"id:{template.id}", template.to_dict())

                logger.info(f"Updated policy template {template_id}")
                return template

        except SQLAlchemyError as e:
            logger.error(f"Database error updating template {template_id}: {e}")
            raise RepositoryError(f"Failed to update template: {e}")

    def delete_template(self, template_id: str) -> bool:
        """Delete template by template_id"""
        try:
            with self.get_session() as session:
                template = (
                    session.query(PolicyTemplate)
                    .filter(PolicyTemplate.template_id == template_id)
                    .first()
                )

                if not template:
                    return False

                session.delete(template)
                session.flush()

                # Remove from cache
                self._cache_delete(f"template:{template_id}")
                self._cache_delete(f"id:{template.id}")

                logger.info(f"Deleted policy template {template_id}")
                return True

        except SQLAlchemyError as e:
            logger.error(f"Database error deleting template {template_id}: {e}")
            raise RepositoryError(f"Failed to delete template: {e}")

    def validate_template_structure(self, template_id: str) -> bool:
        """Validate template factors structure"""
        template = self.get_by_template_id(template_id)
        if not template:
            return False

        return template.validate_factors_structure()


class ExternalTransactionRepository(BaseRepository[ExternalTransaction]):
    """Repository for ExternalTransaction model with async batch processing support"""

    def __init__(self):
        super().__init__(ExternalTransaction, use_external_db=True)
        self.cache_ttl = 300  # 5 minutes for transaction data

    def _apply_search(self, query, search: str):
        """Apply text search to transaction fields"""
        search_term = f"%{search}%"
        return query.filter(
            or_(
                ExternalTransaction.transaction_id.like(search_term),
                ExternalTransaction.client_id.like(search_term),
                ExternalTransaction.description.like(search_term),
                ExternalTransaction.reference_number.like(search_term),
            )
        )

    @asynccontextmanager
    async def get_async_session(self):
        """Get async database session for external database"""
        async with get_async_external_session() as session:
            yield session

    @retry_on_database_error(max_retries=3)
    async def get_unprocessed_transactions_async(
        self, client_id: Optional[str] = None, limit: Optional[int] = None
    ) -> List[ExternalTransaction]:
        """Get unprocessed transactions ready for billing"""
        try:
            async with self.get_async_session() as session:
                query = session.query(ExternalTransaction).filter(
                    and_(
                        ExternalTransaction.status == "completed",
                        ExternalTransaction.processed == False,
                    )
                )

                if client_id:
                    query = query.filter(ExternalTransaction.client_id == client_id)

                query = query.order_by(ExternalTransaction.transaction_date.asc())

                if limit:
                    query = query.limit(limit)

                result = await query.all()
                logger.info(
                    f"Retrieved {len(result)} unprocessed transactions for client {client_id or 'all'}"
                )
                return result

        except SQLAlchemyError as e:
            logger.error(f"Error getting unprocessed transactions: {e}")
            raise RepositoryError(f"Failed to get unprocessed transactions: {e}")

    @retry_on_database_error(max_retries=3)
    async def get_billable_transactions_batch_async(
        self, batch_size: int, offset: int = 0
    ) -> List[ExternalTransaction]:
        """Get billable transactions in batches for processing"""
        try:
            async with self.get_async_session() as session:
                query = (
                    session.query(ExternalTransaction)
                    .filter(
                        and_(
                            ExternalTransaction.status == "completed",
                            ExternalTransaction.processed == False,
                        )
                    )
                    .order_by(
                        ExternalTransaction.client_id,
                        ExternalTransaction.transaction_date.asc(),
                    )
                    .offset(offset)
                    .limit(batch_size)
                )

                result = await query.all()
                logger.debug(
                    f"Retrieved batch of {len(result)} transactions (offset: {offset}, limit: {batch_size})"
                )
                return result

        except SQLAlchemyError as e:
            logger.error(f"Error getting transaction batch: {e}")
            raise RepositoryError(f"Failed to get transaction batch: {e}")

    async def stream_unprocessed_transactions(
        self, batch_size: int = 100, client_id: Optional[str] = None
    ) -> AsyncGenerator[List[ExternalTransaction], None]:
        """Stream unprocessed transactions in batches"""
        offset = 0
        while True:
            try:
                async with self.get_async_session() as session:
                    query = session.query(ExternalTransaction).filter(
                        and_(
                            ExternalTransaction.status == "completed",
                            ExternalTransaction.processed == False,
                        )
                    )

                    if client_id:
                        query = query.filter(ExternalTransaction.client_id == client_id)

                    query = (
                        query.order_by(
                            ExternalTransaction.client_id,
                            ExternalTransaction.transaction_date.asc(),
                        )
                        .offset(offset)
                        .limit(batch_size)
                    )

                    batch = await query.all()

                    if not batch:
                        break

                    logger.debug(
                        f"Streaming batch of {len(batch)} transactions (offset: {offset})"
                    )
                    yield batch

                    offset += batch_size

                    # If we got fewer than batch_size, we're done
                    if len(batch) < batch_size:
                        break

            except SQLAlchemyError as e:
                logger.error(f"Error streaming transactions: {e}")
                raise RepositoryError(f"Failed to stream transactions: {e}")

    @retry_on_database_error(max_retries=3)
    async def mark_transactions_processed_async(
        self, transaction_ids: List[str], invoice_ids: List[str]
    ) -> int:
        """Mark transactions as processed with associated invoice IDs"""
        try:
            async with self.get_async_session() as session:
                # Note: External database is read-only, so this would typically
                # be handled by updating a local tracking table or sending to external system
                # For now, we'll log the operation
                logger.info(
                    f"Would mark {len(transaction_ids)} transactions as processed"
                )
                logger.debug(f"Transaction IDs: {transaction_ids}")
                logger.debug(f"Invoice IDs: {invoice_ids}")

                # In a real implementation, this might update a local tracking table
                # or send updates to the external system via API
                return len(transaction_ids)

        except SQLAlchemyError as e:
            logger.error(f"Error marking transactions as processed: {e}")
            raise RepositoryError(f"Failed to mark transactions as processed: {e}")

    @retry_on_database_error(max_retries=3)
    async def get_processing_statistics_async(
        self,
        client_id: Optional[str] = None,
        date_range: Optional[Tuple[date, date]] = None,
    ) -> Dict[str, Any]:
        """Get processing statistics for transactions"""
        try:
            async with self.get_async_session() as session:
                query = session.query(
                    func.count(ExternalTransaction.id).label("total_count"),
                    func.count(ExternalTransaction.id)
                    .filter(ExternalTransaction.processed == True)
                    .label("processed_count"),
                    func.count(ExternalTransaction.id)
                    .filter(
                        and_(
                            ExternalTransaction.status == "completed",
                            ExternalTransaction.processed == False,
                        )
                    )
                    .label("unprocessed_count"),
                    func.sum(ExternalTransaction.amount).label("total_amount"),
                    func.sum(ExternalTransaction.amount)
                    .filter(ExternalTransaction.processed == True)
                    .label("processed_amount"),
                )

                if client_id:
                    query = query.filter(ExternalTransaction.client_id == client_id)

                if date_range:
                    start_date, end_date = date_range
                    query = query.filter(
                        and_(
                            ExternalTransaction.transaction_date >= start_date,
                            ExternalTransaction.transaction_date <= end_date,
                        )
                    )

                result = await query.first()

                stats = {
                    "total_transactions": result.total_count or 0,
                    "processed_transactions": result.processed_count or 0,
                    "unprocessed_transactions": result.unprocessed_count or 0,
                    "total_amount": float(result.total_amount or 0),
                    "processed_amount": float(result.processed_amount or 0),
                    "processing_rate": (
                        result.processed_count / result.total_count * 100
                    )
                    if result.total_count
                    else 0,
                }

                logger.debug(f"Processing statistics: {stats}")
                return stats

        except SQLAlchemyError as e:
            logger.error(f"Error getting processing statistics: {e}")
            raise RepositoryError(f"Failed to get processing statistics: {e}")

    @retry_on_database_error(max_retries=3)
    async def count_unprocessed_transactions_async(
        self, client_id: Optional[str] = None
    ) -> int:
        """Count unprocessed transactions"""
        try:
            async with self.get_async_session() as session:
                query = session.query(func.count(ExternalTransaction.id)).filter(
                    and_(
                        ExternalTransaction.status == "completed",
                        ExternalTransaction.processed == False,
                    )
                )

                if client_id:
                    query = query.filter(ExternalTransaction.client_id == client_id)

                count = await query.scalar()
                logger.debug(f"Unprocessed transaction count: {count}")
                return count or 0

        except SQLAlchemyError as e:
            logger.error(f"Error counting unprocessed transactions: {e}")
            raise RepositoryError(f"Failed to count unprocessed transactions: {e}")


class ProcessingLogRepository(BaseRepository[ProcessingLog]):
    """Repository for ProcessingLog model with async processing support"""

    def __init__(self):
        super().__init__(ProcessingLog, use_external_db=True)
        self.cache_ttl = 600  # 10 minutes for processing logs

    def _apply_search(self, query, search: str):
        """Apply text search to processing log fields"""
        search_term = f"%{search}%"
        return query.filter(
            or_(
                ProcessingLog.transaction_id.like(search_term),
                ProcessingLog.client_id.like(search_term),
                ProcessingLog.processing_status.like(search_term),
                ProcessingLog.error_message.like(search_term),
            )
        )

    @asynccontextmanager
    async def get_async_session(self):
        """Get async database session for external database"""
        async with get_async_external_session() as session:
            yield session

    @retry_on_database_error(max_retries=3)
    async def create_processing_log_async(
        self,
        transaction_id: str,
        client_id: str,
        status: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> ProcessingLog:
        """Create a new processing log entry"""
        try:
            async with self.get_async_session() as session:
                log_entry = ProcessingLog(
                    transaction_id=transaction_id,
                    client_id=client_id,
                    processing_status=status,
                    processing_details=details or {},
                )

                session.add(log_entry)
                await session.flush()
                await session.refresh(log_entry)

                logger.info(
                    f"Created processing log for transaction {transaction_id} with status {status}"
                )
                return log_entry

        except SQLAlchemyError as e:
            logger.error(f"Error creating processing log: {e}")
            raise RepositoryError(f"Failed to create processing log: {e}")

    @retry_on_database_error(max_retries=3)
    async def update_processing_status_async(
        self,
        log_id: int,
        status: str,
        duration: Optional[Decimal] = None,
        error_message: Optional[str] = None,
    ) -> bool:
        """Update processing status and details"""
        try:
            async with self.get_async_session() as session:
                log_entry = (
                    await session.query(ProcessingLog)
                    .filter(ProcessingLog.id == log_id)
                    .first()
                )

                if not log_entry:
                    logger.warning(f"Processing log {log_id} not found for update")
                    return False

                log_entry.processing_status = status
                if duration is not None:
                    log_entry.processing_duration = duration
                if error_message is not None:
                    log_entry.error_message = error_message

                await session.flush()

                logger.info(f"Updated processing log {log_id} to status {status}")
                return True

        except SQLAlchemyError as e:
            logger.error(f"Error updating processing log {log_id}: {e}")
            raise RepositoryError(f"Failed to update processing log: {e}")

    @retry_on_database_error(max_retries=3)
    async def get_failed_processing_logs_async(
        self, max_attempts: int = 3
    ) -> List[ProcessingLog]:
        """Get processing logs that failed and are candidates for retry"""
        try:
            async with self.get_async_session() as session:
                query = (
                    session.query(ProcessingLog)
                    .filter(
                        and_(
                            ProcessingLog.processing_status == "failed",
                            ProcessingLog.attempt_number < max_attempts,
                        )
                    )
                    .order_by(ProcessingLog.processed_date.asc())
                )

                result = await query.all()
                logger.info(f"Found {len(result)} failed processing logs for retry")
                return result

        except SQLAlchemyError as e:
            logger.error(f"Error getting failed processing logs: {e}")
            raise RepositoryError(f"Failed to get failed processing logs: {e}")

    @retry_on_database_error(max_retries=3)
    async def get_processing_statistics_async(self) -> Dict[str, Any]:
        """Get processing performance statistics"""
        try:
            async with self.get_async_session() as session:
                # Get status counts
                status_query = session.query(
                    ProcessingLog.processing_status,
                    func.count(ProcessingLog.id).label("count"),
                ).group_by(ProcessingLog.processing_status)

                status_results = await status_query.all()

                # Get performance metrics
                perf_query = session.query(
                    func.avg(ProcessingLog.processing_duration).label("avg_duration"),
                    func.min(ProcessingLog.processing_duration).label("min_duration"),
                    func.max(ProcessingLog.processing_duration).label("max_duration"),
                    func.count(ProcessingLog.id).label("total_processed"),
                ).filter(ProcessingLog.processing_duration.isnot(None))

                perf_result = await perf_query.first()

                # Get recent activity (last 24 hours)
                recent_cutoff = datetime.utcnow() - timedelta(hours=24)
                recent_query = session.query(
                    func.count(ProcessingLog.id).label("recent_count")
                ).filter(ProcessingLog.processed_date >= recent_cutoff)

                recent_result = await recent_query.first()

                stats = {
                    "status_counts": {
                        row.processing_status: row.count for row in status_results
                    },
                    "performance": {
                        "avg_duration_seconds": float(perf_result.avg_duration or 0),
                        "min_duration_seconds": float(perf_result.min_duration or 0),
                        "max_duration_seconds": float(perf_result.max_duration or 0),
                        "total_processed": perf_result.total_processed or 0,
                    },
                    "recent_activity": {
                        "last_24h_count": recent_result.recent_count or 0
                    },
                }

                logger.debug(f"Processing statistics: {stats}")
                return stats

        except SQLAlchemyError as e:
            logger.error(f"Error getting processing statistics: {e}")
            raise RepositoryError(f"Failed to get processing statistics: {e}") from e


class InvoicePreviewRepository(BaseRepository[InvoicePreview]):
    """Repository for InvoicePreview model with async support"""

    def __init__(self):
        super().__init__(InvoicePreview)
        self.cache_ttl = 1800  # 30 minutes for invoice previews

    def _apply_search(self, query, search: str):
        """Apply text search to invoice preview fields"""
        search_term = f"%{search}%"
        return query.filter(
            or_(
                InvoicePreview.client_id.like(search_term),
                InvoicePreview.invoice_number.like(search_term),
                InvoicePreview.notes.like(search_term),
            )
        )

    @asynccontextmanager
    async def get_async_session(self):
        """Get async database session for local database"""
        async with get_async_local_session() as session:
            yield session

    @retry_on_database_error(max_retries=3)
    async def create_preview_from_calculation_async(
        self,
        calculation_result: Dict[str, Any],
        client_id: str,
        policy_id: int,
        rule_id: int,
    ) -> InvoicePreview:
        """Create invoice preview from calculation result"""
        try:
            async with self.get_async_session() as session:
                # Generate invoice number
                invoice_number = await self._generate_invoice_number_async(
                    session, client_id
                )

                # Create invoice preview
                preview = InvoicePreview(
                    client_id=client_id,
                    policy_id=policy_id,
                    interpreted_rule_id=rule_id,
                    invoice_number=invoice_number,
                    invoice_date=date.today(),
                    due_date=date.today() + timedelta(days=30),  # Default 30 days
                    status=InvoiceStatus.DRAFT,
                    line_items=calculation_result.get("line_items", []),
                    calculation_details=calculation_result.get(
                        "calculation_details", {}
                    ),
                    applied_policy=calculation_result.get(
                        "applied_policy_snapshot", {}
                    ),
                    subtotal=Decimal(str(calculation_result.get("subtotal", 0))),
                    discount_amount=Decimal(
                        str(calculation_result.get("discount_amount", 0))
                    ),
                    total_amount=Decimal(
                        str(calculation_result.get("total_amount", 0))
                    ),
                )

                session.add(preview)
                await session.flush()
                await session.refresh(preview)

                # Cache the preview
                self._cache_set(f"preview:{preview.preview_id}", preview.to_dict())

                logger.info(
                    f"Created invoice preview {preview.invoice_number} for client {client_id}"
                )
                return preview

        except SQLAlchemyError as e:
            logger.error(f"Error creating invoice preview: {e}")
            raise RepositoryError(f"Failed to create invoice preview: {e}")

    async def _generate_invoice_number_async(
        self, session: AsyncSession, client_id: str
    ) -> str:
        """Generate unique invoice number for client"""
        # Get the latest invoice number for this client
        latest = (
            await session.query(InvoicePreview)
            .filter(InvoicePreview.client_id == client_id)
            .order_by(InvoicePreview.created_at.desc())
            .first()
        )

        if latest and latest.invoice_number:
            # Extract number from format like "INV-CLIENT123-001"
            try:
                parts = latest.invoice_number.split("-")
                if len(parts) >= 3:
                    last_num = int(parts[-1])
                    new_num = last_num + 1
                else:
                    new_num = 1
            except (ValueError, IndexError):
                new_num = 1
        else:
            new_num = 1

        return f"INV-{client_id}-{new_num:03d}"

    @retry_on_database_error(max_retries=3)
    async def get_by_preview_id_async(
        self, preview_id: str
    ) -> Optional[InvoicePreview]:
        """Get invoice preview by preview ID with async support"""
        # Check cache first
        cached = self._cache_get(f"preview:{preview_id}")
        if cached:
            return (
                InvoicePreview.from_dict(cached)
                if hasattr(InvoicePreview, "from_dict")
                else cached
            )

        try:
            async with self.get_async_session() as session:
                preview = (
                    await session.query(InvoicePreview)
                    .options(joinedload(InvoicePreview.client_policy))
                    .options(joinedload(InvoicePreview.interpreted_rule))
                    .filter(InvoicePreview.preview_id == preview_id)
                    .first()
                )

                if preview:
                    # Cache the result
                    self._cache_set(f"preview:{preview_id}", preview.to_dict())
                    logger.debug(
                        f"Retrieved invoice preview {preview_id} from database"
                    )
                else:
                    logger.warning(f"Invoice preview {preview_id} not found")

                return preview

        except SQLAlchemyError as e:
            logger.error(f"Error retrieving invoice preview {preview_id}: {e}")
            raise RepositoryError(f"Failed to retrieve invoice preview: {e}")

    @retry_on_database_error(max_retries=3)
    async def get_previews_by_status_async(
        self, status: InvoiceStatus, client_id: Optional[str] = None
    ) -> List[InvoicePreview]:
        """Get invoice previews by status"""
        try:
            async with self.get_async_session() as session:
                query = (
                    session.query(InvoicePreview)
                    .options(joinedload(InvoicePreview.client_policy))
                    .options(joinedload(InvoicePreview.interpreted_rule))
                    .filter(InvoicePreview.status == status)
                )

                if client_id:
                    query = query.filter(InvoicePreview.client_id == client_id)

                query = query.order_by(InvoicePreview.created_at.desc())

                result = await query.all()
                logger.debug(
                    f"Found {len(result)} invoice previews with status {status}"
                )
                return result

        except SQLAlchemyError as e:
            logger.error(f"Error getting previews by status: {e}")
            raise RepositoryError(f"Failed to get previews by status: {e}")

    async def update_preview_status_async(
        self,
        preview_id: str,
        status: InvoiceStatus,
        user_id: str,
        notes: Optional[str] = None,
    ) -> bool:
        """Update invoice preview status"""
        try:
            async with self.get_async_session() as session:
                preview = (
                    await session.query(InvoicePreview)
                    .filter(InvoicePreview.preview_id == preview_id)
                    .first()
                )

                if not preview:
                    logger.warning(
                        f"Invoice preview {preview_id} not found for status update"
                    )
                    return False

                old_status = preview.status
                preview.status = status

                if status == InvoiceStatus.APPROVED:
                    preview.approved_by = user_id
                    preview.approved_at = func.now()
                    preview.approval_notes = notes

                await session.flush()

                # Update cache
                self._cache_set(f"preview:{preview_id}", preview.to_dict())

                logger.info(
                    f"Updated invoice preview {preview_id} status from {old_status} to {status}"
                )
                return True

        except SQLAlchemyError as e:
            logger.error(f"Error updating preview status: {e}")
            raise RepositoryError(f"Failed to update preview status: {e}") from e


# Repository instances for easy access
client_policy_repo = ClientPolicyRepository()
interpreted_rule_repo = InterpretedRuleRepository()
policy_template_repo = PolicyTemplateRepository()
external_transaction_repo = ExternalTransactionRepository()
processing_log_repo = ProcessingLogRepository()
invoice_preview_repo = InvoicePreviewRepository()


# Utility functions for common operations
def get_repository(model_class: Type[ModelType]) -> BaseRepository[ModelType]:
    """Get repository instance for a model class"""
    if model_class == ClientPolicy:
        return client_policy_repo
    elif model_class == InterpretedRule:
        return interpreted_rule_repo
    elif model_class == PolicyTemplate:
        return policy_template_repo
    elif model_class == ExternalTransaction:
        return external_transaction_repo
    elif model_class == ProcessingLog:
        return processing_log_repo
    elif model_class == InvoicePreview:
        return invoice_preview_repo
    else:
        return BaseRepository(model_class)


def health_check_repositories() -> Dict[str, Any]:
    """Perform health check on all repositories"""
    health_status = {
        "repositories": {},
        "overall_status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
    }

    repositories = [
        ("client_policy", client_policy_repo),
        ("interpreted_rule", interpreted_rule_repo),
        ("policy_template", policy_template_repo),
        ("external_transaction", external_transaction_repo),
        ("processing_log", processing_log_repo),
        ("invoice_preview", invoice_preview_repo),
    ]

    for name, repo in repositories:
        try:
            # Test basic operations
            count = repo.count()
            health_status["repositories"][name] = {
                "status": "healthy",
                "record_count": count,
                "cache_prefix": repo.cache_prefix,
            }
        except Exception as e:
            health_status["repositories"][name] = {
                "status": "unhealthy",
                "error": str(e),
            }
            health_status["overall_status"] = "unhealthy"

    return health_status


# Export all repository classes and instances
__all__ = [
    "BaseRepository",
    "ClientPolicyRepository",
    "InterpretedRuleRepository",
    "PolicyTemplateRepository",
    "ExternalTransactionRepository",
    "ProcessingLogRepository",
    "InvoicePreviewRepository",
    "client_policy_repo",
    "interpreted_rule_repo",
    "policy_template_repo",
    "external_transaction_repo",
    "processing_log_repo",
    "invoice_preview_repo",
    "get_repository",
    "health_check_repositories",
    "RepositoryError",
    "ValidationError",
    "NotFoundError",
    "PaginationParams",
    "FilterParams",
    "QueryResult",
]
