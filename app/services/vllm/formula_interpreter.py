"""
Formula interpreter service using vLLM.

This module provides a high-level service for interpreting natural language
billing policies into structured formulas using the vLLM service.
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

from app.config.settings import get_llm_config
from app.database.connection import get_db_session
from app.models.client_policies import ClientPolicy
from app.models.interpreted_rules import InterpretedRule
from app.models.policy_templates import PolicyTemplate

from .client import VLLMClient
from .types import (
    FormulaType,
    InterpretationRequest,
    InterpretedFormula,
    ValidationStatus,
)

logger = logging.getLogger(__name__)


class FormulaInterpreter:
    """
    Service for interpreting natural language policies into structured formulas.

    This service provides high-level functionality for interpreting billing policies
    using the vLLM service and managing the results in the database.
    """

    def __init__(self, client: Optional[VLLMClient] = None) -> None:
        """
        Initialize formula interpreter.

        Args:
            client: vLLM client instance, creates new one if not provided
        """
        self.client = client or VLLMClient()
        self.config = get_llm_config()
        self.min_confidence = self.config["min_confidence_score"]
        self.validation_threshold = self.config["validation_threshold"]

    async def interpret_client_policy(
        self,
        client_id: str,
        policy_text: str,
        context: Optional[Dict[str, Any]] = None,
        expected_type: Optional[FormulaType] = None,
        template_id: Optional[str] = None,
    ) -> Tuple[bool, Optional[InterpretedFormula], str]:
        """
        Interpret a client's policy text into a structured formula.

        Args:
            client_id: Client identifier
            policy_text: Natural language policy text
            context: Additional context for interpretation
            expected_type: Expected formula type
            template_id: Template identifier if using template

        Returns:
            Tuple of (success, formula, message)
        """
        try:
            # Create interpretation request
            request = InterpretationRequest(
                policy_text=policy_text,
                context=context or {},
                expected_type=expected_type,
                client_id=client_id,
                template_id=template_id,
            )

            # Call vLLM service
            response = await self.client.interpret_formula(request)

            if not response.success:
                return False, None, response.error_message or "Interpretation failed"

            if not response.formula:
                return False, None, "No formula returned from interpretation"

            # Check confidence score
            if response.formula.confidence.score < self.min_confidence:
                return (
                    False,
                    None,
                    f"Confidence score too low: {response.formula.confidence.score}",
                )

            # Save to database
            await self._save_interpreted_rule(client_id, response.formula)

            return True, response.formula, "Interpretation successful"

        except Exception as e:
            logger.error(f"Error interpreting policy for client {client_id}: {e}")
            return False, None, f"Interpretation error: {str(e)}"

    async def interpret_with_template(
        self,
        client_id: str,
        policy_text: str,
        template_id: str,
        template_parameters: Optional[Dict[str, Any]] = None,
    ) -> Tuple[bool, Optional[InterpretedFormula], str]:
        """
        Interpret policy using a specific template.

        Args:
            client_id: Client identifier
            policy_text: Natural language policy text
            template_id: Template identifier to use
            template_parameters: Parameters to customize the template

        Returns:
            Tuple of (success, formula, message)
        """
        try:
            # Get template from database
            async with get_db_session() as session:
                template = PolicyTemplate.get_by_template_id(session, template_id)
                if not template:
                    return False, None, f"Template not found: {template_id}"

                # Prepare context with template
                context = {
                    "template": template.get_factors(),
                    "template_parameters": template_parameters or {},
                    "template_description": template.description,
                }

                # Determine expected type from template
                factors = template.get_factors()
                expected_type = FormulaType(factors.get("calculation_type", "custom"))

                return await self.interpret_client_policy(
                    client_id=client_id,
                    policy_text=policy_text,
                    context=context,
                    expected_type=expected_type,
                    template_id=template_id,
                )

        except Exception as e:
            logger.error(f"Error interpreting with template {template_id}: {e}")
            return False, None, f"Template interpretation error: {str(e)}"

    async def batch_interpret_policies(
        self, policies: List[Dict[str, Any]]
    ) -> List[Tuple[str, bool, Optional[InterpretedFormula], str]]:
        """
        Interpret multiple policies in batch.

        Args:
            policies: List of policy dictionaries with keys: client_id, policy_text, context, expected_type

        Returns:
            List of tuples: (client_id, success, formula, message)
        """
        results = []

        # Process policies concurrently
        tasks = []
        for policy in policies:
            task = self.interpret_client_policy(
                client_id=policy["client_id"],
                policy_text=policy["policy_text"],
                context=policy.get("context"),
                expected_type=policy.get("expected_type"),
            )
            tasks.append((policy["client_id"], task))

        # Wait for all tasks to complete
        for client_id, task in tasks:
            try:
                success, formula, message = await task
                results.append((client_id, success, formula, message))
            except Exception as e:
                logger.error(
                    f"Error in batch interpretation for client {client_id}: {e}"
                )
                results.append((client_id, False, None, f"Batch error: {str(e)}"))

        return results

    async def re_interpret_policy(
        self, client_id: str, policy_version: Optional[int] = None
    ) -> Tuple[bool, Optional[InterpretedFormula], str]:
        """
        Re-interpret an existing policy.

        Args:
            client_id: Client identifier
            policy_version: Policy version to re-interpret, uses latest if not specified

        Returns:
            Tuple of (success, formula, message)
        """
        try:
            async with get_db_session() as session:
                # Get client policy
                client_policy = (
                    session.query(ClientPolicy)
                    .filter(ClientPolicy.client_id == client_id)
                    .first()
                )

                if not client_policy:
                    return False, None, f"Client policy not found: {client_id}"

                # Get policy version
                if policy_version is None:
                    policy_version = client_policy.policy_version

                # Get the policy text for the specified version
                policy_text = client_policy.policy_text

                # Re-interpret
                return await self.interpret_client_policy(
                    client_id=client_id,
                    policy_text=policy_text,
                    context={"re_interpret": True, "original_version": policy_version},
                )

        except Exception as e:
            logger.error(f"Error re-interpreting policy for client {client_id}: {e}")
            return False, None, f"Re-interpretation error: {str(e)}"

    async def get_interpretation_history(
        self, client_id: str, limit: int = 10
    ) -> List[InterpretedRule]:
        """
        Get interpretation history for a client.

        Args:
            client_id: Client identifier
            limit: Maximum number of records to return

        Returns:
            List of interpreted rules
        """
        # TODO: Implement when database connection is available
        logger.warning("Database session not available, returning empty list")
        return []

    async def validate_interpretation(
        self,
        client_id: str,
        formula: InterpretedFormula,
        test_data: Optional[Dict[str, Any]] = None,
    ) -> Tuple[bool, str]:
        """
        Validate an interpreted formula.

        Args:
            client_id: Client identifier
            formula: Formula to validate
            test_data: Test data for validation

        Returns:
            Tuple of (is_valid, message)
        """
        try:
            from .validator import FormulaValidator

            validator = FormulaValidator(self.client)
            validation_response = await validator.validate_formula(
                client_id=client_id, formula=formula, test_data=test_data
            )

            if not validation_response.success:
                return False, validation_response.error_message or "Validation failed"

            if not validation_response.validation_result:
                return False, "No validation result returned"

            is_valid = validation_response.validation_result.is_valid

            # Update formula validation status
            if is_valid:
                formula.validation_status = ValidationStatus.VALIDATED
            else:
                formula.validation_status = ValidationStatus.FAILED

            # Update database
            await self._update_interpreted_rule(client_id, formula)

            return is_valid, "Validation completed"

        except Exception as e:
            logger.error(f"Error validating interpretation for client {client_id}: {e}")
            return False, f"Validation error: {str(e)}"

    async def _save_interpreted_rule(
        self, client_id: str, formula: InterpretedFormula
    ) -> None:
        """
        Save interpreted rule to database.

        Args:
            client_id: Client identifier
            formula: Interpreted formula to save
        """
        # TODO: Implement when database connection is available
        logger.warning(
            f"Database session not available, skipping save for client {client_id}"
        )
        pass

    async def _update_interpreted_rule(
        self, client_id: str, formula: InterpretedFormula
    ) -> None:
        """
        Update existing interpreted rule in database.

        Args:
            client_id: Client identifier
            formula: Updated formula
        """
        # TODO: Implement when database connection is available
        logger.warning(
            f"Database session not available, skipping update for client {client_id}"
        )
        pass

    async def get_low_confidence_interpretations(
        self, threshold: float = 0.7
    ) -> List[InterpretedRule]:
        """
        Get interpretations with low confidence scores.

        Args:
            threshold: Confidence threshold (default 0.7)

        Returns:
            List of interpreted rules with low confidence
        """
        # TODO: Implement when database connection is available
        logger.warning("Database session not available, returning empty list")
        return []

    async def get_pending_validations(self) -> List[InterpretedRule]:
        """
        Get interpretations pending validation.

        Returns:
            List of interpreted rules pending validation
        """
        # TODO: Implement when database connection is available
        logger.warning("Database session not available, returning empty list")
        return []
