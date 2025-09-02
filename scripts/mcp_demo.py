#!/usr/bin/env python3
"""
MCP (Model Context Protocol) Server Demo Script.

This script demonstrates the complete MCP server functionality including:
- Formula interpretation from natural language
- Policy parsing and template suggestions
- Formula validation and testing
- Template versioning and lifecycle management

The demo runs both the server and client to show end-to-end functionality.
"""

import asyncio
import logging
import time
import uuid

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def demo_formula_interpretation(client) -> None:
    """Demonstrate formula interpretation functionality."""
    logger.info("=== Formula Interpretation Demo ===")

    # Example policy texts
    policies = [
        {
            "name": "Basic Fixed Charge",
            "text": "cargo fijo de $50 por mes",
            "client_id": "client_001",
        },
        {
            "name": "Per Transaction",
            "text": "cargo de $0.05 por transacción después de las primeras 100",
            "client_id": "client_002",
        },
        {
            "name": "Tiered Pricing",
            "text": "tarifa escalonada: 0-1000 transacciones a $0.01, 1001-5000 a $0.008, más de 5000 a $0.006",
            "client_id": "client_003",
        },
        {
            "name": "Complex Mixed",
            "text": "cargo fijo de $75 + $0.03 por transacción + $0.02 por MB de datos transferidos + descuento del 10% para clientes premium",
            "client_id": "client_004",
        },
    ]

    for policy in policies:
        logger.info(f"\n--- {policy['name']} ---")
        logger.info(f"Policy: {policy['text']}")

        try:
            result = await client.interpret_formula(
                policy_text=policy["text"],
                client_id=policy["client_id"],
                context={"billing_frequency": "monthly", "currency": "USD"},
            )

            if result.get("status") == "success":
                formula = result.get("formula", {})
                confidence = result.get("confidence", {})

                logger.info("✅ Interpretation successful")
                logger.info(f"Formula ID: {formula.get('formula_id', 'N/A')}")
                logger.info(f"Formula Type: {formula.get('formula_type', 'N/A')}")
                logger.info(f"Confidence Score: {confidence.get('score', 'N/A')}")
                logger.info(f"Processing Time: {result.get('processing_time', 'N/A')}s")

                # Show components
                components = formula.get("components", [])
                if components:
                    logger.info("Components:")
                    for comp in components:
                        logger.info(
                            f"  - {comp.get('name', 'N/A')}: {comp.get('value', 'N/A')} ({comp.get('component_type', 'N/A')})"
                        )

            else:
                logger.error(
                    f"❌ Interpretation failed: {result.get('error_message', 'Unknown error')}"
                )

        except Exception as e:
            logger.error(f"❌ Error during interpretation: {e}")

        # Small delay between requests
        await asyncio.sleep(1)


async def demo_policy_parsing(client) -> None:
    """Demonstrate policy parsing functionality."""
    logger.info("\n=== Policy Parsing Demo ===")

    # Example policies for parsing
    policies = [
        {
            "name": "Simple Policy",
            "text": "cargo mensual fijo de $100",
            "expected_type": "simple",
        },
        {
            "name": "Complex Policy",
            "text": "cargo base de $50 + $0.10 por transacción + descuento del 15% si el total supera $1000",
            "expected_type": "complex",
        },
    ]

    for policy in policies:
        logger.info(f"\n--- {policy['name']} ---")
        logger.info(f"Policy: {policy['text']}")

        try:
            result = await client.parse_policy(
                policy_text=policy["text"],
                policy_type=policy["expected_type"],
                context={"domain": "billing", "complexity": "medium"},
            )

            if result.get("status") == "success":
                parsed_policy = result.get("parsed_policy", {})
                suggested_templates = result.get("suggested_templates", [])
                confidence = result.get("confidence", {})

                logger.info("✅ Parsing successful")
                logger.info(f"Policy Type: {parsed_policy.get('policy_type', 'N/A')}")
                logger.info(
                    f"Billing Model: {parsed_policy.get('billing_model', 'N/A')}"
                )
                logger.info(f"Confidence Score: {confidence.get('score', 'N/A')}")
                logger.info(f"Processing Time: {result.get('processing_time', 'N/A')}s")

                if suggested_templates:
                    logger.info("Suggested Templates:")
                    for template in suggested_templates:
                        logger.info(f"  - {template}")

            else:
                logger.error(
                    f"❌ Parsing failed: {result.get('error_message', 'Unknown error')}"
                )

        except Exception as e:
            logger.error(f"❌ Error during parsing: {e}")

        await asyncio.sleep(1)


async def demo_formula_validation(client) -> None:
    """Demonstrate formula validation functionality."""
    logger.info("\n=== Formula Validation Demo ===")

    # Example formulas to validate
    formulas = [
        {
            "name": "Simple Fixed Charge",
            "formula": {
                "formula_id": str(uuid.uuid4()),
                "formula_type": "fixed_charge",
                "components": [
                    {
                        "component_type": "fixed_charge",
                        "name": "base_charge",
                        "value": 50.00,
                        "description": "Base monthly charge",
                    }
                ],
                "executable_code": "base_charge = 50.00",
                "variables": {"base_charge": 50.00},
                "conditions": [],
                "metadata": {"mock": True},
            },
        },
        {
            "name": "Complex Formula",
            "formula": {
                "formula_id": str(uuid.uuid4()),
                "formula_type": "complex_mixed",
                "components": [
                    {
                        "component_type": "fixed_charge",
                        "name": "base_charge",
                        "value": 75.00,
                        "description": "Base charge",
                    },
                    {
                        "component_type": "per_transaction",
                        "name": "transaction_fee",
                        "value": 0.03,
                        "description": "Per transaction fee",
                    },
                ],
                "executable_code": "total = base_charge + (transactions * transaction_fee)",
                "variables": {"base_charge": 75.00, "transaction_fee": 0.03},
                "conditions": [],
                "metadata": {"mock": True},
            },
        },
    ]

    for formula_data in formulas:
        logger.info(f"\n--- {formula_data['name']} ---")

        try:
            result = await client.validate_formula(
                formula=formula_data["formula"],
                test_data={
                    "transactions": [100, 500, 1000],
                    "data_transferred_mb": [50, 200, 500],
                },
                validation_level="comprehensive",
            )

            if result.get("status") == "success":
                validation_result = result.get("validation_result", {})
                confidence = result.get("confidence", {})

                logger.info("✅ Validation successful")
                logger.info(f"Is Valid: {validation_result.get('is_valid', 'N/A')}")
                logger.info(f"Confidence Score: {confidence.get('score', 'N/A')}")
                logger.info(f"Processing Time: {result.get('processing_time', 'N/A')}s")

                # Show errors and warnings
                errors = validation_result.get("errors", [])
                warnings = validation_result.get("warnings", [])
                suggestions = validation_result.get("suggestions", [])

                if errors:
                    logger.info("Errors:")
                    for error in errors:
                        logger.info(f"  ❌ {error}")

                if warnings:
                    logger.info("Warnings:")
                    for warning in warnings:
                        logger.info(f"  ⚠️ {warning}")

                if suggestions:
                    logger.info("Suggestions:")
                    for suggestion in suggestions:
                        logger.info(f"  💡 {suggestion}")

                # Show test results
                test_results = validation_result.get("test_results", {})
                if test_results:
                    logger.info("Test Results:")
                    for test_name, test_result in test_results.items():
                        logger.info(f"  {test_name}: {test_result}")

            else:
                logger.error(
                    f"❌ Validation failed: {result.get('error_message', 'Unknown error')}"
                )

        except Exception as e:
            logger.error(f"❌ Error during validation: {e}")

        await asyncio.sleep(1)


async def demo_template_operations(client) -> None:
    """Demonstrate template operations functionality."""
    logger.info("\n=== Template Operations Demo ===")

    # List templates
    logger.info("\n--- Listing Templates ---")
    try:
        result = await client.template_operation(operation="list")

        if result.get("status") == "success":
            templates = result.get("templates", [])
            logger.info(f"✅ Found {len(templates)} templates")

            for template in templates:
                logger.info(
                    f"  - {template.get('template_id', 'N/A')}: {template.get('name', 'N/A')}"
                )
                logger.info(f"    Description: {template.get('description', 'N/A')}")
                logger.info(f"    Category: {template.get('category', 'N/A')}")
                logger.info(f"    Version: {template.get('version', 'N/A')}")
                logger.info(f"    Active: {template.get('is_active', 'N/A')}")
                logger.info(f"    Usage Count: {template.get('usage_count', 'N/A')}")
                logger.info("")
        else:
            logger.error(
                f"❌ Failed to list templates: {result.get('error_message', 'Unknown error')}"
            )

    except Exception as e:
        logger.error(f"❌ Error listing templates: {e}")

    # Create a new template
    logger.info("\n--- Creating New Template ---")
    try:
        new_template = {
            "template_id": f"demo_template_{int(time.time())}",
            "name": "Demo Template",
            "description": "Template created during demo",
            "category": "demo",
            "policy_text": "cargo fijo de $25 + $0.02 por transacción",
            "factors": {"fixed_charge": 25.00, "per_transaction_rate": 0.02},
            "version": 1,
            "is_active": True,
            "usage_count": 0,
        }

        result = await client.template_operation(
            operation="create", template_data=new_template
        )

        if result.get("status") == "success":
            template = result.get("template", {})
            logger.info("✅ Template created successfully")
            logger.info(f"Template ID: {template.get('template_id', 'N/A')}")
            logger.info(f"Name: {template.get('name', 'N/A')}")
            logger.info(f"Version: {template.get('version', 'N/A')}")
        else:
            logger.error(
                f"❌ Failed to create template: {result.get('error_message', 'Unknown error')}"
            )

    except Exception as e:
        logger.error(f"❌ Error creating template: {e}")

    # Get a specific template
    logger.info("\n--- Getting Specific Template ---")
    try:
        result = await client.template_operation(
            operation="get", template_id="basic_fixed_charge"
        )

        if result.get("status") == "success":
            template = result.get("template", {})
            if template:
                logger.info("✅ Template retrieved successfully")
                logger.info(f"Template ID: {template.get('template_id', 'N/A')}")
                logger.info(f"Name: {template.get('name', 'N/A')}")
                logger.info(f"Description: {template.get('description', 'N/A')}")
            else:
                logger.info("ℹ️ Template not found")
        else:
            logger.error(
                f"❌ Failed to get template: {result.get('error_message', 'Unknown error')}"
            )

    except Exception as e:
        logger.error(f"❌ Error getting template: {e}")


async def demo_health_check(client) -> None:
    """Demonstrate health check functionality."""
    logger.info("\n=== Health Check Demo ===")

    try:
        result = await client.health_check()

        logger.info("✅ Health check successful")
        logger.info(f"Status: {result.get('status', 'N/A')}")
        logger.info(f"Uptime: {result.get('uptime', 'N/A')}s")
        logger.info(f"Request Count: {result.get('request_count', 'N/A')}")
        logger.info(f"Error Count: {result.get('error_count', 'N/A')}")
        logger.info(f"Timestamp: {result.get('timestamp', 'N/A')}")

    except Exception as e:
        logger.error(f"❌ Health check failed: {e}")


async def demo_get_methods(client) -> None:
    """Demonstrate getting available methods."""
    logger.info("\n=== Available Methods Demo ===")

    try:
        result = await client.get_methods()

        logger.info(f"✅ Retrieved {len(result)} available methods")

        for method_name, method_info in result.items():
            logger.info(f"\nMethod: {method_name}")
            logger.info(f"Description: {method_info.get('description', 'N/A')}")
            logger.info(f"Required Params: {method_info.get('required_params', [])}")
            logger.info(f"Optional Params: {method_info.get('optional_params', [])}")

    except Exception as e:
        logger.error(f"❌ Failed to get methods: {e}")


async def run_mcp_demo() -> None:
    """Run the complete MCP demo."""
    logger.info("🚀 Starting MCP Server Demo")
    logger.info("=" * 50)

    # Import MCP client
    try:
        from app.services.mcp import MCPClient
    except ImportError as e:
        logger.error(f"❌ Failed to import MCP client: {e}")
        logger.error("Make sure the MCP server is running and accessible")
        return

    # Create MCP client
    client = MCPClient(server_url="http://localhost:8001")

    try:
        # Run all demos
        await demo_get_methods(client)
        await demo_formula_interpretation(client)
        await demo_policy_parsing(client)
        await demo_formula_validation(client)
        await demo_template_operations(client)
        await demo_health_check(client)

        logger.info("\n" + "=" * 50)
        logger.info("✅ MCP Demo completed successfully!")

    except Exception as e:
        logger.error(f"❌ Demo failed: {e}")
        logger.error("Make sure the MCP server is running on http://localhost:8001")

    finally:
        logger.info("Demo finished")


def run_mcp_server() -> None:
    """Run the MCP server."""
    logger.info("🚀 Starting MCP Server")

    try:
        from app.services.mcp import run_mcp_server

        run_mcp_server()
    except ImportError as e:
        logger.error(f"❌ Failed to import MCP server: {e}")
    except Exception as e:
        logger.error(f"❌ Failed to start MCP server: {e}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "server":
        # Run server mode
        run_mcp_server()
    else:
        # Run demo mode
        asyncio.run(run_mcp_demo())
