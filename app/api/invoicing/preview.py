"""
Invoice Preview API endpoints.

This module provides REST API endpoints for invoice preview management,
including creation, retrieval, modification, and validation.
"""

import logging
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db_session
from app.models.external_transactions import ExternalTransaction
from app.models.interpreted_rules import InterpretedRule
from app.models.invoice_previews import InvoiceStatus
from app.services.invoicing.preview_service import InvoicePreviewService
from app.utils.pagination import PaginatedResponse, PaginationParams

logger = logging.getLogger(__name__)
router = APIRouter()


# Pydantic models for request/response
class InvoicePreviewCreateRequest(BaseModel):
    """Request model for creating invoice previews"""

    client_id: str = Field(..., description="Client identifier")
    transaction_ids: List[str] = Field(
        ..., description="List of transaction IDs to invoice"
    )
    interpreted_rule_id: int = Field(..., description="Interpreted rule ID to apply")
    invoice_date: Optional[date] = Field(
        None, description="Invoice date (defaults to today)"
    )
    due_date: Optional[date] = Field(
        None, description="Due date (defaults to 30 days from invoice date)"
    )
    currency: str = Field("USD", description="Currency code")
    notes: Optional[str] = Field(None, description="Additional notes")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")


class InvoicePreviewModifyRequest(BaseModel):
    """Request model for modifying invoice previews"""

    line_items: Optional[List[Dict[str, Any]]] = Field(
        None, description="Updated line items"
    )
    subtotal: Optional[Decimal] = Field(None, description="Updated subtotal")
    discount_amount: Optional[Decimal] = Field(
        None, description="Updated discount amount"
    )
    notes: Optional[str] = Field(None, description="Updated notes")


class InvoicePreviewResponse(BaseModel):
    """Response model for invoice previews"""

    preview_id: str
    invoice_number: str
    client_id: str
    invoice_date: date
    due_date: date
    status: str
    line_items: List[Dict[str, Any]]
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    currency: str
    notes: Optional[str]
    calculation_details: Optional[Dict[str, Any]]
    applied_policy: Optional[Dict[str, Any]]
    metadata: Optional[Dict[str, Any]]
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class InvoicePreviewListResponse(PaginatedResponse[InvoicePreviewResponse]):
    """Response model for invoice preview lists"""

    pass


class CalculationDetailsResponse(BaseModel):
    """Response model for calculation details"""

    calculation_details: Dict[str, Any]
    applied_policy: Dict[str, Any]
    line_items: List[Dict[str, Any]]
    totals: Dict[str, Any]


class ValidationResponse(BaseModel):
    """Response model for validation results"""

    is_valid: bool
    errors: List[str]
    warnings: List[str]
    quickbooks_format: Optional[Dict[str, Any]]


# Dependency injection
def get_preview_service() -> InvoicePreviewService:
    """Get invoice preview service instance."""
    return InvoicePreviewService()


# API Endpoints
@router.post("/", response_model=InvoicePreviewResponse, status_code=201)
async def create_invoice_preview(
    request: InvoicePreviewCreateRequest,
    preview_service: InvoicePreviewService = Depends(get_preview_service),
    session: Session = Depends(get_db_session),
):
    """
    Create a new invoice preview from transactions and interpreted rules.

    This endpoint creates an invoice preview by applying interpreted billing rules
    to a set of transactions for a specific client.
    """
    try:
        # Get transactions
        transactions = []
        for transaction_id in request.transaction_ids:
            transaction = (
                session.query(ExternalTransaction)
                .filter(ExternalTransaction.transaction_id == transaction_id)
                .first()
            )
            if not transaction:
                raise HTTPException(
                    status_code=404, detail=f"Transaction {transaction_id} not found"
                )
            transactions.append(transaction)

        # Get interpreted rule
        interpreted_rule = (
            session.query(InterpretedRule)
            .filter(InterpretedRule.id == request.interpreted_rule_id)
            .first()
        )
        if not interpreted_rule:
            raise HTTPException(
                status_code=404,
                detail=f"Interpreted rule {request.interpreted_rule_id} not found",
            )

        # Create invoice preview
        invoice_preview = preview_service.create_invoice_preview(
            client_id=request.client_id,
            transactions=transactions,
            interpreted_rule=interpreted_rule,
            invoice_date=request.invoice_date,
            due_date=request.due_date,
            currency=request.currency,
            notes=request.notes,
            metadata=request.metadata,
        )

        return InvoicePreviewResponse.from_orm(invoice_preview)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating invoice preview: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/{preview_id}", response_model=InvoicePreviewResponse)
async def get_invoice_preview(
    preview_id: str = Path(..., description="Invoice preview ID"),
    preview_service: InvoicePreviewService = Depends(get_preview_service),
):
    """
    Get an invoice preview by its ID.

    Returns the complete invoice preview data including line items,
    calculation details, and metadata.
    """
    try:
        invoice_preview = preview_service.get_invoice_preview(preview_id)
        if not invoice_preview:
            raise HTTPException(
                status_code=404, detail=f"Invoice preview {preview_id} not found"
            )

        return InvoicePreviewResponse.from_orm(invoice_preview)

    except Exception as e:
        logger.error(f"Error retrieving invoice preview: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/number/{invoice_number}", response_model=InvoicePreviewResponse)
async def get_invoice_preview_by_number(
    invoice_number: str = Path(..., description="Invoice number"),
    preview_service: InvoicePreviewService = Depends(get_preview_service),
):
    """
    Get an invoice preview by its invoice number.

    Returns the complete invoice preview data for the specified invoice number.
    """
    try:
        invoice_preview = preview_service.get_invoice_preview_by_number(invoice_number)
        if not invoice_preview:
            raise HTTPException(
                status_code=404,
                detail=f"Invoice preview with number {invoice_number} not found",
            )

        return InvoicePreviewResponse.from_orm(invoice_preview)

    except Exception as e:
        logger.error(f"Error retrieving invoice preview by number: {e}")
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.get("/", response_model=InvoicePreviewListResponse)
async def list_invoice_previews(
    pagination: PaginationParams = Depends(),
    client_id: Optional[str] = Query(None, description="Filter by client ID"),
    status: Optional[InvoiceStatus] = Query(None, description="Filter by status"),
    preview_service: InvoicePreviewService = Depends(get_preview_service),
):
    """
    List invoice previews with optional filtering and pagination.

    Returns a paginated list of invoice previews, optionally filtered
    by client ID and/or status.
    """
    try:
        if client_id:
            previews = preview_service.get_client_previews(client_id, status)
        else:
            if status == InvoiceStatus.PENDING_APPROVAL:
                previews = preview_service.get_pending_approval_previews()
            elif status == InvoiceStatus.APPROVED:
                previews = preview_service.get_approved_unsent_previews()
            else:
                # For other statuses or no status filter, we'd need to implement
                # a more general query method in the service
                raise HTTPException(
                    status_code=400,
                    detail="Status filtering not implemented for this endpoint",
                )

        # Apply pagination
        total_count = len(previews)
        start_idx = pagination.offset
        end_idx = start_idx + pagination.limit
        paginated_previews = previews[start_idx:end_idx]

        preview_responses = [
            InvoicePreviewResponse.from_orm(p) for p in paginated_previews
        ]

        return InvoicePreviewListResponse.create(
            items=preview_responses, total=total_count, pagination=pagination
        )

    except Exception as e:
        logger.error(f"Error listing invoice previews: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.put("/{preview_id}", response_model=InvoicePreviewResponse)
async def modify_invoice_preview(
    request: InvoicePreviewModifyRequest,
    preview_id: str = Path(..., description="Invoice preview ID"),
    modified_by: str = Query(..., description="User making modifications"),
    notes: Optional[str] = Query(None, description="Modification notes"),
    preview_service: InvoicePreviewService = Depends(get_preview_service),
):
    """
    Modify an invoice preview with manual adjustments.

    Allows manual modification of line items, amounts, and notes
    while maintaining audit trail of changes.
    """
    try:
        modifications = {}
        if request.line_items is not None:
            modifications["line_items"] = request.line_items
        if request.subtotal is not None:
            modifications["subtotal"] = request.subtotal
        if request.discount_amount is not None:
            modifications["discount_amount"] = request.discount_amount
        if request.notes is not None:
            modifications["notes"] = request.notes

        if not modifications:
            raise HTTPException(status_code=400, detail="No modifications provided")

        invoice_preview = preview_service.modify_invoice_preview(
            preview_id=preview_id,
            modified_by=modified_by,
            modifications=modifications,
            notes=notes,
        )

        return InvoicePreviewResponse.from_orm(invoice_preview)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error modifying invoice preview: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/{preview_id}", response_model=InvoicePreviewResponse)
async def cancel_invoice_preview(
    preview_id: str = Path(..., description="Invoice preview ID"),
    cancelled_by: str = Query(..., description="User cancelling the preview"),
    notes: Optional[str] = Query(None, description="Cancellation notes"),
    preview_service: InvoicePreviewService = Depends(get_preview_service),
):
    """
    Cancel an invoice preview.

    Marks the invoice preview as cancelled and maintains audit trail.
    """
    try:
        invoice_preview = preview_service.cancel_invoice_preview(
            preview_id=preview_id, cancelled_by=cancelled_by, notes=notes
        )

        return InvoicePreviewResponse.from_orm(invoice_preview)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Error cancelling invoice preview: {e}")
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.get(
    "/{preview_id}/calculation-details", response_model=CalculationDetailsResponse
)
async def get_calculation_details(
    preview_id: str = Path(..., description="Invoice preview ID"),
    preview_service: InvoicePreviewService = Depends(get_preview_service),
):
    """
    Get detailed calculation breakdown for an invoice preview.

    Returns comprehensive calculation details including applied rules,
    line item breakdown, and totals.
    """
    try:
        calculation_details = preview_service.get_calculation_details(preview_id)
        return CalculationDetailsResponse(**calculation_details)

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting calculation details: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/{preview_id}/validation", response_model=ValidationResponse)
async def validate_preview_for_quickbooks(
    preview_id: str = Path(..., description="Invoice preview ID"),
    preview_service: InvoicePreviewService = Depends(get_preview_service),
):
    """
    Validate an invoice preview for QuickBooks submission.

    Performs comprehensive validation including approval status,
    amount validation, and QuickBooks format preparation.
    """
    try:
        validation_result = preview_service.validate_preview_for_quickbooks(preview_id)
        return ValidationResponse(**validation_result)

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error validating invoice preview: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/{preview_id}/approval-history")
async def get_approval_history(
    preview_id: str = Path(..., description="Invoice preview ID"),
    preview_service: InvoicePreviewService = Depends(get_preview_service),
):
    """
    Get approval history for an invoice preview.

    Returns the complete audit trail of approval actions and modifications.
    """
    try:
        approval_history = preview_service.get_approval_history(preview_id)
        return {
            "preview_id": preview_id,
            "approval_history": [
                {
                    "action": entry.action.value,
                    "user_id": entry.user_id,
                    "notes": entry.notes,
                    "previous_values": entry.get_previous_values(),
                    "new_values": entry.get_new_values(),
                    "metadata": entry.get_metadata(),
                    "created_at": entry.created_at.isoformat(),
                }
                for entry in approval_history
            ],
        }

    except Exception as e:
        logger.error(f"Error getting approval history: {e}")
        raise HTTPException(status_code=500, detail="Internal server error") from e
