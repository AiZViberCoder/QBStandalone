"""
MCP (Model Context Protocol) protocol implementation.

This module implements the core MCP protocol for communication between
the MCP server and clients, including message handling, request/response
processing, and protocol validation.
"""

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, List, Optional

from .types import (
    MCPErrorCode,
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

logger = logging.getLogger(__name__)


@dataclass
class MCPMethod:
    """MCP method definition."""

    name: str
    handler: Callable[[Dict[str, Any]], Awaitable[Dict[str, Any]]]
    description: str
    required_params: List[str]
    optional_params: List[str]


class MCPProtocol:
    """
    MCP protocol implementation for formula interpretation.

    This class handles the core MCP protocol including message routing,
    request validation, response formatting, and error handling.
    """

    def __init__(self):
        self.methods: Dict[str, MCPMethod] = {}
        self.middleware: List[Callable] = []
        self._request_handlers: Dict[str, Callable] = {}
        self._response_handlers: Dict[str, Callable] = {}

    def register_method(
        self,
        name: str,
        handler: Callable[[Dict[str, Any]], Awaitable[Dict[str, Any]]],
        description: str = "",
        required_params: Optional[List[str]] = None,
        optional_params: Optional[List[str]] = None,
    ) -> None:
        """
        Register a new MCP method.

        Args:
            name: Method name
            handler: Async handler function
            description: Method description
            required_params: Required parameters
            optional_params: Optional parameters
        """
        self.methods[name] = MCPMethod(
            name=name,
            handler=handler,
            description=description,
            required_params=required_params or [],
            optional_params=optional_params or [],
        )
        logger.info(f"Registered MCP method: {name}")

    def add_middleware(self, middleware: Callable) -> None:
        """Add middleware to the protocol stack."""
        self.middleware.append(middleware)
        logger.debug(f"Added MCP middleware: {middleware.__name__}")

    async def handle_request(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle an MCP request.

        Args:
            request_data: Raw request data

        Returns:
            Response data
        """
        start_time = datetime.utcnow()
        request_id = request_data.get("request_id", str(uuid.uuid4()))

        try:
            # Apply middleware
            processed_request = await self._apply_middleware(request_data)

            # Extract method and parameters
            method_name = processed_request.get("method")
            params = processed_request.get("params", {})

            if not method_name:
                return self._create_error_response(
                    request_id, MCPErrorCode.INVALID_REQUEST, "Method name is required"
                )

            # Find and validate method
            if method_name not in self.methods:
                return self._create_error_response(
                    request_id,
                    MCPErrorCode.INVALID_REQUEST,
                    f"Unknown method: {method_name}",
                )

            method = self.methods[method_name]

            # Validate required parameters
            missing_params = [
                param for param in method.required_params if param not in params
            ]
            if missing_params:
                return self._create_error_response(
                    request_id,
                    MCPErrorCode.INVALID_REQUEST,
                    f"Missing required parameters: {missing_params}",
                )

            # Execute method
            result = await method.handler(params)

            # Create success response
            processing_time = (datetime.utcnow() - start_time).total_seconds()
            response = {
                "request_id": request_id,
                "status": MCPStatus.SUCCESS,
                "result": result,
                "processing_time": processing_time,
                "timestamp": datetime.utcnow().isoformat(),
            }

            return response

        except Exception as e:
            logger.error(f"Error handling MCP request {request_id}: {e}")
            processing_time = (datetime.utcnow() - start_time).total_seconds()
            return self._create_error_response(
                request_id, MCPErrorCode.EXTERNAL_SERVICE_ERROR, str(e), processing_time
            )

    async def _apply_middleware(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """Apply middleware to request data."""
        processed_request = request_data
        for middleware in self.middleware:
            processed_request = await middleware(processed_request)
        return processed_request

    def _create_error_response(
        self,
        request_id: str,
        error_code: MCPErrorCode,
        error_message: str,
        processing_time: float = 0.0,
    ) -> Dict[str, Any]:
        """Create an error response."""
        return {
            "request_id": request_id,
            "status": MCPStatus.ERROR,
            "error": {
                "code": error_code.value,
                "message": error_message,
                "timestamp": datetime.utcnow().isoformat(),
            },
            "processing_time": processing_time,
            "timestamp": datetime.utcnow().isoformat(),
        }

    def get_methods(self) -> Dict[str, Dict[str, Any]]:
        """Get information about all registered methods."""
        return {
            name: {
                "description": method.description,
                "required_params": method.required_params,
                "optional_params": method.optional_params,
            }
            for name, method in self.methods.items()
        }


class MCPMessageHandler:
    """Handler for MCP message processing."""

    def __init__(self, protocol: MCPProtocol):
        self.protocol = protocol

    async def handle_message(self, message: str) -> str:
        """
        Handle an MCP message.

        Args:
            message: JSON string message

        Returns:
            JSON string response
        """
        try:
            # Parse message
            request_data = json.loads(message)

            # Handle request
            response_data = await self.protocol.handle_request(request_data)

            # Return response
            return json.dumps(response_data, default=str)

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON message: {e}")
            error_response = {
                "status": MCPStatus.ERROR,
                "error": {
                    "code": MCPErrorCode.INVALID_REQUEST.value,
                    "message": f"Invalid JSON: {str(e)}",
                    "timestamp": datetime.utcnow().isoformat(),
                },
            }
            return json.dumps(error_response, default=str)

        except Exception as e:
            logger.error(f"Error handling message: {e}")
            error_response = {
                "status": MCPStatus.ERROR,
                "error": {
                    "code": MCPErrorCode.EXTERNAL_SERVICE_ERROR.value,
                    "message": str(e),
                    "timestamp": datetime.utcnow().isoformat(),
                },
            }
            return json.dumps(error_response, default=str)


class MCPRequestValidator:
    """Validator for MCP requests."""

    @staticmethod
    def validate_formula_request(request: MCPFormulaRequest) -> List[str]:
        """Validate formula interpretation request."""
        errors = []

        if not request.policy_text.strip():
            errors.append("Policy text cannot be empty")

        if len(request.policy_text) > 10000:
            errors.append("Policy text too long (max 10000 characters)")

        if request.expected_type and request.expected_type not in [
            "fixed_charge",
            "per_transaction",
            "tiered_pricing",
            "percentage_based",
            "volume_discount",
            "complex_mixed",
        ]:
            errors.append("Invalid expected formula type")

        return errors

    @staticmethod
    def validate_policy_request(request: MCPPolicyRequest) -> List[str]:
        """Validate policy parsing request."""
        errors = []

        if not request.policy_text.strip():
            errors.append("Policy text cannot be empty")

        if len(request.policy_text) > 10000:
            errors.append("Policy text too long (max 10000 characters)")

        return errors

    @staticmethod
    def validate_validation_request(request: MCPValidationRequest) -> List[str]:
        """Validate formula validation request."""
        errors = []

        if not request.formula:
            errors.append("Formula is required")

        if request.validation_level not in ["basic", "standard", "comprehensive"]:
            errors.append("Invalid validation level")

        return errors

    @staticmethod
    def validate_template_request(request: MCPTemplateRequest) -> List[str]:
        """Validate template operation request."""
        errors = []

        if request.operation not in ["get", "create", "update", "list", "delete"]:
            errors.append("Invalid operation")

        if request.operation in ["get", "update", "delete"] and not request.template_id:
            errors.append("Template ID required for this operation")

        if request.operation in ["create", "update"] and not request.template_data:
            errors.append("Template data required for this operation")

        return errors


class MCPResponseFormatter:
    """Formatter for MCP responses."""

    @staticmethod
    def format_formula_response(
        request: MCPFormulaRequest,
        formula: Optional[Dict[str, Any]] = None,
        confidence: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
        processing_time: float = 0.0,
    ) -> MCPFormulaResponse:
        """Format formula interpretation response."""
        if error:
            return MCPFormulaResponse(
                request_id=request.request_id,
                status=MCPStatus.ERROR,
                error_code=MCPErrorCode.INTERPRETATION_FAILED,
                error_message=error,
                processing_time=processing_time,
            )

        return MCPFormulaResponse(
            request_id=request.request_id,
            status=MCPStatus.SUCCESS,
            formula=formula,
            confidence=confidence,
            processing_time=processing_time,
        )

    @staticmethod
    def format_policy_response(
        request: MCPPolicyRequest,
        parsed_policy: Optional[Dict[str, Any]] = None,
        suggested_templates: Optional[List[str]] = None,
        confidence: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
        processing_time: float = 0.0,
    ) -> MCPPolicyResponse:
        """Format policy parsing response."""
        if error:
            return MCPPolicyResponse(
                request_id=request.request_id,
                status=MCPStatus.ERROR,
                error_code=MCPErrorCode.INTERPRETATION_FAILED,
                error_message=error,
                processing_time=processing_time,
            )

        return MCPPolicyResponse(
            request_id=request.request_id,
            status=MCPStatus.SUCCESS,
            parsed_policy=parsed_policy or {},
            suggested_templates=suggested_templates or [],
            confidence=confidence,
            processing_time=processing_time,
        )

    @staticmethod
    def format_validation_response(
        request: MCPValidationRequest,
        validation_result: Optional[Dict[str, Any]] = None,
        confidence: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
        processing_time: float = 0.0,
    ) -> MCPValidationResponse:
        """Format formula validation response."""
        if error:
            return MCPValidationResponse(
                request_id=request.request_id,
                status=MCPStatus.ERROR,
                error_code=MCPErrorCode.VALIDATION_FAILED,
                error_message=error,
                processing_time=processing_time,
            )

        return MCPValidationResponse(
            request_id=request.request_id,
            status=MCPStatus.SUCCESS,
            validation_result=validation_result,
            confidence=confidence,
            processing_time=processing_time,
        )

    @staticmethod
    def format_template_response(
        request: MCPTemplateRequest,
        templates: Optional[List[Dict[str, Any]]] = None,
        template: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
        processing_time: float = 0.0,
    ) -> MCPTemplateResponse:
        """Format template operation response."""
        if error:
            return MCPTemplateResponse(
                request_id=request.request_id,
                status=MCPStatus.ERROR,
                error_code=MCPErrorCode.TEMPLATE_NOT_FOUND,
                error_message=error,
                processing_time=processing_time,
            )

        return MCPTemplateResponse(
            request_id=request.request_id,
            status=MCPStatus.SUCCESS,
            templates=templates or [],
            template=template,
            processing_time=processing_time,
        )
