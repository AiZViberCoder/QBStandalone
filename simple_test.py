#!/usr/bin/env python3
"""
Simple test script to debug the application startup issues.
"""

from fastapi import FastAPI

def create_simple_app():
    """Create a minimal FastAPI app for testing"""
    app = FastAPI(title="Simple Test App")
    
    @app.get("/health")
    async def health():
        return {"status": "ok", "message": "Simple app is running"}
    
    return app

if __name__ == "__main__":
    import uvicorn
    app = create_simple_app()
    uvicorn.run(app, host="0.0.0.0", port=8000)