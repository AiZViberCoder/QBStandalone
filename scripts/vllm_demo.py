#!/usr/bin/env python3
"""
Demo script for vLLM services integration.

This script demonstrates the usage of the vLLM services for:
- Formula interpretation
- Policy parsing
- Formula validation
- Template versioning
"""

import asyncio
import logging

from app.services.vllm import (
    FormulaInterpreter,
    FormulaType,
    FormulaValidator,
    PolicyParser,
    PolicyType,
    TemplateVersioningService,
    VLLMClient,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def demo_formula_interpretation() -> None:
    """Demonstrate formula interpretation functionality."""
    logger.info("=== Formula Interpretation Demo ===")

    # Initialize services
    client = VLLMClient()
    interpreter = FormulaInterpreter(client)

    # Example policy text
    policy_text = """
    Charge a fixed fee of $50 per month plus 2.5% of the total transaction volume.
    Apply a 10% discount for clients with more than 1000 transactions per month.
    Add a late payment penalty of 5% if payment is received after 30 days.
    """

    logger.info(f"Interpreting policy: {policy_text.strip()}")

    # Interpret the policy
    success, formula, message = await interpreter.interpret_client_policy(
        client_id="demo_client_001",
        policy_text=policy_text,
        expected_type=FormulaType.HYBRID,
    )

    if success and formula:
        logger.info(f"✅ Interpretation successful: {message}")
        logger.info(f"Formula type: {formula.formula_type}")
        logger.info(f"Confidence score: {formula.confidence.score:.2f}")
        logger.info(f"Natural language: {formula.natural_language}")
        logger.info(f"Components: {len(formula.components)}")

        for i, component in enumerate(formula.components):
            logger.info(f"  Component {i + 1}: {component.type} = {component.value}")
    else:
        logger.error(f"❌ Interpretation failed: {message}")


async def demo_policy_parsing() -> None:
    """Demonstrate policy parsing functionality."""
    logger.info("\n=== Policy Parsing Demo ===")

    # Initialize services
    client = VLLMClient()
    parser = PolicyParser(client)

    # Example policy text
    policy_text = """
    For all transactions above $1000, apply a tiered pricing structure:
    - First $1000: 3% fee
    - $1001 to $5000: 2.5% fee
    - Above $5000: 2% fee
    
    Provide early payment discount of 1% if paid within 15 days.
    """

    logger.info(f"Parsing policy: {policy_text.strip()}")

    # Parse the policy
    (
        success,
        parsed_rules,
        suggested_templates,
        message,
    ) = await parser.parse_policy_text(
        policy_text=policy_text,
        policy_type=PolicyType.INVOICING,
        include_templates=True,
    )

    if success:
        logger.info(f"✅ Parsing successful: {message}")
        logger.info(f"Parsed rules keys: {list(parsed_rules.keys())}")

        if suggested_templates:
            logger.info(f"Suggested templates: {len(suggested_templates)}")
            for template in suggested_templates[:3]:  # Show first 3
                logger.info(
                    f"  - {template.name} ({template.category}): {template.confidence:.2f}"
                )
    else:
        logger.error(f"❌ Parsing failed: {message}")


async def demo_formula_validation() -> None:
    """Demonstrate formula validation functionality."""
    logger.info("\n=== Formula Validation Demo ===")

    # Initialize services
    client = VLLMClient()
    validator = FormulaValidator(client)

    # Create a sample formula for validation
    from app.services.vllm.types import (
        ConfidenceScore,
        FormulaComponent,
        InterpretedFormula,
        ValidationStatus,
    )

    # Create sample formula
    formula = InterpretedFormula(
        formula_type=FormulaType.PERCENTAGE_BASED,
        components=[
            FormulaComponent(
                type="percentage", value=2.5, description="Transaction fee percentage"
            ),
            FormulaComponent(
                type="amount", value=1000, description="Minimum transaction amount"
            ),
        ],
        calculation_logic={
            "type": "arithmetic",
            "expression": "amount * percentage / 100",
            "variables": {"amount": {"type": "float"}, "percentage": {"type": "float"}},
        },
        natural_language="Apply 2.5% fee to transactions above $1000",
        confidence=ConfidenceScore(score=0.85),
        validation_status=ValidationStatus.PENDING,
    )

    logger.info("Validating sample formula...")

    # Test data for validation
    test_data = {
        "test_cases": [
            {
                "name": "test_1000_transaction",
                "inputs": {"amount": 1000, "percentage": 2.5},
                "expected_result": 25.0,
                "tolerance": 0.01,
            },
            {
                "name": "test_5000_transaction",
                "inputs": {"amount": 5000, "percentage": 2.5},
                "expected_result": 125.0,
                "tolerance": 0.01,
            },
        ]
    }

    # Validate the formula
    response = await validator.validate_formula(
        client_id="demo_client_001", formula=formula, test_data=test_data
    )

    if response.success and response.validation_result:
        logger.info("✅ Validation completed")
        logger.info(f"Valid: {response.validation_result.is_valid}")
        logger.info(f"Confidence: {response.confidence.score:.2f}")

        if response.validation_result.errors:
            logger.warning(f"Errors: {response.validation_result.errors}")

        if response.validation_result.warnings:
            logger.warning(f"Warnings: {response.validation_result.warnings}")

        if response.validation_result.suggestions:
            logger.info(f"Suggestions: {response.validation_result.suggestions}")
    else:
        logger.error(f"❌ Validation failed: {response.error_message}")


async def demo_template_versioning() -> None:
    """Demonstrate template versioning functionality."""
    logger.info("\n=== Template Versioning Demo ===")

    # Initialize services
    client = VLLMClient()
    versioning_service = TemplateVersioningService(client)

    # Example template data
    template_id = "demo_tiered_pricing_v1"
    policy_text = """
    Tiered pricing structure for high-volume clients:
    - 0-1000 transactions: $2 per transaction
    - 1001-5000 transactions: $1.5 per transaction
    - 5001+ transactions: $1 per transaction
    """

    logger.info(f"Creating template version: {template_id}")

    # Create a new template version
    success, new_version, message = await versioning_service.create_template_version(
        template_id=template_id,
        new_policy_text=policy_text,
        changes=[
            "Initial version created",
            "Added tiered pricing structure",
            "Defined transaction volume thresholds",
        ],
        description="Tiered pricing template for high-volume clients",
        author="demo_user",
    )

    if success and new_version:
        logger.info(f"✅ Template version created: {message}")
        logger.info(f"Version: {new_version.version}")
        logger.info(f"Active: {new_version.is_active}")
        logger.info(f"Usage count: {new_version.usage_count}")

        # Get version history
        history = await versioning_service.get_template_version_history(template_id)
        logger.info(f"Version history: {len(history)} versions")

        # Track usage
        await versioning_service.track_template_usage(template_id, new_version.version)
        logger.info("✅ Usage tracked")

        # Get usage statistics
        stats = await versioning_service.get_template_usage_statistics(template_id)
        logger.info(f"Usage statistics: {stats}")
    else:
        logger.error(f"❌ Template version creation failed: {message}")


async def demo_health_check() -> None:
    """Demonstrate vLLM service health check."""
    logger.info("\n=== vLLM Service Health Check ===")

    # Initialize client
    client = VLLMClient()

    # Check health
    health_status = await client.health_check()

    if health_status.get("status") == "healthy":
        logger.info("✅ vLLM service is healthy")
        logger.info(f"Model: {health_status.get('model')}")
        logger.info(f"Version: {health_status.get('version')}")
        logger.info(f"Uptime: {health_status.get('uptime')}")
    else:
        logger.error(f"❌ vLLM service is unhealthy: {health_status.get('error')}")


async def main() -> None:
    """Run all demos."""
    logger.info("🚀 Starting vLLM Services Demo")

    try:
        # Run health check first
        await demo_health_check()

        # Run demos
        await demo_formula_interpretation()
        await demo_policy_parsing()
        await demo_formula_validation()
        await demo_template_versioning()

        logger.info("\n🎉 All demos completed successfully!")

    except Exception as e:
        logger.error(f"❌ Demo failed with error: {e}")
        raise


if __name__ == "__main__":
    # Run the demo
    asyncio.run(main())
