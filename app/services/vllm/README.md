# vLLM Services Integration

Este módulo proporciona servicios completos para la integración con vLLM para interpretación de fórmulas, parsing de políticas, validación y gestión de versiones de plantillas.

## Características Principales

### 🔍 **Interpretación de Fórmulas**
- Conversión de políticas en lenguaje natural a fórmulas estructuradas
- Soporte para múltiples tipos de fórmulas (cargo fijo, por transacción, porcentaje, escalonado, etc.)
- Puntuación de confianza para cada interpretación
- Integración con base de datos para persistencia

### 📝 **Parser de Políticas**
- Análisis de reglas de facturación en lenguaje natural
- Sugerencias automáticas de plantillas
- Validación de reglas parseadas
- Contexto específico por cliente

### ✅ **Validación de Fórmulas**
- Validación sintáctica y lógica
- Cálculos de prueba con datos de ejemplo
- Puntuación de confianza para validaciones
- Sugerencias de mejora

### 📚 **Sistema de Versionado de Plantillas**
- Control de versiones completo para plantillas de políticas
- Historial de cambios detallado
- Estadísticas de uso
- Activación/desactivación de versiones

## Arquitectura

```
app/services/vllm/
├── __init__.py              # Exportaciones principales
├── types.py                 # Definiciones de tipos de datos
├── client.py               # Cliente HTTP para vLLM
├── formula_interpreter.py  # Servicio de interpretación
├── policy_parser.py        # Servicio de parsing
├── validator.py            # Servicio de validación
├── template_versioning.py  # Servicio de versionado
└── README.md              # Esta documentación
```

## Configuración

### Variables de Entorno

```bash
# Configuración del servicio vLLM
LLM_SERVICE_URL=http://monolith:8000/api/v1/llm/interpret
LLM_API_KEY=your_api_key_here
LLM_TIMEOUT=30
LLM_MAX_RETRIES=3

# Configuración específica de vLLM
VLLM_MODEL=meta-llama/Llama-2-7b-chat-hf
VLLM_MAX_TOKENS=2048
VLLM_TEMPERATURE=0.1

# Umbrales de confianza
LLM_MIN_CONFIDENCE=0.8
LLM_VALIDATION_THRESHOLD=0.9
```

### Configuración en settings.py

```python
from app.config.settings import get_llm_config

config = get_llm_config()
print(config)
```

## Uso Básico

### 1. Interpretación de Fórmulas

```python
from app.services.vllm import FormulaInterpreter, FormulaType

# Inicializar servicio
interpreter = FormulaInterpreter()

# Interpretar política
success, formula, message = await interpreter.interpret_client_policy(
    client_id="client_001",
    policy_text="Charge $50 per month plus 2.5% of transaction volume",
    expected_type=FormulaType.HYBRID
)

if success:
    print(f"Fórmula interpretada: {formula.natural_language}")
    print(f"Confianza: {formula.confidence.score:.2f}")
```

### 2. Parsing de Políticas

```python
from app.services.vllm import PolicyParser, PolicyType

# Inicializar servicio
parser = PolicyParser()

# Parsear política
success, parsed_rules, templates, message = await parser.parse_policy_text(
    policy_text="Apply tiered pricing: 3% for first $1000, 2.5% for $1001-$5000",
    policy_type=PolicyType.INVOICING,
    include_templates=True
)

if success:
    print(f"Reglas parseadas: {len(parsed_rules)}")
    print(f"Plantillas sugeridas: {len(templates)}")
```

### 3. Validación de Fórmulas

```python
from app.services.vllm import FormulaValidator

# Inicializar servicio
validator = FormulaValidator()

# Validar fórmula
response = await validator.validate_formula(
    client_id="client_001",
    formula=formula,
    test_data={
        "test_cases": [
            {
                "name": "test_1000",
                "inputs": {"amount": 1000},
                "expected_result": 25.0
            }
        ]
    }
)

if response.success:
    print(f"Válida: {response.validation_result.is_valid}")
    print(f"Errores: {response.validation_result.errors}")
```

### 4. Gestión de Versionado

```python
from app.services.vllm import TemplateVersioningService

# Inicializar servicio
versioning = TemplateVersioningService()

# Crear nueva versión
success, new_version, message = await versioning.create_template_version(
    template_id="tiered_pricing_v1",
    new_policy_text="Updated policy text...",
    changes=["Added new tier", "Updated percentages"],
    description="Updated tiered pricing template"
)

# Activar versión
await versioning.activate_template_version("tiered_pricing_v1", 2)

# Obtener historial
history = await versioning.get_template_version_history("tiered_pricing_v1")
```

## Tipos de Datos

### FormulaType
```python
class FormulaType(str, Enum):
    FIXED_CHARGE = "fixed_charge"
    PER_TRANSACTION = "per_transaction"
    PERCENTAGE_BASED = "percentage_based"
    TIERED_PRICING = "tiered_pricing"
    DISCOUNT = "discount"
    HYBRID = "hybrid"
    CUSTOM = "custom"
```

### PolicyType
```python
class PolicyType(str, Enum):
    INVOICING = "invoicing"
    DISCOUNT = "discount"
    PENALTY = "penalty"
    CREDIT = "credit"
    ADJUSTMENT = "adjustment"
    COMPOUND = "compound"
```

### ConfidenceScore
```python
class ConfidenceScore(BaseModel):
    score: float  # 0.0 - 1.0
    factors: List[str]
    warnings: List[str]
```

## Base de Datos

### Tablas Principales

#### `policy_templates`
- Almacena plantillas de políticas base
- Incluye versionado básico (current_version, total_versions)

#### `policy_template_versions`
- Historial completo de versiones
- Metadatos de cambios y uso
- Control de activación/desactivación

#### `interpreted_rules`
- Reglas interpretadas por cliente
- Puntuación de confianza
- Estado de validación

### Migraciones

```bash
# Ejecutar migraciones
alembic upgrade head

# Crear nueva migración
alembic revision --autogenerate -m "Add vLLM features"
```

## Manejo de Errores

### Errores Comunes

1. **Servicio vLLM no disponible**
   ```python
   try:
       response = await client.health_check()
   except Exception as e:
       logger.error(f"vLLM service unavailable: {e}")
   ```

2. **Confianza baja**
   ```python
   if formula.confidence.score < 0.8:
       logger.warning("Low confidence interpretation")
   ```

3. **Validación fallida**
   ```python
   if not response.validation_result.is_valid:
       for error in response.validation_result.errors:
           logger.error(f"Validation error: {error}")
   ```

### Logging

```python
import logging

# Configurar logging para servicios vLLM
logging.getLogger("app.services.vllm").setLevel(logging.DEBUG)
```

## Testing

### Script de Demostración

```bash
# Ejecutar demo completo
python scripts/vllm_demo.py
```

### Tests Unitarios

```python
import pytest
from app.services.vllm import FormulaInterpreter

@pytest.mark.asyncio
async def test_formula_interpretation():
    interpreter = FormulaInterpreter()
    success, formula, message = await interpreter.interpret_client_policy(
        client_id="test_client",
        policy_text="Charge $10 per transaction"
    )
    assert success
    assert formula.formula_type == FormulaType.PER_TRANSACTION
```

## Monitoreo y Métricas

### Health Checks

```python
# Verificar estado del servicio
health = await client.health_check()
if health["status"] == "healthy":
    print("✅ vLLM service is operational")
```

### Métricas de Confianza

```python
# Obtener interpretaciones de baja confianza
low_confidence = await interpreter.get_low_confidence_interpretations(threshold=0.7)

# Obtener validaciones pendientes
pending = await interpreter.get_pending_validations()
```

## Optimización

### Configuración de Rendimiento

```python
# Aumentar timeout para procesamiento complejo
config = get_llm_config()
config["timeout"] = 60

# Ajustar temperatura para mayor consistencia
config["vllm_temperature"] = 0.05
```

### Procesamiento en Lote

```python
# Interpretar múltiples políticas
policies = [
    {"client_id": "client1", "policy_text": "..."},
    {"client_id": "client2", "policy_text": "..."}
]

results = await interpreter.batch_interpret_policies(policies)
```

## Seguridad

### Validación de Entrada

- Todas las entradas se validan con Pydantic
- Sanitización de texto de políticas
- Validación de tipos de fórmulas

### Control de Acceso

```python
# Verificar permisos antes de operaciones
if not user.has_permission("vllm:interpret"):
    raise PermissionError("Insufficient permissions")
```

## Troubleshooting

### Problemas Comunes

1. **Timeout en interpretación**
   - Aumentar `LLM_TIMEOUT`
   - Verificar conectividad con servicio vLLM

2. **Baja confianza**
   - Revisar claridad del texto de política
   - Ajustar `VLLM_TEMPERATURE`

3. **Errores de validación**
   - Verificar estructura de datos de prueba
   - Revisar lógica de cálculo

### Logs de Debug

```python
import logging
logging.getLogger("app.services.vllm").setLevel(logging.DEBUG)
```

## Contribución

### Estructura de Código

- Usar anotaciones de tipo completas
- Documentar todas las funciones públicas
- Seguir convenciones de naming de Python
- Incluir tests para nuevas funcionalidades

### Flujo de Desarrollo

1. Crear feature branch
2. Implementar funcionalidad
3. Agregar tests
4. Actualizar documentación
5. Crear pull request

## Licencia

Este módulo es parte del proyecto QBStandalone y sigue las mismas políticas de licencia. 