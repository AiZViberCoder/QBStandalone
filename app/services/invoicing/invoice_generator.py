"""
Invoice Generator Service for creating structured invoices with line items and discounts.

This module provides comprehensive invoice generation capabilities including
line item management, discount calculations, tax handling, and QuickBooks integration.
"""

import copy
import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List, Optional
from uuid import uuid4

from sqlalchemy.orm import Session

from app.database.connection import get_db_session
from app.models.invoice_previews import InvoiceLineItem, InvoicePreview, InvoiceStatus
from app.services.invoicing.calculation_engine import (
    InvoiceCalculationEngine,
)
from app.services.invoicing.preview_service import InvoicePreviewService

logger = logging.getLogger(__name__)


@dataclass
class DiscountRule:
    """Represents a discount rule for invoice generation"""

    discount_type: str  # 'percentage', 'amount', 'tiered'
    value: Decimal
    description: str
    conditions: Dict[str, Any] = field(default_factory=dict)
    priority: int = 0

    def __post_init__(self):
        """Ensure decimal fields are properly typed."""
        self.value = Decimal(str(self.value))


@dataclass
class TaxRule:
    """Represents a tax rule for invoice generation"""

    tax_rate: Decimal
    tax_name: str
    tax_code: str
    applies_to: List[str] = field(default_factory=list)  # Line item codes

    def __post_init__(self):
        """Ensure decimal fields are properly typed."""
        self.tax_rate = Decimal(str(self.tax_rate))


@dataclass
class InvoiceLineItemData:
    """Represents line item data for invoice generation"""

    description: str
    quantity: Decimal
    rate: Decimal
    amount: Optional[Decimal] = None
    item_code: Optional[str] = None
    tax_code: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Ensure decimal fields are properly typed and calculate amount if not provided."""
        self.quantity = Decimal(str(self.quantity))
        self.rate = Decimal(str(self.rate))

        if self.amount is None:
            self.amount = self.quantity * self.rate
        else:
            self.amount = Decimal(str(self.amount))


class InvoiceGeneratorService:
    """
    Service for generating structured invoices with line items and discounts.

    This service handles the complete invoice generation process including:
    - Line item creation and management
    - Discount application and calculation
    - Tax calculation and application
    - QuickBooks format preparation
    - Invoice validation and optimization
    """

    def __init__(self):
        """Initialize the invoice generator service."""
        self.preview_service = InvoicePreviewService()
        self.calculation_engine = InvoiceCalculationEngine()

    def generate_invoice_from_preview(
        self,
        preview_id: str,
        additional_line_items: Optional[List[InvoiceLineItemData]] = None,
        discount_rules: Optional[List[DiscountRule]] = None,
        tax_rules: Optional[List[TaxRule]] = None,
        notes: Optional[str] = None,
    ) -> InvoicePreview:
        """
        Generate a complete invoice from an existing preview with additional items and rules.

        Args:
            preview_id: Preview identifier
            additional_line_items: Additional line items to add
            discount_rules: Discount rules to apply
            tax_rules: Tax rules to apply
            notes: Additional notes

        Returns:
            Updated InvoicePreview instance

        Raises:
            ValueError: If preview not found or invalid
        """
        # Get the original preview
        original_preview = self.preview_service.get_invoice_preview(preview_id)
        if not original_preview:
            raise ValueError(f"Invoice preview {preview_id} not found")

        # Create a new preview based on the original
        new_preview = self._create_preview_from_existing(
            original_preview,
            additional_line_items or [],
            discount_rules or [],
            tax_rules or [],
            notes,
        )

        return new_preview

    def _create_preview_from_existing(
        self,
        original_preview: InvoicePreview,
        additional_line_items: List[InvoiceLineItemData],
        discount_rules: List[DiscountRule],
        tax_rules: List[TaxRule],
        notes: Optional[str],
    ) -> InvoicePreview:
        """Create a new preview from an existing one with modifications."""
        # Start with original line items
        line_items = copy.deepcopy(original_preview.line_items)

        # Add additional line items
        for item_data in additional_line_items:
            line_item = {
                "description": item_data.description,
                "quantity": float(item_data.quantity),
                "rate": float(item_data.rate),
                "amount": float(item_data.amount),
                "item_code": item_data.item_code,
                "tax_code": item_data.tax_code,
                "metadata": item_data.metadata,
            }
            line_items.append(line_item)

        # Calculate subtotal
        subtotal = sum(Decimal(str(item["amount"])) for item in line_items)

        # Apply discounts
        discount_amount = self._apply_discount_rules(
            subtotal, discount_rules, original_preview.metadata
        )

        # Calculate tax
        tax_amount = self._apply_tax_rules(
            line_items, tax_rules, subtotal - discount_amount
        )

        # Calculate total
        total_amount = subtotal - discount_amount + tax_amount

        # Create new preview
        new_preview = InvoicePreview(
            preview_id=str(uuid4()),
            client_id=original_preview.client_id,
            policy_id=original_preview.policy_id,
            interpreted_rule_id=original_preview.interpreted_rule_id,
            invoice_date=original_preview.invoice_date,
            due_date=original_preview.due_date,
            status=InvoiceStatus.DRAFT,
            line_items=line_items,
            calculation_details={
                "original_preview_id": original_preview.preview_id,
                "additional_line_items": len(additional_line_items),
                "discount_rules_applied": len(discount_rules),
                "tax_rules_applied": len(tax_rules),
                "generation_timestamp": datetime.now().isoformat(),
            },
            applied_policy=original_preview.applied_policy,
            subtotal=subtotal,
            discount_amount=discount_amount,
            tax_amount=tax_amount,
            total_amount=total_amount,
            currency=original_preview.currency,
            notes=notes or original_preview.notes,
            metadata={
                "generated_from_preview": original_preview.preview_id,
                "additional_line_items": [
                    item.__dict__ for item in additional_line_items
                ],
                "discount_rules": [rule.__dict__ for rule in discount_rules],
                "tax_rules": [rule.__dict__ for rule in tax_rules],
            },
        )

        # Generate invoice number and save
        with get_db_session() as session:
            new_preview.invoice_number = InvoicePreview.generate_invoice_number(
                session, original_preview.client_id
            )

            session.add(new_preview)
            session.commit()
            session.refresh(new_preview)

            # Create structured line items
            self._create_structured_line_items_from_data(
                session, new_preview, line_items
            )

            session.commit()

        logger.info(
            f"Generated new invoice {new_preview.invoice_number} from preview {original_preview.preview_id}"
        )
        return new_preview

    def _apply_discount_rules(
        self,
        subtotal: Decimal,
        discount_rules: List[DiscountRule],
        metadata: Dict[str, Any],
    ) -> Decimal:
        """Apply discount rules to calculate total discount."""
        total_discount = Decimal("0.00")

        # Sort rules by priority (higher priority first)
        sorted_rules = sorted(discount_rules, key=lambda x: x.priority, reverse=True)

        for rule in sorted_rules:
            if self._evaluate_discount_conditions(rule, subtotal, metadata):
                discount_amount = self._calculate_discount_amount(rule, subtotal)
                total_discount += discount_amount

                logger.info(f"Applied discount: {rule.description} - {discount_amount}")

        return total_discount

    def _evaluate_discount_conditions(
        self, rule: DiscountRule, subtotal: Decimal, metadata: Dict[str, Any]
    ) -> bool:
        """Evaluate if discount conditions are met."""
        conditions = rule.conditions

        # Check minimum amount
        if "min_amount" in conditions:
            min_amount = Decimal(str(conditions["min_amount"]))
            if subtotal < min_amount:
                return False

        # Check maximum amount
        if "max_amount" in conditions:
            max_amount = Decimal(str(conditions["max_amount"]))
            if subtotal > max_amount:
                return False

        # Check client type
        if "client_type" in conditions:
            client_type = metadata.get("client_type")
            if client_type != conditions["client_type"]:
                return False

        # Check date range
        if "date_from" in conditions and "date_to" in conditions:
            current_date = date.today()
            date_from = datetime.strptime(conditions["date_from"], "%Y-%m-%d").date()
            date_to = datetime.strptime(conditions["date_to"], "%Y-%m-%d").date()

            if not (date_from <= current_date <= date_to):
                return False

        return True

    def _calculate_discount_amount(
        self, rule: DiscountRule, subtotal: Decimal
    ) -> Decimal:
        """Calculate discount amount based on rule type."""
        if rule.discount_type == "percentage":
            return (subtotal * rule.value / Decimal("100")).quantize(
                Decimal("0.01"), ROUND_HALF_UP
            )
        elif rule.discount_type == "amount":
            return min(rule.value, subtotal)  # Don't discount more than subtotal
        elif rule.discount_type == "tiered":
            return self._calculate_tiered_discount(rule, subtotal)
        else:
            logger.warning(f"Unknown discount type: {rule.discount_type}")
            return Decimal("0.00")

    def _calculate_tiered_discount(
        self, rule: DiscountRule, subtotal: Decimal
    ) -> Decimal:
        """Calculate tiered discount based on amount ranges."""
        tiers = rule.conditions.get("tiers", [])

        for tier in tiers:
            min_amount = Decimal(str(tier.get("min_amount", "0")))
            max_amount = Decimal(str(tier.get("max_amount", "999999")))
            discount_rate = Decimal(str(tier.get("discount_rate", "0")))

            if min_amount <= subtotal <= max_amount:
                return (subtotal * discount_rate / Decimal("100")).quantize(
                    Decimal("0.01"), ROUND_HALF_UP
                )

        return Decimal("0.00")

    def _apply_tax_rules(
        self,
        line_items: List[Dict[str, Any]],
        tax_rules: List[TaxRule],
        taxable_amount: Decimal,
    ) -> Decimal:
        """Apply tax rules to calculate total tax."""
        total_tax = Decimal("0.00")

        for rule in tax_rules:
            # Apply tax to specific line items if specified
            if rule.applies_to:
                for item in line_items:
                    if item.get("item_code") in rule.applies_to:
                        item_amount = Decimal(str(item["amount"]))
                        item_tax = (
                            item_amount * rule.tax_rate / Decimal("100")
                        ).quantize(Decimal("0.01"), ROUND_HALF_UP)
                        total_tax += item_tax

                        # Update line item with tax information
                        item["tax_amount"] = float(item_tax)
                        item["tax_code"] = rule.tax_code
                        item["tax_name"] = rule.tax_name
            else:
                # Apply tax to entire taxable amount
                tax_amount = (taxable_amount * rule.tax_rate / Decimal("100")).quantize(
                    Decimal("0.01"), ROUND_HALF_UP
                )
                total_tax += tax_amount

        return total_tax

    def _create_structured_line_items_from_data(
        self,
        session: Session,
        invoice_preview: InvoicePreview,
        line_items_data: List[Dict[str, Any]],
    ) -> None:
        """Create structured line items from line items data."""
        for i, item_data in enumerate(line_items_data, 1):
            structured_item = InvoiceLineItem(
                invoice_preview_id=invoice_preview.id,
                line_number=i,
                item_code=item_data.get("item_code"),
                description=item_data["description"],
                quantity=Decimal(str(item_data["quantity"])),
                rate=Decimal(str(item_data["rate"])),
                amount=Decimal(str(item_data["amount"])),
                tax_code=item_data.get("tax_code"),
            )
            session.add(structured_item)

    def add_line_item_to_preview(
        self,
        preview_id: str,
        line_item_data: InvoiceLineItemData,
        recalculate: bool = True,
    ) -> InvoicePreview:
        """
        Add a single line item to an existing preview.

        Args:
            preview_id: Preview identifier
            line_item_data: Line item data to add
            recalculate: Whether to recalculate totals

        Returns:
            Updated InvoicePreview instance

        Raises:
            ValueError: If preview not found
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            # Add line item to existing items
            line_items = copy.deepcopy(invoice_preview.line_items)

            new_line_item = {
                "description": line_item_data.description,
                "quantity": float(line_item_data.quantity),
                "rate": float(line_item_data.rate),
                "amount": float(line_item_data.amount),
                "item_code": line_item_data.item_code,
                "tax_code": line_item_data.tax_code,
                "metadata": line_item_data.metadata,
            }

            line_items.append(new_line_item)
            invoice_preview.line_items = line_items

            if recalculate:
                invoice_preview.calculate_totals()

            session.commit()
            session.refresh(invoice_preview)

            logger.info(f"Added line item to preview {preview_id}")
            return invoice_preview

    def apply_discount_to_preview(
        self, preview_id: str, discount_rule: DiscountRule
    ) -> InvoicePreview:
        """
        Apply a discount rule to an existing preview.

        Args:
            preview_id: Preview identifier
            discount_rule: Discount rule to apply

        Returns:
            Updated InvoicePreview instance

        Raises:
            ValueError: If preview not found
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            # Apply discount
            discount_amount = self._apply_discount_rules(
                invoice_preview.subtotal, [discount_rule], invoice_preview.metadata
            )

            invoice_preview.discount_amount = discount_amount
            invoice_preview.calculate_totals()

            # Update calculation details
            calculation_details = invoice_preview.get_calculation_details()
            calculation_details["discounts_applied"] = calculation_details.get(
                "discounts_applied", []
            )
            calculation_details["discounts_applied"].append(
                {
                    "description": discount_rule.description,
                    "amount": float(discount_amount),
                    "type": discount_rule.discount_type,
                    "applied_at": datetime.now().isoformat(),
                }
            )

            invoice_preview.calculation_details = calculation_details
            session.commit()
            session.refresh(invoice_preview)

            logger.info(
                f"Applied discount to preview {preview_id}: {discount_rule.description}"
            )
            return invoice_preview

    def apply_tax_to_preview(
        self, preview_id: str, tax_rule: TaxRule
    ) -> InvoicePreview:
        """
        Apply a tax rule to an existing preview.

        Args:
            preview_id: Preview identifier
            tax_rule: Tax rule to apply

        Returns:
            Updated InvoicePreview instance

        Raises:
            ValueError: If preview not found
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            # Apply tax
            taxable_amount = invoice_preview.subtotal - invoice_preview.discount_amount
            tax_amount = self._apply_tax_rules(
                invoice_preview.line_items, [tax_rule], taxable_amount
            )

            invoice_preview.tax_amount = tax_amount
            invoice_preview.calculate_totals()

            # Update calculation details
            calculation_details = invoice_preview.get_calculation_details()
            calculation_details["taxes_applied"] = calculation_details.get(
                "taxes_applied", []
            )
            calculation_details["taxes_applied"].append(
                {
                    "name": tax_rule.tax_name,
                    "code": tax_rule.tax_code,
                    "rate": float(tax_rule.tax_rate),
                    "amount": float(tax_amount),
                    "applied_at": datetime.now().isoformat(),
                }
            )

            invoice_preview.calculation_details = calculation_details
            session.commit()
            session.refresh(invoice_preview)

            logger.info(f"Applied tax to preview {preview_id}: {tax_rule.tax_name}")
            return invoice_preview

    def optimize_invoice_structure(
        self, preview_id: str, optimization_rules: Dict[str, Any]
    ) -> InvoicePreview:
        """
        Optimize invoice structure based on business rules.

        Args:
            preview_id: Preview identifier
            optimization_rules: Rules for optimization

        Returns:
            Optimized InvoicePreview instance

        Raises:
            ValueError: If preview not found
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            # Apply optimization rules
            optimized_line_items = self._optimize_line_items(
                invoice_preview.line_items, optimization_rules
            )

            invoice_preview.line_items = optimized_line_items
            invoice_preview.calculate_totals()

            # Update calculation details
            calculation_details = invoice_preview.get_calculation_details()
            calculation_details["optimization_applied"] = {
                "rules": optimization_rules,
                "optimized_at": datetime.now().isoformat(),
                "original_line_count": len(invoice_preview.line_items),
                "optimized_line_count": len(optimized_line_items),
            }

            invoice_preview.calculation_details = calculation_details
            session.commit()
            session.refresh(invoice_preview)

            logger.info(f"Optimized invoice structure for preview {preview_id}")
            return invoice_preview

    def _optimize_line_items(
        self, line_items: List[Dict[str, Any]], optimization_rules: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Optimize line items based on business rules."""
        optimized_items = []

        # Group similar items if enabled
        if optimization_rules.get("group_similar_items", False):
            grouped_items = {}

            for item in line_items:
                key = (item.get("item_code"), item.get("rate"))
                if key in grouped_items:
                    grouped_items[key]["quantity"] += item["quantity"]
                    grouped_items[key]["amount"] += item["amount"]
                else:
                    grouped_items[key] = copy.deepcopy(item)

            optimized_items = list(grouped_items.values())
        else:
            optimized_items = copy.deepcopy(line_items)

        # Sort items by amount (largest first) if enabled
        if optimization_rules.get("sort_by_amount", False):
            optimized_items.sort(key=lambda x: x["amount"], reverse=True)

        return optimized_items

    def validate_invoice_structure(self, preview_id: str) -> Dict[str, Any]:
        """
        Validate invoice structure for completeness and accuracy.

        Args:
            preview_id: Preview identifier

        Returns:
            Validation results dictionary

        Raises:
            ValueError: If preview not found
        """
        invoice_preview = self.preview_service.get_invoice_preview(preview_id)
        if not invoice_preview:
            raise ValueError(f"Invoice preview {preview_id} not found")

        validation_result = {
            "is_valid": True,
            "errors": [],
            "warnings": [],
            "suggestions": [],
        }

        # Validate line items
        if not invoice_preview.line_items:
            validation_result["is_valid"] = False
            validation_result["errors"].append(
                "Invoice must have at least one line item"
            )

        # Validate amounts
        calculated_subtotal = sum(
            Decimal(str(item["amount"])) for item in invoice_preview.line_items
        )
        if abs(calculated_subtotal - invoice_preview.subtotal) > Decimal("0.01"):
            validation_result["is_valid"] = False
            validation_result["errors"].append("Subtotal calculation mismatch")

        # Validate discount
        if invoice_preview.discount_amount > invoice_preview.subtotal:
            validation_result["is_valid"] = False
            validation_result["errors"].append("Discount amount cannot exceed subtotal")

        # Validate total
        expected_total = (
            invoice_preview.subtotal
            - invoice_preview.discount_amount
            + invoice_preview.tax_amount
        )
        if abs(expected_total - invoice_preview.total_amount) > Decimal("0.01"):
            validation_result["is_valid"] = False
            validation_result["errors"].append("Total amount calculation mismatch")

        # Check for potential optimizations
        if len(invoice_preview.line_items) > 10:
            validation_result["suggestions"].append(
                "Consider grouping similar line items for better readability"
            )

        # Check for missing descriptions
        for i, item in enumerate(invoice_preview.line_items):
            if not item.get("description", "").strip():
                validation_result["warnings"].append(
                    f"Line item {i + 1} has no description"
                )

        return validation_result
