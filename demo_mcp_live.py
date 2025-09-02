#!/usr/bin/env python3
"""
Live MCP Server Demo - Interactive demonstration of MCP functionality.
"""

import asyncio
import time

from app.services.mcp import MCPClient


async def demo_formula_interpretation():
    """Live demo of formula interpretation."""
    print("\n🧠 === DEMO: Interpretación de Fórmulas ===")

    client = MCPClient("http://localhost:8002")

    # Ejemplo 1: Cargo fijo simple
    print("\n📝 Ejemplo 1: Cargo fijo simple")
    print("Política: 'cargo fijo de $50 por mes'")

    result = await client.interpret_formula(
        policy_text="cargo fijo de $50 por mes", client_id="demo_client_001"
    )

    if result.get("status") == "success":
        formula = result.get("formula", {})
        confidence = result.get("confidence", {})

        print("✅ Interpretación exitosa!")
        print(f"   ID de Fórmula: {formula.get('formula_id', 'N/A')}")
        print(f"   Tipo: {formula.get('formula_type', 'N/A')}")
        print(f"   Confianza: {confidence.get('score', 'N/A')}")
        print(f"   Tiempo de procesamiento: {result.get('processing_time', 'N/A')}s")

        # Mostrar componentes
        components = formula.get("components", [])
        if components:
            print("   Componentes:")
            for comp in components:
                print(
                    f"     - {comp.get('name', 'N/A')}: ${comp.get('value', 'N/A')} ({comp.get('component_type', 'N/A')})"
                )
    else:
        print(f"❌ Error: {result.get('error_message', 'Error desconocido')}")

    # Ejemplo 2: Fórmula compleja
    print("\n📝 Ejemplo 2: Fórmula compleja")
    print(
        "Política: 'cargo fijo de $75 + $0.03 por transacción + descuento del 10% para clientes premium'"
    )

    result = await client.interpret_formula(
        policy_text="cargo fijo de $75 + $0.03 por transacción + descuento del 10% para clientes premium",
        client_id="demo_client_002",
    )

    if result.get("status") == "success":
        formula = result.get("formula", {})
        confidence = result.get("confidence", {})

        print("✅ Interpretación exitosa!")
        print(f"   ID de Fórmula: {formula.get('formula_id', 'N/A')}")
        print(f"   Tipo: {formula.get('formula_type', 'N/A')}")
        print(f"   Confianza: {confidence.get('score', 'N/A')}")
        print(f"   Tiempo de procesamiento: {result.get('processing_time', 'N/A')}s")

        # Mostrar código ejecutable
        executable_code = formula.get("executable_code", "")
        if executable_code:
            print(f"   Código ejecutable: {executable_code}")
    else:
        print(f"❌ Error: {result.get('error_message', 'Error desconocido')}")


async def demo_policy_parsing():
    """Live demo of policy parsing."""
    print("\n📋 === DEMO: Parsing de Políticas ===")

    client = MCPClient("http://localhost:8002")

    # Ejemplo: Política compleja
    print("\n📝 Ejemplo: Política compleja")
    print(
        "Política: 'cargo base de $100 + $0.10 por transacción + descuento del 15% si el total supera $1000'"
    )

    result = await client.parse_policy(
        policy_text="cargo base de $100 + $0.10 por transacción + descuento del 15% si el total supera $1000",
        policy_type="complex",
        context={"domain": "billing", "complexity": "high"},
    )

    if result.get("status") == "success":
        parsed_policy = result.get("parsed_policy", {})
        suggested_templates = result.get("suggested_templates", [])
        confidence = result.get("confidence", {})

        print("✅ Parsing exitoso!")
        print(f"   Tipo de Política: {parsed_policy.get('policy_type', 'N/A')}")
        print(f"   Modelo de Facturación: {parsed_policy.get('billing_model', 'N/A')}")
        print(f"   Confianza: {confidence.get('score', 'N/A')}")
        print(f"   Tiempo de procesamiento: {result.get('processing_time', 'N/A')}s")

        if suggested_templates:
            print("   Templates sugeridos:")
            for template in suggested_templates:
                print(f"     - {template}")
    else:
        print(f"❌ Error: {result.get('error_message', 'Error desconocido')}")


async def demo_formula_validation():
    """Live demo of formula validation."""
    print("\n✅ === DEMO: Validación de Fórmulas ===")

    client = MCPClient("http://localhost:8002")

    # Crear fórmula de prueba
    test_formula = {
        "formula_id": "demo_formula_001",
        "formula_type": "complex_mixed",
        "components": [
            {
                "component_type": "fixed_charge",
                "name": "base_charge",
                "value": 75.00,
                "description": "Cargo base mensual",
            },
            {
                "component_type": "per_transaction",
                "name": "transaction_fee",
                "value": 0.03,
                "description": "Cargo por transacción",
            },
            {
                "component_type": "discount",
                "name": "premium_discount",
                "value": 0.10,
                "description": "Descuento para clientes premium",
            },
        ],
        "executable_code": "total = base_charge + (transactions * transaction_fee) * (1 - premium_discount)",
        "variables": {
            "base_charge": 75.00,
            "transaction_fee": 0.03,
            "premium_discount": 0.10,
        },
        "conditions": [
            {"type": "premium_customer", "condition": "customer_type == 'premium'"}
        ],
        "metadata": {"demo": True},
    }

    print("\n📝 Validando fórmula compleja:")
    print(
        "Fórmula: cargo fijo de $75 + $0.03 por transacción + descuento del 10% para clientes premium"
    )

    result = await client.validate_formula(
        formula=test_formula,
        test_data={
            "transactions": [100, 500, 1000, 2000],
            "customer_type": ["standard", "premium"],
            "data_transferred_mb": [50, 200, 500, 1000],
        },
        validation_level="comprehensive",
    )

    if result.get("status") == "success":
        validation_result = result.get("validation_result", {})
        confidence = result.get("confidence", {})

        print("✅ Validación exitosa!")
        print(f"   Válida: {validation_result.get('is_valid', 'N/A')}")
        print(f"   Confianza: {confidence.get('score', 'N/A')}")
        print(f"   Tiempo de procesamiento: {result.get('processing_time', 'N/A')}s")

        # Mostrar errores y advertencias
        errors = validation_result.get("errors", [])
        warnings = validation_result.get("warnings", [])
        suggestions = validation_result.get("suggestions", [])

        if errors:
            print("   Errores encontrados:")
            for error in errors:
                print(f"     ❌ {error}")

        if warnings:
            print("   Advertencias:")
            for warning in warnings:
                print(f"     ⚠️ {warning}")

        if suggestions:
            print("   Sugerencias:")
            for suggestion in suggestions:
                print(f"     💡 {suggestion}")

        # Mostrar resultados de pruebas
        test_results = validation_result.get("test_results", {})
        if test_results:
            print("   Resultados de pruebas:")
            for test_name, test_result in test_results.items():
                print(f"     {test_name}: {test_result}")
    else:
        print(f"❌ Error: {result.get('error_message', 'Error desconocido')}")


async def demo_template_operations():
    """Live demo of template operations."""
    print("\n📚 === DEMO: Operaciones de Templates ===")

    client = MCPClient("http://localhost:8002")

    # Listar templates existentes
    print("\n📋 Listando templates existentes...")
    result = await client.template_operation(operation="list")

    if result.get("status") == "success":
        templates = result.get("templates", [])
        print(f"✅ Encontrados {len(templates)} templates")

        for template in templates:
            print(
                f"   - {template.get('template_id', 'N/A')}: {template.get('name', 'N/A')}"
            )
            print(f"     Descripción: {template.get('description', 'N/A')}")
            print(f"     Categoría: {template.get('category', 'N/A')}")
            print(f"     Versión: {template.get('version', 'N/A')}")
            print(f"     Activo: {template.get('is_active', 'N/A')}")
            print(f"     Uso: {template.get('usage_count', 'N/A')} veces")
            print()
    else:
        print(f"❌ Error: {result.get('error_message', 'Error desconocido')}")

    # Crear nuevo template
    print("📝 Creando nuevo template...")
    new_template = {
        "template_id": f"demo_template_{int(time.time())}",
        "name": "Template de Demostración",
        "description": "Template creado durante la demostración en vivo",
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
        print("✅ Template creado exitosamente!")
        print(f"   ID: {template.get('template_id', 'N/A')}")
        print(f"   Nombre: {template.get('name', 'N/A')}")
        print(f"   Versión: {template.get('version', 'N/A')}")
    else:
        print(f"❌ Error: {result.get('error_message', 'Error desconocido')}")


async def demo_health_and_metrics():
    """Live demo of health check and metrics."""
    print("\n🏥 === DEMO: Health Check y Métricas ===")

    client = MCPClient("http://localhost:8002")

    # Health check
    print("\n📊 Verificando estado del servidor...")
    result = await client.health_check()

    print(f"✅ Estado del servidor: {result.get('status', 'N/A')}")
    print(f"   Tiempo activo: {result.get('uptime', 'N/A')}s")
    print(f"   Requests procesados: {result.get('request_count', 'N/A')}")
    print(f"   Errores: {result.get('error_count', 'N/A')}")
    print(f"   Timestamp: {result.get('timestamp', 'N/A')}")

    # Métodos disponibles
    print("\n🔧 Métodos MCP disponibles:")
    result = await client.get_methods()

    for method_name, method_info in result.items():
        print(f"   - {method_name}")
        print(f"     Descripción: {method_info.get('description', 'N/A')}")
        print(f"     Parámetros requeridos: {method_info.get('required_params', [])}")
        print(f"     Parámetros opcionales: {method_info.get('optional_params', [])}")
        print()


async def main():
    """Main demo function."""
    print("🚀 === DEMOSTRACIÓN EN VIVO DEL SERVIDOR MCP ===")
    print("Model Context Protocol para Interpretación de Fórmulas de Facturación")
    print("=" * 70)

    # Verificar que el servidor esté ejecutándose
    print("🔍 Verificando conexión con el servidor...")
    try:
        client = MCPClient("http://localhost:8002")
        await client.health_check()
        print("✅ Servidor MCP está ejecutándose correctamente!")
    except Exception as e:
        print(f"❌ No se puede conectar al servidor: {e}")
        print("💡 Asegúrate de que el servidor esté ejecutándose en el puerto 8002")
        return

    # Ejecutar todas las demostraciones
    await demo_formula_interpretation()
    await demo_policy_parsing()
    await demo_formula_validation()
    await demo_template_operations()
    await demo_health_and_metrics()

    print("\n" + "=" * 70)
    print("🎉 ¡DEMOSTRACIÓN COMPLETADA EXITOSAMENTE!")
    print(
        "El servidor MCP está funcionando correctamente con todas sus funcionalidades."
    )
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
