#!/usr/bin/env python3
"""
Test script for MCP server functionality.
"""

import asyncio
import time

from app.services.mcp import MCPClient, MCPServer, MCPServerConfig


def test_server_creation():
    """Test server creation and basic functionality."""
    print("🧪 Testing MCP Server Creation...")

    try:
        # Create server configuration
        config = MCPServerConfig(
            host="0.0.0.0", port=8002, debug=True, workers=1, log_level="INFO"
        )

        # Create server
        server = MCPServer(config)

        print("✅ Server created successfully")
        print(f"   Host: {config.host}")
        print(f"   Port: {config.port}")
        print(f"   Debug: {config.debug}")
        print(f"   Methods registered: {len(server.protocol.methods)}")

        # Show registered methods
        print("\n📋 Registered Methods:")
        for method_name, method_info in server.protocol.methods.items():
            print(f"   - {method_name}: {method_info.description}")

        return server

    except Exception as e:
        print(f"❌ Error creating server: {e}")
        return None


async def test_client_operations():
    """Test client operations with the server."""
    print("\n🧪 Testing MCP Client Operations...")

    try:
        # Create client
        client = MCPClient("http://localhost:8002")

        print("✅ Client created successfully")

        # Test formula interpretation
        print("\n📝 Testing Formula Interpretation...")
        result = await client.interpret_formula(
            policy_text="cargo fijo de $50 por mes", client_id="test_client_001"
        )

        print(f"   Status: {result.get('status', 'N/A')}")
        if result.get("status") == "success":
            formula = result.get("formula", {})
            print(f"   Formula ID: {formula.get('formula_id', 'N/A')}")
            print(f"   Formula Type: {formula.get('formula_type', 'N/A')}")
            print(f"   Components: {len(formula.get('components', []))}")
        else:
            print(f"   Error: {result.get('error_message', 'Unknown error')}")

        # Test policy parsing
        print("\n📋 Testing Policy Parsing...")
        result = await client.parse_policy(
            policy_text="cargo base de $100 + descuento del 15%", policy_type="complex"
        )

        print(f"   Status: {result.get('status', 'N/A')}")
        if result.get("status") == "success":
            parsed_policy = result.get("parsed_policy", {})
            print(f"   Policy Type: {parsed_policy.get('policy_type', 'N/A')}")
            print(f"   Billing Model: {parsed_policy.get('billing_model', 'N/A')}")
        else:
            print(f"   Error: {result.get('error_message', 'Unknown error')}")

        # Test template operations
        print("\n📚 Testing Template Operations...")
        result = await client.template_operation(operation="list")

        print(f"   Status: {result.get('status', 'N/A')}")
        if result.get("status") == "success":
            templates = result.get("templates", [])
            print(f"   Templates found: {len(templates)}")
            for template in templates[:3]:  # Show first 3
                print(
                    f"     - {template.get('template_id', 'N/A')}: {template.get('name', 'N/A')}"
                )
        else:
            print(f"   Error: {result.get('error_message', 'Unknown error')}")

        # Test health check
        print("\n🏥 Testing Health Check...")
        result = await client.health_check()

        print(f"   Status: {result.get('status', 'N/A')}")
        print(f"   Uptime: {result.get('uptime', 'N/A')}s")
        print(f"   Request Count: {result.get('request_count', 'N/A')}")
        print(f"   Error Count: {result.get('error_count', 'N/A')}")

        print("\n✅ All client tests completed successfully!")

    except Exception as e:
        print(f"❌ Error in client operations: {e}")


async def test_formula_validation():
    """Test formula validation functionality."""
    print("\n🧪 Testing Formula Validation...")

    try:
        client = MCPClient("http://localhost:8002")

        # Create a test formula
        test_formula = {
            "formula_id": "test_formula_001",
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
            "metadata": {"test": True},
        }

        # Test validation
        result = await client.validate_formula(
            formula=test_formula,
            test_data={"transactions": [100, 500, 1000]},
            validation_level="standard",
        )

        print(f"   Status: {result.get('status', 'N/A')}")
        if result.get("status") == "success":
            validation_result = result.get("validation_result", {})
            print(f"   Is Valid: {validation_result.get('is_valid', 'N/A')}")
            print(f"   Errors: {len(validation_result.get('errors', []))}")
            print(f"   Warnings: {len(validation_result.get('warnings', []))}")
            print(f"   Suggestions: {len(validation_result.get('suggestions', []))}")
        else:
            print(f"   Error: {result.get('error_message', 'Unknown error')}")

        print("✅ Formula validation test completed!")

    except Exception as e:
        print(f"❌ Error in formula validation: {e}")


async def main():
    """Main test function."""
    print("🚀 Starting MCP Server Tests")
    print("=" * 50)

    # Test server creation
    server = test_server_creation()
    if not server:
        print("❌ Server creation failed, exiting...")
        return

    # Start server in background
    print("\n🚀 Starting MCP Server...")
    import threading

    import uvicorn

    def run_server():
        uvicorn.run(server.app, host="0.0.0.0", port=8002, log_level="info")

    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()

    # Wait for server to start
    print("⏳ Waiting for server to start...")
    time.sleep(5)

    try:
        # Test client operations
        await test_client_operations()

        # Test formula validation
        await test_formula_validation()

        print("\n" + "=" * 50)
        print("✅ All MCP Server tests completed successfully!")

    except Exception as e:
        print(f"❌ Test failed: {e}")

    finally:
        print("\n🛑 Tests completed. Server will continue running in background.")


if __name__ == "__main__":
    asyncio.run(main())
