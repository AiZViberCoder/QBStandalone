#!/usr/bin/env python3
"""
Debug app to test exception handlers one by one
"""

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
import time

app = FastAPI(title="Debug App")

@app.get("/health")
async def health():
    return {"status": "ok", "message": "Debug app is running"}

# Test exception handlers one by one
try:
    from app.database.connection import DatabaseConnectionError, ExternalDatabaseError
    
    @app.exception_handler(DatabaseConnectionError)
    async def database_connection_exception_handler(request: Request, exc: DatabaseConnectionError):
        return JSONResponse(
            status_code=503,
            content={"error": "Database connection error", "detail": str(exc)}
        )
    
    print("DatabaseConnectionError handler added successfully")
except Exception as e:
    print(f"Failed to add DatabaseConnectionError handler: {e}")

try:
    @app.exception_handler(ExternalDatabaseError)
    async def external_database_exception_handler(request: Request, exc: ExternalDatabaseError):
        return JSONResponse(
            status_code=503,
            content={"error": "External database error", "detail": str(exc)}
        )
    
    print("ExternalDatabaseError handler added successfully")
except Exception as e:
    print(f"Failed to add ExternalDatabaseError handler: {e}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)