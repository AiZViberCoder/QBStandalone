"""
Policy parser service for natural language billing rules.

This module provides a service for parsing natural language billing policies
into structured rules using the vLLM service.
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

from app.config.settings import get_llm_config
from app.database.connection import get_db_session
from app.models.client_policies import ClientPolicy
from app.models.policy_templates import PolicyTemplate

from .client import VLLMClient
from .types import PolicyParseRequest, PolicyType
from .types import PolicyTemplate as PolicyTemplateType

logger = logging.getLogger(__name__)


class PolicyParser:
    """
    Service for parsing natural language billing policies into structured rules.

    This service provides functionality for parsing billing policies using the vLLM
    service and suggesting appropriate templates.
    """

    def __init__(self, client: Optional[VLLMClient] = None) -> None:
        """
        Initialize policy parser.

        Args:
            client: vLLM client instance, creates new one if not provided
        """
        self.client = client or VLLMClient()
        self.config = get_llm_config()
        self.min_confidence = self.config["min_confidence_score"]

    async def parse_policy_text(
        self,
        policy_text: str,
        policy_type: Optional[PolicyType] = None,
        client_context: Optional[Dict[str, Any]] = None,
        include_templates: bool = True,
        validation_level: str = "standard",
    ) -> Tuple[bool, Optional[Dict[str, Any]], List[PolicyTemplateType], str]:
        """
        Parse natural language policy text into structured rules.

        Args:
            policy_text: Natural language policy text
            policy_type: Expected policy type
            client_context: Client-specific context
            include_templates: Whether to include template suggestions
            validation_level: Validation level (basic, standard, strict)

        Returns:
            Tuple of (success, parsed_rules, suggested_templates, message)
        """
        try:
            # Create parse request
            request = PolicyParseRequest(
                policy_text=policy_text,
                policy_type=policy_type,
                client_context=client_context or {},
                include_templates=include_templates,
                validation_level=validation_level,
            )

            # Call vLLM service
            response = await self.client.parse_policy(request)

            if not response.success:
                return False, None, [], response.error_message or "Parsing failed"

            # Check confidence score
            if response.confidence.score < self.min_confidence:
                return (
                    False,
                    None,
                    [],
                    f"Confidence score too low: {response.confidence.score}",
                )

            return (
                True,
                response.parsed_rules,
                response.suggested_templates,
                "Parsing successful",
            )

        except Exception as e:
            logger.error(f"Error parsing policy text: {e}")
            return False, None, [], f"Parsing error: {str(e)}"

    async def parse_client_policy(
        self,
        client_id: str,
        policy_text: Optional[str] = None,
        policy_type: Optional[PolicyType] = None,
        include_templates: bool = True,
    ) -> Tuple[bool, Optional[Dict[str, Any]], List[PolicyTemplateType], str]:
        """
        Parse a client's policy with context.

        Args:
            client_id: Client identifier
            policy_text: Policy text, uses client's current policy if not provided
            policy_type: Expected policy type
            include_templates: Whether to include template suggestions

        Returns:
            Tuple of (success, parsed_rules, suggested_templates, message)
        """
        try:
            # Get client context
            client_context = await self._get_client_context(client_id)

            # Get policy text if not provided
            if policy_text is None:
                policy_text = await self._get_client_policy_text(client_id)
                if not policy_text:
                    return False, None, [], f"Client policy not found: {client_id}"

            return await self.parse_policy_text(
                policy_text=policy_text,
                policy_type=policy_type,
                client_context=client_context,
                include_templates=include_templates,
            )

        except Exception as e:
            logger.error(f"Error parsing client policy for {client_id}: {e}")
            return False, None, [], f"Client policy parsing error: {str(e)}"

    async def suggest_templates(
        self, policy_text: str, category: Optional[str] = None, limit: int = 5
    ) -> List[PolicyTemplateType]:
        """
        Suggest policy templates based on policy text.

        Args:
            policy_text: Policy text to match against templates
            category: Optional category filter
            limit: Maximum number of suggestions

        Returns:
            List of suggested templates with confidence scores
        """
        try:
            # Parse policy to get template suggestions
            success, _, suggested_templates, _ = await self.parse_policy_text(
                policy_text=policy_text, include_templates=True
            )

            if not success:
                return []

            # Filter by category if specified
            if category:
                suggested_templates = [
                    template
                    for template in suggested_templates
                    if template.category == category
                ]

            # Sort by confidence and limit results
            suggested_templates.sort(key=lambda x: x.confidence, reverse=True)
            return suggested_templates[:limit]

        except Exception as e:
            logger.error(f"Error suggesting templates: {e}")
            return []

    async def batch_parse_policies(
        self, policies: List[Dict[str, Any]]
    ) -> List[
        Tuple[str, bool, Optional[Dict[str, Any]], List[PolicyTemplateType], str]
    ]:
        """
        Parse multiple policies in batch.

        Args:
            policies: List of policy dictionaries with keys: client_id, policy_text, policy_type

        Returns:
            List of tuples: (client_id, success, parsed_rules, suggested_templates, message)
        """
        results = []

        # Process policies concurrently
        tasks = []
        for policy in policies:
            task = self.parse_client_policy(
                client_id=policy["client_id"],
                policy_text=policy.get("policy_text"),
                policy_type=policy.get("policy_type"),
                include_templates=policy.get("include_templates", True),
            )
            tasks.append((policy["client_id"], task))

        # Wait for all tasks to complete
        for client_id, task in tasks:
            try:
                success, parsed_rules, suggested_templates, message = await task
                results.append(
                    (client_id, success, parsed_rules, suggested_templates, message)
                )
            except Exception as e:
                logger.error(f"Error in batch parsing for client {client_id}: {e}")
                results.append((client_id, False, None, [], f"Batch error: {str(e)}"))

        return results

    async def validate_parsed_rules(
        self, parsed_rules: Dict[str, Any], policy_type: Optional[PolicyType] = None
    ) -> Tuple[bool, List[str], List[str]]:
        """
        Validate parsed rules for consistency and completeness.

        Args:
            parsed_rules: Parsed rules to validate
            policy_type: Expected policy type for validation

        Returns:
            Tuple of (is_valid, errors, warnings)
        """
        try:
            errors = []
            warnings = []

            # Basic structure validation
            if not isinstance(parsed_rules, dict):
                errors.append("Parsed rules must be a dictionary")
                return False, errors, warnings

            # Check for required fields
            required_fields = ["calculation_type", "rules"]
            for field in required_fields:
                if field not in parsed_rules:
                    errors.append(f"Missing required field: {field}")

            if errors:
                return False, errors, warnings

            # Validate calculation type
            valid_calculation_types = [
                "fixed_charge",
                "per_transaction",
                "percentage_based",
                "tiered_pricing",
                "discount",
                "hybrid",
                "custom",
            ]

            calculation_type = parsed_rules.get("calculation_type")
            if calculation_type not in valid_calculation_types:
                errors.append(f"Invalid calculation type: {calculation_type}")

            # Validate rules structure
            rules = parsed_rules.get("rules", [])
            if not isinstance(rules, list):
                errors.append("Rules must be a list")
            else:
                for i, rule in enumerate(rules):
                    if not isinstance(rule, dict):
                        errors.append(f"Rule {i} must be a dictionary")
                    elif "type" not in rule:
                        errors.append(f"Rule {i} missing 'type' field")

            # Policy type specific validation
            if policy_type:
                await self._validate_policy_type_specific(
                    parsed_rules, policy_type, errors, warnings
                )

            return len(errors) == 0, errors, warnings

        except Exception as e:
            logger.error(f"Error validating parsed rules: {e}")
            return False, [f"Validation error: {str(e)}"], []

    async def _validate_policy_type_specific(
        self,
        parsed_rules: Dict[str, Any],
        policy_type: PolicyType,
        errors: List[str],
        warnings: List[str],
    ) -> None:
        """
        Validate rules specific to policy type.

        Args:
            parsed_rules: Parsed rules to validate
            policy_type: Policy type for specific validation
            errors: List to append errors to
            warnings: List to append warnings to
        """
        try:
            if policy_type == PolicyType.INVOICING:
                # Validate invoicing-specific rules
                if "base_amount" not in parsed_rules:
                    warnings.append("Invoicing policy should specify base_amount")

                if "currency" not in parsed_rules:
                    warnings.append("Invoicing policy should specify currency")

            elif policy_type == PolicyType.DISCOUNT:
                # Validate discount-specific rules
                if (
                    "discount_percentage" not in parsed_rules
                    and "discount_amount" not in parsed_rules
                ):
                    errors.append(
                        "Discount policy must specify discount_percentage or discount_amount"
                    )

                if "minimum_amount" not in parsed_rules:
                    warnings.append("Discount policy should specify minimum_amount")

            elif policy_type == PolicyType.PENALTY:
                # Validate penalty-specific rules
                if (
                    "penalty_amount" not in parsed_rules
                    and "penalty_percentage" not in parsed_rules
                ):
                    errors.append(
                        "Penalty policy must specify penalty_amount or penalty_percentage"
                    )

                if "trigger_conditions" not in parsed_rules:
                    warnings.append("Penalty policy should specify trigger_conditions")

            elif policy_type == PolicyType.TIERED_PRICING:
                # Validate tiered pricing-specific rules
                tiers = parsed_rules.get("tiers", [])
                if not tiers:
                    errors.append("Tiered pricing policy must specify tiers")
                else:
                    for i, tier in enumerate(tiers):
                        if not isinstance(tier, dict):
                            errors.append(f"Tier {i} must be a dictionary")
                        elif "min_amount" not in tier or "max_amount" not in tier:
                            errors.append(
                                f"Tier {i} must specify min_amount and max_amount"
                            )
                        elif "rate" not in tier:
                            errors.append(f"Tier {i} must specify rate")

        except Exception as e:
            logger.error(f"Error in policy type specific validation: {e}")
            errors.append(f"Policy type validation error: {str(e)}")

    async def _get_client_context(self, client_id: str) -> Dict[str, Any]:
        """
        Get client context for policy parsing.

        Args:
            client_id: Client identifier

        Returns:
            Client context dictionary
        """
        # TODO: Implement when database connection is available
        logger.warning(
            f"Database session not available, returning empty context for client {client_id}"
        )
        return {}

    async def _get_client_policy_text(self, client_id: str) -> Optional[str]:
        """
        Get client's current policy text.

        Args:
            client_id: Client identifier

        Returns:
            Policy text or None if not found
        """
        try:
            async with get_db_session() as session:
                client_policy = (
                    session.query(ClientPolicy)
                    .filter(ClientPolicy.client_id == client_id)
                    .first()
                )

                return client_policy.policy_text if client_policy else None

        except Exception as e:
            logger.error(f"Error getting client policy text for {client_id}: {e}")
            return None

    async def get_available_templates(
        self, category: Optional[str] = None, limit: int = 20
    ) -> List[PolicyTemplateType]:
        """
        Get available policy templates from database.

        Args:
            category: Optional category filter
            limit: Maximum number of templates to return

        Returns:
            List of available templates
        """
        try:
            async with get_db_session() as session:
                query = session.query(PolicyTemplate)

                if category:
                    query = query.filter(PolicyTemplate.category == category)

                templates = query.limit(limit).all()

                # Convert to PolicyTemplateType objects
                result = []
                for template in templates:
                    template_type = PolicyTemplateType(
                        template_id=template.template_id,
                        name=template.template_id,  # Use template_id as name
                        description=template.description or "",
                        category=template.category or "general",
                        confidence=1.0,  # Full confidence for database templates
                        factors=template.get_factors(),
                    )
                    result.append(template_type)

                return result

        except Exception as e:
            logger.error(f"Error getting available templates: {e}")
            return []

    async def create_template_from_policy(
        self,
        policy_text: str,
        template_id: str,
        category: str,
        description: Optional[str] = None,
    ) -> Tuple[bool, str]:
        """
        Create a new template from parsed policy.

        Args:
            policy_text: Policy text to create template from
            template_id: Unique template identifier
            category: Template category
            description: Template description

        Returns:
            Tuple of (success, message)
        """
        try:
            # Parse the policy
            success, parsed_rules, _, message = await self.parse_policy_text(
                policy_text=policy_text, include_templates=False
            )

            if not success:
                return False, f"Failed to parse policy: {message}"

            # Validate parsed rules
            is_valid, errors, warnings = await self.validate_parsed_rules(parsed_rules)

            if not is_valid:
                return False, f"Invalid parsed rules: {', '.join(errors)}"

            # Create template in database
            async with get_db_session() as session:
                # Check if template already exists
                existing = PolicyTemplate.get_by_template_id(session, template_id)
                if existing:
                    return False, f"Template already exists: {template_id}"

                # Create new template
                new_template = PolicyTemplate(
                    template_id=template_id,
                    policy_text=policy_text,
                    factors_json=parsed_rules,
                    description=description
                    or f"Template created from policy: {template_id}",
                    category=category,
                )

                session.add(new_template)
                session.commit()

                return True, f"Template created successfully: {template_id}"

        except Exception as e:
            logger.error(f"Error creating template from policy: {e}")
            return False, f"Template creation error: {str(e)}"

    async def update_template_from_policy(
        self, template_id: str, policy_text: str, description: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Update existing template from parsed policy.

        Args:
            template_id: Template identifier to update
            policy_text: New policy text
            description: New description (optional)

        Returns:
            Tuple of (success, message)
        """
        try:
            # Parse the policy
            success, parsed_rules, _, message = await self.parse_policy_text(
                policy_text=policy_text, include_templates=False
            )

            if not success:
                return False, f"Failed to parse policy: {message}"

            # Validate parsed rules
            is_valid, errors, warnings = await self.validate_parsed_rules(parsed_rules)

            if not is_valid:
                return False, f"Invalid parsed rules: {', '.join(errors)}"

            # Update template in database
            async with get_db_session() as session:
                template = PolicyTemplate.get_by_template_id(session, template_id)
                if not template:
                    return False, f"Template not found: {template_id}"

                # Update template
                template.policy_text = policy_text
                template.factors_json = parsed_rules
                if description:
                    template.description = description

                session.commit()

                return True, f"Template updated successfully: {template_id}"

        except Exception as e:
            logger.error(f"Error updating template from policy: {e}")
            return False, f"Template update error: {str(e)}"
