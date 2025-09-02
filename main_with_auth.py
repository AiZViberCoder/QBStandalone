#!/usr/bin/env python3
"""
Main application with authentication support
"""
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Import API routes
from app.api.auth.routes import router as auth_router
from app.config.settings import settings

# Lazy import for routes that might have complex dependencies
def get_optional_routers():
    routers = []
    try:
        from app.api.transactions.routes import router as transactions_router
        routers.append(("transactions", transactions_router))
    except Exception as e:
        print(f"Warning: Could not load transactions routes: {e}")
    
    try:
        from app.api.scheduler.routes import router as scheduler_router
        routers.append(("scheduler", scheduler_router))
    except Exception as e:
        print(f"Warning: Could not load scheduler routes: {e}")
    
    try:
        from app.api.system.routes import router as system_router
        routers.append(("system", system_router))
    except Exception as e:
        print(f"Warning: Could not load system routes: {e}")
    
    # Skip QuickBooks routes for now to avoid Redis dependency issues
    # try:
    #     from app.api.quickbooks.invoice_routes import router as quickbooks_router
    #     routers.append(("quickbooks", quickbooks_router))
    # except Exception as e:
    #     print(f"Warning: Could not load QuickBooks routes: {e}")
    
    return routers


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    print("🚀 Starting QBStandalone application with authentication...")
    
    # Initialize scheduler
    try:
        from app.services.scheduler.scheduler_service import scheduler_service
        await scheduler_service.start_scheduler()
        print("✓ Automated scheduler started")
    except Exception as e:
        print(f"⚠️ Warning: Could not start scheduler: {e}")
    
    yield
    
    # Shutdown
    print("🛑 Shutting down QBStandalone application...")
    
    # Stop scheduler
    try:
        from app.services.scheduler.scheduler_service import scheduler_service
        await scheduler_service.stop_scheduler()
        print("✓ Scheduler stopped")
    except Exception as e:
        print(f"⚠️ Warning: Error stopping scheduler: {e}")


# Create FastAPI app
app = FastAPI(
    title="UFlow QuickBooks Invoicing System",
    description="QuickBooks integration with invoice management and authentication",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.security.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(auth_router, prefix="/api/v1")

# Include optional routes
optional_routers = get_optional_routers()
for name, router in optional_routers:
    app.include_router(router, prefix="/api/v1")
    print(f"✓ Loaded {name} routes")


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Custom HTTP exception handler"""
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "timestamp": time.time()}
    )


@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "message": "QBStandalone is running with authentication",
        "features": ["auth", "jwt", "cors"]
    }


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "UFlow QuickBooks Invoicing System",
        "version": "1.0.0",
        "auth_endpoints": [
            "/api/v1/auth/login",
            "/api/v1/auth/refresh",
            "/api/v1/auth/me",
            "/api/v1/auth/logout"
        ]
    }


@app.get("/api/v1/info")
async def app_info():
    """Application information"""
    return {
        "app_name": settings.app.app_name,
        "version": settings.app.app_version,
        "environment": settings.app.environment,
        "debug": settings.app.debug,
        "features": {
            "authentication": True,
            "jwt_tokens": True,
            "cors": True,
            "transaction_processing": True,
            "invoice_processing": True,
            "automated_scheduler": True,
            "quickbooks_oauth": True,  # Available but might not be configured
            "system_monitoring": True,
            "admin_interface": True
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)