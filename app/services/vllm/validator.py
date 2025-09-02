"""
Formula validator service with confidence scoring.

This module provides a service for validating interpreted formulas
and calculating confidence scores for the validation results.
"""

import logging
import math
from typing import Any, Dict, List, Optional, Tuple

from app.config.settings import get_llm_config
from app.database.connection import get_db_session
from app.models.interpreted_rules import InterpretedRule

from .client import VLLMClient
from .types import (
    ConfidenceScore,
    FormulaType,
    InterpretedFormula,
    ValidationRequest,
    ValidationResponse,
    ValidationResult,
)

logger = logging.getLogger(__name__)


class FormulaValidator:
    """
    Service for validating interpreted formulas and calculating confidence scores.

    This service provides comprehensive validation of interpreted formulas
    including syntax validation, logical validation, and test calculations.
    """

    def __init__(self, client: Optional[VLLMClient] = None) -> None:
        """
        Initialize formula validator.

        Args:
            client: vLLM client instance, creates new one if not provided
        """
        self.client = client or VLLMClient()
        self.config = get_llm_config()
        self.validation_threshold = self.config["validation_threshold"]

    async def validate_formula(
        self,
        client_id: str,
        formula: InterpretedFormula,
        test_data: Optional[Dict[str, Any]] = None,
        validation_rules: Optional[Dict[str, Any]] = None,
    ) -> ValidationResponse:
        """
        Validate an interpreted formula with comprehensive checks.

        Args:
            client_id: Client identifier
            formula: Formula to validate
            test_data: Test data for validation
            validation_rules: Custom validation rules

        Returns:
            Validation response with results and confidence score
        """
        try:
            # Create validation request
            request = ValidationRequest(
                formula=formula,
                test_data=test_data or {},
                validation_rules=validation_rules or {},
                client_context={"client_id": client_id},
            )

            # Call vLLM service for AI-based validation
            response = await self.client.validate_formula(request)

            if not response.success:
                return response

            # Perform additional local validations
            local_validation = await self._perform_local_validation(formula, test_data)

            # Combine AI and local validation results
            combined_result = await self._combine_validation_results(
                response.validation_result, local_validation
            )

            # Calculate combined confidence score
            combined_confidence = await self._calculate_combined_confidence(
                response.confidence, local_validation["confidence"]
            )

            # Create final validation response
            final_response = ValidationResponse(
                success=True,
                validation_result=combined_result,
                confidence=combined_confidence,
                processing_time=response.processing_time,
            )

            return final_response

        except Exception as e:
            logger.error(f"Error validating formula for client {client_id}: {e}")
            return ValidationResponse(
                success=False,
                error_message=str(e),
                confidence=ConfidenceScore(score=0.0),
                processing_time=0.0,
            )

    async def validate_formula_by_id(
        self, client_id: str, policy_version: Optional[int] = None
    ) -> ValidationResponse:
        """
        Validate formula by retrieving it from database.

        Args:
            client_id: Client identifier
            policy_version: Policy version, uses latest if not specified

        Returns:
            Validation response
        """
        try:
            # Get interpreted rule from database
            async with get_db_session() as session:
                if policy_version is None:
                    rule = InterpretedRule.get_latest_for_client(session, client_id)
                else:
                    rules = InterpretedRule.get_rules_by_policy_version(
                        session, client_id, policy_version
                    )
                    rule = rules[0] if rules else None

                if not rule:
                    return ValidationResponse(
                        success=False,
                        error_message=f"No interpreted rule found for client {client_id}",
                        confidence=ConfidenceScore(score=0.0),
                        processing_time=0.0,
                    )

                # Convert to InterpretedFormula
                formula_data = rule.get_parsed_rules()
                formula = InterpretedFormula(**formula_data)

                # Generate test data
                test_data = await self._generate_test_data(formula)

                return await self.validate_formula(client_id, formula, test_data)

        except Exception as e:
            logger.error(f"Error validating formula by ID for client {client_id}: {e}")
            return ValidationResponse(
                success=False,
                error_message=str(e),
                confidence=ConfidenceScore(score=0.0),
                processing_time=0.0,
            )

    async def batch_validate_formulas(
        self, formulas: List[Tuple[str, InterpretedFormula]]
    ) -> List[Tuple[str, ValidationResponse]]:
        """
        Validate multiple formulas in batch.

        Args:
            formulas: List of tuples (client_id, formula)

        Returns:
            List of tuples (client_id, validation_response)
        """
        results = []

        # Process formulas concurrently
        tasks = []
        for client_id, formula in formulas:
            task = self.validate_formula(client_id, formula)
            tasks.append((client_id, task))

        # Wait for all tasks to complete
        for client_id, task in tasks:
            try:
                response = await task
                results.append((client_id, response))
            except Exception as e:
                logger.error(f"Error in batch validation for client {client_id}: {e}")
                error_response = ValidationResponse(
                    success=False,
                    error_message=str(e),
                    confidence=ConfidenceScore(score=0.0),
                    processing_time=0.0,
                )
                results.append((client_id, error_response))

        return results

    async def _perform_local_validation(
        self, formula: InterpretedFormula, test_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Perform local validation checks on the formula.

        Args:
            formula: Formula to validate
            test_data: Test data for validation

        Returns:
            Local validation results
        """
        errors = []
        warnings = []
        suggestions = []
        confidence_factors = []

        try:
            # Validate formula structure
            structure_validation = await self._validate_formula_structure(formula)
            errors.extend(structure_validation["errors"])
            warnings.extend(structure_validation["warnings"])
            confidence_factors.extend(structure_validation["confidence_factors"])

            # Validate calculation logic
            logic_validation = await self._validate_calculation_logic(formula)
            errors.extend(logic_validation["errors"])
            warnings.extend(logic_validation["warnings"])
            confidence_factors.extend(logic_validation["confidence_factors"])

            # Validate components
            component_validation = await self._validate_formula_components(formula)
            errors.extend(component_validation["errors"])
            warnings.extend(component_validation["warnings"])
            confidence_factors.extend(component_validation["confidence_factors"])

            # Test calculations if test data provided
            if test_data:
                test_validation = await self._validate_test_calculations(
                    formula, test_data
                )
                errors.extend(test_validation["errors"])
                warnings.extend(test_validation["warnings"])
                confidence_factors.extend(test_validation["confidence_factors"])

            # Generate suggestions
            suggestions = await self._generate_validation_suggestions(
                formula, errors, warnings
            )

            # Calculate local confidence score
            local_confidence = await self._calculate_local_confidence(
                confidence_factors, errors, warnings
            )

            return {
                "is_valid": len(errors) == 0,
                "errors": errors,
                "warnings": warnings,
                "suggestions": suggestions,
                "confidence": local_confidence,
                "confidence_factors": confidence_factors,
            }

        except Exception as e:
            logger.error(f"Error in local validation: {e}")
            return {
                "is_valid": False,
                "errors": [f"Local validation error: {str(e)}"],
                "warnings": [],
                "suggestions": [],
                "confidence": ConfidenceScore(score=0.0),
                "confidence_factors": [],
            }

    async def _validate_formula_structure(
        self, formula: InterpretedFormula
    ) -> Dict[str, Any]:
        """
        Validate formula structure and basic requirements.

        Args:
            formula: Formula to validate

        Returns:
            Structure validation results
        """
        errors = []
        warnings = []
        confidence_factors = []

        # Check formula type
        if not formula.formula_type:
            errors.append("Formula type is required")
        else:
            confidence_factors.append("Valid formula type")

        # Check components
        if not formula.components:
            errors.append("Formula must have at least one component")
        else:
            confidence_factors.append(
                f"Formula has {len(formula.components)} components"
            )

        # Check calculation logic
        if not formula.calculation_logic:
            errors.append("Calculation logic is required")
        else:
            confidence_factors.append("Calculation logic present")

        # Check natural language description
        if not formula.natural_language or len(formula.natural_language.strip()) < 10:
            warnings.append("Natural language description should be more detailed")
        else:
            confidence_factors.append("Detailed natural language description")

        return {
            "errors": errors,
            "warnings": warnings,
            "confidence_factors": confidence_factors,
        }

    async def _validate_calculation_logic(
        self, formula: InterpretedFormula
    ) -> Dict[str, Any]:
        """
        Validate calculation logic for consistency and correctness.

        Args:
            formula: Formula to validate

        Returns:
            Logic validation results
        """
        errors = []
        warnings = []
        confidence_factors = []

        logic = formula.calculation_logic

        # Check for required logic fields
        required_fields = ["type", "expression"]
        for field in required_fields:
            if field not in logic:
                errors.append(f"Calculation logic missing required field: {field}")

        if errors:
            return {
                "errors": errors,
                "warnings": warnings,
                "confidence_factors": confidence_factors,
            }

        # Validate logic type
        valid_logic_types = ["arithmetic", "conditional", "function", "hybrid"]
        logic_type = logic.get("type")
        if logic_type not in valid_logic_types:
            errors.append(f"Invalid logic type: {logic_type}")
        else:
            confidence_factors.append(f"Valid logic type: {logic_type}")

        # Validate expression
        expression = logic.get("expression")
        if not expression:
            errors.append("Calculation expression is required")
        else:
            # Basic expression validation
            if isinstance(expression, str):
                if len(expression.strip()) < 3:
                    errors.append("Calculation expression too short")
                else:
                    confidence_factors.append("Valid expression format")
            elif isinstance(expression, dict):
                confidence_factors.append("Structured expression format")
            else:
                errors.append("Invalid expression format")

        # Validate variables if present
        variables = logic.get("variables", {})
        if variables:
            for var_name, var_def in variables.items():
                if not isinstance(var_def, dict):
                    errors.append(f"Invalid variable definition for {var_name}")
                elif "type" not in var_def:
                    errors.append(f"Variable {var_name} missing type definition")
                else:
                    confidence_factors.append(f"Valid variable: {var_name}")

        return {
            "errors": errors,
            "warnings": warnings,
            "confidence_factors": confidence_factors,
        }

    async def _validate_formula_components(
        self, formula: InterpretedFormula
    ) -> Dict[str, Any]:
        """
        Validate individual formula components.

        Args:
            formula: Formula to validate

        Returns:
            Component validation results
        """
        errors = []
        warnings = []
        confidence_factors = []

        for i, component in enumerate(formula.components):
            # Validate component type
            if not component.type:
                errors.append(f"Component {i} missing type")
            else:
                confidence_factors.append(
                    f"Component {i} has valid type: {component.type}"
                )

            # Validate component value
            if component.value is None:
                errors.append(f"Component {i} missing value")
            else:
                # Type-specific validation
                if component.type == "amount":
                    if not isinstance(component.value, (int, float, str)):
                        errors.append(f"Component {i} amount must be numeric")
                    else:
                        try:
                            float(component.value)
                            confidence_factors.append(f"Component {i} has valid amount")
                        except ValueError:
                            errors.append(f"Component {i} amount is not a valid number")

                elif component.type == "percentage":
                    if not isinstance(component.value, (int, float, str)):
                        errors.append(f"Component {i} percentage must be numeric")
                    else:
                        try:
                            pct = float(component.value)
                            if pct < 0 or pct > 100:
                                warnings.append(
                                    f"Component {i} percentage should be between 0 and 100"
                                )
                            else:
                                confidence_factors.append(
                                    f"Component {i} has valid percentage"
                                )
                        except ValueError:
                            errors.append(
                                f"Component {i} percentage is not a valid number"
                            )

                elif component.type == "condition":
                    if not isinstance(component.value, dict):
                        errors.append(f"Component {i} condition must be a dictionary")
                    else:
                        confidence_factors.append(
                            f"Component {i} has valid condition structure"
                        )

            # Validate description if present
            if component.description:
                if len(component.description.strip()) < 5:
                    warnings.append(
                        f"Component {i} description should be more detailed"
                    )
                else:
                    confidence_factors.append(f"Component {i} has detailed description")

        return {
            "errors": errors,
            "warnings": warnings,
            "confidence_factors": confidence_factors,
        }

    async def _validate_test_calculations(
        self, formula: InterpretedFormula, test_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Validate formula with test calculations.

        Args:
            formula: Formula to validate
            test_data: Test data for calculations

        Returns:
            Test validation results
        """
        errors = []
        warnings = []
        confidence_factors = []

        try:
            # Perform test calculations
            test_results = await self._perform_test_calculations(formula, test_data)

            # Validate results
            for test_name, result in test_results.items():
                if result.get("error"):
                    errors.append(f"Test {test_name} failed: {result['error']}")
                else:
                    calculated_value = result.get("calculated_value")
                    expected_value = result.get("expected_value")

                    if calculated_value is not None and expected_value is not None:
                        # Check if results are within acceptable range
                        tolerance = result.get(
                            "tolerance", 0.01
                        )  # 1% default tolerance
                        diff = abs(calculated_value - expected_value)
                        max_diff = abs(expected_value) * tolerance

                        if diff > max_diff:
                            warnings.append(
                                f"Test {test_name}: calculated {calculated_value}, "
                                f"expected {expected_value} (diff: {diff:.4f})"
                            )
                        else:
                            confidence_factors.append(
                                f"Test {test_name} passed within tolerance"
                            )
                    else:
                        confidence_factors.append(
                            f"Test {test_name} executed successfully"
                        )

        except Exception as e:
            errors.append(f"Test calculation error: {str(e)}")

        return {
            "errors": errors,
            "warnings": warnings,
            "confidence_factors": confidence_factors,
        }

    async def _perform_test_calculations(
        self, formula: InterpretedFormula, test_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Perform test calculations using the formula.

        Args:
            formula: Formula to test
            test_data: Test data

        Returns:
            Test calculation results
        """
        results = {}

        try:
            # Extract test cases
            test_cases = test_data.get("test_cases", [])

            for i, test_case in enumerate(test_cases):
                test_name = test_case.get("name", f"test_{i}")

                try:
                    # Extract input values
                    inputs = test_case.get("inputs", {})

                    # Apply formula calculation
                    calculated_value = await self._apply_formula_calculation(
                        formula, inputs
                    )

                    # Get expected result
                    expected_value = test_case.get("expected_result")
                    tolerance = test_case.get("tolerance", 0.01)

                    results[test_name] = {
                        "calculated_value": calculated_value,
                        "expected_value": expected_value,
                        "tolerance": tolerance,
                        "inputs": inputs,
                    }

                except Exception as e:
                    results[test_name] = {
                        "error": str(e),
                        "inputs": test_case.get("inputs", {}),
                    }

        except Exception as e:
            results["general_error"] = {"error": str(e)}

        return results

    async def _apply_formula_calculation(
        self, formula: InterpretedFormula, inputs: Dict[str, Any]
    ) -> float:
        """
        Apply formula calculation with given inputs.

        Args:
            formula: Formula to apply
            inputs: Input values

        Returns:
            Calculated result
        """
        try:
            logic = formula.calculation_logic
            expression = logic.get("expression", "")

            # Simple arithmetic expression evaluation
            if isinstance(expression, str):
                # Replace variables with input values
                for var_name, var_value in inputs.items():
                    expression = expression.replace(f"${var_name}", str(var_value))

                # Basic arithmetic evaluation (simplified)
                # In a real implementation, you'd use a proper expression evaluator
                result = eval(expression, {"__builtins__": {}}, {"math": math})
                return float(result)

            elif isinstance(expression, dict):
                # Handle structured expressions
                return await self._evaluate_structured_expression(expression, inputs)

            else:
                raise ValueError("Invalid expression format")

        except Exception as e:
            raise ValueError(f"Calculation error: {str(e)}") from e

    async def _evaluate_structured_expression(
        self, expression: Dict[str, Any], inputs: Dict[str, Any]
    ) -> float:
        """
        Evaluate structured expression.

        Args:
            expression: Structured expression
            inputs: Input values

        Returns:
            Calculated result
        """
        # This is a simplified implementation
        # In a real system, you'd have a more sophisticated expression evaluator

        expr_type = expression.get("type", "arithmetic")

        if expr_type == "arithmetic":
            operation = expression.get("operation", "add")
            operands = expression.get("operands", [])

            # Get operand values
            values = []
            for operand in operands:
                if isinstance(operand, str) and operand.startswith("$"):
                    var_name = operand[1:]
                    values.append(inputs.get(var_name, 0))
                else:
                    values.append(float(operand))

            # Perform operation
            if operation == "add":
                return sum(values)
            elif operation == "multiply":
                result = 1
                for value in values:
                    result *= value
                return result
            elif operation == "subtract":
                return values[0] - sum(values[1:]) if len(values) > 1 else -values[0]
            elif operation == "divide":
                if len(values) < 2:
                    raise ValueError("Division requires at least 2 operands")
                result = values[0]
                for value in values[1:]:
                    if value == 0:
                        raise ValueError("Division by zero")
                    result /= value
                return result
            else:
                raise ValueError(f"Unsupported operation: {operation}")

        else:
            raise ValueError(f"Unsupported expression type: {expr_type}")

    async def _generate_validation_suggestions(
        self, formula: InterpretedFormula, errors: List[str], warnings: List[str]
    ) -> List[str]:
        """
        Generate suggestions for improving the formula.

        Args:
            formula: Formula to analyze
            errors: Validation errors
            warnings: Validation warnings

        Returns:
            List of improvement suggestions
        """
        suggestions = []

        # Suggestions based on errors
        for error in errors:
            if "missing type" in error:
                suggestions.append("Add type information to all formula components")
            elif "missing value" in error:
                suggestions.append("Ensure all components have valid values")
            elif "invalid expression" in error:
                suggestions.append("Review and fix calculation expression syntax")

        # Suggestions based on warnings
        for warning in warnings:
            if "description should be more detailed" in warning:
                suggestions.append(
                    "Provide more detailed descriptions for better clarity"
                )
            elif "percentage should be between 0 and 100" in warning:
                suggestions.append("Verify percentage values are within expected range")

        # General suggestions based on formula type
        if formula.formula_type == FormulaType.TIERED_PRICING:
            suggestions.append(
                "Consider adding minimum and maximum thresholds for tiers"
            )
        elif formula.formula_type == FormulaType.PERCENTAGE_BASED:
            suggestions.append("Consider adding minimum and maximum percentage limits")
        elif formula.formula_type == FormulaType.HYBRID:
            suggestions.append(
                "Ensure hybrid formula clearly defines when each component applies"
            )

        # Suggestions based on confidence score
        if formula.confidence.score < 0.7:
            suggestions.append(
                "Consider reviewing the natural language description for clarity"
            )
            suggestions.append("Add more specific examples or edge cases")

        return list(set(suggestions))  # Remove duplicates

    async def _calculate_local_confidence(
        self, confidence_factors: List[str], errors: List[str], warnings: List[str]
    ) -> ConfidenceScore:
        """
        Calculate local confidence score based on validation results.

        Args:
            confidence_factors: Positive factors
            errors: Validation errors
            warnings: Validation warnings

        Returns:
            Confidence score
        """
        # Base confidence
        base_score = 0.5

        # Positive factors
        factor_score = min(len(confidence_factors) * 0.1, 0.3)

        # Error penalties
        error_penalty = min(len(errors) * 0.2, 0.5)

        # Warning penalties
        warning_penalty = min(len(warnings) * 0.05, 0.2)

        # Calculate final score
        final_score = max(
            0.0, min(1.0, base_score + factor_score - error_penalty - warning_penalty)
        )

        # Generate factors and warnings
        factors = confidence_factors.copy()
        warnings_list = warnings.copy()

        if final_score < 0.5:
            warnings_list.append("Low confidence due to validation issues")

        return ConfidenceScore(
            score=final_score, factors=factors, warnings=warnings_list
        )

    async def _combine_validation_results(
        self, ai_result: ValidationResult, local_result: Dict[str, Any]
    ) -> ValidationResult:
        """
        Combine AI and local validation results.

        Args:
            ai_result: AI validation result
            local_result: Local validation result

        Returns:
            Combined validation result
        """
        # Combine errors
        combined_errors = ai_result.errors.copy()
        combined_errors.extend(local_result.get("errors", []))

        # Combine warnings
        combined_warnings = ai_result.warnings.copy()
        combined_warnings.extend(local_result.get("warnings", []))

        # Combine suggestions
        combined_suggestions = ai_result.suggestions.copy()
        combined_suggestions.extend(local_result.get("suggestions", []))

        # Determine overall validity
        is_valid = ai_result.is_valid and local_result.get("is_valid", True)

        # Combine test results
        combined_test_results = ai_result.test_results or {}
        if local_result.get("test_results"):
            combined_test_results.update(local_result["test_results"])

        return ValidationResult(
            is_valid=is_valid,
            errors=combined_errors,
            warnings=combined_warnings,
            test_results=combined_test_results,
            suggestions=combined_suggestions,
        )

    async def _calculate_combined_confidence(
        self, ai_confidence: ConfidenceScore, local_confidence: ConfidenceScore
    ) -> ConfidenceScore:
        """
        Calculate combined confidence score from AI and local validation.

        Args:
            ai_confidence: AI confidence score
            local_confidence: Local confidence score

        Returns:
            Combined confidence score
        """
        # Weighted average (AI gets more weight)
        ai_weight = 0.7
        local_weight = 0.3

        combined_score = (ai_confidence.score * ai_weight) + (
            local_confidence.score * local_weight
        )

        # Combine factors and warnings
        combined_factors = ai_confidence.factors.copy()
        combined_factors.extend(local_confidence.factors)

        combined_warnings = ai_confidence.warnings.copy()
        combined_warnings.extend(local_confidence.warnings)

        return ConfidenceScore(
            score=combined_score, factors=combined_factors, warnings=combined_warnings
        )

    async def _generate_test_data(self, formula: InterpretedFormula) -> Dict[str, Any]:
        """
        Generate test data for formula validation.

        Args:
            formula: Formula to generate test data for

        Returns:
            Generated test data
        """
        test_cases = []

        try:
            # Generate basic test cases based on formula type
            if formula.formula_type == FormulaType.FIXED_CHARGE:
                test_cases = [
                    {
                        "name": "basic_fixed_charge",
                        "inputs": {"base_amount": 100},
                        "expected_result": 100,
                        "tolerance": 0.01,
                    }
                ]

            elif formula.formula_type == FormulaType.PERCENTAGE_BASED:
                test_cases = [
                    {
                        "name": "basic_percentage",
                        "inputs": {"amount": 1000, "percentage": 10},
                        "expected_result": 100,
                        "tolerance": 0.01,
                    },
                    {
                        "name": "zero_amount",
                        "inputs": {"amount": 0, "percentage": 10},
                        "expected_result": 0,
                        "tolerance": 0.01,
                    },
                ]

            elif formula.formula_type == FormulaType.TIERED_PRICING:
                test_cases = [
                    {
                        "name": "tier_1",
                        "inputs": {"amount": 500},
                        "expected_result": 50,
                        "tolerance": 0.01,
                    },
                    {
                        "name": "tier_2",
                        "inputs": {"amount": 1500},
                        "expected_result": 150,
                        "tolerance": 0.01,
                    },
                ]

            else:
                # Generic test case
                test_cases = [
                    {
                        "name": "generic_test",
                        "inputs": {"amount": 100},
                        "expected_result": None,  # Will be calculated
                        "tolerance": 0.01,
                    }
                ]

        except Exception as e:
            logger.warning(f"Error generating test data: {e}")
            test_cases = []

        return {"test_cases": test_cases, "formula_type": formula.formula_type.value}
