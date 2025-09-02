"""
Type definitions for vLLM service integration.

This module defines the data types and structures used for communicating
with the vLLM service for formula interpretation and policy parsing.
"""

from enum import Enum
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field, validator


class FormulaType(str, Enum):
    """Types of formulas that can be interpreted."""

    FIXED_CHARGE = "fixed_charge"
    PER_TRANSACTION = "per_transaction"
    PERCENTAGE_BASED = "percentage_based"
    TIERED_PRICING = "tiered_pricing"
    DISCOUNT = "discount"
    HYBRID = "hybrid"
    CUSTOM = "custom"


class PolicyType(str, Enum):
    """Types of billing policies."""

    INVOICING = "invoicing"
    DISCOUNT = "discount"
    PENALTY = "penalty"
    CREDIT = "credit"
    ADJUSTMENT = "adjustment"
    COMPOUND = "compound"


class ValidationStatus(str, Enum):
    """Validation status for interpreted formulas."""

    PENDING = "pending"
    VALIDATED = "validated"
    FAILED = "failed"
    WARNING = "warning"


class ConfidenceScore(BaseModel):
    """Confidence score for formula interpretation."""

    score: float = Field(
        ..., ge=0.0, le=1.0, description="Confidence score between 0.0 and 1.0"
    )
    factors: List[str] = Field(
        default_factory=list, description="Factors affecting confidence"
    )
    warnings: List[str] = Field(
        default_factory=list, description="Warnings about interpretation"
    )

    @validator("score")
    def validate_score(cls, v: float) -> float:
        """Validate confidence score is within valid range."""
        if not 0.0 <= v <= 1.0:
            raise ValueError("Confidence score must be between 0.0 and 1.0")
        return v

    def get_percentage(self) -> float:
        """Get confidence score as percentage."""
        return self.score * 100

    def is_high_confidence(self, threshold: float = 0.8) -> bool:
        """Check if confidence score is above threshold."""
        return self.score >= threshold

    def is_low_confidence(self, threshold: float = 0.6) -> bool:
        """Check if confidence score is below threshold."""
        return self.score < threshold


class FormulaComponent(BaseModel):
    """Component of a billing formula."""

    type: str = Field(..., description="Type of formula component")
    value: Union[float, str, Dict[str, Any]] = Field(
        ..., description="Value of the component"
    )
    description: Optional[str] = Field(None, description="Human-readable description")
    validation_rules: Optional[Dict[str, Any]] = Field(
        None, description="Validation rules for this component"
    )

    class Config:
        """Pydantic configuration."""

        use_enum_values = True


class InterpretedFormula(BaseModel):
    """Interpreted formula structure."""

    formula_type: FormulaType = Field(
        ..., description="Type of the interpreted formula"
    )
    components: List[FormulaComponent] = Field(
        default_factory=list, description="Formula components"
    )
    calculation_logic: Dict[str, Any] = Field(
        ..., description="Calculation logic in structured format"
    )
    natural_language: str = Field(
        ..., description="Natural language description of the formula"
    )
    confidence: ConfidenceScore = Field(
        ..., description="Confidence score for interpretation"
    )
    validation_status: ValidationStatus = Field(
        default=ValidationStatus.PENDING, description="Validation status"
    )

    class Config:
        """Pydantic configuration."""

        use_enum_values = True


class InterpretationRequest(BaseModel):
    """Request for formula interpretation."""

    policy_text: str = Field(
        ..., min_length=1, description="Natural language policy text"
    )
    context: Optional[Dict[str, Any]] = Field(
        None, description="Additional context for interpretation"
    )
    expected_type: Optional[FormulaType] = Field(
        None, description="Expected formula type"
    )
    client_id: Optional[str] = Field(None, description="Client identifier for context")
    template_id: Optional[str] = Field(
        None, description="Template identifier if using template"
    )

    class Config:
        """Pydantic configuration."""

        use_enum_values = True


class InterpretationResponse(BaseModel):
    """Response from formula interpretation."""

    success: bool = Field(..., description="Whether interpretation was successful")
    formula: Optional[InterpretedFormula] = Field(
        None, description="Interpreted formula"
    )
    error_message: Optional[str] = Field(
        None, description="Error message if interpretation failed"
    )
    processing_time: float = Field(..., description="Processing time in seconds")
    model_used: str = Field(..., description="vLLM model used for interpretation")
    tokens_used: Optional[int] = Field(None, description="Number of tokens used")

    class Config:
        """Pydantic configuration."""

        use_enum_values = True


class PolicyParseRequest(BaseModel):
    """Request for policy parsing."""

    policy_text: str = Field(
        ..., min_length=1, description="Natural language policy text"
    )
    policy_type: Optional[PolicyType] = Field(None, description="Expected policy type")
    client_context: Optional[Dict[str, Any]] = Field(
        None, description="Client-specific context"
    )
    include_templates: bool = Field(
        default=True, description="Whether to include template suggestions"
    )
    validation_level: str = Field(
        default="standard", description="Validation level: basic, standard, strict"
    )

    class Config:
        """Pydantic configuration."""

        use_enum_values = True


class PolicyTemplate(BaseModel):
    """Policy template suggestion."""

    template_id: str = Field(..., description="Template identifier")
    name: str = Field(..., description="Template name")
    description: str = Field(..., description="Template description")
    category: str = Field(..., description="Template category")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Match confidence")
    factors: Dict[str, Any] = Field(..., description="Template factors")


class PolicyParseResponse(BaseModel):
    """Response from policy parsing."""

    success: bool = Field(..., description="Whether parsing was successful")
    parsed_rules: Dict[str, Any] = Field(
        default_factory=dict, description="Parsed policy rules"
    )
    suggested_templates: List[PolicyTemplate] = Field(
        default_factory=list, description="Suggested templates"
    )
    confidence: ConfidenceScore = Field(..., description="Overall parsing confidence")
    warnings: List[str] = Field(default_factory=list, description="Parsing warnings")
    error_message: Optional[str] = Field(
        None, description="Error message if parsing failed"
    )
    processing_time: float = Field(..., description="Processing time in seconds")

    class Config:
        """Pydantic configuration."""

        use_enum_values = True


class ValidationRequest(BaseModel):
    """Request for formula validation."""

    formula: InterpretedFormula = Field(..., description="Formula to validate")
    test_data: Optional[Dict[str, Any]] = Field(
        None, description="Test data for validation"
    )
    validation_rules: Optional[Dict[str, Any]] = Field(
        None, description="Custom validation rules"
    )
    client_context: Optional[Dict[str, Any]] = Field(
        None, description="Client-specific context"
    )

    class Config:
        """Pydantic configuration."""

        use_enum_values = True


class ValidationResult(BaseModel):
    """Result of formula validation."""

    is_valid: bool = Field(..., description="Whether formula is valid")
    errors: List[str] = Field(default_factory=list, description="Validation errors")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings")
    test_results: Optional[Dict[str, Any]] = Field(
        None, description="Test calculation results"
    )
    suggestions: List[str] = Field(
        default_factory=list, description="Improvement suggestions"
    )


class ValidationResponse(BaseModel):
    """Response from formula validation."""

    success: bool = Field(..., description="Whether validation was successful")
    validation_result: Optional[ValidationResult] = Field(
        None, description="Validation results"
    )
    confidence: ConfidenceScore = Field(..., description="Validation confidence")
    processing_time: float = Field(..., description="Processing time in seconds")
    error_message: Optional[str] = Field(
        None, description="Error message if validation failed"
    )

    class Config:
        """Pydantic configuration."""

        use_enum_values = True


class PolicyVersion(BaseModel):
    """Policy version information."""

    version: int = Field(..., description="Version number")
    created_at: str = Field(..., description="Creation timestamp")
    changes: List[str] = Field(
        default_factory=list, description="Changes in this version"
    )
    author: Optional[str] = Field(None, description="Author of the version")
    status: str = Field(default="draft", description="Version status")


class TemplateVersion(BaseModel):
    """Template version information."""

    template_id: str = Field(..., description="Template identifier")
    version: int = Field(..., description="Version number")
    created_at: str = Field(..., description="Creation timestamp")
    changes: List[str] = Field(
        default_factory=list, description="Changes in this version"
    )
    is_active: bool = Field(default=True, description="Whether this version is active")
    usage_count: int = Field(
        default=0, description="Number of times this version was used"
    )
