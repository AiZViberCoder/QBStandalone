# QBStandalone - Plan Completo en Fases

## RESUMEN EJECUTIVO

**Objetivo**: Sistema interno que lee transacciones de BD remota, las procesa con MCP, guarda totales en BD local y genera invoices en QuickBooks.

**Arquitectura**: Sin APIs HTTP, solo procesamiento interno con componentes modulares.

**Credenciales QuickBooks**:
- Client ID: `ABaLHNGPaB7j22N5xWR6Np2KmzSL5EU94iJQtT8oebOk1Q61TQ`
- Client Secret: `LKHFqD2h4qQ168fIusoX1Iwr9wFNLyMuYlbcDUrB`
- Environment: Development

---

## FASE 1: INFRAESTRUCTURA Y CONFIGURACIÓN

### 1.1 Configuración de Base de Datos Local
- **Objetivo**: Crear todas las tablas necesarias en PostgreSQL local
- **Tablas a crear**:
  - `processed_totals`: Totales procesados por entidad/período
  - `entity_rules`: Reglas MCP específicas por entidad
  - `quickbooks_invoices`: Invoices creados en QuickBooks
  - `processing_logs`: Logs de auditoría
  - `entity_config`: Configuración de entidades
- **Índices**: Para optimizar consultas por entidad, período y estado
- **Triggers**: Para actualizar automáticamente `updated_at`
- **Vistas**: Para consultas frecuentes (pending_invoices, processing_summary)

### 1.2 Configuración de Variables de Entorno
- **Archivo**: `.env` con todas las configuraciones
- **Variables críticas**:
  - Credenciales QuickBooks
  - Conexión BD remota (pendiente de datos)
  - Conexión BD local
  - URL MCP service (localhost:44097)
  - Configuraciones de procesamiento

### 1.3 Estructura de Directorios
```
QBStandalone/
├── config.py              # Configuración centralizada
├── requirements.txt        # Dependencias Python
├── process_transactions.py # Script principal
├── components/
│   ├── remote_reader.py   # Lectura BD remota
│   ├── mcp_processor.py   # Procesamiento MCP
│   ├── quickbooks_client.py # Cliente QuickBooks
│   └── local_manager.py   # Gestión BD local
├── logs/                  # Logs de procesamiento
├── backups/               # Backups de datos
└── tests/                 # Tests unitarios
```

---

## FASE 2: COMPONENTES CORE

### 2.1 RemoteDataReader
- **Función**: Conectar y leer de BD remota
- **Métodos principales**:
  - `get_entities()`: Lista de entidades disponibles
  - `get_transactions(entity_id, start_date, end_date)`: Transacciones por período
  - `get_transaction_summary()`: Resumen estadístico
  - `get_categories_by_entity()`: Desglose por categorías
  - `get_available_periods()`: Períodos disponibles
- **Manejo de errores**: Reconexión automática, timeouts
- **Logging**: Todas las operaciones registradas

### 2.2 MCPProcessor
- **Función**: Procesar transacciones usando MCP (llama.cpp)
- **Métodos principales**:
  - `process_transactions(transactions, rules)`: Procesamiento principal
  - `apply_entity_rules(entity_id, data)`: Aplicar reglas específicas
  - `parse_mcp_response(response)`: Parsear respuesta MCP
- **Prompt engineering**: Templates para diferentes tipos de procesamiento
- **Fallback**: Si MCP falla, procesamiento básico local
- **Caching**: Cachear respuestas MCP para evitar reprocesamiento

### 2.3 LocalDataManager
- **Función**: Gestión de BD local
- **Métodos principales**:
  - `save_totals(entity_id, period, totals)`: Guardar totales procesados
  - `get_pending_invoices()`: Totales pendientes de invoice
  - `mark_as_invoiced(entity_id, period, invoice_id)`: Marcar como procesado
  - `get_entity_rules(entity_id)`: Obtener reglas de entidad
  - `log_processing_operation()`: Registrar operaciones
- **Transacciones**: Asegurar consistencia de datos
- **Backup**: Backup automático antes de operaciones críticas

### 2.4 QuickBooksClient
- **Función**: Interacción con QuickBooks API
- **Métodos principales**:
  - `authenticate()`: OAuth2 authentication
  - `get_customer(entity_id)`: Obtener cliente
  - `create_invoice(invoice_data)`: Crear invoice
  - `refresh_token()`: Renovar tokens expirados
- **Manejo de tokens**: Almacenamiento seguro, renovación automática
- **Rate limiting**: Respetar límites de API
- **Error handling**: Reintentos con backoff exponencial

---

## FASE 3: FLUJO DE PROCESAMIENTO

### 3.1 Flujo Principal
```
1. Obtener entidades de BD remota
2. Para cada entidad:
   a. Obtener reglas específicas de BD local
   b. Determinar período a procesar
   c. Leer transacciones de BD remota
   d. Procesar con MCP
   e. Guardar totales en BD local
   f. Generar invoice si corresponde
3. Registrar resultados y logs
```

### 3.2 Lógica de Períodos
- **Frecuencia configurable**: Diaria, semanal, mensual, trimestral
- **Período actual**: Mes en curso por defecto
- **Períodos pendientes**: Procesar períodos no procesados
- **Validación**: No procesar períodos futuros

### 3.3 Reglas de Negocio
- **Reglas por entidad**: Configurables en BD local
- **Tipos de reglas**:
  - Mínimo de monto para invoice
  - Categorías válidas
  - Tasa de impuestos
  - Descuentos aplicables
  - Agrupación de transacciones
- **Aplicación MCP**: Las reglas se envían al MCP para procesamiento inteligente

### 3.4 Criterios de Invoice
- **Monto mínimo**: Configurable por entidad
- **Frecuencia**: Según configuración de entidad
- **Período completo**: Solo procesar períodos completos
- **Estado pendiente**: Solo totales con estado 'pending'

---

## FASE 4: INTEGRACIÓN MCP

### 4.1 Prompt Templates
- **Template base**: Estructura estándar para procesamiento
- **Variables dinámicas**:
  - Transacciones (JSON)
  - Reglas de entidad
  - Período de procesamiento
  - Contexto histórico
- **Formato de respuesta**: JSON estructurado

### 4.2 Procesamiento MCP
- **Análisis de transacciones**: Categorización inteligente
- **Aplicación de reglas**: Según configuración de entidad
- **Cálculo de totales**: Por categoría y general
- **Generación de resumen**: Para invoice
- **Validaciones**: Verificar coherencia de datos

### 4.3 Fallback Strategy
- **MCP no disponible**: Procesamiento local básico
- **Timeout MCP**: Reintento con timeout reducido
- **Error de respuesta**: Parseo manual de transacciones
- **Logging**: Registrar cuando se usa fallback

---

## FASE 5: AUTOMATIZACIÓN

### 5.1 Script Principal
- **Archivo**: `process_transactions.py`
- **Funcionalidades**:
  - Configuración automática
  - Procesamiento por lotes
  - Manejo de errores
  - Logging detallado
  - Notificaciones de estado

### 5.2 Cron Job
- **Frecuencia**: Diaria a las 2:00 AM
- **Comando**: `python3 /path/to/process_transactions.py`
- **Logs**: Redirigir a archivo de log
- **Monitoreo**: Verificar ejecución exitosa

### 5.3 Monitoreo y Alertas
- **Logs estructurados**: JSON para fácil parsing
- **Métricas clave**:
  - Entidades procesadas
  - Transacciones leídas
  - Invoices generados
  - Errores por componente
- **Alertas**: Email/Slack en caso de errores críticos

---

## FASE 6: TESTING Y VALIDACIÓN

### 6.1 Tests Unitarios
- **Cada componente**: Tests independientes
- **Mocks**: Para BD remota y QuickBooks
- **Cobertura**: >80% de código
- **Frameworks**: pytest, unittest

### 6.2 Tests de Integración
- **Flujo completo**: End-to-end testing
- **Datos de prueba**: Conjunto de datos realistas
- **Validación**: Verificar resultados esperados
- **Performance**: Tiempos de respuesta aceptables

### 6.3 Validación de Datos
- **Integridad**: Verificar consistencia de datos
- **Rangos**: Validar montos y fechas
- **Duplicados**: Detectar y manejar duplicados
- **Completitud**: Verificar datos requeridos

---

## FASE 7: DESPLIEGUE Y MANTENIMIENTO

### 7.1 Despliegue
- **Servidor**: Ubuntu/Debian con Python 3.10+
- **Dependencias**: Instalación automática
- **Permisos**: Usuario dedicado con permisos mínimos
- **Firewall**: Solo puertos necesarios

### 7.2 Backup Strategy
- **BD local**: Backup diario
- **Logs**: Rotación automática
- **Configuración**: Versionado en Git
- **Recuperación**: Scripts de restore

### 7.3 Mantenimiento
- **Logs**: Revisión semanal
- **Performance**: Monitoreo continuo
- **Actualizaciones**: Proceso automatizado
- **Documentación**: Mantener actualizada

---

## DATOS REQUERIDOS

### Para completar la implementación necesitamos:

1. **Conexión BD Remota**:
   - Host/IP del servidor
   - Puerto (default: 5432)
   - Nombre de la base de datos
   - Usuario y contraseña
   - Estructura de la tabla `transactions`

2. **Estructura de Transacciones**:
   - Nombres exactos de columnas
   - Tipos de datos
   - Campos obligatorios vs opcionales
   - Ejemplos de datos reales

3. **Reglas de Negocio**:
   - Reglas específicas por entidad
   - Criterios de agrupación
   - Lógica de cálculo de totales
   - Validaciones especiales

4. **Configuración QuickBooks**:
   - Realm ID (después de OAuth)
   - Mapeo entidad → Customer ID
   - Configuración de items/services

---

## CRONOGRAMA ESTIMADO

- **Fase 1**: 1-2 días (Infraestructura)
- **Fase 2**: 3-4 días (Componentes core)
- **Fase 3**: 2-3 días (Flujo de procesamiento)
- **Fase 4**: 2-3 días (Integración MCP)
- **Fase 5**: 1-2 días (Automatización)
- **Fase 6**: 2-3 días (Testing)
- **Fase 7**: 1-2 días (Despliegue)

**Total estimado**: 12-19 días

---

## RIESGOS Y MITIGACIONES

### Riesgos Técnicos
- **BD remota no disponible**: Retry con backoff exponencial
- **MCP service down**: Fallback a procesamiento local
- **QuickBooks API limits**: Rate limiting y colas
- **Memoria insuficiente**: Procesamiento por lotes

### Riesgos de Negocio
- **Datos incorrectos**: Validaciones múltiples
- **Duplicación de invoices**: Checks de unicidad
- **Pérdida de datos**: Backup y transacciones
- **Cumplimiento**: Logging completo para auditoría

---

## PRÓXIMOS PASOS

1. **Confirmar datos de BD remota**
2. **Validar estructura de transacciones**
3. **Definir reglas de negocio específicas**
4. **Configurar OAuth con QuickBooks**
5. **Iniciar implementación por fases**

¿Quieres que profundice en alguna fase específica o necesitas ajustar algún aspecto del diseño? 