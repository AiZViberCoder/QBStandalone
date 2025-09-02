"""
External transaction SQLAlchemy models for reading transaction data from external database.

This module defines models for reading transaction data from the external database
that needs to be processed for invoice generation. These models are read-only and
provide type-safe access to external transaction data.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    and_,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import validates

from app.database.base import PrimaryKeyMixin, TimestampMixin

# Create separate base for external database models
ExternalBase = declarative_base()


class ExternalTransaction(ExternalBase, PrimaryKeyMixin, TimestampMixin):
    """
    SQLAlchemy model for reading transaction data from external database.

    This model maps to the dbo.rulepolicyexecutions table in the external database
    and provides read-only access to transaction data for invoice generation.

    Attributes:
        transaction_id (str): Unique identifier for the transaction
        client_id (str): Client identifier for the transaction
        amount (Decimal): Transaction amount
        currency (str): Currency code (e.g., 'USD', 'EUR')
        transaction_date (date): Date when the transaction occurred
        description (str): Transaction description
        metadata (dict): JSONB field containing flexible transaction metadata
        status (str): Transaction status
        reference_number (str): External reference number
        category (str): Transaction category
        processed (bool): Whether transaction has been processed for invoicing
        processing_date (datetime): When transaction was processed
        invoice_id (str): Associated invoice ID if processed
    """

    __tablename__ = "rulepolicyexecutions"
    __table_args__ = (
        Index("idx_external_transactions_client_id", "client_id"),
        Index("idx_external_transactions_transaction_date", "transaction_date"),
        Index("idx_external_transactions_status", "status"),
        Index("idx_external_transactions_processed", "processed"),
        Index("idx_external_transactions_amount", "amount"),
        Index("idx_external_transactions_currency", "currency"),
        Index("idx_external_transactions_reference", "reference_number"),
        Index("idx_external_transactions_category", "category"),
        Index("idx_external_transactions_client_date", "client_id", "transaction_date"),
        {"comment": "External transaction data from dbo.rulepolicyexecutions table"},
    )

    # Unique transaction identifier
    transaction_id = Column(
        String(100),
        unique=True,
        nullable=False,
        comment="Unique identifier for the transaction",
    )

    # Client identifier
    client_id = Column(
        String(100), nullable=False, comment="Client identifier for the transaction"
    )

    # Transaction amount
    amount = Column(
        Numeric(precision=15, scale=2), nullable=False, comment="Transaction amount"
    )

    # Currency code
    currency = Column(
        String(3),
        nullable=False,
        default="USD",
        comment="Currency code (e.g., 'USD', 'EUR')",
    )

    # Transaction date
    transaction_date = Column(
        Date, nullable=False, comment="Date when the transaction occurred"
    )

    # Transaction description
    description = Column(Text, nullable=True, comment="Transaction description")

    # Flexible metadata in JSONB format
    transaction_metadata = Column(
        JSONB,
        nullable=True,
        comment="JSONB field containing flexible transaction metadata",
    )

    # Transaction status
    status = Column(
        String(50),
        nullable=False,
        default="pending",
        comment="Transaction status (pending, completed, failed, cancelled)",
    )

    # External reference number
    reference_number = Column(
        String(100), nullable=True, comment="External reference number"
    )

    # Transaction category
    category = Column(String(100), nullable=True, comment="Transaction category")

    # Processing status for invoicing
    processed = Column(
        Boolean,
        nullable=False,
        default=False,
        comment="Whether transaction has been processed for invoicing",
    )

    # Processing timestamp
    processing_date = Column(
        DateTime(timezone=True),
        nullable=True,
        comment="When transaction was processed for invoicing",
    )

    # Associated invoice ID
    invoice_id = Column(
        String(100), nullable=True, comment="Associated invoice ID if processed"
    )

    @validates("currency")
    def validate_currency(self, key, currency):
        """Validate currency code format"""
        if currency and len(currency) != 3:
            raise ValueError("Currency code must be exactly 3 characters")
        return currency.upper() if currency else currency

    @validates("amount")
    def validate_amount(self, key, amount):
        """Validate transaction amount"""
        if amount is not None and amount < 0:
            raise ValueError("Transaction amount cannot be negative")
        return amount

    @validates("status")
    def validate_status(self, key, status):
        """Validate transaction status"""
        valid_statuses = {"pending", "completed", "failed", "cancelled"}
        if status and status.lower() not in valid_statuses:
            raise ValueError(f"Status must be one of: {', '.join(valid_statuses)}")
        return status.lower() if status else status

    def __repr__(self) -> str:
        """String representation of the ExternalTransaction instance."""
        return (
            f"<ExternalTransaction(transaction_id='{self.transaction_id}', "
            f"client_id='{self.client_id}', amount={self.amount}, "
            f"currency='{self.currency}')>"
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert ExternalTransaction instance to dictionary representation."""
        result = {}
        for column in self.__table__.columns:
            value = getattr(self, column.name)
            if isinstance(value, datetime):
                value = value.isoformat()
            elif isinstance(value, date):
                value = value.isoformat()
            elif isinstance(value, Decimal):
                value = float(value)
            result[column.name] = value
        return result

    def get_metadata(self) -> Dict[str, Any]:
        """Get transaction metadata as dictionary."""
        return self.transaction_metadata or {}

    def get_metadata_value(self, key: str, default: Any = None) -> Any:
        """Get specific value from transaction metadata."""
        metadata = self.get_metadata()
        return metadata.get(key, default)

    def get_formatted_amount(self) -> str:
        """Get formatted amount with currency."""
        return f"{self.amount:.2f} {self.currency}"

    def is_completed(self) -> bool:
        """Check if transaction is completed."""
        return self.status == "completed"

    def is_processed(self) -> bool:
        """Check if transaction has been processed for invoicing."""
        return self.processed

    def is_billable(self) -> bool:
        """Check if transaction is billable (completed and not processed)."""
        return self.is_completed() and not self.is_processed()

    @classmethod
    def get_by_client(cls, session, client_id: str, limit: int = None):
        """Get transactions for a specific client."""
        query = session.query(cls).filter(cls.client_id == client_id)
        query = query.order_by(cls.transaction_date.desc(), cls.created_at.desc())
        if limit:
            query = query.limit(limit)
        return query.all()

    @classmethod
    def get_by_date_range(
        cls, session, start_date: date, end_date: date, client_id: str = None
    ):
        """Get transactions within a date range."""
        query = session.query(cls).filter(
            and_(cls.transaction_date >= start_date, cls.transaction_date <= end_date)
        )
        if client_id:
            query = query.filter(cls.client_id == client_id)
        return query.order_by(cls.transaction_date.desc()).all()

    @classmethod
    def get_unprocessed(cls, session, client_id: str = None):
        """Get unprocessed transactions ready for invoicing."""
        query = session.query(cls).filter(
            and_(cls.status == "completed", not cls.processed)
        )
        if client_id:
            query = query.filter(cls.client_id == client_id)
        return query.order_by(cls.transaction_date.asc()).all()

    @classmethod
    def get_by_status(cls, session, status: str, client_id: str = None):
        """Get transactions by status."""
        query = session.query(cls).filter(cls.status == status.lower())
        if client_id:
            query = query.filter(cls.client_id == client_id)
        return query.order_by(cls.transaction_date.desc()).all()

    @classmethod
    def get_by_amount_range(
        cls, session, min_amount: Decimal, max_amount: Decimal, client_id: str = None
    ):
        """Get transactions within an amount range."""
        query = session.query(cls).filter(
            and_(cls.amount >= min_amount, cls.amount <= max_amount)
        )
        if client_id:
            query = query.filter(cls.client_id == client_id)
        return query.order_by(cls.amount.desc()).all()

    @classmethod
    def get_summary_by_client(
        cls, session, client_id: str, start_date: date = None, end_date: date = None
    ):
        """Get transaction summary for a client."""
        query = session.query(
            func.count(cls.id).label("transaction_count"),
            func.sum(cls.amount).label("total_amount"),
            func.avg(cls.amount).label("average_amount"),
            func.min(cls.amount).label("min_amount"),
            func.max(cls.amount).label("max_amount"),
        ).filter(cls.client_id == client_id)

        if start_date:
            query = query.filter(cls.transaction_date >= start_date)
        if end_date:
            query = query.filter(cls.transaction_date <= end_date)

        return query.first()

    @classmethod
    def search_by_description(cls, session, search_term: str, client_id: str = None):
        """Search transactions by description."""
        query = session.query(cls).filter(cls.description.ilike(f"%{search_term}%"))
        if client_id:
            query = query.filter(cls.client_id == client_id)
        return query.order_by(cls.transaction_date.desc()).all()


class TransactionMetadata(ExternalBase, PrimaryKeyMixin, TimestampMixin):
    """
    Model for structured transaction metadata handling.

    This model provides a structured way to handle transaction metadata
    that might be stored in various formats in the external system.
    """

    __tablename__ = "transaction_metadata"
    __table_args__ = (
        Index("idx_transaction_metadata_transaction_id", "transaction_id"),
        Index("idx_transaction_metadata_key", "metadata_key"),
        Index("idx_transaction_metadata_type", "metadata_type"),
        {"comment": "Structured metadata for external transactions"},
    )

    # Reference to external transaction
    transaction_id = Column(
        String(100), nullable=False, comment="Reference to external transaction ID"
    )

    # Metadata key
    metadata_key = Column(
        String(100), nullable=False, comment="Metadata key identifier"
    )

    # Metadata value
    metadata_value = Column(Text, nullable=True, comment="Metadata value")

    # Metadata type for proper casting
    metadata_type = Column(
        String(50),
        nullable=False,
        default="string",
        comment="Type of metadata value (string, number, boolean, json)",
    )

    # Additional structured data
    structured_data = Column(
        JSONB, nullable=True, comment="Additional structured metadata in JSONB format"
    )

    def __repr__(self) -> str:
        """String representation of the TransactionMetadata instance."""
        return (
            f"<TransactionMetadata(transaction_id='{self.transaction_id}', "
            f"key='{self.metadata_key}', type='{self.metadata_type}')>"
        )

    def get_typed_value(self) -> Any:
        """Get metadata value with proper type casting."""
        if self.metadata_value is None:
            return None

        if self.metadata_type == "number":
            try:
                return Decimal(self.metadata_value)
            except:
                return self.metadata_value
        elif self.metadata_type == "boolean":
            return self.metadata_value.lower() in ("true", "1", "yes", "on")
        elif self.metadata_type == "json":
            try:
                import json

                return json.loads(self.metadata_value)
            except json.JSONDecodeError:  # Specify expected exception
                return self.metadata_value
        else:
            return self.metadata_value

    @classmethod
    def get_for_transaction(cls, session, transaction_id: str):
        """Get all metadata for a specific transaction."""
        return session.query(cls).filter(cls.transaction_id == transaction_id).all()

    @classmethod
    def get_by_key(cls, session, transaction_id: str, metadata_key: str):
        """Get specific metadata by key for a transaction."""
        return (
            session.query(cls)
            .filter(
                and_(
                    cls.transaction_id == transaction_id,
                    cls.metadata_key == metadata_key,
                )
            )
            .first()
        )


class ProcessingLog(ExternalBase, PrimaryKeyMixin, TimestampMixin):
    """
    Model for tracking transaction processing status and history.

    This model tracks the processing status of transactions for invoice generation,
    providing audit trail and error tracking capabilities.
    """

    __tablename__ = "processing_log"
    __table_args__ = (
        Index("idx_processing_log_transaction_id", "transaction_id"),
        Index("idx_processing_log_status", "processing_status"),
        Index("idx_processing_log_client_id", "client_id"),
        Index("idx_processing_log_processed_date", "processed_date"),
        {"comment": "Log of transaction processing for invoice generation"},
    )

    # Reference to external transaction
    transaction_id = Column(
        String(100), nullable=False, comment="Reference to external transaction ID"
    )

    # Client ID for easier querying
    client_id = Column(String(100), nullable=False, comment="Client identifier")

    # Processing status
    processing_status = Column(
        String(50),
        nullable=False,
        comment="Processing status (pending, processing, completed, failed, skipped)",
    )

    # Processing date
    processed_date = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="When the processing occurred",
    )

    # Processing details
    processing_details = Column(
        JSONB, nullable=True, comment="Details about the processing operation"
    )

    # Error information if processing failed
    error_message = Column(
        Text, nullable=True, comment="Error message if processing failed"
    )

    # Associated invoice ID if successful
    invoice_id = Column(
        String(100),
        nullable=True,
        comment="Associated invoice ID if processing was successful",
    )

    # Processing attempt number
    attempt_number = Column(
        Integer,
        nullable=False,
        default=1,
        comment="Processing attempt number for retry tracking",
    )

    # Processing duration in seconds
    processing_duration = Column(
        Numeric(precision=10, scale=3),
        nullable=True,
        comment="Processing duration in seconds",
    )

    @validates("processing_status")
    def validate_processing_status(self, key, status):
        """Validate processing status."""
        valid_statuses = {"pending", "processing", "completed", "failed", "skipped"}
        if status and status.lower() not in valid_statuses:
            raise ValueError(
                f"Processing status must be one of: {', '.join(valid_statuses)}"
            )
        return status.lower() if status else status

    def __repr__(self) -> str:
        """String representation of the ProcessingLog instance."""
        return (
            f"<ProcessingLog(transaction_id='{self.transaction_id}', "
            f"status='{self.processing_status}', attempt={self.attempt_number})>"
        )

    def is_successful(self) -> bool:
        """Check if processing was successful."""
        return self.processing_status == "completed"

    def is_failed(self) -> bool:
        """Check if processing failed."""
        return self.processing_status == "failed"

    def is_pending(self) -> bool:
        """Check if processing is pending."""
        return self.processing_status == "pending"

    def get_processing_details(self) -> Dict[str, Any]:
        """Get processing details as dictionary."""
        return self.processing_details or {}

    def add_processing_detail(self, key: str, value: Any) -> None:
        """Add a processing detail."""
        if self.processing_details is None:
            self.processing_details = {}
        self.processing_details[key] = value

    @classmethod
    def get_for_transaction(cls, session, transaction_id: str):
        """Get all processing logs for a specific transaction."""
        return (
            session.query(cls)
            .filter(cls.transaction_id == transaction_id)
            .order_by(cls.processed_date.desc())
            .all()
        )

    @classmethod
    def get_latest_for_transaction(cls, session, transaction_id: str):
        """Get the latest processing log for a specific transaction."""
        return (
            session.query(cls)
            .filter(cls.transaction_id == transaction_id)
            .order_by(cls.processed_date.desc())
            .first()
        )

    @classmethod
    def get_failed_processing(cls, session, client_id: str = None):
        """Get failed processing logs."""
        query = session.query(cls).filter(cls.processing_status == "failed")
        if client_id:
            query = query.filter(cls.client_id == client_id)
        return query.order_by(cls.processed_date.desc()).all()

    @classmethod
    def get_by_client(cls, session, client_id: str, status: str = None):
        """Get processing logs for a specific client."""
        query = session.query(cls).filter(cls.client_id == client_id)
        if status:
            query = query.filter(cls.processing_status == status.lower())
        return query.order_by(cls.processed_date.desc()).all()

    @classmethod
    def get_retry_candidates(cls, session, max_attempts: int = 3):
        """Get transactions that are candidates for retry processing."""
        return (
            session.query(cls)
            .filter(
                and_(
                    cls.processing_status == "failed", cls.attempt_number < max_attempts
                )
            )
            .order_by(cls.processed_date.asc())
            .all()
        )

    @classmethod
    def get_processing_statistics(
        cls,
        session,
        client_id: str = None,
        start_date: datetime = None,
        end_date: datetime = None,
    ):
        """Get processing statistics."""
        query = session.query(
            cls.processing_status,
            func.count(cls.id).label("count"),
            func.avg(cls.processing_duration).label("avg_duration"),
            func.sum(cls.processing_duration).label("total_duration"),
        )

        if client_id:
            query = query.filter(cls.client_id == client_id)
        if start_date:
            query = query.filter(cls.processed_date >= start_date)
        if end_date:
            query = query.filter(cls.processed_date <= end_date)

        return query.group_by(cls.processing_status).all()


# Utility functions for external database operations
class ExternalTransactionUtils:
    """Utility class for external transaction operations."""

    @staticmethod
    def get_billable_transactions(
        session, client_id: str, start_date: date = None, end_date: date = None
    ) -> List[ExternalTransaction]:
        """Get all billable transactions for a client within a date range."""
        query = session.query(ExternalTransaction).filter(
            and_(
                ExternalTransaction.client_id == client_id,
                ExternalTransaction.status == "completed",
                not ExternalTransaction.processed,
            )
        )

        if start_date:
            query = query.filter(ExternalTransaction.transaction_date >= start_date)
        if end_date:
            query = query.filter(ExternalTransaction.transaction_date <= end_date)

        return query.order_by(ExternalTransaction.transaction_date.asc()).all()

    @staticmethod
    def calculate_billing_summary(
        transactions: List[ExternalTransaction],
    ) -> Dict[str, Any]:
        """Calculate billing summary for a list of transactions."""
        if not transactions:
            return {
                "transaction_count": 0,
                "total_amount": Decimal("0.00"),
                "average_amount": Decimal("0.00"),
                "currencies": [],
                "date_range": None,
            }

        total_amount = sum(t.amount for t in transactions)
        currencies = {t.currency for t in transactions}
        dates = [t.transaction_date for t in transactions]

        return {
            "transaction_count": len(transactions),
            "total_amount": total_amount,
            "average_amount": total_amount / len(transactions),
            "currencies": currencies,
            "date_range": {"start": min(dates), "end": max(dates)},
        }

    @staticmethod
    def group_transactions_by_currency(
        transactions: List[ExternalTransaction],
    ) -> Dict[str, List[ExternalTransaction]]:
        """Group transactions by currency."""
        grouped = {}
        for transaction in transactions:
            currency = transaction.currency
            if currency not in grouped:
                grouped[currency] = []
            grouped[currency].append(transaction)
        return grouped

    @staticmethod
    def filter_transactions_by_metadata(
        transactions: List[ExternalTransaction], metadata_filters: Dict[str, Any]
    ) -> List[ExternalTransaction]:
        """Filter transactions by metadata criteria."""
        filtered = []
        for transaction in transactions:
            metadata = transaction.get_metadata()
            match = True

            for key, expected_value in metadata_filters.items():
                if key not in metadata or metadata[key] != expected_value:
                    match = False
                    break

            if match:
                filtered.append(transaction)

        return filtered


# Export all models and utilities
__all__ = [
    "ExternalBase",
    "ExternalTransaction",
    "TransactionMetadata",
    "ProcessingLog",
    "ExternalTransactionUtils",
]
