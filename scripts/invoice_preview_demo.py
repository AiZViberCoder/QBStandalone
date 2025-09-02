#!/usr/bin/env python3
"""
Invoice Preview System Demo Script.

This script demonstrates the complete invoice preview system including:
- Creating invoice previews from transactions
- Managing approval workflows
- Generating invoices with line items and discounts
- Validation and optimization
"""

import logging
import os
import sys
from datetime import date
from decimal import Decimal

# Add the project root to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database.connection import get_db_session
from app.models.client_policies import ClientPolicy
from app.models.external_transactions import ExternalTransaction
from app.models.interpreted_rules import InterpretedRule
from app.services.invoicing import (
    ApprovalWorkflowService,
    DiscountRule,
    InvoiceGeneratorService,
    InvoiceLineItemData,
    InvoicePreviewService,
    TaxRule,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class InvoicePreviewDemo:
    """Demo class for showcasing the invoice preview system."""

    def __init__(self):
        """Initialize the demo with service instances."""
        self.preview_service = InvoicePreviewService()
        self.approval_service = ApprovalWorkflowService()
        self.generator_service = InvoiceGeneratorService()

        # Demo data
        self.demo_client_id = "DEMO_CLIENT_001"
        self.demo_transactions = []
        self.demo_interpreted_rule = None

    def setup_demo_data(self):
        """Set up demo data including transactions and interpreted rules."""
        logger.info("Setting up demo data...")

        with get_db_session() as session:
            # Create demo client policy if it doesn't exist
            client_policy = (
                session.query(ClientPolicy)
                .filter(ClientPolicy.client_id == self.demo_client_id)
                .first()
            )

            if not client_policy:
                client_policy = ClientPolicy(
                    client_id=self.demo_client_id,
                    policy_text="cargo fijo de $50 + $0.05 por transacción después de las primeras 100",
                    factors_json={
                        "fixed_charge": 50.00,
                        "per_transaction_rate": 0.05,
                        "free_transactions": 100,
                    },
                    version=1,
                )
                session.add(client_policy)
                session.commit()
                session.refresh(client_policy)

            # Create demo interpreted rule
            self.demo_interpreted_rule = (
                session.query(InterpretedRule)
                .filter(InterpretedRule.client_policy_id == client_policy.id)
                .first()
            )

            if not self.demo_interpreted_rule:
                self.demo_interpreted_rule = InterpretedRule(
                    client_policy_id=client_policy.id,
                    policy_version=1,
                    parsed_rules={
                        "fixed_charge": {
                            "type": "fixed",
                            "amount": 50.00,
                            "description": "Cargo fijo mensual",
                        },
                        "per_transaction": {
                            "type": "per_transaction",
                            "rate": 0.05,
                            "free_limit": 100,
                            "description": "Cargo por transacción después del límite gratuito",
                        },
                    },
                    confidence_score=0.95,
                    validation_status="validated",
                )
                session.add(self.demo_interpreted_rule)
                session.commit()
                session.refresh(self.demo_interpreted_rule)

            # Create demo transactions
            self.demo_transactions = []
            for i in range(150):  # 150 transactions (50 over the free limit)
                transaction = ExternalTransaction(
                    transaction_id=f"DEMO_TXN_{i:03d}",
                    client_id=self.demo_client_id,
                    amount=Decimal("10.00"),
                    currency="USD",
                    transaction_date=date.today(),
                    description=f"Demo transaction {i + 1}",
                    metadata={
                        "service_type": "api_call",
                        "endpoint": "/api/v1/data",
                        "response_time_ms": 150 + i,
                    },
                )
                session.add(transaction)
                self.demo_transactions.append(transaction)

            session.commit()

        logger.info(f"Created {len(self.demo_transactions)} demo transactions")
        logger.info(f"Demo interpreted rule ID: {self.demo_interpreted_rule.id}")

    def demo_create_invoice_preview(self):
        """Demonstrate creating an invoice preview."""
        logger.info("\n=== Demo: Creating Invoice Preview ===")

        try:
            # Create invoice preview
            invoice_preview = self.preview_service.create_invoice_preview(
                client_id=self.demo_client_id,
                transactions=self.demo_transactions,
                interpreted_rule=self.demo_interpreted_rule,
                invoice_date=date.today(),
                due_date=date.today().replace(day=date.today().day + 30),
                currency="USD",
                notes="Demo invoice preview created for testing",
                metadata={
                    "demo": True,
                    "created_by": "demo_script",
                    "transaction_count": len(self.demo_transactions),
                },
            )

            logger.info(f"✅ Created invoice preview: {invoice_preview.invoice_number}")
            logger.info(f"   Preview ID: {invoice_preview.preview_id}")
            logger.info(f"   Total Amount: ${invoice_preview.total_amount}")
            logger.info(f"   Line Items: {len(invoice_preview.line_items)}")
            logger.info(f"   Status: {invoice_preview.status.value}")

            return invoice_preview

        except Exception as e:
            logger.error(f"❌ Error creating invoice preview: {e}")
            return None

    def demo_approval_workflow(self, preview_id: str):
        """Demonstrate the approval workflow."""
        logger.info("\n=== Demo: Approval Workflow ===")

        try:
            # Submit for approval
            logger.info("Submitting for approval...")
            submit_result = self.approval_service.submit_for_approval(
                preview_id=preview_id,
                submitted_by="demo_user",
                notes="Demo submission for approval workflow testing",
            )

            logger.info("✅ Submitted for approval")
            logger.info(f"   Status: {submit_result['status']}")
            logger.info(f"   Current Level: {submit_result['current_level']}")
            logger.info(f"   Next Approver: {submit_result['next_approver_role']}")

            # Get workflow status
            status = self.approval_service.get_workflow_status(preview_id)
            logger.info(f"   Workflow Status: {status['status']}")
            logger.info(f"   Current Step: {status['current_step']}")

            # Approve first step (manager)
            logger.info("\nApproving first step (manager)...")
            approve_result = self.approval_service.approve_step(
                preview_id=preview_id,
                approved_by="manager_user",
                approver_role="manager",
                notes="Manager approval - amounts look correct",
            )

            logger.info("✅ Approved first step")
            logger.info(f"   Status: {approve_result['status']}")
            logger.info(f"   Current Step: {approve_result['current_step']}")

            # Approve final step (finance)
            logger.info("\nApproving final step (finance)...")
            final_approve = self.approval_service.approve_step(
                preview_id=preview_id,
                approved_by="finance_user",
                approver_role="finance",
                notes="Finance approval - ready for QuickBooks",
            )

            logger.info("✅ Approved final step")
            logger.info(f"   Status: {final_approve['status']}")
            logger.info(
                f"   Final Approval: {final_approve.get('final_approval', False)}"
            )

            return True

        except Exception as e:
            logger.error(f"❌ Error in approval workflow: {e}")
            return False

    def demo_invoice_generation(self, preview_id: str):
        """Demonstrate invoice generation with additional items and rules."""
        logger.info("\n=== Demo: Invoice Generation ===")

        try:
            # Create additional line items
            additional_items = [
                InvoiceLineItemData(
                    description="Setup fee for new services",
                    quantity=Decimal("1"),
                    rate=Decimal("25.00"),
                    item_code="SETUP_FEE",
                    tax_code="TAXABLE",
                ),
                InvoiceLineItemData(
                    description="Premium support package",
                    quantity=Decimal("1"),
                    rate=Decimal("100.00"),
                    item_code="PREMIUM_SUPPORT",
                    tax_code="TAXABLE",
                ),
            ]

            # Create discount rules
            discount_rules = [
                DiscountRule(
                    discount_type="percentage",
                    value=Decimal("10.00"),
                    description="New customer discount",
                    conditions={"client_type": "new", "min_amount": 100.00},
                    priority=1,
                )
            ]

            # Create tax rules
            tax_rules = [
                TaxRule(
                    tax_rate=Decimal("8.5"),
                    tax_name="State Sales Tax",
                    tax_code="SALES_TAX",
                    applies_to=["TAXABLE"],
                )
            ]

            # Generate new invoice
            new_preview = self.generator_service.generate_invoice_from_preview(
                preview_id=preview_id,
                additional_line_items=additional_items,
                discount_rules=discount_rules,
                tax_rules=tax_rules,
                notes="Enhanced invoice with additional services and discounts",
            )

            logger.info(f"✅ Generated enhanced invoice: {new_preview.invoice_number}")
            logger.info(f"   New Preview ID: {new_preview.preview_id}")
            logger.info(f"   Total Amount: ${new_preview.total_amount}")
            logger.info(f"   Line Items: {len(new_preview.line_items)}")
            logger.info(f"   Discount Amount: ${new_preview.discount_amount}")
            logger.info(f"   Tax Amount: ${new_preview.tax_amount}")

            return new_preview

        except Exception as e:
            logger.error(f"❌ Error in invoice generation: {e}")
            return None

    def demo_validation_and_optimization(self, preview_id: str):
        """Demonstrate validation and optimization features."""
        logger.info("\n=== Demo: Validation and Optimization ===")

        try:
            # Validate invoice structure
            logger.info("Validating invoice structure...")
            validation_result = self.generator_service.validate_invoice_structure(
                preview_id
            )

            logger.info("✅ Validation completed")
            logger.info(f"   Is Valid: {validation_result['is_valid']}")
            logger.info(f"   Errors: {len(validation_result['errors'])}")
            logger.info(f"   Warnings: {len(validation_result['warnings'])}")
            logger.info(f"   Suggestions: {len(validation_result['suggestions'])}")

            if validation_result["errors"]:
                logger.warning("   Errors found:")
                for error in validation_result["errors"]:
                    logger.warning(f"     - {error}")

            if validation_result["suggestions"]:
                logger.info("   Suggestions:")
                for suggestion in validation_result["suggestions"]:
                    logger.info(f"     - {suggestion}")

            # Optimize invoice structure
            logger.info("\nOptimizing invoice structure...")
            optimization_rules = {"group_similar_items": True, "sort_by_amount": True}

            optimized_preview = self.generator_service.optimize_invoice_structure(
                preview_id=preview_id, optimization_rules=optimization_rules
            )

            logger.info("✅ Optimization completed")
            logger.info(f"   Optimized Preview ID: {optimized_preview.preview_id}")
            logger.info(f"   Line Items: {len(optimized_preview.line_items)}")

            return True

        except Exception as e:
            logger.error(f"❌ Error in validation/optimization: {e}")
            return False

    def demo_calculation_details(self, preview_id: str):
        """Demonstrate getting calculation details."""
        logger.info("\n=== Demo: Calculation Details ===")

        try:
            # Get calculation details
            calculation_details = self.preview_service.get_calculation_details(
                preview_id
            )

            logger.info("✅ Retrieved calculation details")
            logger.info(
                f"   Calculation Details Keys: {list(calculation_details['calculation_details'].keys())}"
            )
            logger.info(
                f"   Applied Policy Keys: {list(calculation_details['applied_policy'].keys())}"
            )
            logger.info(f"   Line Items: {len(calculation_details['line_items'])}")
            logger.info(f"   Totals: {calculation_details['totals']}")

            # Show some calculation details
            if "fixed_charges" in calculation_details["calculation_details"]:
                fixed_charges = calculation_details["calculation_details"][
                    "fixed_charges"
                ]
                logger.info(f"   Fixed Charges: {fixed_charges}")

            if "per_transaction_charges" in calculation_details["calculation_details"]:
                per_txn = calculation_details["calculation_details"][
                    "per_transaction_charges"
                ]
                logger.info(f"   Per Transaction Charges: {per_txn}")

            return True

        except Exception as e:
            logger.error(f"❌ Error getting calculation details: {e}")
            return False

    def demo_quickbooks_validation(self, preview_id: str):
        """Demonstrate QuickBooks validation."""
        logger.info("\n=== Demo: QuickBooks Validation ===")

        try:
            # Validate for QuickBooks
            validation_result = self.preview_service.validate_preview_for_quickbooks(
                preview_id
            )

            logger.info("✅ QuickBooks validation completed")
            logger.info(f"   Is Valid: {validation_result['is_valid']}")
            logger.info(f"   Errors: {len(validation_result['errors'])}")
            logger.info(f"   Warnings: {len(validation_result['warnings'])}")

            if validation_result["errors"]:
                logger.warning("   Validation Errors:")
                for error in validation_result["errors"]:
                    logger.warning(f"     - {error}")

            if validation_result["warnings"]:
                logger.info("   Validation Warnings:")
                for warning in validation_result["warnings"]:
                    logger.info(f"     - {warning}")

            if validation_result["quickbooks_format"]:
                logger.info("   QuickBooks format generated successfully")
                qb_format = validation_result["quickbooks_format"]
                logger.info(f"     Customer ID: {qb_format.get('customer_id')}")
                logger.info(f"     Line Items: {len(qb_format.get('line_items', []))}")

            return validation_result["is_valid"]

        except Exception as e:
            logger.error(f"❌ Error in QuickBooks validation: {e}")
            return False

    def run_complete_demo(self):
        """Run the complete demo workflow."""
        logger.info("🚀 Starting Invoice Preview System Demo")
        logger.info("=" * 50)

        try:
            # Setup demo data
            self.setup_demo_data()

            # Create invoice preview
            preview = self.demo_create_invoice_preview()
            if not preview:
                logger.error("Failed to create invoice preview. Stopping demo.")
                return

            preview_id = preview.preview_id

            # Run approval workflow
            approval_success = self.demo_approval_workflow(preview_id)
            if not approval_success:
                logger.warning("Approval workflow had issues, but continuing...")

            # Generate enhanced invoice
            enhanced_preview = self.demo_invoice_generation(preview_id)
            if enhanced_preview:
                enhanced_preview_id = enhanced_preview.preview_id

                # Validate and optimize enhanced invoice
                self.demo_validation_and_optimization(enhanced_preview_id)
                self.demo_calculation_details(enhanced_preview_id)
                self.demo_quickbooks_validation(enhanced_preview_id)

            # Show final summary
            logger.info("\n" + "=" * 50)
            logger.info("🎉 Demo completed successfully!")
            logger.info("=" * 50)

            # Get final status of all previews
            with get_db_session() as session:
                from app.models.invoice_previews import InvoicePreview

                previews = (
                    session.query(InvoicePreview)
                    .filter(InvoicePreview.client_id == self.demo_client_id)
                    .all()
                )

                logger.info("📊 Demo Summary:")
                logger.info(f"   Total Previews Created: {len(previews)}")

                for preview in previews:
                    logger.info(
                        f"   - {preview.invoice_number}: ${preview.total_amount} ({preview.status.value})"
                    )

        except Exception as e:
            logger.error(f"❌ Demo failed with error: {e}")
            import traceback

            traceback.print_exc()


def main():
    """Main function to run the demo."""
    demo = InvoicePreviewDemo()
    demo.run_complete_demo()


if __name__ == "__main__":
    main()
