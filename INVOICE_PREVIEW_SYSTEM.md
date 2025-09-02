# SISTEMA DE PREVIEW DE FACTURAS - DOCUMENTACIÓN COMPLETA

## VISIÓN GENERAL

El sistema de preview de facturas es un componente integral del sistema UFlow Invoicing que proporciona capacidades completas para crear, gestionar y aprobar facturas antes de su envío a QuickBooks. El sistema incluye cálculo detallado, workflow de aprobación multi-nivel, generación de facturas con line items y descuentos, y capacidades de almacenamiento y modificación.

## ARQUITECTURA DEL SISTEMA

### COMPONENTES PRINCIPALES

1. **InvoicePreviewService**: Servicio principal para gestión de previews
2. **ApprovalWorkflowService**: Gestión de workflows de aprobación multi-nivel
3. **InvoiceGeneratorService**: Generación de facturas con line items y descuentos
4. **InvoiceCalculationEngine**: Motor de cálculo para aplicar reglas de facturación
5. **APIs REST**: Endpoints para todas las operaciones del sistema

### FLUJO DE TRABAJO

```
Transacciones → Cálculo → Preview → Aprobación → Generación → QuickBooks
     ↓           ↓         ↓         ↓           ↓           ↓
  Lectura    Aplicación  Creación  Workflow   Line Items  Envío
  Externa    de Reglas   Preview   Multi-nivel + Descuentos Final
```

## SERVICIOS PRINCIPALES

### 1. INVOICE PREVIEW SERVICE

**Funcionalidades principales:**
- Creación de previews desde transacciones y reglas interpretadas
- Gestión del ciclo de vida completo de previews
- Cálculo detallado con desglose de reglas aplicadas
- Validación para envío a QuickBooks
- Historial de aprobación y auditoría

**Ejemplo de uso:**
```python
from app.services.invoicing import InvoicePreviewService

service = InvoicePreviewService()

# Crear preview
preview = service.create_invoice_preview(
    client_id="CLIENT_123",
    transactions=transactions,
    interpreted_rule=rule,
    invoice_date=date.today(),
    currency="USD"
)

# Obtener detalles de cálculo
details = service.get_calculation_details(preview.preview_id)

# Validar para QuickBooks
validation = service.validate_preview_for_quickbooks(preview.preview_id)
```

### 2. APPROVAL WORKFLOW SERVICE

**Funcionalidades principales:**
- Workflow de aprobación multi-nivel configurable
- Auto-aprobación basada en umbrales
- Escalación automática y manual
- Notificaciones y auditoría completa
- Gestión de roles y permisos

**Configuración de workflow:**
```python
from app.services.invoicing import ApprovalWorkflowService, ApprovalStep, ApprovalLevel

service = ApprovalWorkflowService()

# Workflow personalizado
workflow_config = ApprovalWorkflowConfig(
    steps=[
        ApprovalStep(
            level=ApprovalLevel.MANAGER,
            approver_role="manager",
            timeout_hours=24,
            escalation_role="director"
        ),
        ApprovalStep(
            level=ApprovalLevel.FINANCE,
            approver_role="finance",
            timeout_hours=48
        )
    ],
    auto_approve_threshold=100.00,
    escalation_timeout_hours=24
)

# Enviar para aprobación
result = service.submit_for_approval(
    preview_id="preview_123",
    submitted_by="user@company.com",
    workflow_config=workflow_config
)
```

### 3. INVOICE GENERATOR SERVICE

**Funcionalidades principales:**
- Generación de facturas con line items adicionales
- Aplicación de reglas de descuento complejas
- Cálculo y aplicación de impuestos
- Optimización de estructura de facturas
- Validación de integridad

**Ejemplo de generación:**
```python
from app.services.invoicing import InvoiceGeneratorService, InvoiceLineItemData, DiscountRule, TaxRule

service = InvoiceGeneratorService()

# Line items adicionales
additional_items = [
    InvoiceLineItemData(
        description="Setup fee",
        quantity=Decimal('1'),
        rate=Decimal('25.00'),
        item_code="SETUP_FEE"
    )
]

# Reglas de descuento
discount_rules = [
    DiscountRule(
        discount_type="percentage",
        value=Decimal('10.00'),
        description="New customer discount",
        conditions={"min_amount": 100.00}
    )
]

# Reglas de impuestos
tax_rules = [
    TaxRule(
        tax_rate=Decimal('8.5'),
        tax_name="State Sales Tax",
        tax_code="SALES_TAX"
    )
]

# Generar factura
new_preview = service.generate_invoice_from_preview(
    preview_id="original_preview_123",
    additional_line_items=additional_items,
    discount_rules=discount_rules,
    tax_rules=tax_rules
)
```

## APIS REST

### ENDPOINTS DE PREVIEW

**Crear preview:**
```http
POST /api/invoicing/preview/
{
    "client_id": "CLIENT_123",
    "transaction_ids": ["TXN_001", "TXN_002"],
    "interpreted_rule_id": 1,
    "invoice_date": "2024-01-15",
    "currency": "USD"
}
```

**Obtener preview:**
```http
GET /api/invoicing/preview/{preview_id}
```

**Modificar preview:**
```http
PUT /api/invoicing/preview/{preview_id}
{
    "line_items": [...],
    "subtotal": 150.00,
    "notes": "Manual adjustment"
}
```

**Validar para QuickBooks:**
```http
GET /api/invoicing/preview/{preview_id}/validation
```

### ENDPOINTS DE APROBACIÓN

**Enviar para aprobación:**
```http
POST /api/invoicing/approval/{preview_id}/submit
{
    "submitted_by": "user@company.com",
    "notes": "Ready for review"
}
```

**Aprobar paso:**
```http
POST /api/invoicing/approval/{preview_id}/approve
{
    "approved_by": "manager@company.com",
    "approver_role": "manager",
    "notes": "Approved"
}
```

**Escalar aprobación:**
```http
POST /api/invoicing/approval/{preview_id}/escalate
{
    "escalated_by": "user@company.com",
    "escalation_reason": "Urgent approval needed",
    "target_role": "director"
}
```

### ENDPOINTS DE GENERACIÓN

**Generar factura desde preview:**
```http
POST /api/invoicing/generation/{preview_id}/generate
{
    "additional_line_items": [
        {
            "description": "Setup fee",
            "quantity": 1,
            "rate": 25.00
        }
    ],
    "discount_rules": [
        {
            "discount_type": "percentage",
            "value": 10.00,
            "description": "New customer discount"
        }
    ]
}
```

**Aplicar descuento:**
```http
POST /api/invoicing/generation/{preview_id}/discounts
{
    "discount_rule": {
        "discount_type": "amount",
        "value": 50.00,
        "description": "Loyalty discount"
    }
}
```

**Optimizar estructura:**
```http
POST /api/invoicing/generation/{preview_id}/optimize
{
    "group_similar_items": true,
    "sort_by_amount": true
}
```

## MODELOS DE DATOS

### INVOICE PREVIEW

```sql
CREATE TABLE invoice_previews (
    id SERIAL PRIMARY KEY,
    preview_id UUID UNIQUE NOT NULL,
    client_id VARCHAR(100) NOT NULL,
    invoice_number VARCHAR(50) UNIQUE NOT NULL,
    invoice_date DATE NOT NULL,
    due_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'draft',
    line_items JSONB NOT NULL,
    calculation_details JSONB,
    applied_policy JSONB,
    subtotal DECIMAL(12,2) NOT NULL,
    discount_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
    tax_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
    total_amount DECIMAL(12,2) NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'USD',
    notes TEXT,
    metadata JSONB,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

### APPROVAL HISTORY

```sql
CREATE TABLE approval_history (
    id SERIAL PRIMARY KEY,
    invoice_preview_id INTEGER REFERENCES invoice_previews(id),
    action VARCHAR(20) NOT NULL,
    user_id VARCHAR(100) NOT NULL,
    notes TEXT,
    previous_values JSONB,
    new_values JSONB,
    metadata JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);
```

### INVOICE LINE ITEMS

```sql
CREATE TABLE invoice_line_items (
    id SERIAL PRIMARY KEY,
    invoice_preview_id INTEGER REFERENCES invoice_previews(id),
    line_number INTEGER NOT NULL,
    item_code VARCHAR(50),
    description TEXT NOT NULL,
    quantity DECIMAL(10,3) NOT NULL,
    rate DECIMAL(12,2) NOT NULL,
    amount DECIMAL(12,2) NOT NULL,
    tax_code VARCHAR(20),
    created_at TIMESTAMP DEFAULT NOW()
);
```

## REGLAS DE DESCUENTO

### TIPOS DE DESCUENTO

1. **Porcentaje**: Descuento porcentual sobre el subtotal
   ```python
   DiscountRule(
       discount_type="percentage",
       value=Decimal('10.00'),  # 10%
       description="Volume discount"
   )
   ```

2. **Monto fijo**: Descuento de cantidad fija
   ```python
   DiscountRule(
       discount_type="amount",
       value=Decimal('50.00'),  # $50
       description="Loyalty discount"
   )
   ```

3. **Escalonado**: Descuento basado en rangos de monto
   ```python
   DiscountRule(
       discount_type="tiered",
       value=Decimal('0.00'),
       description="Tiered discount",
       conditions={
           "tiers": [
               {"min_amount": 0, "max_amount": 1000, "discount_rate": 5},
               {"min_amount": 1001, "max_amount": 5000, "discount_rate": 10},
               {"min_amount": 5001, "max_amount": 999999, "discount_rate": 15}
           ]
       }
   )
   ```

### CONDICIONES DE DESCUENTO

```python
conditions = {
    "min_amount": 100.00,           # Monto mínimo
    "max_amount": 1000.00,          # Monto máximo
    "client_type": "premium",       # Tipo de cliente
    "date_from": "2024-01-01",      # Fecha desde
    "date_to": "2024-12-31"         # Fecha hasta
}
```

## REGLAS DE IMPUESTOS

### CONFIGURACIÓN DE IMPUESTOS

```python
# Impuesto general
TaxRule(
    tax_rate=Decimal('8.5'),
    tax_name="State Sales Tax",
    tax_code="SALES_TAX"
)

# Impuesto específico por item
TaxRule(
    tax_rate=Decimal('10.0'),
    tax_name="Luxury Tax",
    tax_code="LUXURY_TAX",
    applies_to=["LUXURY_ITEM_001", "LUXURY_ITEM_002"]
)
```

## WORKFLOW DE APROBACIÓN

### CONFIGURACIÓN PREDETERMINADA

```python
default_workflow = ApprovalWorkflowConfig(
    steps=[
        ApprovalStep(
            level=ApprovalLevel.MANAGER,
            approver_role="manager",
            required=True,
            timeout_hours=24,
            escalation_role="director"
        ),
        ApprovalStep(
            level=ApprovalLevel.FINANCE,
            approver_role="finance",
            required=True,
            timeout_hours=48,
            escalation_role="director"
        )
    ],
    auto_approve_threshold=100.00,
    require_manual_approval_above=1000.00,
    escalation_timeout_hours=24,
    max_approval_levels=3
)
```

### ESTADOS DEL WORKFLOW

- **PENDING**: Pendiente de aprobación
- **APPROVED**: Aprobado completamente
- **REJECTED**: Rechazado
- **ESCALATED**: Escalado a nivel superior
- **CANCELLED**: Cancelado

## VALIDACIÓN Y OPTIMIZACIÓN

### VALIDACIÓN DE ESTRUCTURA

```python
validation_result = generator_service.validate_invoice_structure(preview_id)

# Resultado incluye:
{
    "is_valid": True,
    "errors": [],
    "warnings": ["Line item 3 has no description"],
    "suggestions": ["Consider grouping similar line items"]
}
```

### OPTIMIZACIÓN

```python
optimization_rules = {
    "group_similar_items": True,    # Agrupar items similares
    "sort_by_amount": True          # Ordenar por monto
}

optimized_preview = generator_service.optimize_invoice_structure(
    preview_id=preview_id,
    optimization_rules=optimization_rules
)
```

## INTEGRACIÓN CON QUICKBOOKS

### FORMATO DE SALIDA

```python
quickbooks_format = {
    "customer_id": "QB_CUSTOMER_123",
    "invoice_date": "2024-01-15",
    "due_date": "2024-02-15",
    "line_items": [
        {
            "description": "API Processing Services",
            "quantity": 1500,
            "unit_price": 0.05,
            "amount": 75.00,
            "item_code": "API_PROCESSING"
        }
    ],
    "subtotal": 80.00,
    "discount": 8.00,
    "tax": 6.12,
    "total": 78.12,
    "currency": "USD"
}
```

### VALIDACIÓN PARA QUICKBOOKS

```python
validation = preview_service.validate_preview_for_quickbooks(preview_id)

# Verificaciones incluidas:
# - Preview debe estar aprobado
# - Montos deben ser positivos
# - Debe tener al menos un line item
# - Campos requeridos deben estar presentes
```

## SCRIPT DE DEMOSTRACIÓN

### EJECUTAR DEMO

```bash
cd /path/to/QBStandalone
python scripts/invoice_preview_demo.py
```

### FUNCIONALIDADES DEMOSTRADAS

1. **Configuración de datos demo**
   - Creación de cliente demo
   - Generación de transacciones de prueba
   - Configuración de reglas interpretadas

2. **Creación de preview**
   - Generación automática desde transacciones
   - Aplicación de reglas de facturación
   - Cálculo de montos y line items

3. **Workflow de aprobación**
   - Envío para aprobación
   - Aprobación multi-nivel
   - Gestión de estados

4. **Generación de facturas**
   - Adición de line items
   - Aplicación de descuentos
   - Cálculo de impuestos

5. **Validación y optimización**
   - Validación de estructura
   - Optimización de line items
   - Preparación para QuickBooks

## MONITOREO Y LOGGING

### LOGS PRINCIPALES

```python
# Creación de preview
logger.info(f"Created invoice preview {invoice_number} for client {client_id}")

# Aprobación
logger.info(f"Invoice preview {invoice_number} approved by {approved_by}")

# Generación
logger.info(f"Generated new invoice {new_invoice_number} from preview {original_preview_id}")

# Errores
logger.error(f"Error creating invoice preview: {error}")
```

### MÉTRICAS CLAVE

- **Tiempo de procesamiento**: Latencia de creación de previews
- **Tasa de aprobación**: Porcentaje de previews aprobados
- **Tiempo de aprobación**: Duración promedio del workflow
- **Errores de validación**: Frecuencia de errores de validación
- **Uso de recursos**: CPU, memoria, conexiones de BD

## CONFIGURACIÓN Y DESPLIEGUE

### VARIABLES DE ENTORNO

```bash
# Configuración de base de datos
UFLOW_DB_HOST=postgres
UFLOW_DB_PORT=5432
UFLOW_DB_NAME=uflow_invoicing
UFLOW_DB_USER=uflow_user
UFLOW_DB_PASSWORD=secure_password

# Configuración de workflow
AUTO_APPROVE_THRESHOLD=100.00
ESCALATION_TIMEOUT_HOURS=24
MAX_APPROVAL_LEVELS=3

# Configuración de notificaciones
NOTIFICATION_ENABLED=true
NOTIFICATION_EMAIL_ENDPOINT=smtp://localhost:587
```

### DOCKER COMPOSE

```yaml
services:
  uflow-invoicing:
    build: .
    ports:
      - "8000:8000"
    environment:
      - UFLOW_DB_HOST=postgres
      - UFLOW_DB_NAME=uflow_invoicing
    depends_on:
      - postgres
      - redis

  postgres:
    image: postgres:13
    environment:
      - POSTGRES_DB=uflow_invoicing
      - POSTGRES_USER=uflow_user
      - POSTGRES_PASSWORD=secure_password
    volumes:
      - postgres_data:/var/lib/postgresql/data

  redis:
    image: redis:6-alpine
    ports:
      - "6379:6379"
```

## TROUBLESHOOTING

### PROBLEMAS COMUNES

1. **Error de cálculo**
   - Verificar reglas interpretadas
   - Validar transacciones de entrada
   - Revisar logs de cálculo

2. **Workflow bloqueado**
   - Verificar timeouts de aprobación
   - Revisar roles de aprobadores
   - Escalar manualmente si es necesario

3. **Errores de validación**
   - Revisar estructura de line items
   - Verificar montos y cálculos
   - Validar campos requeridos

4. **Problemas de rendimiento**
   - Optimizar consultas de base de datos
   - Implementar caching
   - Monitorear uso de recursos

### COMANDOS DE DIAGNÓSTICO

```bash
# Verificar estado de previews
curl -X GET "http://localhost:8000/api/invoicing/preview/?status=pending_approval"

# Verificar workflow de aprobación
curl -X GET "http://localhost:8000/api/invoicing/approval/{preview_id}/status"

# Validar preview
curl -X GET "http://localhost:8000/api/invoicing/preview/{preview_id}/validation"

# Obtener logs
docker-compose logs uflow-invoicing
```

## ROADMAP FUTURO

### FASE 1 - OPTIMIZACIONES
- [ ] Cache inteligente para cálculos
- [ ] Procesamiento paralelo de previews
- [ ] Optimización de consultas de BD
- [ ] Métricas avanzadas de rendimiento

### FASE 2 - FUNCIONALIDADES AVANZADAS
- [ ] Soporte multi-moneda
- [ ] Cálculo automático de impuestos
- [ ] Facturas recurrentes
- [ ] Integración con sistemas de pago

### FASE 3 - INTELIGENCIA ARTIFICIAL
- [ ] Predicción de facturación
- [ ] Detección de anomalías
- [ ] Categorización automática
- [ ] Sugerencias de optimización

## CONCLUSIÓN

El sistema de preview de facturas proporciona una solución completa y robusta para la gestión de facturas antes de su envío a QuickBooks. Con capacidades avanzadas de cálculo, workflow de aprobación flexible, y generación de facturas con line items y descuentos, el sistema está diseñado para manejar las necesidades complejas de facturación empresarial.

La arquitectura modular permite fácil extensión y personalización, mientras que las APIs REST proporcionan integración sencilla con sistemas externos. El sistema incluye validación completa, auditoría detallada, y capacidades de optimización para garantizar la precisión y eficiencia en el proceso de facturación. 