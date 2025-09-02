# MCP (Model Context Protocol) Server

## Descripción

El servidor MCP (Model Context Protocol) es una implementación completa del protocolo MCP para la interpretación de fórmulas de facturación. Este servidor proporciona una interfaz estandarizada para convertir políticas de facturación escritas en lenguaje natural en fórmulas estructuradas y ejecutables.

## Características Principales

### 🧠 Interpretación de Fórmulas
- Conversión de políticas en lenguaje natural a fórmulas estructuradas
- Soporte para múltiples tipos de fórmulas (cargo fijo, por transacción, escalonado, etc.)
- Análisis semántico y extracción de componentes
- Generación de código ejecutable

### 📋 Parsing de Políticas
- Análisis de políticas de facturación complejas
- Sugerencias de templates relevantes
- Extracción de factores y variables
- Clasificación automática de tipos de políticas

### ✅ Validación de Fórmulas
- Validación estructural y lógica de fórmulas
- Pruebas con datos de ejemplo
- Detección de errores y ambigüedades
- Sugerencias de mejora

### 📚 Gestión de Templates
- Creación y gestión de templates de políticas
- Versionado de templates
- Seguimiento de uso y estadísticas
- Activación/desactivación de versiones

## Arquitectura

### Componentes Principales

```
MCP Server
├── Protocol Layer (MCPProtocol)
├── Message Handler (MCPMessageHandler)
├── Business Logic Handlers
│   ├── FormulaInterpretationHandler
│   ├── PolicyParsingHandler
│   ├── FormulaValidationHandler
│   └── TemplateVersioningHandler
├── Type System (MCPTypes)
└── FastAPI Web Server
```

### Flujo de Procesamiento

1. **Recepción de Request**: El servidor recibe requests HTTP en formato JSON
2. **Validación**: Se valida la estructura y contenido del request
3. **Routing**: Se determina el handler apropiado basado en el método
4. **Procesamiento**: Se ejecuta la lógica de negocio específica
5. **Respuesta**: Se formatea y retorna la respuesta en formato MCP

## Instalación y Configuración

### Prerrequisitos

```bash
# Dependencias Python
pip install fastapi uvicorn httpx pydantic sqlalchemy redis

# Dependencias opcionales para vLLM
pip install transformers torch
```

### Configuración del Servidor

```python
from app.services.mcp import MCPServerConfig, MCPServer

# Configuración personalizada
config = MCPServerConfig(
    host="0.0.0.0",
    port=8001,
    debug=True,
    workers=4,
    log_level="INFO"
)

# Crear y ejecutar servidor
server = MCPServer(config)
server.run()
```

### Variables de Entorno

```bash
# Configuración del servidor MCP
MCP_SERVER_HOST=0.0.0.0
MCP_SERVER_PORT=8001
MCP_SERVER_DEBUG=false
MCP_SERVER_WORKERS=1
MCP_SERVER_LOG_LEVEL=INFO

# Configuración de vLLM (opcional)
VLLM_SERVICE_URL=http://localhost:8000/api/v1/llm
VLLM_API_KEY=your_api_key
VLLM_MODEL=meta-llama/Llama-2-7b-chat-hf
```

## Uso

### Iniciar el Servidor

```bash
# Ejecutar directamente
python -m app.services.mcp.server

# O usando el script de demo
python scripts/mcp_demo.py server
```

### Endpoints Disponibles

#### 1. Interpretación de Fórmulas
```http
POST /mcp/interpret
Content-Type: application/json

{
  "policy_text": "cargo fijo de $50 + $0.05 por transacción",
  "client_id": "client_123",
  "context": {
    "billing_frequency": "monthly",
    "currency": "USD"
  }
}
```

#### 2. Parsing de Políticas
```http
POST /mcp/parse
Content-Type: application/json

{
  "policy_text": "cargo base de $100 + descuento del 15%",
  "policy_type": "complex",
  "context": {
    "domain": "billing"
  }
}
```

#### 3. Validación de Fórmulas
```http
POST /mcp/validate
Content-Type: application/json

{
  "formula": {
    "formula_id": "formula_123",
    "formula_type": "fixed_charge",
    "components": [...],
    "executable_code": "base_charge = 50.00"
  },
  "test_data": {
    "transactions": [100, 500, 1000]
  }
}
```

#### 4. Operaciones de Templates
```http
POST /mcp/templates
Content-Type: application/json

{
  "operation": "create",
  "template_data": {
    "template_id": "basic_fixed",
    "name": "Basic Fixed Charge",
    "description": "Simple fixed monthly charge",
    "policy_text": "cargo fijo de $50",
    "category": "basic"
  }
}
```

#### 5. Información del Servidor
```http
GET /health
GET /mcp/methods
GET /
```

### Cliente MCP

```python
from app.services.mcp import MCPClient

async with MCPClient("http://localhost:8001") as client:
    # Interpretar fórmula
    result = await client.interpret_formula(
        policy_text="cargo fijo de $50 por mes",
        client_id="client_123"
    )
    
    # Parsear política
    result = await client.parse_policy(
        policy_text="cargo base + descuento",
        policy_type="complex"
    )
    
    # Validar fórmula
    result = await client.validate_formula(
        formula=formula_data,
        test_data={"transactions": [100, 500]}
    )
    
    # Operaciones de templates
    result = await client.template_operation(
        operation="list"
    )
```

## Tipos de Datos

### MCPFormulaRequest
```python
{
    "request_id": "uuid",
    "policy_text": "string",
    "client_id": "string (opcional)",
    "context": "dict (opcional)",
    "expected_type": "FormulaType (opcional)",
    "template_id": "string (opcional)"
}
```

### MCPFormulaResponse
```python
{
    "request_id": "uuid",
    "status": "MCPStatus",
    "formula": "InterpretedFormula (opcional)",
    "confidence": "ConfidenceScore (opcional)",
    "error_code": "MCPErrorCode (opcional)",
    "error_message": "string (opcional)",
    "processing_time": "float"
}
```

### InterpretedFormula
```python
{
    "formula_id": "string",
    "formula_type": "FormulaType",
    "components": ["FormulaComponent"],
    "executable_code": "string",
    "variables": "dict",
    "conditions": ["dict"],
    "metadata": "dict"
}
```

## Ejemplos de Uso

### Ejemplo 1: Interpretación Básica

```python
import asyncio
from app.services.mcp import MCPClient

async def interpret_basic_policy():
    async with MCPClient("http://localhost:8001") as client:
        result = await client.interpret_formula(
            policy_text="cargo fijo de $50 por mes",
            client_id="client_001"
        )
        
        if result["status"] == "success":
            formula = result["formula"]
            print(f"Fórmula interpretada: {formula['formula_type']}")
            print(f"Componentes: {len(formula['components'])}")
            print(f"Confianza: {result['confidence']['score']}")

asyncio.run(interpret_basic_policy())
```

### Ejemplo 2: Validación Completa

```python
async def validate_complex_formula():
    async with MCPClient("http://localhost:8001") as client:
        formula = {
            "formula_id": "formula_123",
            "formula_type": "complex_mixed",
            "components": [
                {
                    "component_type": "fixed_charge",
                    "name": "base_charge",
                    "value": 75.00
                },
                {
                    "component_type": "per_transaction",
                    "name": "transaction_fee",
                    "value": 0.03
                }
            ],
            "executable_code": "total = base_charge + (transactions * transaction_fee)",
            "variables": {"base_charge": 75.00, "transaction_fee": 0.03},
            "conditions": [],
            "metadata": {}
        }
        
        result = await client.validate_formula(
            formula=formula,
            test_data={"transactions": [100, 500, 1000]},
            validation_level="comprehensive"
        )
        
        if result["status"] == "success":
            validation = result["validation_result"]
            print(f"Válido: {validation['is_valid']}")
            print(f"Errores: {len(validation['errors'])}")
            print(f"Advertencias: {len(validation['warnings'])}")

asyncio.run(validate_complex_formula())
```

### Ejemplo 3: Gestión de Templates

```python
async def manage_templates():
    async with MCPClient("http://localhost:8001") as client:
        # Listar templates
        result = await client.template_operation(operation="list")
        templates = result["templates"]
        print(f"Templates disponibles: {len(templates)}")
        
        # Crear nuevo template
        new_template = {
            "template_id": "custom_template",
            "name": "Template Personalizado",
            "description": "Template para cargos mixtos",
            "category": "custom",
            "policy_text": "cargo fijo + cargo por transacción",
            "factors": {"fixed": 25.00, "per_transaction": 0.02}
        }
        
        result = await client.template_operation(
            operation="create",
            template_data=new_template
        )
        
        if result["status"] == "success":
            print("Template creado exitosamente")

asyncio.run(manage_templates())
```

## Integración con vLLM

El servidor MCP puede integrarse con servicios vLLM para procesamiento de IA:

### Configuración de vLLM

```python
# En la configuración del servidor
VLLM_SERVICE_URL = "http://localhost:8000/api/v1/llm"
VLLM_MODEL = "meta-llama/Llama-2-7b-chat-hf"
VLLM_MAX_TOKENS = 2048
VLLM_TEMPERATURE = 0.1
```

### Uso con vLLM

```python
# El servidor automáticamente usa vLLM si está disponible
# Si no está disponible, usa interpretación mock para testing

async def interpret_with_vllm():
    async with MCPClient("http://localhost:8001") as client:
        result = await client.interpret_formula(
            policy_text="cargo escalonado: 0-1000 a $0.01, 1001-5000 a $0.008",
            context={"use_ai": True}
        )
        
        # El resultado incluirá procesamiento de vLLM si está configurado
        print(f"Procesado con vLLM: {result.get('metadata', {}).get('vllm_used', False)}")
```

## Monitoreo y Métricas

### Health Check

```http
GET /health

Response:
{
    "status": "healthy",
    "uptime": 3600.5,
    "request_count": 150,
    "error_count": 2,
    "timestamp": "2024-01-15T10:30:00Z"
}
```

### Métricas Disponibles

- **Uptime**: Tiempo de funcionamiento del servidor
- **Request Count**: Número total de requests procesados
- **Error Count**: Número de errores encontrados
- **Error Rate**: Tasa de error (errores/requests)
- **Methods Registered**: Número de métodos MCP registrados

## Logging

El servidor utiliza logging estructurado:

```python
import logging

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Logs del servidor MCP
logger = logging.getLogger("app.services.mcp")
```

### Niveles de Log

- **DEBUG**: Información detallada de debugging
- **INFO**: Información general de operaciones
- **WARNING**: Advertencias sobre operaciones
- **ERROR**: Errores en el procesamiento
- **CRITICAL**: Errores críticos del sistema

## Testing

### Ejecutar Tests

```bash
# Ejecutar demo completo
python scripts/mcp_demo.py

# Ejecutar servidor en modo demo
python scripts/mcp_demo.py server

# Tests unitarios (cuando estén implementados)
pytest tests/test_mcp_server.py
```

### Ejemplos de Testing

```python
import pytest
from app.services.mcp import MCPClient

@pytest.mark.asyncio
async def test_formula_interpretation():
    async with MCPClient("http://localhost:8001") as client:
        result = await client.interpret_formula(
            policy_text="cargo fijo de $50"
        )
        
        assert result["status"] == "success"
        assert "formula" in result
        assert result["formula"]["formula_type"] == "fixed_charge"

@pytest.mark.asyncio
async def test_policy_parsing():
    async with MCPClient("http://localhost:8001") as client:
        result = await client.parse_policy(
            policy_text="cargo base + descuento"
        )
        
        assert result["status"] == "success"
        assert "parsed_policy" in result
        assert "suggested_templates" in result
```

## Troubleshooting

### Problemas Comunes

1. **Servidor no inicia**
   - Verificar puerto disponible
   - Revisar dependencias instaladas
   - Verificar configuración

2. **Errores de conexión**
   - Verificar URL del servidor
   - Revisar firewall/red
   - Verificar que el servidor esté ejecutándose

3. **Errores de interpretación**
   - Verificar formato del request
   - Revisar logs del servidor
   - Verificar configuración de vLLM

### Logs de Debug

```bash
# Ejecutar con logging detallado
MCP_SERVER_LOG_LEVEL=DEBUG python -m app.services.mcp.server
```

## Contribución

### Estructura del Código

```
app/services/mcp/
├── __init__.py          # Exports principales
├── types.py            # Tipos de datos MCP
├── protocol.py         # Protocolo MCP base
├── handlers.py         # Handlers de lógica de negocio
├── server.py           # Servidor FastAPI
└── README.md           # Documentación
```

### Agregar Nuevos Métodos

1. Crear handler en `handlers.py`
2. Registrar método en `server.py`
3. Agregar tipos en `types.py`
4. Documentar en README
5. Agregar tests

### Guidelines

- Seguir el protocolo MCP estándar
- Usar tipos de datos Pydantic
- Implementar logging apropiado
- Agregar documentación
- Incluir tests unitarios

## Licencia

Este proyecto está bajo la licencia MIT. Ver el archivo LICENSE para más detalles.

## Soporte

Para soporte y preguntas:

- Crear un issue en el repositorio
- Revisar la documentación
- Consultar los logs del servidor
- Verificar la configuración 