#!/usr/bin/env python3
"""
Minimal version of main.py for debugging
"""

import time
from fastapi import FastAPI

# Create FastAPI app
app = FastAPI()

@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "message": "Minimal app is running"
    }

@app.get("/")
async def root():
    """Root endpoint"""
    return {"message": "UFlow QuickBooks Invoicing System - Minimal"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)