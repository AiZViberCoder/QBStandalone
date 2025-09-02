# CLAUDE.md - Guía de Referencia para Claude Code

## 📋 CONTEXTO DEL PROYECTO

**QBStandalone** es un sistema de facturación automatizado que actúa como middleware entre transacciones externas y QuickBooks. NO es una API multi-usuario, sino un procesador automatizado con interface admin simple.

## 🎯 PROPÓSITO PRINCIPAL

Sistema que:
1. Lee transacciones de una base de datos externa
2. Aplica políticas de facturación configurables
3. Genera facturas según esas políticas
4. Envía las facturas aprobadas a QuickBooks automáticamente
5. Proporciona una interface admin para monitoreo y control

## 📚 DOCUMENTOS DE REFERENCIA CRÍTICOS

### OBLIGATORIOS - Leer SIEMPRE antes de trabajar:
- **`@CODE_REVIEW.md`** - Análisis completo de problemas y estado actual
- **`@PLAN.md`** - Plan de implementación detallado con todos los pasos
- **`@README.md`** - Documentación general del proyecto

### Documentos adicionales importantes:
- `DESIGN_COMPLETE.md` - Diseño arquitectónico original
- `INVOICE_PREVIEW_SYSTEM.md` - Sistema de preview de facturas
- `docker-compose.yml` - Configuración de servicios

## 🏗️ ARQUITECTURA ACTUAL

### Backend (FastAPI)
```
app/
├── api/           # Endpoints REST
├── services/      # Lógica de negocio
├── models/        # Modelos SQLAlchemy
├── database/      # Repositorios y conexiones
├── middleware/    # Seguridad, logging, etc.
└── config/        # Configuración (Pydantic)
```

### Frontend (React + TypeScript)
```
frontend/src/
├── components/    # Componentes React
├── pages/         # Páginas de la aplicación
├── api/           # Cliente API (Axios)
└── utils/         # Utilidades
```

### Bases de Datos
- **PostgreSQL Local**: Políticas, reglas, facturas generadas
- **Base Externa**: Transacciones (solo lectura)
- **Redis**: Cache y gestión de tokens

## 🚨 PROBLEMAS CRÍTICOS CONOCIDOS

### BLOQUEANTES - Resolver PRIMERO:
1. **Error de indentación** en `app/database/repositories.py:1784-1790`
2. **Código muerto comentado** al final de `repositories.py`
3. **Falta archivo .env** con configuración

### CRÍTICOS DE SEGURIDAD:
- SQL Injection en queries raw (`app/database/connection.py:695-698`)
- Tokens JWT en localStorage (cambiar a httpOnly cookies)
- Operaciones síncronas bloqueantes (`main.py:209`)
- Paginación en memoria (debe ser en BD)

## 🛠️ COMANDOS ESENCIALES

### Verificar estado del sistema:
```bash
# Ver si hay errores de sintaxis
python3 -c "import app.database.repositories"

# Verificar configuración
python3 -c "from app.config.settings import settings; print(settings)"

# Ejecutar localmente
uvicorn main:app --reload --port 8000
```

### Linting y formateo:
```bash
# Formatear código
ruff format app/

# Verificar problemas
ruff check app/

# Type checking
mypy app/
```

### Base de datos:
```bash
# Ejecutar migraciones
alembic upgrade head

# Crear nueva migración
alembic revision --autogenerate -m "descripción"
```

## 🔧 SERVICIOS A COMPLETAR

### Prioridad ALTA - Core functionality:
1. **TransactionProcessor** (`app/services/transactions/`)
   - Leer transacciones externas
   - Validar y transformar datos
   - Procesamiento en lotes

2. **InvoiceGenerator** (`app/services/invoicing/`)
   - Generar facturas desde transacciones
   - Aplicar políticas de facturación
   - Cálculos y totales

3. **QuickBooksSync** (`app/services/quickbooks/`)
   - OAuth completo
   - Envío de facturas
   - Sincronización de clientes

4. **LLMService** (`app/services/llm/`)
   - Cliente compatible con OpenAI API
   - Interpretación de políticas
   - NO usar vLLM local

## 🔐 CONFIGURACIÓN REQUERIDA (.env)

Crear archivo `.env` con:
```env
# Base de datos local
UFLOW_DB_HOST=localhost
UFLOW_DB_PORT=5432
UFLOW_DB_NAME=uflow_invoicing
UFLOW_DB_USER=uflow_user
UFLOW_DB_PASSWORD=[GENERAR_SEGURO]

# Base de datos externa
EXTERNAL_DB_HOST=localhost
EXTERNAL_DB_NAME=external_db
EXTERNAL_DB_USER=reader
EXTERNAL_DB_PASSWORD=[GENERAR_SEGURO]

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379

# Seguridad
SECRET_KEY=[GENERAR_CON: python3 -c "import secrets; print(secrets.token_urlsafe(32))"]
ENCRYPTION_KEY=[GENERAR_SEGURO]

# QuickBooks
QUICKBOOKS_CLIENT_ID=[OBTENER_DE_QB]
QUICKBOOKS_CLIENT_SECRET=[OBTENER_DE_QB]
QUICKBOOKS_REDIRECT_URI=http://localhost:8000/api/quickbooks/callback

# LLM Service (OpenAI compatible)
LLM_API_KEY=[TU_API_KEY]
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-3.5-turbo

# Admin
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=[GENERAR_CON_BCRYPT]
```

## 📝 FLUJO DE TRABAJO TÍPICO

### Para implementar una nueva funcionalidad:
1. **Leer documentación** relevante (@CODE_REVIEW.md, @PLAN.md)
2. **Verificar estado actual** del código
3. **Implementar** siguiendo el patrón existente
4. **Testear** localmente
5. **Documentar** cambios realizados

### Para corregir un problema:
1. **Identificar** el problema en CODE_REVIEW.md
2. **Localizar** el código afectado
3. **Implementar** la solución recomendada
4. **Verificar** que no rompe nada más
5. **Actualizar** documentación si es necesario

## ⚡ ORDEN DE IMPLEMENTACIÓN SUGERIDO

### FASE 1: Hacer funcional (CRÍTICO)
1. ✅ Corregir error de indentación
2. ✅ Crear .env con configuración
3. ✅ Corregir vulnerabilidades SQL
4. ✅ Fix operaciones bloqueantes

### FASE 2: Completar servicios
1. ✅ TransactionProcessor
2. ✅ InvoiceGenerator
3. ✅ QuickBooks OAuth
4. ✅ LLM integration

### FASE 3: Interface Admin
1. ✅ Login simple
2. ✅ Dashboard
3. ✅ Gestión de facturas
4. ✅ Configuración

### FASE 4: Automatización
1. ✅ Scheduler/Cron
2. ✅ Queue system
3. ✅ Retry logic
4. ✅ Monitoring

## 🎯 OBJETIVO FINAL

Sistema completamente automatizado que:
- **Procesa** transacciones periódicamente sin intervención
- **Genera** facturas según políticas configuradas
- **Envía** automáticamente a QuickBooks
- **Notifica** errores al administrador
- **Proporciona** interface simple para monitoreo

## ⚠️ NOTAS IMPORTANTES

### NO implementar:
- ❌ Sistema complejo de usuarios/roles
- ❌ Multi-tenancy
- ❌ API pública
- ❌ vLLM local (usar API OpenAI-compatible)

### SÍ implementar:
- ✅ Admin único con autenticación simple
- ✅ Procesamiento automatizado robusto
- ✅ Integración completa con QuickBooks
- ✅ Manejo de errores exhaustivo
- ✅ Logging detallado

## 🔍 DEBUGGING TIPS

### Si el sistema no arranca:
1. Verificar error de indentación en repositories.py
2. Verificar que existe .env con configuración
3. Verificar que PostgreSQL y Redis están corriendo
4. Revisar logs: `docker-compose logs backend`

### Si QuickBooks no funciona:
1. Verificar credenciales en .env
2. Verificar callback URL configurado en QB
3. Revisar tokens en Redis
4. Verificar logs de OAuth

### Si las facturas no se generan:
1. Verificar que hay transacciones en BD externa
2. Verificar políticas configuradas
3. Revisar logs del InvoiceGenerator
4. Verificar permisos de BD

## 📊 MÉTRICAS DE ÉXITO

El sistema está completo cuando:
- ✅ Procesa transacciones automáticamente cada X minutos
- ✅ Genera facturas correctamente según políticas
- ✅ Envía facturas a QuickBooks sin errores
- ✅ Admin puede ver estado y logs
- ✅ Sistema se recupera de errores automáticamente

## 🆘 RECURSOS DE AYUDA

- QuickBooks API: https://developer.intuit.com/app/developer/qbo/docs/api/accounting/all-entities/invoice
- FastAPI: https://fastapi.tiangolo.com/
- SQLAlchemy: https://docs.sqlalchemy.org/
- React Query: https://tanstack.com/query/latest

## 📌 RECORDATORIOS FINALES

1. **SIEMPRE** leer @CODE_REVIEW.md antes de empezar
2. **SIEMPRE** verificar que no rompes tests existentes
3. **SIEMPRE** seguir los patrones de código existentes
4. **NUNCA** commitear .env o secrets
5. **NUNCA** hacer cambios sin entender el impacto

---

**Este archivo es tu guía principal. Consúltalo siempre que trabajes en el proyecto.**