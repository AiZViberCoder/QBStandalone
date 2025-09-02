# QBStandalone - Diseño Completo del Sistema

## 1. ARQUITECTURA GENERAL

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   BD REMOTA     │    │   PROCESADOR    │    │   BD LOCAL      │
│   (PostgreSQL)  │───▶│   INTERNO       │───▶│   (PostgreSQL)  │
│                 │    │                 │    │                 │
│ - Transacciones │    │ - MCP Engine    │    │ - Totales       │
│ - Entidades     │    │ - Reglas        │    │ - Invoices      │
│ - Períodos      │    │ - Cálculos      │    │ - Estados       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                                ▼
                       ┌─────────────────┐
                       │   QUICKBOOKS    │
                       │                 │
                       │ - OAuth2        │
                       │ - API Calls     │
                       │ - Invoice Gen   │
                       └─────────────────┘
```

## 2. CONFIGURACIÓN Y CREDENCIALES

### QuickBooks Credentials
```python
QUICKBOOKS_CONFIG = {
    "client_id": "ABaLHNGPaB7j22N5xWR6Np2KmzSL5EU94iJQtT8oebOk1Q61TQ",
    "client_secret": "LKHFqD2h4qQ168fIusoX1Iwr9wFNLyMuYlbcDUrB",
    "environment": "development",  # o "production"
    "redirect_uri": "http://localhost:8000/quickbooks/callback"
}
```

### Base de Datos Remota
```python
REMOTE_DB_CONFIG = {
    "host": "tu_servidor_remoto.com",
    "port": 5432,
    "database": "nombre_bd_remota",
    "user": "usuario_remoto",
    "password": "password_remoto"
}
```

### Base de Datos Local
```python
LOCAL_DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "uflow_db",
    "user": "uflow_user",
    "password": "uflow_password"
}
```

### MCP Service
```python
MCP_CONFIG = {
    "service_url": "http://localhost:44097",  # llama.cpp server
    "model": "deepseek-coder",
    "timeout": 30
}
```

## 3. FLUJO DE PROCESAMIENTO

### 3.1 Lectura de Datos Remotos
```python
def read_remote_transactions(entity_id: str, start_date: str, end_date: str):
    """
    Lee transacciones de la BD remota para una entidad y período específico
    """
    query = """
    SELECT 
        transaction_id,
        entity_id,
        transaction_date,
        description,
        amount,
        currency,
        category,
        metadata
    FROM transactions 
    WHERE entity_id = %s 
    AND transaction_date BETWEEN %s AND %s
    ORDER BY transaction_date
    """
    # Ejecutar query y retornar resultados
```

### 3.2 Procesamiento MCP
```python
def process_with_mcp(transactions: List[Dict], entity_rules: Dict):
    """
    Procesa transacciones usando MCP con reglas específicas de la entidad
    """
    # Preparar prompt para MCP
    prompt = f"""
    Procesa las siguientes transacciones aplicando las reglas de la entidad:
    
    Reglas: {entity_rules}
    
    Transacciones:
    {transactions}
    
    Calcula:
    1. Totales por categoría
    2. Aplicar reglas de negocio
    3. Generar resumen para invoice
    """
    
    # Llamar MCP service
    response = mcp_client.process(prompt)
    return parse_mcp_response(response)
```

### 3.3 Guardado de Totales Locales
```python
def save_totals_to_local_db(entity_id: str, period: str, totals: Dict):
    """
    Guarda los totales procesados en la BD local
    """
    query = """
    INSERT INTO processed_totals 
    (entity_id, period_start, period_end, total_amount, 
     category_breakdown, mcp_rules_applied, created_at)
    VALUES (%s, %s, %s, %s, %s, %s, NOW())
    ON CONFLICT (entity_id, period_start) 
    DO UPDATE SET 
        total_amount = EXCLUDED.total_amount,
        category_breakdown = EXCLUDED.category_breakdown,
        updated_at = NOW()
    """
```

### 3.4 Generación de Invoices
```python
def generate_quickbooks_invoice(entity_id: str, period: str):
    """
    Genera invoice en QuickBooks basado en totales locales
    """
    # 1. Obtener totales de BD local
    totals = get_totals_from_local_db(entity_id, period)
    
    # 2. Obtener información del cliente de QuickBooks
    customer = quickbooks_client.get_customer(entity_id)
    
    # 3. Crear invoice en QuickBooks
    invoice_data = {
        "customer_id": customer["id"],
        "line_items": totals["category_breakdown"],
        "total": totals["total_amount"],
        "description": f"Invoice for period {period}"
    }
    
    invoice = quickbooks_client.create_invoice(invoice_data)
    
    # 4. Marcar como procesado en BD local
    mark_as_invoiced(entity_id, period, invoice["id"])
```

## 4. ESTRUCTURA DE BASE DE DATOS LOCAL

### Tabla: processed_totals
```sql
CREATE TABLE processed_totals (
    id SERIAL PRIMARY KEY,
    entity_id VARCHAR(100) NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    total_amount DECIMAL(12,2) NOT NULL,
    category_breakdown JSONB,
    mcp_rules_applied JSONB,
    quickbooks_invoice_id VARCHAR(100),
    status VARCHAR(20) DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(entity_id, period_start)
);
```

### Tabla: entity_rules
```sql
CREATE TABLE entity_rules (
    id SERIAL PRIMARY KEY,
    entity_id VARCHAR(100) NOT NULL,
    rule_name VARCHAR(100) NOT NULL,
    rule_config JSONB NOT NULL,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT NOW()
);
```

### Tabla: quickbooks_invoices
```sql
CREATE TABLE quickbooks_invoices (
    id SERIAL PRIMARY KEY,
    quickbooks_id VARCHAR(100) UNIQUE NOT NULL,
    entity_id VARCHAR(100) NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    total_amount DECIMAL(12,2) NOT NULL,
    status VARCHAR(20) DEFAULT 'draft',
    created_at TIMESTAMP DEFAULT NOW()
);
```

## 5. COMPONENTES PRINCIPALES

### 5.1 RemoteDataReader
```python
class RemoteDataReader:
    def __init__(self, config: Dict):
        self.config = config
        self.connection = None
    
    def connect(self):
        """Conecta a la BD remota"""
    
    def get_entities(self) -> List[str]:
        """Obtiene lista de entidades disponibles"""
    
    def get_transactions(self, entity_id: str, start_date: str, end_date: str) -> List[Dict]:
        """Lee transacciones para entidad y período"""
```

### 5.2 MCPProcessor
```python
class MCPProcessor:
    def __init__(self, config: Dict):
        self.config = config
        self.client = MCPClient(config["service_url"])
    
    def process_transactions(self, transactions: List[Dict], rules: Dict) -> Dict:
        """Procesa transacciones usando MCP"""
    
    def apply_entity_rules(self, entity_id: str, data: Dict) -> Dict:
        """Aplica reglas específicas de la entidad"""
```

### 5.3 QuickBooksClient
```python
class QuickBooksClient:
    def __init__(self, config: Dict):
        self.config = config
        self.access_token = None
    
    def authenticate(self):
        """Autenticación OAuth2 con QuickBooks"""
    
    def get_customer(self, entity_id: str) -> Dict:
        """Obtiene información del cliente"""
    
    def create_invoice(self, invoice_data: Dict) -> Dict:
        """Crea invoice en QuickBooks"""
```

### 5.4 LocalDataManager
```python
class LocalDataManager:
    def __init__(self, config: Dict):
        self.config = config
    
    def save_totals(self, entity_id: str, period: str, totals: Dict):
        """Guarda totales procesados"""
    
    def get_pending_invoices(self) -> List[Dict]:
        """Obtiene totales pendientes de invoice"""
    
    def mark_as_invoiced(self, entity_id: str, period: str, invoice_id: str):
        """Marca como procesado"""
```

## 6. FLUJO PRINCIPAL DE EJECUCIÓN

```python
def main_processing_flow():
    """
    Flujo principal de procesamiento
    """
    # 1. Configurar componentes
    remote_reader = RemoteDataReader(REMOTE_DB_CONFIG)
    mcp_processor = MCPProcessor(MCP_CONFIG)
    quickbooks_client = QuickBooksClient(QUICKBOOKS_CONFIG)
    local_manager = LocalDataManager(LOCAL_DB_CONFIG)
    
    # 2. Obtener entidades a procesar
    entities = remote_reader.get_entities()
    
    for entity_id in entities:
        # 3. Obtener reglas de la entidad
        entity_rules = local_manager.get_entity_rules(entity_id)
        
        # 4. Obtener período a procesar (ej: mes actual)
        period = get_current_period()
        
        # 5. Leer transacciones remotas
        transactions = remote_reader.get_transactions(
            entity_id, 
            period["start"], 
            period["end"]
        )
        
        # 6. Procesar con MCP
        processed_data = mcp_processor.process_transactions(
            transactions, 
            entity_rules
        )
        
        # 7. Guardar totales en BD local
        local_manager.save_totals(
            entity_id, 
            period["start"], 
            processed_data
        )
        
        # 8. Generar invoice si corresponde
        if should_generate_invoice(entity_id, period):
            invoice = quickbooks_client.create_invoice(
                entity_id, 
                period
            )
            local_manager.mark_as_invoiced(
                entity_id, 
                period["start"], 
                invoice["id"]
            )
```

## 7. CONFIGURACIÓN DE EJECUCIÓN

### 7.1 Variables de Entorno
```bash
# QuickBooks
QUICKBOOKS_CLIENT_ID=ABaLHNGPaB7j22N5xWR6Np2KmzSL5EU94iJQtT8oebOk1Q61TQ
QUICKBOOKS_CLIENT_SECRET=LKHFqD2h4qQ168fIusoX1Iwr9wFNLyMuYlbcDUrB
QUICKBOOKS_ENVIRONMENT=development

# Base de Datos Remota
REMOTE_DB_HOST=tu_servidor_remoto.com
REMOTE_DB_PORT=5432
REMOTE_DB_NAME=nombre_bd_remota
REMOTE_DB_USER=usuario_remoto
REMOTE_DB_PASSWORD=password_remoto

# Base de Datos Local
LOCAL_DB_HOST=localhost
LOCAL_DB_PORT=5432
LOCAL_DB_NAME=uflow_db
LOCAL_DB_USER=uflow_user
LOCAL_DB_PASSWORD=uflow_password

# MCP Service
MCP_SERVICE_URL=http://localhost:44097
MCP_MODEL=deepseek-coder
```

### 7.2 Cron Job
```bash
# Procesar diariamente a las 2 AM
0 2 * * * /usr/bin/python3 /home/aiz/Documents/dev/QBStandalone/process_transactions.py
```

## 8. ARCHIVOS PRINCIPALES A CREAR

1. **`process_transactions.py`** - Script principal de procesamiento
2. **`config.py`** - Configuración centralizada
3. **`remote_reader.py`** - Lectura de BD remota
4. **`mcp_processor.py`** - Procesamiento MCP
5. **`quickbooks_client.py`** - Cliente QuickBooks
6. **`local_manager.py`** - Gestión BD local
7. **`requirements.txt`** - Dependencias
8. **`setup_database.sql`** - Scripts de BD

## 9. PRÓXIMOS PASOS

1. **Configurar conexión a BD remota** (necesitas los datos de conexión)
2. **Crear tablas en BD local**
3. **Implementar componentes principales**
4. **Configurar MCP service**
5. **Probar flujo completo**
6. **Configurar ejecución automática**

¿Quieres que empiece implementando algún componente específico o necesitas ajustar algo del diseño? 