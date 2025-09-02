"""
MCP (Model Context Protocol) server implementation.

This module implements the main MCP server that provides a complete
interface for formula interpretation, policy parsing, validation,
and template management following the Model Context Protocol specification.
"""

import json
import logging
import time
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .handlers import (
    FormulaInterpretationHandler,
    FormulaValidationHandler,
    PolicyParsingHandler,
    TemplateVersioningHandler,
)
from .protocol import MCPMessageHandler, MCPProtocol
from .types import MCPErrorCode, MCPStatus

logger = logging.getLogger(__name__)


@dataclass
class MCPServerConfig:
    """Configuration for MCP server."""

    host: str = "0.0.0.0"
    port: int = 8001
    debug: bool = False
    workers: int = 1
    log_level: str = "INFO"
    enable_health_check: bool = True
    enable_metrics: bool = True
    cors_origins: List[str] = None

    def __post_init__(self):
        if self.cors_origins is None:
            self.cors_origins = ["*"]


class MCPServer:
    """
    MCP (Model Context Protocol) server for formula interpretation.

    This server provides a complete MCP implementation with:
    - Formula interpretation from natural language
    - Policy parsing and template suggestions
    - Formula validation and testing
    - Template versioning and lifecycle management
    """

    def __init__(self, config: Optional[MCPServerConfig] = None):
        self.config = config or MCPServerConfig()
        self.protocol = MCPProtocol()
        self.message_handler = MCPMessageHandler(self.protocol)

        # Initialize handlers
        self.formula_handler = FormulaInterpretationHandler()
        self.policy_handler = PolicyParsingHandler()
        self.validation_handler = FormulaValidationHandler()
        self.template_handler = TemplateVersioningHandler()

        # FastAPI application
        self.app = self._create_fastapi_app()

        # Server state
        self._startup_time: Optional[datetime] = None
        self._request_count = 0
        self._error_count = 0

        # Register MCP methods
        self._register_methods()

        logger.info("MCP Server initialized")

    def _create_fastapi_app(self) -> FastAPI:
        """Create and configure FastAPI application."""
        app = FastAPI(
            title="MCP Formula Interpretation Server",
            description="Model Context Protocol server for billing formula interpretation",
            version="1.0.0",
            docs_url="/docs" if self.config.debug else None,
            redoc_url="/redoc" if self.config.debug else None,
        )

        # Add CORS middleware
        from fastapi.middleware.cors import CORSMiddleware

        app.add_middleware(
            CORSMiddleware,
            allow_origins=self.config.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

        # Register routes
        self._register_routes(app)

        return app

    def _register_routes(self, app: FastAPI) -> None:
        """Register FastAPI routes."""

        @app.post("/mcp/interpret")
        async def interpret_formula(request: Request) -> JSONResponse:
            """MCP endpoint for formula interpretation."""
            return await self._handle_mcp_request(request, "interpret_formula")

        @app.post("/mcp/parse")
        async def parse_policy(request: Request) -> JSONResponse:
            """MCP endpoint for policy parsing."""
            return await self._handle_mcp_request(request, "parse_policy")

        @app.post("/mcp/validate")
        async def validate_formula(request: Request) -> JSONResponse:
            """MCP endpoint for formula validation."""
            return await self._handle_mcp_request(request, "validate_formula")

        @app.post("/mcp/templates")
        async def template_operation(request: Request) -> JSONResponse:
            """MCP endpoint for template operations."""
            return await self._handle_mcp_request(request, "template_operation")

        @app.get("/mcp/methods")
        async def get_methods() -> JSONResponse:
            """Get available MCP methods."""
            return JSONResponse(content=self.protocol.get_methods())

        @app.get("/health")
        async def health_check() -> JSONResponse:
            """Health check endpoint."""
            return JSONResponse(
                content={
                    "status": "healthy",
                    "uptime": self._get_uptime(),
                    "request_count": self._request_count,
                    "error_count": self._error_count,
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        @app.get("/")
        async def root() -> JSONResponse:
            """Root endpoint with server information."""
            return JSONResponse(
                content={
                    "service": "MCP Formula Interpretation Server",
                    "version": "1.0.0",
                    "status": "running",
                    "endpoints": {
                        "interpret": "/mcp/interpret",
                        "parse": "/mcp/parse",
                        "validate": "/mcp/validate",
                        "templates": "/mcp/templates",
                        "methods": "/mcp/methods",
                        "health": "/health",
                    },
                }
            )

    async def _handle_mcp_request(self, request: Request, method: str) -> JSONResponse:
        """Handle MCP request and return JSON response."""
        self._request_count += 1
        start_time = time.time()

        try:
            # Parse request body
            body = await request.json()

            # Add method to request
            mcp_request = {
                "request_id": body.get("request_id", str(uuid.uuid4())),
                "method": method,
                "params": body,
            }

            # Handle request through protocol
            response_data = await self.protocol.handle_request(mcp_request)

            # Add processing time
            processing_time = time.time() - start_time
            response_data["processing_time"] = processing_time

            return JSONResponse(content=response_data)

        except json.JSONDecodeError as e:
            self._error_count += 1
            logger.error(f"Invalid JSON in request: {e}")
            return JSONResponse(
                status_code=400,
                content={
                    "status": MCPStatus.ERROR.value,
                    "error": {
                        "code": MCPErrorCode.INVALID_REQUEST.value,
                        "message": f"Invalid JSON: {str(e)}",
                        "timestamp": datetime.utcnow().isoformat(),
                    },
                },
            )

        except Exception as e:
            self._error_count += 1
            logger.error(f"Error handling MCP request: {e}")
            return JSONResponse(
                status_code=500,
                content={
                    "status": MCPStatus.ERROR.value,
                    "error": {
                        "code": MCPErrorCode.EXTERNAL_SERVICE_ERROR.value,
                        "message": str(e),
                        "timestamp": datetime.utcnow().isoformat(),
                    },
                },
            )

    def _register_methods(self) -> None:
        """Register all MCP methods with the protocol."""

        # Formula interpretation
        self.protocol.register_method(
            name="interpret_formula",
            handler=self.formula_handler.handle_interpret_formula,
            description="Interpret natural language policy into structured formula",
            required_params=["policy_text"],
            optional_params=["client_id", "context", "expected_type", "template_id"],
        )

        # Policy parsing
        self.protocol.register_method(
            name="parse_policy",
            handler=self.policy_handler.handle_parse_policy,
            description="Parse natural language policy and suggest templates",
            required_params=["policy_text"],
            optional_params=["client_id", "policy_type", "context"],
        )

        # Formula validation
        self.protocol.register_method(
            name="validate_formula",
            handler=self.validation_handler.handle_validate_formula,
            description="Validate interpreted formula and provide confidence score",
            required_params=["formula"],
            optional_params=["test_data", "validation_level"],
        )

        # Template operations
        self.protocol.register_method(
            name="template_operation",
            handler=self.template_handler.handle_template_operation,
            description="Manage policy templates (create, read, update, delete, list)",
            required_params=["operation"],
            optional_params=["template_id", "template_data", "filters"],
        )

        logger.info(f"Registered {len(self.protocol.methods)} MCP methods")

    def _get_uptime(self) -> float:
        """Get server uptime in seconds."""
        if self._startup_time is None:
            return 0.0
        return (datetime.utcnow() - self._startup_time).total_seconds()

    async def start(self) -> None:
        """Start the MCP server."""
        self._startup_time = datetime.utcnow()
        logger.info(f"Starting MCP server on {self.config.host}:{self.config.port}")

        # Configure uvicorn
        config = uvicorn.Config(
            app=self.app,
            host=self.config.host,
            port=self.config.port,
            log_level=self.config.log_level.lower(),
            workers=self.config.workers,
            access_log=True,
        )

        # Create and run server
        server = uvicorn.Server(config)
        await server.serve()

    def run(self) -> None:
        """Run the MCP server synchronously."""
        self._startup_time = datetime.utcnow()
        logger.info(f"Starting MCP server on {self.config.host}:{self.config.port}")

        uvicorn.run(
            app=self.app,
            host=self.config.host,
            port=self.config.port,
            log_level=self.config.log_level.lower(),
            workers=self.config.workers,
        )

    async def stop(self) -> None:
        """Stop the MCP server."""
        logger.info("Stopping MCP server")
        # Cleanup can be added here if needed

    def get_stats(self) -> Dict[str, Any]:
        """Get server statistics."""
        return {
            "uptime": self._get_uptime(),
            "request_count": self._request_count,
            "error_count": self._error_count,
            "error_rate": self._error_count / max(self._request_count, 1),
            "methods_registered": len(self.protocol.methods),
            "startup_time": self._startup_time.isoformat()
            if self._startup_time
            else None,
        }


class MCPClient:
    """
    MCP client for communicating with the MCP server.

    This client provides a convenient interface for making requests
    to the MCP server for formula interpretation and related operations.
    """

    def __init__(self, server_url: str = "http://localhost:8001"):
        self.server_url = server_url.rstrip("/")
        self.session = None

        # Import httpx for async HTTP requests
        try:
            import httpx

            self.httpx = httpx
        except ImportError as e:
            raise ImportError("httpx is required for MCPClient") from e

    async def __aenter__(self):
        """Async context manager entry."""
        self.session = self.httpx.AsyncClient(timeout=30.0)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.aclose()

    async def interpret_formula(
        self,
        policy_text: str,
        client_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        expected_type: Optional[str] = None,
        template_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Interpret natural language policy into formula."""
        request_data = {
            "policy_text": policy_text,
            "client_id": client_id,
            "context": context or {},
            "expected_type": expected_type,
            "template_id": template_id,
        }

        async with self.httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.server_url}/mcp/interpret", json=request_data
            )
            response.raise_for_status()
            return response.json()

    async def parse_policy(
        self,
        policy_text: str,
        client_id: Optional[str] = None,
        policy_type: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Parse natural language policy."""
        request_data = {
            "policy_text": policy_text,
            "client_id": client_id,
            "policy_type": policy_type,
            "context": context or {},
        }

        async with self.httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.server_url}/mcp/parse", json=request_data
            )
            response.raise_for_status()
            return response.json()

    async def validate_formula(
        self,
        formula: Dict[str, Any],
        test_data: Optional[Dict[str, Any]] = None,
        validation_level: str = "standard",
    ) -> Dict[str, Any]:
        """Validate interpreted formula."""
        request_data = {
            "formula": formula,
            "test_data": test_data,
            "validation_level": validation_level,
        }

        async with self.httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.server_url}/mcp/validate", json=request_data
            )
            response.raise_for_status()
            return response.json()

    async def template_operation(
        self,
        operation: str,
        template_id: Optional[str] = None,
        template_data: Optional[Dict[str, Any]] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Perform template operation."""
        request_data = {
            "operation": operation,
            "template_id": template_id,
            "template_data": template_data,
            "filters": filters or {},
        }

        async with self.httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.server_url}/mcp/templates", json=request_data
            )
            response.raise_for_status()
            return response.json()

    async def get_methods(self) -> Dict[str, Any]:
        """Get available MCP methods."""
        async with self.httpx.AsyncClient() as client:
            response = await client.get(f"{self.server_url}/mcp/methods")
            response.raise_for_status()
            return response.json()

    async def health_check(self) -> Dict[str, Any]:
        """Check server health."""
        async with self.httpx.AsyncClient() as client:
            response = await client.get(f"{self.server_url}/health")
            response.raise_for_status()
            return response.json()


def create_mcp_server(config: Optional[MCPServerConfig] = None) -> MCPServer:
    """Factory function to create MCP server."""
    return MCPServer(config)


def run_mcp_server(config: Optional[MCPServerConfig] = None) -> None:
    """Run MCP server with default configuration."""
    server_config = config or MCPServerConfig()
    server = MCPServer(server_config)
    server.run()


if __name__ == "__main__":
    # Run server when executed directly
    run_mcp_server()
