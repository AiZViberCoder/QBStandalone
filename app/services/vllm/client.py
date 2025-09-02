"""
vLLM client for formula interpretation and policy parsing.

This module provides a client for communicating with the vLLM service
for natural language processing of billing policies and formulas.
"""

import asyncio
import logging
import time
from typing import Any, Dict, Optional

from httpx import AsyncClient, HTTPStatusError, TimeoutException

from app.config.settings import get_llm_config

from .types import (
    ConfidenceScore,
    FormulaType,
    InterpretationRequest,
    InterpretationResponse,
    PolicyParseRequest,
    PolicyParseResponse,
    ValidationRequest,
    ValidationResponse,
    ValidationStatus,
)

logger = logging.getLogger(__name__)


class VLLMClient:
    """
    Client for communicating with vLLM service.

    This client handles all communication with the vLLM service for
    formula interpretation, policy parsing, and validation.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        """
        Initialize vLLM client.

        Args:
            config: Configuration dictionary, uses default if not provided
        """
        self.config = config or get_llm_config()
        self.service_url = self.config["service_url"]
        self.api_key = self.config.get("api_key")
        self.timeout = self.config["timeout"]
        self.max_retries = self.config["max_retries"]
        self.vllm_model = self.config["vllm_model"]
        self.vllm_max_tokens = self.config["vllm_max_tokens"]
        self.vllm_temperature = self.config["vllm_temperature"]

        # HTTP client configuration
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if self.api_key:
            self.headers["Authorization"] = f"Bearer {self.api_key}"

    async def _make_request(
        self, endpoint: str, data: Dict[str, Any], timeout: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Make HTTP request to vLLM service.

        Args:
            endpoint: API endpoint to call
            data: Request data
            timeout: Request timeout in seconds

        Returns:
            Response data as dictionary

        Raises:
            TimeoutException: If request times out
            HTTPStatusError: If request fails with HTTP error
            Exception: For other errors
        """
        url = f"{self.service_url.rstrip('/')}/{endpoint.lstrip('/')}"
        timeout_seconds = timeout or self.timeout

        async with AsyncClient(timeout=timeout_seconds) as client:
            for attempt in range(self.max_retries):
                try:
                    logger.debug(f"Making request to {url} (attempt {attempt + 1})")

                    response = await client.post(url, json=data, headers=self.headers)

                    response.raise_for_status()
                    return response.json()

                except TimeoutException as e:
                    logger.warning(f"Request timeout on attempt {attempt + 1}: {e}")
                    if attempt == self.max_retries - 1:
                        raise
                    await asyncio.sleep(2**attempt)  # Exponential backoff

                except HTTPStatusError as e:
                    logger.error(f"HTTP error on attempt {attempt + 1}: {e}")
                    if attempt == self.max_retries - 1:
                        raise
                    await asyncio.sleep(2**attempt)

                except Exception as e:
                    logger.error(f"Unexpected error on attempt {attempt + 1}: {e}")
                    if attempt == self.max_retries - 1:
                        raise
                    await asyncio.sleep(2**attempt)

    async def interpret_formula(
        self, request: InterpretationRequest
    ) -> InterpretationResponse:
        """
        Interpret natural language policy into structured formula.

        Args:
            request: Interpretation request containing policy text and context

        Returns:
            Interpretation response with structured formula
        """
        start_time = time.time()

        try:
            # Prepare request data
            request_data = {
                "policy_text": request.policy_text,
                "context": request.context or {},
                "expected_type": request.expected_type.value
                if request.expected_type
                else None,
                "client_id": request.client_id,
                "template_id": request.template_id,
                "model": self.vllm_model,
                "max_tokens": self.vllm_max_tokens,
                "temperature": self.vllm_temperature,
            }

            # Make request to vLLM service
            response_data = await self._make_request("interpret", request_data)

            processing_time = time.time() - start_time

            # Parse response
            if response_data.get("success", False):
                formula_data = response_data.get("formula", {})

                # Create confidence score
                confidence_data = formula_data.get("confidence", {})
                confidence = ConfidenceScore(
                    score=confidence_data.get("score", 0.0),
                    factors=confidence_data.get("factors", []),
                    warnings=confidence_data.get("warnings", []),
                )

                # Create interpreted formula
                from .types import FormulaComponent, InterpretedFormula

                components = []
                for comp_data in formula_data.get("components", []):
                    component = FormulaComponent(
                        type=comp_data["type"],
                        value=comp_data["value"],
                        description=comp_data.get("description"),
                        validation_rules=comp_data.get("validation_rules"),
                    )
                    components.append(component)

                formula = InterpretedFormula(
                    formula_type=FormulaType(formula_data["formula_type"]),
                    components=components,
                    calculation_logic=formula_data["calculation_logic"],
                    natural_language=formula_data["natural_language"],
                    confidence=confidence,
                    validation_status=ValidationStatus(
                        formula_data.get("validation_status", "pending")
                    ),
                )

                return InterpretationResponse(
                    success=True,
                    formula=formula,
                    processing_time=processing_time,
                    model_used=self.vllm_model,
                    tokens_used=response_data.get("tokens_used"),
                )
            else:
                return InterpretationResponse(
                    success=False,
                    error_message=response_data.get("error", "Unknown error"),
                    processing_time=processing_time,
                    model_used=self.vllm_model,
                )

        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"Error interpreting formula: {e}")

            return InterpretationResponse(
                success=False,
                error_message=str(e),
                processing_time=processing_time,
                model_used=self.vllm_model,
            )

    async def parse_policy(self, request: PolicyParseRequest) -> PolicyParseResponse:
        """
        Parse natural language policy into structured rules.

        Args:
            request: Policy parse request containing policy text and context

        Returns:
            Policy parse response with structured rules
        """
        start_time = time.time()

        try:
            # Prepare request data
            request_data = {
                "policy_text": request.policy_text,
                "policy_type": request.policy_type.value
                if request.policy_type
                else None,
                "client_context": request.client_context or {},
                "include_templates": request.include_templates,
                "validation_level": request.validation_level,
                "model": self.vllm_model,
                "max_tokens": self.vllm_max_tokens,
                "temperature": self.vllm_temperature,
            }

            # Make request to vLLM service
            response_data = await self._make_request("parse", request_data)

            processing_time = time.time() - start_time

            # Parse response
            if response_data.get("success", False):
                # Create confidence score
                confidence_data = response_data.get("confidence", {})
                confidence = ConfidenceScore(
                    score=confidence_data.get("score", 0.0),
                    factors=confidence_data.get("factors", []),
                    warnings=confidence_data.get("warnings", []),
                )

                # Create suggested templates
                from .types import PolicyTemplate

                suggested_templates = []
                for template_data in response_data.get("suggested_templates", []):
                    template = PolicyTemplate(
                        template_id=template_data["template_id"],
                        name=template_data["name"],
                        description=template_data["description"],
                        category=template_data["category"],
                        confidence=template_data["confidence"],
                        factors=template_data["factors"],
                    )
                    suggested_templates.append(template)

                return PolicyParseResponse(
                    success=True,
                    parsed_rules=response_data.get("parsed_rules", {}),
                    suggested_templates=suggested_templates,
                    confidence=confidence,
                    warnings=response_data.get("warnings", []),
                    processing_time=processing_time,
                )
            else:
                return PolicyParseResponse(
                    success=False,
                    error_message=response_data.get("error", "Unknown error"),
                    confidence=ConfidenceScore(score=0.0),
                    processing_time=processing_time,
                )

        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"Error parsing policy: {e}")

            return PolicyParseResponse(
                success=False,
                error_message=str(e),
                confidence=ConfidenceScore(score=0.0),
                processing_time=processing_time,
            )

    async def validate_formula(self, request: ValidationRequest) -> ValidationResponse:
        """
        Validate interpreted formula with test data.

        Args:
            request: Validation request containing formula and test data

        Returns:
            Validation response with validation results
        """
        start_time = time.time()

        try:
            # Prepare request data
            request_data = {
                "formula": request.formula.dict(),
                "test_data": request.test_data or {},
                "validation_rules": request.validation_rules or {},
                "client_context": request.client_context or {},
                "model": self.vllm_model,
                "max_tokens": self.vllm_max_tokens,
                "temperature": self.vllm_temperature,
            }

            # Make request to vLLM service
            response_data = await self._make_request("validate", request_data)

            processing_time = time.time() - start_time

            # Parse response
            if response_data.get("success", False):
                # Create confidence score
                confidence_data = response_data.get("confidence", {})
                confidence = ConfidenceScore(
                    score=confidence_data.get("score", 0.0),
                    factors=confidence_data.get("factors", []),
                    warnings=confidence_data.get("warnings", []),
                )

                # Create validation result
                from .types import ValidationResult

                validation_data = response_data.get("validation_result", {})
                validation_result = ValidationResult(
                    is_valid=validation_data.get("is_valid", False),
                    errors=validation_data.get("errors", []),
                    warnings=validation_data.get("warnings", []),
                    test_results=validation_data.get("test_results"),
                    suggestions=validation_data.get("suggestions", []),
                )

                return ValidationResponse(
                    success=True,
                    validation_result=validation_result,
                    confidence=confidence,
                    processing_time=processing_time,
                )
            else:
                return ValidationResponse(
                    success=False,
                    error_message=response_data.get("error", "Unknown error"),
                    confidence=ConfidenceScore(score=0.0),
                    processing_time=processing_time,
                )

        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"Error validating formula: {e}")

            return ValidationResponse(
                success=False,
                error_message=str(e),
                confidence=ConfidenceScore(score=0.0),
                processing_time=processing_time,
            )

    async def health_check(self) -> Dict[str, Any]:
        """
        Check health of vLLM service.

        Returns:
            Health check response
        """
        try:
            response_data = await self._make_request("health", {})
            return {
                "status": "healthy"
                if response_data.get("status") == "ok"
                else "unhealthy",
                "model": response_data.get("model"),
                "version": response_data.get("version"),
                "uptime": response_data.get("uptime"),
            }
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {"status": "unhealthy", "error": str(e)}

    def get_config(self) -> Dict[str, Any]:
        """
        Get current client configuration.

        Returns:
            Configuration dictionary
        """
        return {
            "service_url": self.service_url,
            "timeout": self.timeout,
            "max_retries": self.max_retries,
            "vllm_model": self.vllm_model,
            "vllm_max_tokens": self.vllm_max_tokens,
            "vllm_temperature": self.vllm_temperature,
        }
