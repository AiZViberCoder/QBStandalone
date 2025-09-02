"""
Versión simplificada de la aplicación QBStandalone
"""

import time

import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

# Configuración básica
app = FastAPI(
    title="QBStandalone",
    description="Sistema de facturación con integración QuickBooks",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Estado de la aplicación
app_state = {"startup_time": time.time(), "healthy": True}


@app.get("/")
async def root():
    """Endpoint raíz"""
    return {
        "name": "QBStandalone",
        "version": "1.0.0",
        "status": "running",
        "timestamp": time.time(),
    }


@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "uptime": time.time() - app_state["startup_time"],
    }


@app.get("/api/info")
async def application_info():
    """Información de la aplicación"""
    return {
        "application": {
            "name": "QBStandalone",
            "version": "1.0.0",
            "environment": "development",
            "uptime_seconds": time.time() - app_state["startup_time"],
        },
        "services": {
            "database": "PostgreSQL (localhost:5432)",
            "redis": "Redis (localhost:6379)",
            "llm": "llama.cpp (localhost:44097)",
            "quickbooks": "OAuth2 Ready",
        },
    }


@app.get("/api/invoicing/preview")
async def invoicing_preview():
    """Endpoint de preview de facturas (mockup)"""
    return {
        "message": "Sistema de preview de facturas",
        "status": "available",
        "endpoints": [
            "/api/invoicing/preview/create",
            "/api/invoicing/preview/{id}",
            "/api/invoicing/preview/{id}/approve",
        ],
    }


@app.get("/api/quickbooks/oauth")
async def quickbooks_oauth():
    """Endpoint de OAuth de QuickBooks (mockup)"""
    return {
        "message": "Integración OAuth2 con QuickBooks",
        "status": "configured",
        "client_id": "ABaLHNGPaB7j22N5xWR6Np2KmzSL5EU94iJQtT8oebOk1Q61TQ",
        "endpoints": [
            "/api/quickbooks/oauth/authorize",
            "/api/quickbooks/oauth/callback",
            "/api/quickbooks/oauth/refresh",
        ],
    }


@app.get("/api/transactions")
async def transactions():
    """Endpoint de transacciones (mockup)"""
    return {
        "message": "Procesamiento de transacciones",
        "status": "available",
        "endpoints": [
            "/api/transactions/process",
            "/api/transactions/batch",
            "/api/transactions/validate",
        ],
    }


# Exception handlers
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "Validation error",
            "detail": str(exc),
            "timestamp": time.time(),
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": "HTTP error", "detail": exc.detail, "timestamp": time.time()},
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal server error",
            "detail": str(exc),
            "timestamp": time.time(),
        },
    )


if __name__ == "__main__":
    uvicorn.run(
        "simple_main:app", host="0.0.0.0", port=8000, reload=True, log_level="info"
    )
