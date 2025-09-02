"""
Invoice calculation engine for applying interpreted billing rules to transactions.

This module implements the core calculation engine that transforms transaction data
into structured invoice previews by applying client-specific billing rules from
the InterpretedRule model.
"""

import copy
import logging
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.models.external_transactions import ExternalTransaction
from app.models.interpreted_rules import InterpretedRule

logger = logging.getLogger(__name__)


@dataclass
class LineItem:
    """
    Represents a single line item in an invoice calculation.

    Attributes:
        description: Human-readable description of the charge
        quantity: Quantity of items/units
        rate: Rate per unit
        amount: Total amount (quantity * rate)
        item_code: Optional item code for categorization
        metadata: Additional metadata for the line item
    """

    description: str
    quantity: Decimal
    rate: Decimal
    amount: Decimal
    item_code: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Ensure all decimal fields are properly typed and calculated."""
        self.quantity = Decimal(str(self.quantity))
        self.rate = Decimal(str(self.rate))
        self.amount = Decimal(str(self.amount))

        # Validate that amount matches quantity * rate
        calculated_amount = self.quantity * self.rate
        if abs(self.amount - calculated_amount) > Decimal("0.001"):
            logger.warning(
                f"Line item amount mismatch: {self.amount} vs calculated {calculated_amount}"
            )

    def to_dict(self) -> Dict[str, Any]:
        """Convert line item to dictionary format compatible with InvoicePreview."""
        return {
            "description": self.description,
            "quantity": float(self.quantity),
            "rate": float(self.rate),
            "amount": float(self.amount),
            "item_code": self.item_code,
            "metadata": self.metadata,
        }


@dataclass
class InvoiceCalculationResult:
    """
    Result of invoice calculation containing all calculated data.

    Attributes:
        line_items: List of calculated line items
        subtotal: Sum of all line items before discounts
        discount_amount: Total discount applied
        total_amount: Final amount after discounts
        calculation_details: Detailed breakdown of applied rules
        applied_policy_snapshot: Copy of policy and rule data used
        currency: Currency code for the calculation
        errors: List of errors encountered during calculation
        warnings: List of warnings from calculation
    """

    line_items: List[LineItem] = field(default_factory=list)
    subtotal: Decimal = field(default_factory=lambda: Decimal("0.00"))
    discount_amount: Decimal = field(default_factory=lambda: Decimal("0.00"))
    total_amount: Decimal = field(default_factory=lambda: Decimal("0.00"))
    calculation_details: Dict[str, Any] = field(default_factory=dict)
    applied_policy_snapshot: Dict[str, Any] = field(default_factory=dict)
    currency: str = "USD"
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def __post_init__(self):
        """Ensure decimal fields are properly typed."""
        self.subtotal = Decimal(str(self.subtotal))
        self.discount_amount = Decimal(str(self.discount_amount))
        self.total_amount = Decimal(str(self.total_amount))

    def add_line_item(self, line_item: LineItem) -> None:
        """Add a line item and update subtotal."""
        self.line_items.append(line_item)
        self.subtotal += line_item.amount
        self._recalculate_total()

    def apply_discount(self, discount_amount: Decimal, description: str = None) -> None:
        """Apply a discount and update total."""
        self.discount_amount += Decimal(str(discount_amount))
        self._recalculate_total()

        if description:
            self.calculation_details.setdefault("discounts_applied", []).append(
                {
                    "amount": float(discount_amount),
                    "description": description,
                    "applied_at": datetime.now().isoformat(),
                }
            )

    def _recalculate_total(self) -> None:
        """Recalculate total amount based on subtotal and discounts."""
        self.total_amount = self.subtotal - self.discount_amount
        # Ensure total is not negative
        if self.total_amount < Decimal("0.00"):
            self.total_amount = Decimal("0.00")

    def add_error(self, error: str) -> None:
        """Add an error message."""
        self.errors.append(error)
        logger.error(f"Invoice calculation error: {error}")

    def add_warning(self, warning: str) -> None:
        """Add a warning message."""
        self.warnings.append(warning)
        logger.warning(f"Invoice calculation warning: {warning}")

    def is_valid(self) -> bool:
        """Check if calculation is valid (no errors)."""
        return len(self.errors) == 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary format."""
        return {
            "line_items": [item.to_dict() for item in self.line_items],
            "subtotal": float(self.subtotal),
            "discount_amount": float(self.discount_amount),
            "total_amount": float(self.total_amount),
            "calculation_details": self.calculation_details,
            "applied_policy_snapshot": self.applied_policy_snapshot,
            "currency": self.currency,
            "errors": self.errors,
            "warnings": self.warnings,
        }


class CalculationError(Exception):
    """Exception raised for calculation errors."""

    pass


class RuleValidationError(CalculationError):
    """Exception raised for rule validation errors."""

    pass


class InvoiceCalculationEngine:
    """
    Core invoice calculation engine that applies interpreted billing rules to transactions.

    This engine processes transaction data and applies client-specific billing rules
    to generate structured invoice calculations compatible with the InvoicePreview model.
    """

    def __init__(self):
        """Initialize the calculation engine."""
        self.logger = logging.getLogger(__name__)
        self._rule_processors = {
            "fixed_charge": self._process_fixed_charge,
            "per_transaction": self._process_per_transaction_charge,
            "discount": self._process_discount,
            "metadata_charges": self._process_metadata_charges,
            "tiered_pricing": self._process_tiered_pricing,
            "volume_discount": self._process_volume_discount,
        }

    def calculate_invoice_for_transactions(
        self,
        transactions: List[ExternalTransaction],
        interpreted_rule: InterpretedRule,
        currency: str = "USD",
    ) -> InvoiceCalculationResult:
        """
        Main calculation method that applies interpreted rules to transactions.

        Args:
            transactions: List of transactions to process
            interpreted_rule: Interpreted rule containing billing logic
            currency: Currency code for the calculation

        Returns:
            InvoiceCalculationResult containing all calculated data

        Raises:
            CalculationError: If calculation fails due to invalid data
        """
        if not transactions:
            raise CalculationError("No transactions provided for calculation")

        if not interpreted_rule or not interpreted_rule.is_validated():
            raise CalculationError("Invalid or unvalidated interpreted rule provided")

        # Initialize result
        result = InvoiceCalculationResult(currency=currency)

        # Store policy snapshot
        result.applied_policy_snapshot = {
            "rule_id": interpreted_rule.id,
            "client_id": interpreted_rule.client_id,
            "policy_version": interpreted_rule.policy_version,
            "parsed_rules": copy.deepcopy(interpreted_rule.get_parsed_rules()),
            "confidence_score": float(interpreted_rule.confidence_score)
            if interpreted_rule.confidence_score
            else None,
            "applied_at": datetime.now().isoformat(),
        }

        try:
            # Get parsed rules
            parsed_rules = interpreted_rule.get_parsed_rules()

            # Validate transactions currency consistency
            self._validate_transaction_currencies(transactions, currency, result)

            # Process each rule type
            for rule_type, rule_data in parsed_rules.items():
                if rule_type in self._rule_processors and rule_data:
                    try:
                        self._rule_processors[rule_type](
                            transactions, rule_data, result
                        )
                        result.calculation_details[f"{rule_type}_applied"] = True
                    except Exception as e:
                        error_msg = f"Error processing {rule_type}: {str(e)}"
                        result.add_error(error_msg)
                        result.calculation_details[f"{rule_type}_error"] = error_msg
                else:
                    if rule_data:  # Only warn if rule data exists but processor doesn't
                        result.add_warning(f"Unsupported rule type: {rule_type}")

            # Add transaction summary to calculation details
            result.calculation_details.update(
                {
                    "transaction_count": len(transactions),
                    "transaction_date_range": self._get_transaction_date_range(
                        transactions
                    ),
                    "total_transaction_amount": float(
                        sum(t.amount for t in transactions)
                    ),
                    "currencies_processed": {t.currency for t in transactions},
                }
            )

            # Final validation
            self._validate_calculation_result(result)

        except Exception as e:
            if isinstance(e, CalculationError):
                raise
            else:
                raise CalculationError(f"Unexpected error during calculation: {str(e)}")

        return result

    def _validate_transaction_currencies(
        self,
        transactions: List[ExternalTransaction],
        target_currency: str,
        result: InvoiceCalculationResult,
    ) -> None:
        """Validate currency consistency across transactions."""
        currencies = {t.currency for t in transactions}

        if len(currencies) > 1:
            result.add_warning(
                f"Multiple currencies detected: {currencies}. Using {target_currency} for calculation."
            )

        # Check if any transactions don't match target currency
        mismatched = [t for t in transactions if t.currency != target_currency]
        if mismatched:
            result.add_warning(
                f"{len(mismatched)} transactions have different currency than target {target_currency}"
            )

    def _process_fixed_charge(
        self,
        transactions: List[ExternalTransaction],
        rule_data: Dict[str, Any],
        result: InvoiceCalculationResult,
    ) -> None:
        """
        Process fixed charge rules.

        Expected rule_data format:
        {
            "amount": 100.00,
            "description": "Monthly service fee",
            "frequency": "monthly" (optional)
        }
        """
        try:
            amount = Decimal(str(rule_data.get("amount", 0)))
            description = rule_data.get("description", "Fixed charge")

            if amount <= 0:
                result.add_warning("Fixed charge amount is zero or negative")
                return

            line_item = LineItem(
                description=description,
                quantity=Decimal("1"),
                rate=amount,
                amount=amount,
                item_code="FIXED_CHARGE",
                metadata={
                    "rule_type": "fixed_charge",
                    "frequency": rule_data.get("frequency"),
                },
            )

            result.add_line_item(line_item)

        except (ValueError, TypeError) as e:
            raise RuleValidationError(f"Invalid fixed charge rule data: {e}")

    def _process_per_transaction_charge(
        self,
        transactions: List[ExternalTransaction],
        rule_data: Dict[str, Any],
        result: InvoiceCalculationResult,
    ) -> None:
        """
        Process per-transaction charge rules.

        Expected rule_data format:
        {
            "rate": 0.50,
            "description": "Per transaction fee",
            "minimum_charge": 10.00 (optional),
            "maximum_charge": 1000.00 (optional)
        }
        """
        try:
            rate = Decimal(str(rule_data.get("rate", 0)))
            description = rule_data.get("description", "Per transaction fee")
            minimum_charge = rule_data.get("minimum_charge")
            maximum_charge = rule_data.get("maximum_charge")

            if rate <= 0:
                result.add_warning("Per-transaction rate is zero or negative")
                return

            transaction_count = len(transactions)
            calculated_amount = rate * transaction_count

            # Apply minimum/maximum constraints
            if minimum_charge and calculated_amount < Decimal(str(minimum_charge)):
                calculated_amount = Decimal(str(minimum_charge))
                result.add_warning(f"Applied minimum charge of {minimum_charge}")

            if maximum_charge and calculated_amount > Decimal(str(maximum_charge)):
                calculated_amount = Decimal(str(maximum_charge))
                result.add_warning(f"Applied maximum charge of {maximum_charge}")

            line_item = LineItem(
                description=f"{description} ({transaction_count} transactions)",
                quantity=Decimal(str(transaction_count)),
                rate=rate,
                amount=calculated_amount,
                item_code="PER_TRANSACTION",
                metadata={
                    "rule_type": "per_transaction",
                    "original_rate": float(rate),
                    "minimum_charge": minimum_charge,
                    "maximum_charge": maximum_charge,
                },
            )

            result.add_line_item(line_item)

        except (ValueError, TypeError) as e:
            raise RuleValidationError(f"Invalid per-transaction rule data: {e}")

    def _process_discount(
        self,
        transactions: List[ExternalTransaction],
        rule_data: Dict[str, Any],
        result: InvoiceCalculationResult,
    ) -> None:
        """
        Process discount rules.

        Expected rule_data format:
        {
            "percentage": 10.0,
            "threshold": 100.00 (optional),
            "description": "Volume discount",
            "max_discount": 500.00 (optional)
        }
        """
        try:
            percentage = Decimal(str(rule_data.get("percentage", 0)))
            threshold = rule_data.get("threshold")
            description = rule_data.get("description", "Discount")
            max_discount = rule_data.get("max_discount")

            if percentage <= 0:
                result.add_warning("Discount percentage is zero or negative")
                return

            # Check threshold
            if threshold and result.subtotal < Decimal(str(threshold)):
                result.add_warning(
                    f"Subtotal {result.subtotal} below discount threshold {threshold}"
                )
                return

            # Calculate discount
            discount_amount = result.subtotal * (percentage / 100)

            # Apply maximum discount constraint
            if max_discount and discount_amount > Decimal(str(max_discount)):
                discount_amount = Decimal(str(max_discount))
                result.add_warning(f"Applied maximum discount of {max_discount}")

            result.apply_discount(discount_amount, f"{description} ({percentage}%)")

        except (ValueError, TypeError) as e:
            raise RuleValidationError(f"Invalid discount rule data: {e}")

    def _process_metadata_charges(
        self,
        transactions: List[ExternalTransaction],
        rule_data: Dict[str, Any],
        result: InvoiceCalculationResult,
    ) -> None:
        """
        Process metadata-based charges (API calls, data transfer, etc.).

        Expected rule_data format:
        {
            "charges": [
                {
                    "metadata_key": "api_calls",
                    "rate": 0.01,
                    "description": "API call charges",
                    "unit": "calls"
                },
                {
                    "metadata_key": "data_transfer_gb",
                    "rate": 0.10,
                    "description": "Data transfer charges",
                    "unit": "GB"
                }
            ]
        }
        """
        try:
            charges = rule_data.get("charges", [])

            for charge_config in charges:
                metadata_key = charge_config.get("metadata_key")
                rate = Decimal(str(charge_config.get("rate", 0)))
                description = charge_config.get(
                    "description", f"Charges for {metadata_key}"
                )
                unit = charge_config.get("unit", "units")

                if not metadata_key or rate <= 0:
                    result.add_warning(
                        f"Invalid metadata charge config: {charge_config}"
                    )
                    continue

                # Extract and sum metadata values from all transactions
                total_usage = Decimal("0")
                for transaction in transactions:
                    metadata = transaction.get_metadata()
                    usage_value = metadata.get(metadata_key, 0)
                    try:
                        total_usage += Decimal(str(usage_value))
                    except (ValueError, TypeError):
                        result.add_warning(
                            f"Invalid metadata value for {metadata_key}: {usage_value}"
                        )

                if total_usage > 0:
                    amount = total_usage * rate

                    line_item = LineItem(
                        description=f"{description} ({total_usage} {unit})",
                        quantity=total_usage,
                        rate=rate,
                        amount=amount,
                        item_code=f"METADATA_{metadata_key.upper()}",
                        metadata={
                            "rule_type": "metadata_charges",
                            "metadata_key": metadata_key,
                            "unit": unit,
                        },
                    )

                    result.add_line_item(line_item)

        except (ValueError, TypeError) as e:
            raise RuleValidationError(f"Invalid metadata charges rule data: {e}")

    def _process_tiered_pricing(
        self,
        transactions: List[ExternalTransaction],
        rule_data: Dict[str, Any],
        result: InvoiceCalculationResult,
    ) -> None:
        """
        Process tiered pricing rules.

        Expected rule_data format:
        {
            "tiers": [
                {"min": 0, "max": 100, "rate": 1.00},
                {"min": 101, "max": 500, "rate": 0.80},
                {"min": 501, "max": null, "rate": 0.60}
            ],
            "description": "Tiered transaction pricing",
            "basis": "transaction_count" or "transaction_amount"
        }
        """
        try:
            tiers = rule_data.get("tiers", [])
            description = rule_data.get("description", "Tiered pricing")
            basis = rule_data.get("basis", "transaction_count")

            if not tiers:
                result.add_warning("No tiers defined for tiered pricing")
                return

            # Determine the basis value
            if basis == "transaction_count":
                basis_value = len(transactions)
            elif basis == "transaction_amount":
                basis_value = sum(t.amount for t in transactions)
            else:
                result.add_warning(f"Unknown tiered pricing basis: {basis}")
                return

            # Apply tiered pricing
            remaining_value = Decimal(str(basis_value))
            total_charge = Decimal("0")

            for tier in sorted(tiers, key=lambda x: x.get("min", 0)):
                tier_min = Decimal(str(tier.get("min", 0)))
                tier_max = tier.get("max")
                tier_rate = Decimal(str(tier.get("rate", 0)))

                if remaining_value <= 0:
                    break

                # Calculate tier range
                if tier_max is not None:
                    tier_max = Decimal(str(tier_max))
                    tier_range = min(remaining_value, tier_max - tier_min + 1)
                else:
                    tier_range = remaining_value

                if tier_range > 0:
                    tier_charge = tier_range * tier_rate
                    total_charge += tier_charge
                    remaining_value -= tier_range

                    # Add line item for this tier
                    line_item = LineItem(
                        description=f"{description} - Tier {tier_min}-{tier_max or '∞'}",
                        quantity=tier_range,
                        rate=tier_rate,
                        amount=tier_charge,
                        item_code="TIERED_PRICING",
                        metadata={
                            "rule_type": "tiered_pricing",
                            "tier_min": float(tier_min),
                            "tier_max": float(tier_max) if tier_max else None,
                            "basis": basis,
                        },
                    )

                    result.add_line_item(line_item)

        except (ValueError, TypeError) as e:
            raise RuleValidationError(f"Invalid tiered pricing rule data: {e}")

    def _process_volume_discount(
        self,
        transactions: List[ExternalTransaction],
        rule_data: Dict[str, Any],
        result: InvoiceCalculationResult,
    ) -> None:
        """
        Process volume discount rules based on transaction volume.

        Expected rule_data format:
        {
            "thresholds": [
                {"min_volume": 100, "discount_percentage": 5.0},
                {"min_volume": 500, "discount_percentage": 10.0},
                {"min_volume": 1000, "discount_percentage": 15.0}
            ],
            "description": "Volume discount",
            "basis": "transaction_count" or "transaction_amount"
        }
        """
        try:
            thresholds = rule_data.get("thresholds", [])
            description = rule_data.get("description", "Volume discount")
            basis = rule_data.get("basis", "transaction_count")

            if not thresholds:
                result.add_warning("No thresholds defined for volume discount")
                return

            # Determine the basis value
            if basis == "transaction_count":
                volume = len(transactions)
            elif basis == "transaction_amount":
                volume = sum(t.amount for t in transactions)
            else:
                result.add_warning(f"Unknown volume discount basis: {basis}")
                return

            # Find applicable discount
            applicable_discount = Decimal("0")
            for threshold in sorted(
                thresholds, key=lambda x: x.get("min_volume", 0), reverse=True
            ):
                min_volume = threshold.get("min_volume", 0)
                discount_percentage = threshold.get("discount_percentage", 0)

                if volume >= min_volume:
                    applicable_discount = Decimal(str(discount_percentage))
                    break

            if applicable_discount > 0:
                discount_amount = result.subtotal * (applicable_discount / 100)
                result.apply_discount(
                    discount_amount,
                    f"{description} ({applicable_discount}% for {volume} {basis})",
                )

        except (ValueError, TypeError) as e:
            raise RuleValidationError(f"Invalid volume discount rule data: {e}")

    def _get_transaction_date_range(
        self, transactions: List[ExternalTransaction]
    ) -> Dict[str, str]:
        """Get the date range of transactions."""
        if not transactions:
            return {}

        dates = [t.transaction_date for t in transactions]
        return {
            "start_date": min(dates).isoformat(),
            "end_date": max(dates).isoformat(),
        }

    def _validate_calculation_result(self, result: InvoiceCalculationResult) -> None:
        """Validate the final calculation result."""
        # Check for negative amounts
        if result.total_amount < 0:
            result.add_error("Total amount cannot be negative")

        # Check for reasonable amounts (basic sanity check)
        if result.subtotal > Decimal("1000000"):  # $1M threshold
            result.add_warning("Subtotal exceeds $1,000,000 - please verify")

        # Verify line item calculations
        calculated_subtotal = sum(item.amount for item in result.line_items)
        if abs(calculated_subtotal - result.subtotal) > Decimal("0.01"):
            result.add_error(
                f"Subtotal mismatch: {result.subtotal} vs calculated {calculated_subtotal}"
            )

    def apply_fixed_charges(self, rule_data: Dict[str, Any]) -> LineItem:
        """
        Apply fixed charges and return a line item.

        Args:
            rule_data: Fixed charge rule configuration

        Returns:
            LineItem for the fixed charge
        """
        amount = Decimal(str(rule_data.get("amount", 0)))
        description = rule_data.get("description", "Fixed charge")

        return LineItem(
            description=description,
            quantity=Decimal("1"),
            rate=amount,
            amount=amount,
            item_code="FIXED_CHARGE",
        )

    def apply_per_transaction_charges(
        self, transactions: List[ExternalTransaction], rule_data: Dict[str, Any]
    ) -> LineItem:
        """
        Apply per-transaction charges and return a line item.

        Args:
            transactions: List of transactions
            rule_data: Per-transaction rule configuration

        Returns:
            LineItem for the per-transaction charges
        """
        rate = Decimal(str(rule_data.get("rate", 0)))
        description = rule_data.get("description", "Per transaction fee")
        transaction_count = len(transactions)
        amount = rate * transaction_count

        return LineItem(
            description=f"{description} ({transaction_count} transactions)",
            quantity=Decimal(str(transaction_count)),
            rate=rate,
            amount=amount,
            item_code="PER_TRANSACTION",
        )

    def apply_volume_discounts(
        self, total_amount: Decimal, rule_data: Dict[str, Any]
    ) -> Decimal:
        """
        Apply volume discounts and return discount amount.

        Args:
            total_amount: Total amount to apply discount to
            rule_data: Volume discount rule configuration

        Returns:
            Discount amount to apply
        """
        percentage = Decimal(str(rule_data.get("percentage", 0)))
        threshold = rule_data.get("threshold", 0)

        if total_amount >= Decimal(str(threshold)):
            return total_amount * (percentage / 100)

        return Decimal("0")

    def apply_metadata_based_charges(
        self, transactions: List[ExternalTransaction], rule_data: Dict[str, Any]
    ) -> List[LineItem]:
        """
        Apply metadata-based charges and return line items.

        Args:
            transactions: List of transactions
            rule_data: Metadata charges rule configuration

        Returns:
            List of LineItems for metadata-based charges
        """
        line_items = []
        charges = rule_data.get("charges", [])

        for charge_config in charges:
            metadata_key = charge_config.get("metadata_key")
            rate = Decimal(str(charge_config.get("rate", 0)))
            description = charge_config.get(
                "description", f"Charges for {metadata_key}"
            )

            # Sum metadata values from all transactions
            total_usage = Decimal("0")
            for transaction in transactions:
                metadata = transaction.get_metadata()
                usage_value = metadata.get(metadata_key, 0)
                try:
                    total_usage += Decimal(str(usage_value))
                except (ValueError, TypeError):
                    continue

            if total_usage > 0:
                amount = total_usage * rate
                line_items.append(
                    LineItem(
                        description=f"{description} ({total_usage} units)",
                        quantity=total_usage,
                        rate=rate,
                        amount=amount,
                        item_code=f"METADATA_{metadata_key.upper()}",
                    )
                )

        return line_items
