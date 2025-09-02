"""
Invoice Generation API endpoints.

This module provides REST API endpoints for invoice generation with line items,
discounts, taxes, and optimization capabilities.
"""

import logging
from decimal import Decimal
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field, validator

from app.services.invoicing.invoice_generator import (
    DiscountRule,
    InvoiceGeneratorService,
    InvoiceLineItemData,
    TaxRule,
)
from app.services.invoicing.preview_service import InvoicePreviewService

logger = logging.getLogger(__name__)
router = APIRouter()


# Pydantic models for request/response
class LineItemDataRequest(BaseModel):
    """Request model for line item data"""

    description: str = Field(..., description="Line item description")
    quantity: Decimal = Field(..., description="Quantity")
    rate: Decimal = Field(..., description="Rate per unit")
    amount: Optional[Decimal] = Field(
        None, description="Total amount (calculated if not provided)"
    )
    item_code: Optional[str] = Field(None, description="Item code or SKU")
    tax_code: Optional[str] = Field(None, description="Tax code")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")

    @validator("quantity", "rate")
    def validate_positive_values(cls, v):
        if v <= 0:
            raise ValueError("Quantity and rate must be positive")
        return v


class DiscountRuleRequest(BaseModel):
    """Request model for discount rules"""

    discount_type: str = Field(..., description="Type: percentage, amount, or tiered")
    value: Decimal = Field(..., description="Discount value")
    description: str = Field(..., description="Discount description")
    conditions: Optional[Dict[str, Any]] = Field(
        None, description="Discount conditions"
    )
    priority: int = Field(0, description="Priority (higher = applied first)")

    @validator("discount_type")
    def validate_discount_type(cls, v):
        if v not in ["percentage", "amount", "tiered"]:
            raise ValueError("Discount type must be percentage, amount, or tiered")
        return v

    @validator("value")
    def validate_value(cls, v):
        if v < 0:
            raise ValueError("Discount value must be non-negative")
        return v


class TaxRuleRequest(BaseModel):
    """Request model for tax rules"""

    tax_rate: Decimal = Field(..., description="Tax rate percentage")
    tax_name: str = Field(..., description="Tax name")
    tax_code: str = Field(..., description="Tax code")
    applies_to: Optional[List[str]] = Field(
        None, description="List of item codes to apply tax to"
    )

    @validator("tax_rate")
    def validate_tax_rate(cls, v):
        if v < 0 or v > 100:
            raise ValueError("Tax rate must be between 0 and 100")
        return v


class GenerateInvoiceRequest(BaseModel):
    """Request model for generating invoices from previews"""

    additional_line_items: Optional[List[LineItemDataRequest]] = Field(
        None, description="Additional line items"
    )
    discount_rules: Optional[List[DiscountRuleRequest]] = Field(
        None, description="Discount rules to apply"
    )
    tax_rules: Optional[List[TaxRuleRequest]] = Field(
        None, description="Tax rules to apply"
    )
    notes: Optional[str] = Field(None, description="Additional notes")


class AddLineItemRequest(BaseModel):
    """Request model for adding line items to existing previews"""

    line_item: LineItemDataRequest
    recalculate: bool = Field(True, description="Whether to recalculate totals")


class ApplyDiscountRequest(BaseModel):
    """Request model for applying discounts to existing previews"""

    discount_rule: DiscountRuleRequest


class ApplyTaxRequest(BaseModel):
    """Request model for applying taxes to existing previews"""

    tax_rule: TaxRuleRequest


class OptimizationRulesRequest(BaseModel):
    """Request model for invoice optimization"""

    group_similar_items: bool = Field(False, description="Group similar line items")
    sort_by_amount: bool = Field(False, description="Sort line items by amount")


class ValidationResultResponse(BaseModel):
    """Response model for validation results"""

    is_valid: bool
    errors: List[str]
    warnings: List[str]
    suggestions: List[str]


# Dependency injection
def get_invoice_generator_service() -> InvoiceGeneratorService:
    """Get invoice generator service instance."""
    return InvoiceGeneratorService()


def get_preview_service() -> InvoicePreviewService:
    """Get invoice preview service instance."""
    return InvoicePreviewService()


# API Endpoints
@router.post("/{preview_id}/generate", response_model=Dict[str, Any])
async def generate_invoice_from_preview(
    request: GenerateInvoiceRequest,
    preview_id: str = Path(..., description="Source preview ID"),
    generator_service: InvoiceGeneratorService = Depends(get_invoice_generator_service),
):
    """
    Generate a new invoice from an existing preview with additional items and rules.

    Creates a new invoice preview based on an existing one, adding line items,
    applying discount rules, and calculating taxes.
    """
    try:
        # Convert request models to service models
        additional_line_items = []
        if request.additional_line_items:
            additional_line_items = [
                InvoiceLineItemData(
                    description=item.description,
                    quantity=item.quantity,
                    rate=item.rate,
                    amount=item.amount,
                    item_code=item.item_code,
                    tax_code=item.tax_code,
                    metadata=item.metadata or {},
                )
                for item in request.additional_line_items
            ]

        discount_rules = []
        if request.discount_rules:
            discount_rules = [
                DiscountRule(
                    discount_type=rule.discount_type,
                    value=rule.value,
                    description=rule.description,
                    conditions=rule.conditions or {},
                    priority=rule.priority,
                )
                for rule in request.discount_rules
            ]

        tax_rules = []
        if request.tax_rules:
            tax_rules = [
                TaxRule(
                    tax_rate=rule.tax_rate,
                    tax_name=rule.tax_name,
                    tax_code=rule.tax_code,
                    applies_to=rule.applies_to or [],
                )
                for rule in request.tax_rules
            ]

        # Generate new invoice
        new_preview = generator_service.generate_invoice_from_preview(
            preview_id=preview_id,
            additional_line_items=additional_line_items,
            discount_rules=discount_rules,
            tax_rules=tax_rules,
            notes=request.notes,
        )

        return {
            "new_preview_id": new_preview.preview_id,
            "invoice_number": new_preview.invoice_number,
            "total_amount": float(new_preview.total_amount),
            "currency": new_preview.currency,
            "line_items_count": len(new_preview.line_items),
            "discounts_applied": len(discount_rules),
            "taxes_applied": len(tax_rules),
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error generating invoice: {e}")
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.post("/{preview_id}/line-items", response_model=Dict[str, Any])
async def add_line_item_to_preview(
    request: AddLineItemRequest,
    preview_id: str = Path(..., description="Preview ID"),
    generator_service: InvoiceGeneratorService = Depends(get_invoice_generator_service),
):
    """
    Add a line item to an existing invoice preview.

    Adds a single line item to an existing preview and optionally
    recalculates totals.
    """
    try:
        # Convert request to service model
        line_item_data = InvoiceLineItemData(
            description=request.line_item.description,
            quantity=request.line_item.quantity,
            rate=request.line_item.rate,
            amount=request.line_item.amount,
            item_code=request.line_item.item_code,
            tax_code=request.line_item.tax_code,
            metadata=request.line_item.metadata or {},
        )

        # Add line item
        updated_preview = generator_service.add_line_item_to_preview(
            preview_id=preview_id,
            line_item_data=line_item_data,
            recalculate=request.recalculate,
        )

        return {
            "preview_id": updated_preview.preview_id,
            "line_items_count": len(updated_preview.line_items),
            "subtotal": float(updated_preview.subtotal),
            "total_amount": float(updated_preview.total_amount),
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error adding line item: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/{preview_id}/discounts", response_model=Dict[str, Any])
async def apply_discount_to_preview(
    request: ApplyDiscountRequest,
    preview_id: str = Path(..., description="Preview ID"),
    generator_service: InvoiceGeneratorService = Depends(get_invoice_generator_service),
):
    """
    Apply a discount rule to an existing invoice preview.

    Applies a discount rule to the preview and recalculates totals.
    """
    try:
        # Convert request to service model
        discount_rule = DiscountRule(
            discount_type=request.discount_rule.discount_type,
            value=request.discount_rule.value,
            description=request.discount_rule.description,
            conditions=request.discount_rule.conditions or {},
            priority=request.discount_rule.priority,
        )

        # Apply discount
        updated_preview = generator_service.apply_discount_to_preview(
            preview_id=preview_id, discount_rule=discount_rule
        )

        return {
            "preview_id": updated_preview.preview_id,
            "discount_amount": float(updated_preview.discount_amount),
            "total_amount": float(updated_preview.total_amount),
            "discount_description": discount_rule.description,
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Error applying discount: {e}")
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.post("/{preview_id}/taxes", response_model=Dict[str, Any])
async def apply_tax_to_preview(
    request: ApplyTaxRequest,
    preview_id: str = Path(..., description="Preview ID"),
    generator_service: InvoiceGeneratorService = Depends(get_invoice_generator_service),
):
    """
    Apply a tax rule to an existing invoice preview.

    Applies a tax rule to the preview and recalculates totals.
    """
    try:
        # Convert request to service model
        tax_rule = TaxRule(
            tax_rate=request.tax_rule.tax_rate,
            tax_name=request.tax_rule.tax_name,
            tax_code=request.tax_rule.tax_code,
            applies_to=request.tax_rule.applies_to or [],
        )

        # Apply tax
        updated_preview = generator_service.apply_tax_to_preview(
            preview_id=preview_id, tax_rule=tax_rule
        )

        return {
            "preview_id": updated_preview.preview_id,
            "tax_amount": float(updated_preview.tax_amount),
            "total_amount": float(updated_preview.total_amount),
            "tax_name": tax_rule.tax_name,
            "tax_rate": float(tax_rule.tax_rate),
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error applying tax: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/{preview_id}/optimize", response_model=Dict[str, Any])
async def optimize_invoice_structure(
    request: OptimizationRulesRequest,
    preview_id: str = Path(..., description="Preview ID"),
    generator_service: InvoiceGeneratorService = Depends(get_invoice_generator_service),
):
    """
    Optimize invoice structure based on business rules.

    Applies optimization rules to improve invoice readability and structure.
    """
    try:
        # Convert request to optimization rules
        optimization_rules = {
            "group_similar_items": request.group_similar_items,
            "sort_by_amount": request.sort_by_amount,
        }

        # Optimize invoice
        optimized_preview = generator_service.optimize_invoice_structure(
            preview_id=preview_id, optimization_rules=optimization_rules
        )

        return {
            "preview_id": optimized_preview.preview_id,
            "line_items_count": len(optimized_preview.line_items),
            "optimization_applied": True,
            "group_similar_items": request.group_similar_items,
            "sort_by_amount": request.sort_by_amount,
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error optimizing invoice: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/{preview_id}/validate", response_model=ValidationResultResponse)
async def validate_invoice_structure(
    preview_id: str = Path(..., description="Preview ID"),
    generator_service: InvoiceGeneratorService = Depends(get_invoice_generator_service),
):
    """
    Validate invoice structure for completeness and accuracy.

    Performs comprehensive validation of the invoice structure including
    line items, amounts, and business rules.
    """
    try:
        validation_result = generator_service.validate_invoice_structure(preview_id)
        return ValidationResultResponse(**validation_result)

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error validating invoice: {e}")
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.get("/{preview_id}/line-items")
async def get_line_items(
    preview_id: str = Path(..., description="Preview ID"),
    preview_service: InvoicePreviewService = Depends(get_preview_service),
):
    """
    Get line items for an invoice preview.

    Returns the complete list of line items with their details.
    """
    try:
        invoice_preview = preview_service.get_invoice_preview(preview_id)
        if not invoice_preview:
            raise HTTPException(
                status_code=404, detail=f"Invoice preview {preview_id} not found"
            )

        return {
            "preview_id": preview_id,
            "line_items": invoice_preview.get_line_items(),
            "line_items_count": len(invoice_preview.line_items),
            "subtotal": float(invoice_preview.subtotal),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting line items: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/{preview_id}/totals")
async def get_invoice_totals(
    preview_id: str = Path(..., description="Preview ID"),
    preview_service: InvoicePreviewService = Depends(get_preview_service),
):
    """
    Get invoice totals and breakdown.

    Returns the complete financial breakdown including subtotal,
    discounts, taxes, and total amount.
    """
    try:
        invoice_preview = preview_service.get_invoice_preview(preview_id)
        if not invoice_preview:
            raise HTTPException(
                status_code=404, detail=f"Invoice preview {preview_id} not found"
            )

        return {
            "preview_id": preview_id,
            "subtotal": float(invoice_preview.subtotal),
            "discount_amount": float(invoice_preview.discount_amount),
            "tax_amount": float(invoice_preview.tax_amount),
            "total_amount": float(invoice_preview.total_amount),
            "currency": invoice_preview.currency,
            "line_items_count": len(invoice_preview.line_items),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting invoice totals: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/discount-types")
async def get_available_discount_types():
    """
    Get available discount types and their descriptions.

    Returns information about the different types of discounts
    that can be applied to invoices.
    """
    return {
        "discount_types": [
            {
                "type": "percentage",
                "description": "Percentage discount applied to subtotal",
                "example": "10% discount on orders over $1000",
            },
            {
                "type": "amount",
                "description": "Fixed amount discount",
                "example": "$50 discount for new customers",
            },
            {
                "type": "tiered",
                "description": "Tiered discount based on amount ranges",
                "example": "0-1000: 5%, 1001-5000: 10%, 5000+: 15%",
            },
        ]
    }


@router.get("/tax-types")
async def get_available_tax_types():
    """
    Get available tax types and their descriptions.

    Returns information about the different types of taxes
    that can be applied to invoices.
    """
    return {
        "tax_types": [
            {
                "type": "general",
                "description": "General sales tax applied to entire invoice",
                "example": "8.5% state sales tax",
            },
            {
                "type": "item_specific",
                "description": "Tax applied to specific line items only",
                "example": "Luxury tax on high-value items",
            },
            {
                "type": "exempt",
                "description": "Tax-exempt items or services",
                "example": "Educational services exempt from sales tax",
            },
        ]
    }
