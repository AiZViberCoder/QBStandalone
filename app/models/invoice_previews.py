"""
InvoicePreview SQLAlchemy models for storing invoice previews before QuickBooks submission.

This module defines models for the invoice preview and approval workflow system,
including invoice previews, line items, and approval history tracking.
"""

import uuid
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import relationship, validates
from sqlalchemy.schema import CheckConstraint, Index

from app.database.base import BaseModel


class InvoiceStatus(str, Enum):
    """Enumeration for invoice preview status values"""

    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    SENT = "sent"
    CANCELLED = "cancelled"


class ApprovalAction(str, Enum):
    """Enumeration for approval action types"""

    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"
    MODIFIED = "modified"
    CANCELLED = "cancelled"
    SENT_TO_QB = "sent_to_qb"


class InvoicePreview(BaseModel):
    """
    SQLAlchemy model for invoice previews before QuickBooks submission.

    This model stores invoice previews that are generated from client policies
    and interpreted rules, allowing for validation and approval before final
    invoice creation in QuickBooks.

    Attributes:
        preview_id (UUID): Unique identifier for the invoice preview
        client_id (str): Foreign key reference to client_policies.client_id
        policy_id (int): Foreign key reference to client_policies.id
        interpreted_rule_id (int): Foreign key reference to interpreted_rules.id
        invoice_number (str): Generated invoice number for tracking
        invoice_date (date): Date of the invoice
        due_date (date): Due date for payment
        status (InvoiceStatus): Current status of the invoice preview
        line_items (dict): JSONB field containing invoice line items
        calculation_details (dict): JSONB field containing calculation breakdown
        applied_policy (dict): JSONB field containing applied policy details
        subtotal (Decimal): Subtotal amount before discounts and taxes
        discount_amount (Decimal): Total discount amount applied
        tax_amount (Decimal): Total tax amount
        total_amount (Decimal): Final total amount
        currency (str): Currency code (default USD)
        notes (str): Additional notes or comments
        approved_by (str): User who approved the invoice (optional)
        approved_at (datetime): Timestamp when approved (optional)
        approval_notes (str): Notes from the approval process (optional)
        qb_invoice_id (str): QuickBooks invoice ID after sending (optional)
        sent_to_qb_at (datetime): Timestamp when sent to QuickBooks (optional)
        metadata (dict): Additional metadata for the invoice
    """

    __tablename__ = "invoice_previews"
    __table_args__ = (
        Index("idx_invoice_previews_client_id", "client_id"),
        Index("idx_invoice_previews_status", "status"),
        Index("idx_invoice_previews_invoice_date", "invoice_date"),
        Index("idx_invoice_previews_due_date", "due_date"),
        Index("idx_invoice_previews_preview_id", "preview_id"),
        Index("idx_invoice_previews_invoice_number", "invoice_number"),
        CheckConstraint("subtotal >= 0", name="check_subtotal_positive"),
        CheckConstraint("discount_amount >= 0", name="check_discount_positive"),
        CheckConstraint("tax_amount >= 0", name="check_tax_positive"),
        CheckConstraint("total_amount >= 0", name="check_total_positive"),
        CheckConstraint(
            "invoice_date <= due_date", name="check_due_date_after_invoice_date"
        ),
        {
            "comment": "Stores invoice previews for validation and approval before QuickBooks submission"
        },
    )

    # Unique preview identifier
    preview_id = Column(
        UUID(as_uuid=True),
        unique=True,
        nullable=False,
        default=uuid.uuid4,
        comment="Unique identifier for the invoice preview",
    )

    # Foreign key to client_policies table
    client_id = Column(
        String(100),
        ForeignKey("client_policies.client_id", ondelete="CASCADE"),
        nullable=False,
        comment="Foreign key reference to client_policies.client_id",
    )

    # Foreign key to client_policies table (for the specific policy version)
    policy_id = Column(
        Integer,
        ForeignKey("client_policies.id", ondelete="SET NULL"),
        nullable=True,
        comment="Foreign key reference to client_policies.id",
    )

    # Foreign key to interpreted_rules table
    interpreted_rule_id = Column(
        Integer,
        ForeignKey("interpreted_rules.id", ondelete="SET NULL"),
        nullable=True,
        comment="Foreign key reference to interpreted_rules.id",
    )

    # Invoice identification
    invoice_number = Column(
        String(50),
        unique=True,
        nullable=False,
        comment="Generated invoice number for tracking",
    )

    # Invoice dates
    invoice_date = Column(Date, nullable=False, comment="Date of the invoice")

    due_date = Column(Date, nullable=False, comment="Due date for payment")

    # Invoice status
    status = Column(
        SQLEnum(InvoiceStatus),
        nullable=False,
        default=InvoiceStatus.DRAFT,
        comment="Current status of the invoice preview",
    )

    # Invoice content (JSONB fields)
    line_items = Column(
        JSONB,
        nullable=False,
        comment="JSONB field containing invoice line items with descriptions, quantities, rates",
    )

    calculation_details = Column(
        JSONB,
        nullable=True,
        comment="JSONB field containing detailed calculation breakdown and applied rules",
    )

    applied_policy = Column(
        JSONB,
        nullable=True,
        comment="JSONB field containing snapshot of applied policy and rules",
    )

    # Financial amounts
    subtotal = Column(
        Numeric(precision=12, scale=2),
        nullable=False,
        default=Decimal("0.00"),
        comment="Subtotal amount before discounts and taxes",
    )

    discount_amount = Column(
        Numeric(precision=12, scale=2),
        nullable=False,
        default=Decimal("0.00"),
        comment="Total discount amount applied",
    )

    tax_amount = Column(
        Numeric(precision=12, scale=2),
        nullable=False,
        default=Decimal("0.00"),
        comment="Total tax amount",
    )

    total_amount = Column(
        Numeric(precision=12, scale=2),
        nullable=False,
        default=Decimal("0.00"),
        comment="Final total amount",
    )

    # Currency
    currency = Column(
        String(3), nullable=False, default="USD", comment="Currency code (ISO 4217)"
    )

    # Additional notes
    notes = Column(
        Text, nullable=True, comment="Additional notes or comments for the invoice"
    )

    # Approval workflow fields
    approved_by = Column(
        String(100), nullable=True, comment="User who approved the invoice"
    )

    approved_at = Column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when the invoice was approved",
    )

    approval_notes = Column(
        Text, nullable=True, comment="Notes from the approval process"
    )

    # QuickBooks integration fields
    qb_invoice_id = Column(
        String(100), nullable=True, comment="QuickBooks invoice ID after sending"
    )

    sent_to_qb_at = Column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when sent to QuickBooks",
    )

    # Additional metadata
    invoice_metadata = Column(
        JSONB, nullable=True, comment="Additional metadata for the invoice"
    )

    # Relationships
    client_policy = relationship(
        "ClientPolicy", foreign_keys=[policy_id], backref="invoice_previews"
    )

    interpreted_rule = relationship(
        "InterpretedRule",
        foreign_keys=[interpreted_rule_id],
        backref="invoice_previews",
    )

    line_item_objects = relationship(
        "InvoiceLineItem",
        back_populates="invoice_preview",
        cascade="all, delete-orphan",
        order_by="InvoiceLineItem.line_number",
    )

    approval_history = relationship(
        "ApprovalHistory",
        back_populates="invoice_preview",
        cascade="all, delete-orphan",
        order_by="ApprovalHistory.created_at.desc()",
    )

    def __repr__(self) -> str:
        """String representation of the InvoicePreview instance."""
        return (
            f"<InvoicePreview(preview_id='{self.preview_id}', "
            f"invoice_number='{self.invoice_number}', "
            f"client_id='{self.client_id}', "
            f"status='{self.status}', "
            f"total_amount={self.total_amount})>"
        )

    @validates("status")
    def validate_status(self, key, status):
        """Validate status transitions"""
        if hasattr(self, "status") and self.status:
            # Define valid status transitions
            valid_transitions = {
                InvoiceStatus.DRAFT: [
                    InvoiceStatus.PENDING_APPROVAL,
                    InvoiceStatus.CANCELLED,
                ],
                InvoiceStatus.PENDING_APPROVAL: [
                    InvoiceStatus.APPROVED,
                    InvoiceStatus.REJECTED,
                    InvoiceStatus.DRAFT,
                ],
                InvoiceStatus.APPROVED: [InvoiceStatus.SENT, InvoiceStatus.CANCELLED],
                InvoiceStatus.REJECTED: [InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED],
                InvoiceStatus.SENT: [InvoiceStatus.CANCELLED],
                InvoiceStatus.CANCELLED: [],  # Terminal state
            }

            if status not in valid_transitions.get(self.status, []):
                raise ValueError(
                    f"Invalid status transition from {self.status} to {status}"
                )

        return status

    @validates("currency")
    def validate_currency(self, key, currency):
        """Validate currency code"""
        if currency and len(currency) != 3:
            raise ValueError("Currency code must be 3 characters (ISO 4217)")
        return currency.upper() if currency else currency

    @validates("total_amount", "subtotal", "discount_amount", "tax_amount")
    def validate_amounts(self, key, amount):
        """Validate that amounts are non-negative"""
        if amount is not None and amount < 0:
            raise ValueError(f"{key} cannot be negative")
        return amount

    @hybrid_property
    def is_draft(self) -> bool:
        """Check if invoice is in draft status"""
        return self.status == InvoiceStatus.DRAFT

    @hybrid_property
    def is_pending_approval(self) -> bool:
        """Check if invoice is pending approval"""
        return self.status == InvoiceStatus.PENDING_APPROVAL

    @hybrid_property
    def is_approved(self) -> bool:
        """Check if invoice is approved"""
        return self.status == InvoiceStatus.APPROVED

    @hybrid_property
    def is_rejected(self) -> bool:
        """Check if invoice is rejected"""
        return self.status == InvoiceStatus.REJECTED

    @hybrid_property
    def is_sent(self) -> bool:
        """Check if invoice has been sent to QuickBooks"""
        return self.status == InvoiceStatus.SENT

    @hybrid_property
    def is_cancelled(self) -> bool:
        """Check if invoice is cancelled"""
        return self.status == InvoiceStatus.CANCELLED

    @hybrid_property
    def can_be_edited(self) -> bool:
        """Check if invoice can be edited"""
        return self.status in [InvoiceStatus.DRAFT, InvoiceStatus.REJECTED]

    @hybrid_property
    def can_be_approved(self) -> bool:
        """Check if invoice can be approved"""
        return self.status == InvoiceStatus.PENDING_APPROVAL

    @hybrid_property
    def can_be_sent(self) -> bool:
        """Check if invoice can be sent to QuickBooks"""
        return self.status == InvoiceStatus.APPROVED

    def get_line_items(self) -> List[Dict[str, Any]]:
        """Get line items from JSONB field"""
        return self.line_items or []

    def get_calculation_details(self) -> Dict[str, Any]:
        """Get calculation details from JSONB field"""
        return self.calculation_details or {}

    def get_applied_policy(self) -> Dict[str, Any]:
        """Get applied policy details from JSONB field"""
        return self.applied_policy or {}

    def get_metadata(self) -> Dict[str, Any]:
        """Get metadata from JSONB field"""
        return self.invoice_metadata or {}

    def calculate_totals(self) -> None:
        """Calculate and update invoice totals from line items"""
        line_items = self.get_line_items()

        subtotal = Decimal("0.00")
        for item in line_items:
            quantity = Decimal(str(item.get("quantity", 0)))
            rate = Decimal(str(item.get("rate", 0)))
            subtotal += quantity * rate

        self.subtotal = subtotal

        # Calculate total: subtotal - discount + tax
        self.total_amount = self.subtotal - self.discount_amount + self.tax_amount

    def apply_discount(
        self, discount_amount: Decimal, discount_type: str = "amount"
    ) -> None:
        """Apply discount to the invoice"""
        if discount_type == "percentage":
            self.discount_amount = self.subtotal * (discount_amount / 100)
        else:
            self.discount_amount = discount_amount

        self.calculate_totals()

    def apply_tax(self, tax_rate: Decimal) -> None:
        """Apply tax to the invoice"""
        taxable_amount = self.subtotal - self.discount_amount
        self.tax_amount = taxable_amount * (tax_rate / 100)
        self.calculate_totals()

    def submit_for_approval(self, submitted_by: str, notes: str = None) -> None:
        """Submit invoice for approval"""
        if not self.can_be_edited:
            raise ValueError(
                "Invoice cannot be submitted for approval in current status"
            )

        self.status = InvoiceStatus.PENDING_APPROVAL
        self._add_approval_history(ApprovalAction.SUBMITTED, submitted_by, notes)

    def approve(self, approved_by: str, notes: str = None) -> None:
        """Approve the invoice"""
        if not self.can_be_approved:
            raise ValueError("Invoice cannot be approved in current status")

        self.status = InvoiceStatus.APPROVED
        self.approved_by = approved_by
        self.approved_at = func.now()
        self.approval_notes = notes

        self._add_approval_history(ApprovalAction.APPROVED, approved_by, notes)

    def reject(self, rejected_by: str, notes: str = None) -> None:
        """Reject the invoice"""
        if not self.can_be_approved:
            raise ValueError("Invoice cannot be rejected in current status")

        self.status = InvoiceStatus.REJECTED
        self.approval_notes = notes

        self._add_approval_history(ApprovalAction.REJECTED, rejected_by, notes)

    def mark_as_sent(self, qb_invoice_id: str, sent_by: str = None) -> None:
        """Mark invoice as sent to QuickBooks"""
        if not self.can_be_sent:
            raise ValueError("Invoice cannot be sent in current status")

        self.status = InvoiceStatus.SENT
        self.qb_invoice_id = qb_invoice_id
        self.sent_to_qb_at = func.now()

        self._add_approval_history(
            ApprovalAction.SENT_TO_QB, sent_by, f"Sent to QB with ID: {qb_invoice_id}"
        )

    def cancel(self, cancelled_by: str, notes: str = None) -> None:
        """Cancel the invoice"""
        if self.status == InvoiceStatus.CANCELLED:
            raise ValueError("Invoice is already cancelled")

        self.status = InvoiceStatus.CANCELLED
        self._add_approval_history(ApprovalAction.CANCELLED, cancelled_by, notes)

    def _add_approval_history(
        self, action: ApprovalAction, user: str, notes: str = None
    ) -> None:
        """Add entry to approval history"""
        # This will be handled by the ApprovalHistory model relationship
        pass

    def to_quickbooks_format(self) -> Dict[str, Any]:
        """Convert invoice preview to QuickBooks invoice format"""
        qb_invoice = {
            "Line": [],
            "CustomerRef": {"value": self.client_id},
            "TxnDate": self.invoice_date.isoformat(),
            "DueDate": self.due_date.isoformat(),
            "DocNumber": self.invoice_number,
            "PrivateNote": self.notes,
            "CurrencyRef": {"value": self.currency} if self.currency != "USD" else None,
        }

        # Convert line items
        for idx, item in enumerate(self.get_line_items(), 1):
            qb_line = {
                "Id": str(idx),
                "LineNum": idx,
                "Amount": float(
                    Decimal(str(item.get("quantity", 0)))
                    * Decimal(str(item.get("rate", 0)))
                ),
                "DetailType": "SalesItemLineDetail",
                "SalesItemLineDetail": {
                    "ItemRef": {"value": item.get("item_id", "1")},  # Default item
                    "Qty": float(item.get("quantity", 0)),
                    "UnitPrice": float(item.get("rate", 0)),
                },
            }

            if item.get("description"):
                qb_line["Description"] = item["description"]

            qb_invoice["Line"].append(qb_line)

        # Add discount line if applicable
        if self.discount_amount > 0:
            discount_line = {
                "Amount": -float(self.discount_amount),
                "DetailType": "SalesItemLineDetail",
                "SalesItemLineDetail": {
                    "ItemRef": {"value": "DISCOUNT"}  # Assuming discount item exists
                },
            }
            qb_invoice["Line"].append(discount_line)

        return qb_invoice

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary with proper serialization"""
        result = super().to_dict()

        # Convert Decimal fields to float for JSON serialization
        decimal_fields = ["subtotal", "discount_amount", "tax_amount", "total_amount"]
        for field in decimal_fields:
            if result.get(field) is not None:
                result[field] = float(result[field])

        # Convert UUID to string
        if result.get("preview_id"):
            result["preview_id"] = str(result["preview_id"])

        # Convert dates to ISO format
        if result.get("invoice_date"):
            result["invoice_date"] = result["invoice_date"].isoformat()
        if result.get("due_date"):
            result["due_date"] = result["due_date"].isoformat()

        return result

    @classmethod
    def generate_invoice_number(cls, session, client_id: str) -> str:
        """Generate unique invoice number for client"""
        # Get the latest invoice number for this client
        latest = (
            session.query(cls)
            .filter(cls.client_id == client_id)
            .order_by(cls.created_at.desc())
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

    @classmethod
    def get_by_preview_id(cls, session, preview_id: str):
        """Get invoice preview by preview_id"""
        return session.query(cls).filter(cls.preview_id == preview_id).first()

    @classmethod
    def get_by_invoice_number(cls, session, invoice_number: str):
        """Get invoice preview by invoice number"""
        return session.query(cls).filter(cls.invoice_number == invoice_number).first()

    @classmethod
    def get_pending_approval(cls, session):
        """Get all invoices pending approval"""
        return (
            session.query(cls)
            .filter(cls.status == InvoiceStatus.PENDING_APPROVAL)
            .all()
        )

    @classmethod
    def get_approved_unsent(cls, session):
        """Get all approved invoices that haven't been sent to QuickBooks"""
        return session.query(cls).filter(cls.status == InvoiceStatus.APPROVED).all()

    @classmethod
    def get_for_client(cls, session, client_id: str, status: InvoiceStatus = None):
        """Get invoices for a specific client, optionally filtered by status"""
        query = session.query(cls).filter(cls.client_id == client_id)
        if status:
            query = query.filter(cls.status == status)
        return query.order_by(cls.created_at.desc()).all()


class InvoiceLineItem(BaseModel):
    """
    SQLAlchemy model for structured invoice line items.

    This model provides a normalized structure for invoice line items,
    complementing the JSONB storage in the main InvoicePreview model.
    """

    __tablename__ = "invoice_line_items"
    __table_args__ = (
        Index("idx_invoice_line_items_preview_id", "invoice_preview_id"),
        Index("idx_invoice_line_items_line_number", "line_number"),
        CheckConstraint("quantity > 0", name="check_quantity_positive"),
        CheckConstraint("rate >= 0", name="check_rate_non_negative"),
        {"comment": "Structured storage for invoice line items"},
    )

    # Foreign key to invoice_previews
    invoice_preview_id = Column(
        Integer,
        ForeignKey("invoice_previews.id", ondelete="CASCADE"),
        nullable=False,
        comment="Foreign key reference to invoice_previews.id",
    )

    # Line item details
    line_number = Column(Integer, nullable=False, comment="Line number for ordering")

    item_code = Column(String(50), nullable=True, comment="Item code or SKU")

    description = Column(Text, nullable=False, comment="Description of the line item")

    quantity = Column(
        Numeric(precision=10, scale=3), nullable=False, comment="Quantity of the item"
    )

    rate = Column(
        Numeric(precision=12, scale=2), nullable=False, comment="Rate per unit"
    )

    amount = Column(
        Numeric(precision=12, scale=2),
        nullable=False,
        comment="Total amount for this line (quantity * rate)",
    )

    tax_code = Column(String(20), nullable=True, comment="Tax code for this line item")

    # Relationship
    invoice_preview = relationship("InvoicePreview", back_populates="line_item_objects")

    def __repr__(self) -> str:
        """String representation of the InvoiceLineItem instance."""
        return (
            f"<InvoiceLineItem(id={self.id}, "
            f"line_number={self.line_number}, "
            f"description='{self.description[:30]}...', "
            f"quantity={self.quantity}, "
            f"rate={self.rate}, "
            f"amount={self.amount})>"
        )

    @validates("quantity", "rate")
    def validate_positive_values(self, key, value):
        """Validate that quantity and rate are positive"""
        if value is not None and value < 0:
            raise ValueError(f"{key} cannot be negative")
        if key == "quantity" and value is not None and value <= 0:
            raise ValueError("Quantity must be greater than zero")
        return value

    def calculate_amount(self) -> None:
        """Calculate and update the amount based on quantity and rate"""
        if self.quantity is not None and self.rate is not None:
            self.amount = self.quantity * self.rate

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary with proper serialization"""
        result = super().to_dict()

        # Convert Decimal fields to float for JSON serialization
        decimal_fields = ["quantity", "rate", "amount"]
        for field in decimal_fields:
            if result.get(field) is not None:
                result[field] = float(result[field])

        return result


class ApprovalHistory(BaseModel):
    """
    SQLAlchemy model for tracking invoice approval workflow history.

    This model maintains a complete audit trail of all actions taken
    on invoice previews throughout their lifecycle.
    """

    __tablename__ = "approval_history"
    __table_args__ = (
        Index("idx_approval_history_preview_id", "invoice_preview_id"),
        Index("idx_approval_history_action", "action"),
        Index("idx_approval_history_user", "user_id"),
        Index("idx_approval_history_created_at", "created_at"),
        {"comment": "Tracks approval workflow history for invoice previews"},
    )

    # Foreign key to invoice_previews
    invoice_preview_id = Column(
        Integer,
        ForeignKey("invoice_previews.id", ondelete="CASCADE"),
        nullable=False,
        comment="Foreign key reference to invoice_previews.id",
    )

    # Action details
    action = Column(
        SQLEnum(ApprovalAction), nullable=False, comment="Type of action performed"
    )

    user_id = Column(
        String(100), nullable=False, comment="User who performed the action"
    )

    notes = Column(Text, nullable=True, comment="Notes or comments for this action")

    # Previous and new values for tracking changes
    previous_values = Column(
        JSONB,
        nullable=True,
        comment="Previous values before this action (for modifications)",
    )

    new_values = Column(
        JSONB, nullable=True, comment="New values after this action (for modifications)"
    )

    # Additional metadata
    action_metadata = Column(
        JSONB, nullable=True, comment="Additional metadata for the action"
    )

    # Relationship
    invoice_preview = relationship("InvoicePreview", back_populates="approval_history")

    def __repr__(self) -> str:
        """String representation of the ApprovalHistory instance."""
        return (
            f"<ApprovalHistory(id={self.id}, "
            f"action='{self.action}', "
            f"user_id='{self.user_id}', "
            f"created_at='{self.created_at}')>"
        )

    def get_previous_values(self) -> Dict[str, Any]:
        """Get previous values from JSONB field"""
        return self.previous_values or {}

    def get_new_values(self) -> Dict[str, Any]:
        """Get new values from JSONB field"""
        return self.new_values or {}

    def get_metadata(self) -> Dict[str, Any]:
        """Get metadata from JSONB field"""
        return self.action_metadata or {}

    @classmethod
    def create_entry(
        cls,
        session,
        invoice_preview_id: int,
        action: ApprovalAction,
        user_id: str,
        notes: str = None,
        previous_values: Dict = None,
        new_values: Dict = None,
        metadata: Dict = None,
    ):
        """Create a new approval history entry"""
        entry = cls(
            invoice_preview_id=invoice_preview_id,
            action=action,
            user_id=user_id,
            notes=notes,
            previous_values=previous_values,
            new_values=new_values,
            metadata=metadata,
        )
        session.add(entry)
        return entry

    @classmethod
    def get_history_for_invoice(cls, session, invoice_preview_id: int):
        """Get all history entries for an invoice preview"""
        return (
            session.query(cls)
            .filter(cls.invoice_preview_id == invoice_preview_id)
            .order_by(cls.created_at.desc())
            .all()
        )

    @classmethod
    def get_actions_by_user(cls, session, user_id: str, action: ApprovalAction = None):
        """Get all actions performed by a specific user"""
        query = session.query(cls).filter(cls.user_id == user_id)
        if action:
            query = query.filter(cls.action == action)
        return query.order_by(cls.created_at.desc()).all()
