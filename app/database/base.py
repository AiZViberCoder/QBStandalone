"""
SQLAlchemy declarative base and common database utilities.

This module provides the foundational database components including:
- Declarative base class for all models
- Common mixins for timestamps and shared functionality
- Database utility functions
"""

from datetime import datetime
from typing import Any, Dict

from sqlalchemy import Column, DateTime, Integer, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import declared_attr

# Create the declarative base class
Base = declarative_base()


class TimestampMixin:
    """
    Mixin that adds created_at and updated_at timestamp columns to models.

    Provides automatic timestamp management for database records:
    - created_at: Set when record is first created
    - updated_at: Updated automatically on every record modification
    """

    @declared_attr
    def created_at(cls):
        """Timestamp when the record was created."""
        return Column(
            DateTime(timezone=True),
            server_default=func.now(),
            nullable=False,
            comment="Timestamp when the record was created",
        )

    @declared_attr
    def updated_at(cls):
        """Timestamp when the record was last updated."""
        return Column(
            DateTime(timezone=True),
            server_default=func.now(),
            onupdate=func.now(),
            nullable=False,
            comment="Timestamp when the record was last updated",
        )


class PrimaryKeyMixin:
    """
    Mixin that adds a standard integer primary key column.

    Provides a consistent primary key implementation across all models
    using auto-incrementing integer IDs.
    """

    @declared_attr
    def id(cls):
        """Primary key identifier."""
        return Column(
            Integer,
            primary_key=True,
            autoincrement=True,
            comment="Primary key identifier",
        )


class BaseModel(Base, PrimaryKeyMixin, TimestampMixin):
    """
    Abstract base model that combines common functionality.

    This class provides:
    - Primary key (id)
    - Timestamp tracking (created_at, updated_at)
    - Common utility methods

    All application models should inherit from this class.
    """

    __abstract__ = True

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert model instance to dictionary representation.

        Returns:
            Dict containing all column values, with datetime objects
            converted to ISO format strings.
        """
        result = {}
        for column in self.__table__.columns:
            value = getattr(self, column.name)
            if isinstance(value, datetime):
                value = value.isoformat()
            result[column.name] = value
        return result

    def update_from_dict(self, data: Dict[str, Any]) -> None:
        """
        Update model instance from dictionary data.

        Args:
            data: Dictionary containing field names and values to update
        """
        for key, value in data.items():
            if hasattr(self, key):
                setattr(self, key, value)

    def __repr__(self) -> str:
        """
        String representation of the model instance.

        Returns:
            String showing class name and primary key value.
        """
        return f"<{self.__class__.__name__}(id={getattr(self, 'id', None)})>"


class DatabaseUtilities:
    """
    Utility class for common database operations and helpers.
    """

    @staticmethod
    def create_all_tables(engine):
        """
        Create all tables defined in the metadata.

        Args:
            engine: SQLAlchemy engine instance
        """
        Base.metadata.create_all(bind=engine)

    @staticmethod
    def drop_all_tables(engine):
        """
        Drop all tables defined in the metadata.

        Args:
            engine: SQLAlchemy engine instance
        """
        Base.metadata.drop_all(bind=engine)

    @staticmethod
    def get_table_names():
        """
        Get list of all table names defined in the metadata.

        Returns:
            List of table names
        """
        return list(Base.metadata.tables.keys())

    @staticmethod
    def reflect_database(engine):
        """
        Reflect existing database schema into metadata.

        Args:
            engine: SQLAlchemy engine instance
        """
        Base.metadata.reflect(bind=engine)


# Export commonly used components
__all__ = [
    "Base",
    "BaseModel",
    "TimestampMixin",
    "PrimaryKeyMixin",
    "DatabaseUtilities",
]
