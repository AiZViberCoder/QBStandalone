"""
Invoice Preview Service for managing invoice previews and approval workflow.

This module provides comprehensive functionality for creating, managing, and approving
invoice previews before sending them to QuickBooks. It includes calculation details,
approval workflow, and modification capabilities.
"""

import copy
import logging
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import uuid4

from sqlalchemy.orm import Session

from app.database.connection import get_db_session
from app.models.external_transactions import ExternalTransaction
from app.models.interpreted_rules import InterpretedRule
from app.models.invoice_previews import (
    ApprovalAction,
    ApprovalHistory,
    InvoiceLineItem,
    InvoicePreview,
    InvoiceStatus,
)
from app.services.invoicing.calculation_engine import (
    InvoiceCalculationEngine,
    InvoiceCalculationResult,
)

logger = logging.getLogger(__name__)


class InvoicePreviewService:
    """
    Service for managing invoice previews and approval workflow.

    This service handles the complete lifecycle of invoice previews including:
    - Creation from transactions and policies
    - Calculation with detailed breakdown
    - Approval workflow management
    - Modification capabilities
    - Storage and retrieval
    """

    def __init__(self):
        """Initialize the invoice preview service."""
        self.calculation_engine = InvoiceCalculationEngine()

    def create_invoice_preview(
        self,
        client_id: str,
        transactions: List[ExternalTransaction],
        interpreted_rule: InterpretedRule,
        invoice_date: Optional[date] = None,
        due_date: Optional[date] = None,
        currency: str = "USD",
        notes: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> InvoicePreview:
        """
        Create a new invoice preview from transactions and interpreted rules.

        Args:
            client_id: Client identifier
            transactions: List of transactions to invoice
            interpreted_rule: Interpreted billing rule to apply
            invoice_date: Invoice date (defaults to today)
            due_date: Due date (defaults to 30 days from invoice date)
            currency: Currency code
            notes: Additional notes
            metadata: Additional metadata

        Returns:
            Created InvoicePreview instance

        Raises:
            ValueError: If transactions are empty or invalid
            CalculationError: If calculation fails
        """
        if not transactions:
            raise ValueError("At least one transaction is required")

        # Set default dates
        if invoice_date is None:
            invoice_date = date.today()
        if due_date is None:
            due_date = invoice_date + timedelta(days=30)

        # Calculate invoice using the calculation engine
        calculation_result = self.calculation_engine.calculate_invoice_for_transactions(
            transactions=transactions,
            interpreted_rule=interpreted_rule,
            currency=currency,
        )

        if not calculation_result.is_valid():
            raise ValueError(f"Calculation failed: {calculation_result.errors}")

        # Generate unique preview ID and invoice number
        preview_id = str(uuid4())

        # Create invoice preview
        invoice_preview = InvoicePreview(
            preview_id=preview_id,
            client_id=client_id,
            policy_id=interpreted_rule.client_policy_id,
            interpreted_rule_id=interpreted_rule.id,
            invoice_date=invoice_date,
            due_date=due_date,
            status=InvoiceStatus.DRAFT,
            line_items=calculation_result.to_dict()["line_items"],
            calculation_details=calculation_result.calculation_details,
            applied_policy=calculation_result.applied_policy_snapshot,
            subtotal=calculation_result.subtotal,
            discount_amount=calculation_result.discount_amount,
            tax_amount=Decimal("0.00"),  # Tax calculation can be added later
            total_amount=calculation_result.total_amount,
            currency=currency,
            notes=notes,
            metadata=metadata or {},
        )

        # Generate invoice number
        with get_db_session() as session:
            invoice_preview.invoice_number = InvoicePreview.generate_invoice_number(
                session, client_id
            )

            # Save to database
            session.add(invoice_preview)
            session.commit()
            session.refresh(invoice_preview)

            # Create structured line items
            self._create_structured_line_items(
                session, invoice_preview, calculation_result
            )

            # Add initial approval history entry
            ApprovalHistory.create_entry(
                session=session,
                invoice_preview_id=invoice_preview.id,
                action=ApprovalAction.SUBMITTED,
                user_id="system",
                notes="Invoice preview created automatically",
            )

            session.commit()

        logger.info(
            f"Created invoice preview {invoice_preview.invoice_number} for client {client_id}"
        )
        return invoice_preview

    def _create_structured_line_items(
        self,
        session: Session,
        invoice_preview: InvoicePreview,
        calculation_result: InvoiceCalculationResult,
    ) -> None:
        """Create structured line items from calculation result."""
        for i, line_item in enumerate(calculation_result.line_items, 1):
            structured_item = InvoiceLineItem(
                invoice_preview_id=invoice_preview.id,
                line_number=i,
                item_code=line_item.item_code,
                description=line_item.description,
                quantity=line_item.quantity,
                rate=line_item.rate,
                amount=line_item.amount,
                tax_code=None,  # Can be set based on business rules
            )
            session.add(structured_item)

    def get_invoice_preview(self, preview_id: str) -> Optional[InvoicePreview]:
        """
        Retrieve an invoice preview by its preview ID.

        Args:
            preview_id: Unique preview identifier

        Returns:
            InvoicePreview instance or None if not found
        """
        with get_db_session() as session:
            return InvoicePreview.get_by_preview_id(session, preview_id)

    def get_invoice_preview_by_number(
        self, invoice_number: str
    ) -> Optional[InvoicePreview]:
        """
        Retrieve an invoice preview by its invoice number.

        Args:
            invoice_number: Invoice number

        Returns:
            InvoicePreview instance or None if not found
        """
        with get_db_session() as session:
            return InvoicePreview.get_by_invoice_number(session, invoice_number)

    def get_pending_approval_previews(self) -> List[InvoicePreview]:
        """
        Get all invoice previews pending approval.

        Returns:
            List of InvoicePreview instances pending approval
        """
        with get_db_session() as session:
            return InvoicePreview.get_pending_approval(session)

    def get_approved_unsent_previews(self) -> List[InvoicePreview]:
        """
        Get all approved invoice previews that haven't been sent to QuickBooks.

        Returns:
            List of approved InvoicePreview instances
        """
        with get_db_session() as session:
            return InvoicePreview.get_approved_unsent(session)

    def get_client_previews(
        self, client_id: str, status: Optional[InvoiceStatus] = None
    ) -> List[InvoicePreview]:
        """
        Get invoice previews for a specific client.

        Args:
            client_id: Client identifier
            status: Optional status filter

        Returns:
            List of InvoicePreview instances for the client
        """
        with get_db_session() as session:
            return InvoicePreview.get_for_client(session, client_id, status)

    def submit_for_approval(
        self, preview_id: str, submitted_by: str, notes: Optional[str] = None
    ) -> InvoicePreview:
        """
        Submit an invoice preview for approval.

        Args:
            preview_id: Preview identifier
            submitted_by: User submitting for approval
            notes: Optional notes

        Returns:
            Updated InvoicePreview instance

        Raises:
            ValueError: If preview cannot be submitted
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            if not invoice_preview.can_be_edited:
                raise ValueError(
                    f"Invoice preview {preview_id} cannot be submitted for approval"
                )

            invoice_preview.submit_for_approval(submitted_by, notes)
            session.commit()
            session.refresh(invoice_preview)

            logger.info(
                f"Invoice preview {invoice_preview.invoice_number} submitted for approval by {submitted_by}"
            )
            return invoice_preview

    def approve_invoice_preview(
        self, preview_id: str, approved_by: str, notes: Optional[str] = None
    ) -> InvoicePreview:
        """
        Approve an invoice preview.

        Args:
            preview_id: Preview identifier
            approved_by: User approving the preview
            notes: Optional approval notes

        Returns:
            Updated InvoicePreview instance

        Raises:
            ValueError: If preview cannot be approved
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            if not invoice_preview.can_be_approved:
                raise ValueError(f"Invoice preview {preview_id} cannot be approved")

            invoice_preview.approve(approved_by, notes)
            session.commit()
            session.refresh(invoice_preview)

            logger.info(
                f"Invoice preview {invoice_preview.invoice_number} approved by {approved_by}"
            )
            return invoice_preview

    def reject_invoice_preview(
        self, preview_id: str, rejected_by: str, notes: Optional[str] = None
    ) -> InvoicePreview:
        """
        Reject an invoice preview.

        Args:
            preview_id: Preview identifier
            rejected_by: User rejecting the preview
            notes: Optional rejection notes

        Returns:
            Updated InvoicePreview instance

        Raises:
            ValueError: If preview cannot be rejected
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            if not invoice_preview.can_be_approved:
                raise ValueError(f"Invoice preview {preview_id} cannot be rejected")

            invoice_preview.reject(rejected_by, notes)
            session.commit()
            session.refresh(invoice_preview)

            logger.info(
                f"Invoice preview {invoice_preview.invoice_number} rejected by {rejected_by}"
            )
            return invoice_preview

    def modify_invoice_preview(
        self,
        preview_id: str,
        modified_by: str,
        modifications: Dict[str, Any],
        notes: Optional[str] = None,
    ) -> InvoicePreview:
        """
        Modify an invoice preview with manual adjustments.

        Args:
            preview_id: Preview identifier
            modified_by: User making modifications
            modifications: Dictionary of modifications to apply
            notes: Optional modification notes

        Returns:
            Updated InvoicePreview instance

        Raises:
            ValueError: If preview cannot be modified or modifications are invalid
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            if not invoice_preview.can_be_edited:
                raise ValueError(f"Invoice preview {preview_id} cannot be modified")

            # Store previous values for audit trail
            previous_values = {
                "line_items": copy.deepcopy(invoice_preview.line_items),
                "subtotal": float(invoice_preview.subtotal),
                "discount_amount": float(invoice_preview.discount_amount),
                "total_amount": float(invoice_preview.total_amount),
                "notes": invoice_preview.notes,
            }

            # Apply modifications
            new_values = {}

            if "line_items" in modifications:
                invoice_preview.line_items = modifications["line_items"]
                new_values["line_items"] = modifications["line_items"]

            if "subtotal" in modifications:
                invoice_preview.subtotal = Decimal(str(modifications["subtotal"]))
                new_values["subtotal"] = modifications["subtotal"]

            if "discount_amount" in modifications:
                invoice_preview.discount_amount = Decimal(
                    str(modifications["discount_amount"])
                )
                new_values["discount_amount"] = modifications["discount_amount"]

            if "notes" in modifications:
                invoice_preview.notes = modifications["notes"]
                new_values["notes"] = modifications["notes"]

            # Recalculate total
            invoice_preview.calculate_totals()
            new_values["total_amount"] = float(invoice_preview.total_amount)

            # Update status to draft if it was pending approval
            if invoice_preview.status == InvoiceStatus.PENDING_APPROVAL:
                invoice_preview.status = InvoiceStatus.DRAFT
                new_values["status"] = InvoiceStatus.DRAFT.value

            # Add approval history entry
            ApprovalHistory.create_entry(
                session=session,
                invoice_preview_id=invoice_preview.id,
                action=ApprovalAction.MODIFIED,
                user_id=modified_by,
                notes=notes,
                previous_values=previous_values,
                new_values=new_values,
            )

            session.commit()
            session.refresh(invoice_preview)

            logger.info(
                f"Invoice preview {invoice_preview.invoice_number} modified by {modified_by}"
            )
            return invoice_preview

    def cancel_invoice_preview(
        self, preview_id: str, cancelled_by: str, notes: Optional[str] = None
    ) -> InvoicePreview:
        """
        Cancel an invoice preview.

        Args:
            preview_id: Preview identifier
            cancelled_by: User cancelling the preview
            notes: Optional cancellation notes

        Returns:
            Updated InvoicePreview instance

        Raises:
            ValueError: If preview cannot be cancelled
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            if not invoice_preview.can_be_edited:
                raise ValueError(f"Invoice preview {preview_id} cannot be cancelled")

            invoice_preview.cancel(cancelled_by, notes)
            session.commit()
            session.refresh(invoice_preview)

            logger.info(
                f"Invoice preview {invoice_preview.invoice_number} cancelled by {cancelled_by}"
            )
            return invoice_preview

    def mark_as_sent_to_quickbooks(
        self, preview_id: str, qb_invoice_id: str, sent_by: Optional[str] = None
    ) -> InvoicePreview:
        """
        Mark an invoice preview as sent to QuickBooks.

        Args:
            preview_id: Preview identifier
            qb_invoice_id: QuickBooks invoice ID
            sent_by: User who sent the invoice

        Returns:
            Updated InvoicePreview instance

        Raises:
            ValueError: If preview cannot be marked as sent
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            if not invoice_preview.can_be_sent:
                raise ValueError(
                    f"Invoice preview {preview_id} cannot be marked as sent"
                )

            invoice_preview.mark_as_sent(qb_invoice_id, sent_by)
            session.commit()
            session.refresh(invoice_preview)

            logger.info(
                f"Invoice preview {invoice_preview.invoice_number} marked as sent to QuickBooks"
            )
            return invoice_preview

    def get_approval_history(self, preview_id: str) -> List[ApprovalHistory]:
        """
        Get approval history for an invoice preview.

        Args:
            preview_id: Preview identifier

        Returns:
            List of ApprovalHistory entries
        """
        with get_db_session() as session:
            return ApprovalHistory.get_history_for_invoice(session, preview_id)

    def get_calculation_details(self, preview_id: str) -> Dict[str, Any]:
        """
        Get detailed calculation breakdown for an invoice preview.

        Args:
            preview_id: Preview identifier

        Returns:
            Dictionary with calculation details

        Raises:
            ValueError: If preview not found
        """
        invoice_preview = self.get_invoice_preview(preview_id)
        if not invoice_preview:
            raise ValueError(f"Invoice preview {preview_id} not found")

        return {
            "calculation_details": invoice_preview.get_calculation_details(),
            "applied_policy": invoice_preview.get_applied_policy(),
            "line_items": invoice_preview.get_line_items(),
            "totals": {
                "subtotal": float(invoice_preview.subtotal),
                "discount_amount": float(invoice_preview.discount_amount),
                "tax_amount": float(invoice_preview.tax_amount),
                "total_amount": float(invoice_preview.total_amount),
                "currency": invoice_preview.currency,
            },
        }

    def validate_preview_for_quickbooks(self, preview_id: str) -> Dict[str, Any]:
        """
        Validate an invoice preview for QuickBooks submission.

        Args:
            preview_id: Preview identifier

        Returns:
            Dictionary with validation results

        Raises:
            ValueError: If preview not found
        """
        invoice_preview = self.get_invoice_preview(preview_id)
        if not invoice_preview:
            raise ValueError(f"Invoice preview {preview_id} not found")

        validation_result = {
            "is_valid": True,
            "errors": [],
            "warnings": [],
            "quickbooks_format": None,
        }

        # Check if preview is approved
        if not invoice_preview.is_approved:
            validation_result["is_valid"] = False
            validation_result["errors"].append(
                "Invoice preview must be approved before sending to QuickBooks"
            )

        # Check if already sent
        if invoice_preview.is_sent:
            validation_result["is_valid"] = False
            validation_result["errors"].append(
                "Invoice preview has already been sent to QuickBooks"
            )

        # Validate amounts
        if invoice_preview.total_amount <= 0:
            validation_result["is_valid"] = False
            validation_result["errors"].append("Total amount must be greater than zero")

        # Validate line items
        if not invoice_preview.line_items:
            validation_result["is_valid"] = False
            validation_result["errors"].append(
                "Invoice must have at least one line item"
            )

        # Check for required fields
        if not invoice_preview.client_id:
            validation_result["is_valid"] = False
            validation_result["errors"].append("Client ID is required")

        if not invoice_preview.invoice_date:
            validation_result["is_valid"] = False
            validation_result["errors"].append("Invoice date is required")

        # Generate QuickBooks format if valid
        if validation_result["is_valid"]:
            validation_result["quickbooks_format"] = (
                invoice_preview.to_quickbooks_format()
            )

        return validation_result
