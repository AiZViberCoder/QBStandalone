"""
Pagination utilities for database queries
Prevents OOM and performance issues with large datasets
"""

from typing import Generic, List, TypeVar

from pydantic import BaseModel, Field, validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Query

T = TypeVar("T")


class PaginationParams(BaseModel):
    """Pagination parameters with validation"""

    page: int = Field(default=1, ge=1, description="Page number (1-based)")
    size: int = Field(default=50, ge=1, le=1000, description="Items per page")

    @validator("size")
    def validate_size(cls, v):
        """Limit page size to prevent abuse"""
        max_size = 1000
        if v > max_size:
            raise ValueError(f"Page size cannot exceed {max_size}")
        return v

    @property
    def offset(self) -> int:
        """Calculate offset for database query"""
        return (self.page - 1) * self.size

    @property
    def limit(self) -> int:
        """Get limit for database query"""
        return self.size


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated response wrapper"""

    items: List[T] = Field(..., description="Items for current page")
    total: int = Field(..., description="Total number of items")
    page: int = Field(..., description="Current page number")
    size: int = Field(..., description="Items per page")
    total_pages: int = Field(..., description="Total number of pages")
    has_next: bool = Field(..., description="Whether there is a next page")
    has_prev: bool = Field(..., description="Whether there is a previous page")

    @classmethod
    def create(cls, items: List[T], total: int, pagination: PaginationParams):
        """Create paginated response"""
        total_pages = (total + pagination.size - 1) // pagination.size

        return cls(
            items=items,
            total=total,
            page=pagination.page,
            size=pagination.size,
            total_pages=total_pages,
            has_next=pagination.page < total_pages,
            has_prev=pagination.page > 1,
        )


async def paginate_async_query(
    session: AsyncSession, query, pagination: PaginationParams, count_query=None
) -> PaginatedResponse:
    """
    Paginate an async SQLAlchemy query

    Args:
        session: Async SQLAlchemy session
        query: SQLAlchemy query to paginate
        pagination: Pagination parameters
        count_query: Optional separate count query for optimization

    Returns:
        PaginatedResponse with items and metadata
    """
    # Get total count
    if count_query is not None:
        count_result = await session.execute(count_query)
        total = count_result.scalar()
    else:
        # Use the same query but with count
        count_query = select(func.count()).select_from(query.subquery())
        count_result = await session.execute(count_query)
        total = count_result.scalar()

    # Get paginated items
    paginated_query = query.offset(pagination.offset).limit(pagination.limit)
    result = await session.execute(paginated_query)
    items = result.scalars().all()

    return PaginatedResponse.create(items, total, pagination)


def paginate_sync_query(
    query: Query, pagination: PaginationParams, count_query=None
) -> PaginatedResponse:
    """
    Paginate a sync SQLAlchemy query

    Args:
        query: SQLAlchemy query to paginate
        pagination: Pagination parameters
        count_query: Optional separate count query for optimization

    Returns:
        PaginatedResponse with items and metadata
    """
    # Get total count
    if count_query is not None:
        total = count_query.scalar()
    else:
        total = query.count()

    # Get paginated items
    items = query.offset(pagination.offset).limit(pagination.limit).all()

    return PaginatedResponse.create(items, total, pagination)


# Common pagination presets
SMALL_PAGE = PaginationParams(page=1, size=25)
MEDIUM_PAGE = PaginationParams(page=1, size=50)
LARGE_PAGE = PaginationParams(page=1, size=100)

# Security: Maximum items per page to prevent abuse
MAX_PAGE_SIZE = 1000
DEFAULT_PAGE_SIZE = 50
