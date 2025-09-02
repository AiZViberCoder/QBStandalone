"""
MCP (Model Context Protocol) handlers for formula interpretation.

This module implements the core business logic handlers for the MCP server,
including formula interpretation, policy parsing, validation, and template management.
"""

import json
import logging
import time
import uuid
from decimal import Decimal
from typing import Any, Dict, Union

from .protocol import MCPResponseFormatter
from .types import (
    ConfidenceScore,
    FormulaComponent,
    FormulaType,
    InterpretedFormula,
    MCPErrorCode,
    MCPFormulaRequest,
    MCPPolicyRequest,
    MCPTemplateRequest,
    MCPValidationRequest,
    PolicyTemplate,
)

# Import vLLM services for AI processing
try:
    from ..vllm import (
        FormulaInterpreter,
        FormulaValidator,
        PolicyParser,
        TemplateVersioningService,
    )

    VLLM_SERVICES_AVAILABLE = True
except ImportError:
    VLLM_SERVICES_AVAILABLE = False
    FormulaInterpreter = None
    PolicyParser = None
    FormulaValidator = None
    TemplateVersioningService = None

logger = logging.getLogger(__name__)


class FormulaInterpretationHandler:
    """
    MCP handler for formula interpretation from natural language policies.

    This handler uses AI-powered interpretation to convert natural language
    billing policies into structured, executable formulas.
    """

    def __init__(self):
        self.interpreter = None
        if VLLM_SERVICES_AVAILABLE:
            self.interpreter = FormulaInterpreter()
        else:
            logger.warning("vLLM services not available - using mock interpreter")

    async def handle_interpret_formula(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle formula interpretation request.

        Args:
            params: Request parameters containing policy text and context

        Returns:
            Interpretation result with structured formula
        """
        start_time = time.time()

        try:
            # Parse request
            request = MCPFormulaRequest(
                request_id=params.get("request_id", str(uuid.uuid4())),
                policy_text=params["policy_text"],
                client_id=params.get("client_id"),
                context=params.get("context", {}),
                expected_type=params.get("expected_type"),
                template_id=params.get("template_id"),
            )

            # Validate request
            if not request.policy_text.strip():
                return {
                    "error": "Policy text cannot be empty",
                    "error_code": MCPErrorCode.INVALID_REQUEST.value,
                }

            # Use vLLM interpreter if available
            if self.interpreter:
                result = await self.interpreter.interpret_client_policy(
                    client_id=request.client_id or "unknown",
                    policy_text=request.policy_text,
                    context=request.context,
                )

                # Convert to MCP format
                formula = self._convert_to_mcp_formula(result)
                confidence = self._convert_to_mcp_confidence(
                    result.get("confidence_score", 0.8)
                )

            else:
                # Mock interpretation for testing
                formula = self._create_mock_formula(request.policy_text)
                confidence = ConfidenceScore(
                    score=Decimal("0.75"),
                    factors=["mock_interpretation"],
                    reasoning="Mock interpretation for testing",
                )

            processing_time = time.time() - start_time

            response = MCPResponseFormatter.format_formula_response(
                request=request,
                formula=formula.dict() if formula else None,
                confidence=confidence.dict() if confidence else None,
                processing_time=processing_time,
            )

            # Convert to JSON-serializable format
            return json.loads(response.json())

        except Exception as e:
            logger.error(f"Error in formula interpretation: {e}")
            processing_time = time.time() - start_time
            return {
                "error": str(e),
                "error_code": MCPErrorCode.INTERPRETATION_FAILED.value,
                "processing_time": processing_time,
            }

    def _convert_to_mcp_formula(
        self, vllm_result: Dict[str, Any]
    ) -> InterpretedFormula:
        """Convert vLLM result to MCP formula format."""
        formula_id = str(uuid.uuid4())

        # Extract components from vLLM result
        components = []
        if "components" in vllm_result:
            for comp in vllm_result["components"]:
                component = FormulaComponent(
                    component_type=comp.get("type", "unknown"),
                    name=comp.get("name", ""),
                    value=comp.get("value", 0),
                    description=comp.get("description", ""),
                    metadata=comp.get("metadata", {}),
                )
                components.append(component)

        return InterpretedFormula(
            formula_id=formula_id,
            formula_type=FormulaType.COMPLEX_MIXED,  # Default, could be determined from analysis
            components=components,
            executable_code=vllm_result.get("executable_code", ""),
            variables=vllm_result.get("variables", {}),
            conditions=vllm_result.get("conditions", []),
            metadata=vllm_result.get("metadata", {}),
        )

    def _convert_to_mcp_confidence(
        self, score: Union[float, Decimal]
    ) -> ConfidenceScore:
        """Convert confidence score to MCP format."""
        return ConfidenceScore(
            score=Decimal(str(score)),
            factors=["ai_interpretation"],
            reasoning="AI-powered interpretation confidence",
        )

    def _create_mock_formula(self, policy_text: str) -> InterpretedFormula:
        """Create a mock formula for testing purposes."""
        return InterpretedFormula(
            formula_id=str(uuid.uuid4()),
            formula_type=FormulaType.FIXED_CHARGE,
            components=[
                FormulaComponent(
                    component_type="fixed_charge",
                    name="base_charge",
                    value=Decimal("50.00"),
                    description="Base monthly charge",
                    metadata={},
                )
            ],
            executable_code="base_charge = 50.00",
            variables={"base_charge": 50.00},
            conditions=[],
            metadata={"mock": True, "policy_text": policy_text},
        )


class PolicyParsingHandler:
    """
    MCP handler for policy parsing and template suggestions.

    This handler parses natural language policies and suggests relevant templates.
    """

    def __init__(self):
        self.parser = None
        if VLLM_SERVICES_AVAILABLE:
            self.parser = PolicyParser()
        else:
            logger.warning("vLLM services not available - using mock parser")

    async def handle_parse_policy(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle policy parsing request.

        Args:
            params: Request parameters containing policy text

        Returns:
            Parsed policy result with template suggestions
        """
        start_time = time.time()

        try:
            # Parse request
            request = MCPPolicyRequest(
                request_id=params.get("request_id", str(uuid.uuid4())),
                policy_text=params["policy_text"],
                client_id=params.get("client_id"),
                policy_type=params.get("policy_type"),
                context=params.get("context", {}),
            )

            # Validate request
            if not request.policy_text.strip():
                return {
                    "error": "Policy text cannot be empty",
                    "error_code": MCPErrorCode.INVALID_REQUEST.value,
                }

            # Use vLLM parser if available
            if self.parser:
                result = await self.parser.parse_policy_text(
                    policy_text=request.policy_text, context=request.context
                )

                parsed_policy = result.get("parsed_policy", {})
                suggested_templates = result.get("suggested_templates", [])
                confidence = self._convert_to_mcp_confidence(
                    result.get("confidence_score", 0.8)
                )

            else:
                # Mock parsing for testing
                parsed_policy = self._create_mock_parsed_policy(request.policy_text)
                suggested_templates = ["basic_fixed_charge", "per_transaction"]
                confidence = ConfidenceScore(
                    score=Decimal("0.70"),
                    factors=["mock_parsing"],
                    reasoning="Mock policy parsing for testing",
                )

            processing_time = time.time() - start_time

            response = MCPResponseFormatter.format_policy_response(
                request=request,
                parsed_policy=parsed_policy,
                suggested_templates=suggested_templates,
                confidence=confidence.dict() if confidence else None,
                processing_time=processing_time,
            )

            # Convert to JSON-serializable format
            return json.loads(response.json())

        except Exception as e:
            logger.error(f"Error in policy parsing: {e}")
            processing_time = time.time() - start_time
            return {
                "error": str(e),
                "error_code": MCPErrorCode.INTERPRETATION_FAILED.value,
                "processing_time": processing_time,
            }

    def _create_mock_parsed_policy(self, policy_text: str) -> Dict[str, Any]:
        """Create a mock parsed policy for testing."""
        return {
            "policy_type": "simple",
            "billing_model": "fixed_charge",
            "components": [
                {
                    "type": "fixed_charge",
                    "amount": 50.00,
                    "description": "Base monthly charge",
                }
            ],
            "variables": {"base_charge": 50.00},
            "metadata": {"mock": True, "original_text": policy_text},
        }

    def _convert_to_mcp_confidence(
        self, score: Union[float, Decimal]
    ) -> ConfidenceScore:
        """Convert confidence score to MCP format."""
        return ConfidenceScore(
            score=Decimal(str(score)),
            factors=["ai_parsing"],
            reasoning="AI-powered policy parsing confidence",
        )


class FormulaValidationHandler:
    """
    MCP handler for formula validation and testing.

    This handler validates interpreted formulas and provides confidence scores.
    """

    def __init__(self):
        self.validator = None
        if VLLM_SERVICES_AVAILABLE:
            self.validator = FormulaValidator()
        else:
            logger.warning("vLLM services not available - using mock validator")

    async def handle_validate_formula(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle formula validation request.

        Args:
            params: Request parameters containing formula and test data

        Returns:
            Validation result with confidence score
        """
        start_time = time.time()

        try:
            # Parse request
            formula_data = params["formula"]
            formula = InterpretedFormula(**formula_data)

            request = MCPValidationRequest(
                request_id=params.get("request_id", str(uuid.uuid4())),
                formula=formula,
                test_data=params.get("test_data"),
                validation_level=params.get("validation_level", "standard"),
            )

            # Validate request
            if not request.formula:
                return {
                    "error": "Formula is required",
                    "error_code": MCPErrorCode.INVALID_REQUEST.value,
                }

            # Use vLLM validator if available
            if self.validator:
                result = await self.validator.validate_formula(
                    formula=request.formula, test_data=request.test_data
                )

                validation_result = result.get("validation_result", {})
                confidence = self._convert_to_mcp_confidence(
                    result.get("confidence_score", 0.8)
                )

            else:
                # Mock validation for testing
                validation_result = self._create_mock_validation_result(request.formula)
                confidence = ConfidenceScore(
                    score=Decimal("0.85"),
                    factors=["mock_validation"],
                    reasoning="Mock formula validation for testing",
                )

            processing_time = time.time() - start_time

            response = MCPResponseFormatter.format_validation_response(
                request=request,
                validation_result=validation_result,
                confidence=confidence.dict() if confidence else None,
                processing_time=processing_time,
            )

            # Convert to JSON-serializable format
            return json.loads(response.json())

        except Exception as e:
            logger.error(f"Error in formula validation: {e}")
            processing_time = time.time() - start_time
            return {
                "error": str(e),
                "error_code": MCPErrorCode.VALIDATION_FAILED.value,
                "processing_time": processing_time,
            }

    def _create_mock_validation_result(
        self, formula: InterpretedFormula
    ) -> Dict[str, Any]:
        """Create a mock validation result for testing."""
        return {
            "is_valid": True,
            "errors": [],
            "warnings": ["Mock validation - not a real validation"],
            "suggestions": ["Consider adding more specific conditions"],
            "test_results": {
                "test_case_1": {"input": {"transactions": 100}, "output": 50.00},
                "test_case_2": {"input": {"transactions": 200}, "output": 50.00},
            },
        }

    def _convert_to_mcp_confidence(
        self, score: Union[float, Decimal]
    ) -> ConfidenceScore:
        """Convert confidence score to MCP format."""
        return ConfidenceScore(
            score=Decimal(str(score)),
            factors=["ai_validation"],
            reasoning="AI-powered formula validation confidence",
        )


class TemplateVersioningHandler:
    """
    MCP handler for template versioning and lifecycle management.

    This handler manages policy templates including creation, updates,
    versioning, and usage tracking.
    """

    def __init__(self):
        self.versioning_service = None
        if VLLM_SERVICES_AVAILABLE:
            self.versioning_service = TemplateVersioningService()
        else:
            logger.warning(
                "vLLM services not available - using mock versioning service"
            )

    async def handle_template_operation(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle template operation request.

        Args:
            params: Request parameters containing operation and template data

        Returns:
            Template operation result
        """
        start_time = time.time()

        try:
            # Parse request
            request = MCPTemplateRequest(
                request_id=params.get("request_id", str(uuid.uuid4())),
                operation=params["operation"],
                template_id=params.get("template_id"),
                template_data=PolicyTemplate(**params["template_data"])
                if params.get("template_data")
                else None,
                filters=params.get("filters", {}),
            )

            # Validate request
            if request.operation not in ["get", "create", "update", "list", "delete"]:
                return {
                    "error": "Invalid operation",
                    "error_code": MCPErrorCode.INVALID_REQUEST.value,
                }

            # Use vLLM versioning service if available
            if self.versioning_service:
                result = await self._execute_template_operation(request)
            else:
                # Mock operations for testing
                result = await self._execute_mock_template_operation(request)

            processing_time = time.time() - start_time

            response = MCPResponseFormatter.format_template_response(
                request=request,
                templates=result.get("templates", []),
                template=result.get("template"),
                processing_time=processing_time,
            )

            # Convert to JSON-serializable format
            return json.loads(response.json())

        except Exception as e:
            logger.error(f"Error in template operation: {e}")
            processing_time = time.time() - start_time
            return {
                "error": str(e),
                "error_code": MCPErrorCode.TEMPLATE_NOT_FOUND.value,
                "processing_time": processing_time,
            }

    async def _execute_template_operation(
        self, request: MCPTemplateRequest
    ) -> Dict[str, Any]:
        """Execute template operation using vLLM service."""
        if request.operation == "list":
            templates = await self.versioning_service.get_template_version_history(
                template_id=request.template_id
            )
            return {"templates": [t.dict() for t in templates]}

        elif request.operation == "get":
            template = await self.versioning_service.get_template_version(
                template_id=request.template_id,
                version=request.filters.get("version", 1),
            )
            return {"template": template.dict() if template else None}

        elif request.operation == "create":
            template = await self.versioning_service.create_template_version(
                template_data=request.template_data
            )
            return {"template": template.dict() if template else None}

        elif request.operation == "update":
            template = await self.versioning_service.update_template_version(
                template_id=request.template_id, template_data=request.template_data
            )
            return {"template": template.dict() if template else None}

        elif request.operation == "delete":
            await self.versioning_service.deactivate_template_version(
                template_id=request.template_id
            )
            return {"template": None}

        return {"templates": [], "template": None}

    async def _execute_mock_template_operation(
        self, request: MCPTemplateRequest
    ) -> Dict[str, Any]:
        """Execute mock template operation for testing."""
        if request.operation == "list":
            return {
                "templates": [
                    {
                        "template_id": "basic_fixed_charge",
                        "name": "Basic Fixed Charge",
                        "description": "Simple fixed monthly charge",
                        "category": "basic",
                        "version": 1,
                        "is_active": True,
                        "usage_count": 5,
                    },
                    {
                        "template_id": "per_transaction",
                        "name": "Per Transaction",
                        "description": "Charge per transaction",
                        "category": "transaction_based",
                        "version": 1,
                        "is_active": True,
                        "usage_count": 3,
                    },
                ]
            }

        elif request.operation == "get":
            return {
                "template": {
                    "template_id": request.template_id,
                    "name": f"Template {request.template_id}",
                    "description": "Mock template for testing",
                    "category": "mock",
                    "version": 1,
                    "is_active": True,
                    "usage_count": 1,
                }
            }

        elif request.operation == "create":
            return {
                "template": {
                    "template_id": request.template_data.template_id,
                    "name": request.template_data.name,
                    "description": request.template_data.description,
                    "category": request.template_data.category,
                    "version": 1,
                    "is_active": True,
                    "usage_count": 0,
                }
            }

        return {"templates": [], "template": None}
