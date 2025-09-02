"""
MCP (Model Context Protocol) types for formula interpretation.

This module defines all the data types and structures used in the MCP protocol
for formula interpretation, policy parsing, and validation.
"""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field, validator


class MCPStatus(str, Enum):
    """MCP operation status codes."""

    SUCCESS = "success"
    ERROR = "error"
    PENDING = "pending"
    VALIDATED = "validated"
    FAILED = "failed"
    AMBIGUOUS = "ambiguous"


class MCPErrorCode(str, Enum):
    """MCP error codes for different types of errors."""

    INVALID_REQUEST = "invalid_request"
    INTERPRETATION_FAILED = "interpretation_failed"
    VALIDATION_FAILED = "validation_failed"
    TEMPLATE_NOT_FOUND = "template_not_found"
    POLICY_NOT_FOUND = "policy_not_found"
    INSUFFICIENT_CONTEXT = "insufficient_context"
    AMBIGUOUS_POLICY = "ambiguous_policy"
    EXTERNAL_SERVICE_ERROR = "external_service_error"
    DATABASE_ERROR = "database_error"
    TIMEOUT_ERROR = "timeout_error"


class FormulaType(str, Enum):
    """Types of billing formulas."""

    FIXED_CHARGE = "fixed_charge"
    PER_TRANSACTION = "per_transaction"
    TIERED_PRICING = "tiered_pricing"
    PERCENTAGE_BASED = "percentage_based"
    VOLUME_DISCOUNT = "volume_discount"
    COMPLEX_MIXED = "complex_mixed"


class PolicyType(str, Enum):
    """Types of billing policies."""

    SIMPLE = "simple"
    COMPLEX = "complex"
    TEMPLATE_BASED = "template_based"
    CUSTOM = "custom"


class ValidationStatus(str, Enum):
    """Formula validation status."""

    PENDING = "pending"
    VALIDATED = "validated"
    FAILED = "failed"
    AMBIGUOUS = "ambiguous"


class ConfidenceScore(BaseModel):
    """Confidence score for interpretations and validations."""

    score: Decimal = Field(
        ..., ge=0, le=1, description="Confidence score from 0.0 to 1.0"
    )
    factors: List[str] = Field(
        default_factory=list, description="Factors affecting confidence"
    )
    reasoning: str = Field(default="", description="Explanation of confidence score")

    @validator("score")
    def validate_score(cls, v):
        if not 0 <= v <= 1:
            raise ValueError("Confidence score must be between 0 and 1")
        return v


class FormulaComponent(BaseModel):
    """Individual component of a billing formula."""

    component_type: str = Field(
        ..., description="Type of component (fixed, variable, condition, etc.)"
    )
    name: str = Field(..., description="Component name")
    value: Union[str, int, float, Decimal] = Field(..., description="Component value")
    description: str = Field(default="", description="Human-readable description")
    metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Additional metadata"
    )


class InterpretedFormula(BaseModel):
    """Structured representation of an interpreted billing formula."""

    formula_id: str = Field(..., description="Unique identifier for the formula")
    formula_type: FormulaType = Field(..., description="Type of billing formula")
    components: List[FormulaComponent] = Field(
        default_factory=list, description="Formula components"
    )
    executable_code: str = Field(..., description="Executable code representation")
    variables: Dict[str, Any] = Field(
        default_factory=dict, description="Variables used in formula"
    )
    conditions: List[Dict[str, Any]] = Field(
        default_factory=list, description="Conditional logic"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Additional formula metadata"
    )


class MCPFormulaRequest(BaseModel):
    """MCP request for formula interpretation."""

    request_id: str = Field(..., description="Unique request identifier")
    policy_text: str = Field(..., description="Natural language policy text")
    client_id: Optional[str] = Field(None, description="Client identifier")
    context: Dict[str, Any] = Field(
        default_factory=dict, description="Additional context"
    )
    expected_type: Optional[FormulaType] = Field(
        None, description="Expected formula type"
    )
    template_id: Optional[str] = Field(
        None, description="Template identifier if applicable"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Request timestamp"
    )


class MCPFormulaResponse(BaseModel):
    """MCP response for formula interpretation."""

    request_id: str = Field(..., description="Request identifier")
    status: MCPStatus = Field(..., description="Operation status")
    formula: Optional[InterpretedFormula] = Field(
        None, description="Interpreted formula"
    )
    confidence: Optional[ConfidenceScore] = Field(None, description="Confidence score")
    error_code: Optional[MCPErrorCode] = Field(None, description="Error code if failed")
    error_message: Optional[str] = Field(None, description="Error message if failed")
    processing_time: float = Field(..., description="Processing time in seconds")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Response timestamp"
    )


class MCPPolicyRequest(BaseModel):
    """MCP request for policy parsing."""

    request_id: str = Field(..., description="Unique request identifier")
    policy_text: str = Field(..., description="Natural language policy text")
    client_id: Optional[str] = Field(None, description="Client identifier")
    policy_type: Optional[PolicyType] = Field(None, description="Expected policy type")
    context: Dict[str, Any] = Field(
        default_factory=dict, description="Additional context"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Request timestamp"
    )


class MCPPolicyResponse(BaseModel):
    """MCP response for policy parsing."""

    request_id: str = Field(..., description="Request identifier")
    status: MCPStatus = Field(..., description="Operation status")
    parsed_policy: Dict[str, Any] = Field(
        default_factory=dict, description="Parsed policy structure"
    )
    suggested_templates: List[str] = Field(
        default_factory=list, description="Suggested template IDs"
    )
    confidence: Optional[ConfidenceScore] = Field(None, description="Confidence score")
    error_code: Optional[MCPErrorCode] = Field(None, description="Error code if failed")
    error_message: Optional[str] = Field(None, description="Error message if failed")
    processing_time: float = Field(..., description="Processing time in seconds")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Response timestamp"
    )


class ValidationResult(BaseModel):
    """Result of formula validation."""

    is_valid: bool = Field(..., description="Whether formula is valid")
    errors: List[str] = Field(default_factory=list, description="Validation errors")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings")
    suggestions: List[str] = Field(
        default_factory=list, description="Improvement suggestions"
    )
    test_results: Dict[str, Any] = Field(
        default_factory=dict, description="Test calculation results"
    )


class MCPValidationRequest(BaseModel):
    """MCP request for formula validation."""

    request_id: str = Field(..., description="Unique request identifier")
    formula: InterpretedFormula = Field(..., description="Formula to validate")
    test_data: Optional[Dict[str, Any]] = Field(
        None, description="Test data for validation"
    )
    validation_level: str = Field(default="standard", description="Validation level")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Request timestamp"
    )


class MCPValidationResponse(BaseModel):
    """MCP response for formula validation."""

    request_id: str = Field(..., description="Request identifier")
    status: MCPStatus = Field(..., description="Operation status")
    validation_result: Optional[ValidationResult] = Field(
        None, description="Validation results"
    )
    confidence: Optional[ConfidenceScore] = Field(
        None, description="Validation confidence"
    )
    error_code: Optional[MCPErrorCode] = Field(None, description="Error code if failed")
    error_message: Optional[str] = Field(None, description="Error message if failed")
    processing_time: float = Field(..., description="Processing time in seconds")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Response timestamp"
    )


class PolicyTemplate(BaseModel):
    """Policy template for MCP operations."""

    template_id: str = Field(..., description="Template identifier")
    name: str = Field(..., description="Template name")
    description: str = Field(..., description="Template description")
    category: str = Field(..., description="Template category")
    policy_text: str = Field(..., description="Template policy text")
    factors: Dict[str, Any] = Field(
        default_factory=dict, description="Template factors"
    )
    version: int = Field(default=1, description="Template version")
    is_active: bool = Field(default=True, description="Whether template is active")
    usage_count: int = Field(default=0, description="Number of times used")


class MCPTemplateRequest(BaseModel):
    """MCP request for template operations."""

    request_id: str = Field(..., description="Unique request identifier")
    operation: str = Field(
        ..., description="Operation type (get, create, update, list)"
    )
    template_id: Optional[str] = Field(None, description="Template identifier")
    template_data: Optional[PolicyTemplate] = Field(
        None, description="Template data for create/update"
    )
    filters: Optional[Dict[str, Any]] = Field(
        None, description="Filters for list operations"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Request timestamp"
    )


class MCPTemplateResponse(BaseModel):
    """MCP response for template operations."""

    request_id: str = Field(..., description="Request identifier")
    status: MCPStatus = Field(..., description="Operation status")
    templates: List[PolicyTemplate] = Field(
        default_factory=list, description="Template list"
    )
    template: Optional[PolicyTemplate] = Field(None, description="Single template")
    error_code: Optional[MCPErrorCode] = Field(None, description="Error code if failed")
    error_message: Optional[str] = Field(None, description="Error message if failed")
    processing_time: float = Field(..., description="Processing time in seconds")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Response timestamp"
    )


class MCPError(BaseModel):
    """MCP error response."""

    code: MCPErrorCode = Field(..., description="Error code")
    message: str = Field(..., description="Error message")
    details: Optional[Dict[str, Any]] = Field(
        None, description="Additional error details"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Error timestamp"
    )


class MCPMessage(BaseModel):
    """Base MCP message structure."""

    message_id: str = Field(..., description="Unique message identifier")
    message_type: str = Field(..., description="Message type")
    payload: Dict[str, Any] = Field(..., description="Message payload")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Message timestamp"
    )
    correlation_id: Optional[str] = Field(
        None, description="Correlation ID for request/response"
    )


class MCPRequest(BaseModel):
    """Base MCP request structure."""

    request_id: str = Field(..., description="Unique request identifier")
    method: str = Field(..., description="Request method")
    params: Dict[str, Any] = Field(
        default_factory=dict, description="Request parameters"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Request timestamp"
    )


class MCPResponse(BaseModel):
    """Base MCP response structure."""

    request_id: str = Field(..., description="Request identifier")
    status: MCPStatus = Field(..., description="Response status")
    result: Optional[Dict[str, Any]] = Field(None, description="Response result")
    error: Optional[MCPError] = Field(None, description="Error if failed")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Response timestamp"
    )
