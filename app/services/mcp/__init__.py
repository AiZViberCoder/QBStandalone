"""
MCP (Model Context Protocol) implementation for formula interpretation.

This package implements a complete MCP server that provides:
- Formula interpretation from natural language to executable rules
- Policy parsing and template management
- Formula validation with confidence scoring
- Template versioning and lifecycle management

The MCP server follows the official Model Context Protocol specification
and provides a standardized interface for AI-powered billing formula interpretation.
"""

from .handlers import (
    FormulaInterpretationHandler,
    FormulaValidationHandler,
    PolicyParsingHandler,
    TemplateVersioningHandler,
)
from .protocol import MCPMessage, MCPProtocol, MCPRequest, MCPResponse
from .server import (
    MCPClient,
    MCPServer,
    MCPServerConfig,
    create_mcp_server,
    run_mcp_server,
)
from .types import (
    MCPError,
    MCPFormulaRequest,
    MCPFormulaResponse,
    MCPPolicyRequest,
    MCPPolicyResponse,
    MCPStatus,
    MCPTemplateRequest,
    MCPTemplateResponse,
    MCPValidationRequest,
    MCPValidationResponse,
)

__all__ = [
    "MCPServer",
    "MCPClient",
    "MCPServerConfig",
    "run_mcp_server",
    "create_mcp_server",
    "MCPProtocol",
    "MCPMessage",
    "MCPRequest",
    "MCPResponse",
    "FormulaInterpretationHandler",
    "PolicyParsingHandler",
    "FormulaValidationHandler",
    "TemplateVersioningHandler",
    "MCPFormulaRequest",
    "MCPFormulaResponse",
    "MCPPolicyRequest",
    "MCPPolicyResponse",
    "MCPValidationRequest",
    "MCPValidationResponse",
    "MCPTemplateRequest",
    "MCPTemplateResponse",
    "MCPError",
    "MCPStatus",
]
