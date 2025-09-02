"""
PolicyTemplate SQLAlchemy model for the policy_templates table.

This module defines the PolicyTemplate model that stores predefined policy templates
that can be used as starting points for creating client-specific policies.
"""

from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Column, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from app.database.base import BaseModel


class PolicyTemplateVersion(BaseModel):
    """
    PolicyTemplateVersion model for storing versioned policy templates.

    This model represents the policy_template_versions table which stores
    different versions of policy templates with versioning information.

    Attributes:
        id: Primary key identifier (inherited from BaseModel)
        template_id: Reference to the parent template
        version: Version number
        policy_text: Human-readable policy description in natural language
        factors_json: JSON structure containing policy parameters and rules
        description: Detailed description of the template's purpose and usage
        changes: List of changes made in this version
        is_active: Whether this version is currently active
        usage_count: Number of times this version has been used
        created_at: Timestamp when the version was created (inherited from BaseModel)
        updated_at: Timestamp when the version was last updated (inherited from BaseModel)
    """

    __tablename__ = "policy_template_versions"

    template_id = Column(
        String(50),
        nullable=False,
        index=True,
        comment="Reference to the parent template",
    )

    version = Column(Integer, nullable=False, comment="Version number")

    policy_text = Column(
        Text,
        nullable=False,
        comment="Human-readable policy description in natural language",
    )

    factors_json = Column(
        JSONB,
        nullable=False,
        comment="JSON structure containing policy parameters, rules, and calculation factors",
    )

    description = Column(
        Text,
        nullable=True,
        comment="Detailed description of the template's purpose, usage, and applicability",
    )

    changes = Column(
        JSONB, nullable=True, comment="List of changes made in this version"
    )

    is_active = Column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether this version is currently active",
    )

    usage_count = Column(
        Integer,
        default=0,
        nullable=False,
        comment="Number of times this version has been used",
    )

    def __repr__(self) -> str:
        """
        String representation of the PolicyTemplateVersion instance.

        Returns:
            String showing template_id, version, and active status.
        """
        return f"<PolicyTemplateVersion(template_id='{self.template_id}', version={self.version}, active={self.is_active})>"

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert PolicyTemplateVersion instance to dictionary representation.

        Returns:
            Dict containing all column values with proper type conversion.
        """
        result = super().to_dict()
        return result

    def get_factors(self) -> Dict[str, Any]:
        """
        Get the factors_json as a Python dictionary.

        Returns:
            Dictionary containing the policy factors and parameters.
        """
        return self.factors_json or {}

    def set_factors(self, factors: Dict[str, Any]) -> None:
        """
        Set the factors_json from a Python dictionary.

        Args:
            factors: Dictionary containing policy factors and parameters
        """
        self.factors_json = factors

    def get_changes(self) -> List[str]:
        """
        Get the changes as a Python list.

        Returns:
            List containing the changes made in this version.
        """
        return self.changes or []

    def set_changes(self, changes: List[str]) -> None:
        """
        Set the changes from a Python list.

        Args:
            changes: List containing changes made in this version
        """
        self.changes = changes

    def increment_usage(self) -> None:
        """
        Increment the usage count for this version.
        """
        self.usage_count += 1

    def activate(self) -> None:
        """
        Activate this version.
        """
        self.is_active = True

    def deactivate(self) -> None:
        """
        Deactivate this version.
        """
        self.is_active = False

    @classmethod
    def get_latest_version(
        cls, session, template_id: str
    ) -> Optional["PolicyTemplateVersion"]:
        """
        Get the latest version of a template.

        Args:
            session: SQLAlchemy session
            template_id: The template_id to search for

        Returns:
            PolicyTemplateVersion instance if found, None otherwise
        """
        return (
            session.query(cls)
            .filter(cls.template_id == template_id)
            .order_by(cls.version.desc())
            .first()
        )

    @classmethod
    def get_active_version(
        cls, session, template_id: str
    ) -> Optional["PolicyTemplateVersion"]:
        """
        Get the active version of a template.

        Args:
            session: SQLAlchemy session
            template_id: The template_id to search for

        Returns:
            PolicyTemplateVersion instance if found, None otherwise
        """
        return (
            session.query(cls)
            .filter(cls.template_id == template_id, cls.is_active)
            .first()
        )

    @classmethod
    def get_version(
        cls, session, template_id: str, version: int
    ) -> Optional["PolicyTemplateVersion"]:
        """
        Get a specific version of a template.

        Args:
            session: SQLAlchemy session
            template_id: The template_id to search for
            version: The version number

        Returns:
            PolicyTemplateVersion instance if found, None otherwise
        """
        return (
            session.query(cls)
            .filter(cls.template_id == template_id, cls.version == version)
            .first()
        )

    @classmethod
    def get_all_versions(
        cls, session, template_id: str
    ) -> List["PolicyTemplateVersion"]:
        """
        Get all versions of a template.

        Args:
            session: SQLAlchemy session
            template_id: The template_id to search for

        Returns:
            List of PolicyTemplateVersion instances
        """
        return (
            session.query(cls)
            .filter(cls.template_id == template_id)
            .order_by(cls.version.desc())
            .all()
        )


class PolicyTemplate(BaseModel):
    """
    PolicyTemplate model for storing predefined policy templates.

    This model represents the policy_templates table which stores template policies
    that can be used as starting points for creating client-specific billing policies.
    Templates include common billing patterns like fixed charges, per-transaction fees,
    tiered pricing, and discount structures.

    Attributes:
        id: Primary key identifier (inherited from BaseModel)
        template_id: Unique identifier for the template
        policy_text: Human-readable policy description in natural language
        factors_json: JSON structure containing policy parameters and rules
        description: Detailed description of the template's purpose and usage
        category: Category classification for organizing templates
        current_version: Current active version number
        total_versions: Total number of versions created
        created_at: Timestamp when the template was created (inherited from BaseModel)
        updated_at: Timestamp when the template was last updated (inherited from BaseModel)
    """

    __tablename__ = "policy_templates"

    template_id = Column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
        comment="Unique identifier for the policy template",
    )

    policy_text = Column(
        Text,
        nullable=False,
        comment="Human-readable policy description in natural language",
    )

    factors_json = Column(
        JSONB,
        nullable=False,
        comment="JSON structure containing policy parameters, rules, and calculation factors",
    )

    description = Column(
        Text,
        nullable=True,
        comment="Detailed description of the template's purpose, usage, and applicability",
    )

    category = Column(
        String(50),
        nullable=True,
        index=True,
        comment="Category classification for organizing and filtering templates",
    )

    current_version = Column(
        Integer, default=1, nullable=False, comment="Current active version number"
    )

    total_versions = Column(
        Integer, default=1, nullable=False, comment="Total number of versions created"
    )

    # Relationship to versions
    versions = relationship(
        "PolicyTemplateVersion",
        primaryjoin="PolicyTemplate.template_id == PolicyTemplateVersion.template_id",
        order_by="PolicyTemplateVersion.version.desc()",
    )

    def __repr__(self) -> str:
        """
        String representation of the PolicyTemplate instance.

        Returns:
            String showing template_id and category for easy identification.
        """
        return f"<PolicyTemplate(template_id='{self.template_id}', category='{self.category}')>"

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert PolicyTemplate instance to dictionary representation.

        Returns:
            Dict containing all column values with proper type conversion.
        """
        result = super().to_dict()
        return result

    def get_factors(self) -> Dict[str, Any]:
        """
        Get the factors_json as a Python dictionary.

        Returns:
            Dictionary containing the policy factors and parameters.
        """
        return self.factors_json or {}

    def set_factors(self, factors: Dict[str, Any]) -> None:
        """
        Set the factors_json from a Python dictionary.

        Args:
            factors: Dictionary containing policy factors and parameters
        """
        self.factors_json = factors

    def is_applicable_for_category(self, target_category: str) -> bool:
        """
        Check if this template is applicable for a specific category.

        Args:
            target_category: The category to check against

        Returns:
            True if the template matches the target category or has no category restriction
        """
        return self.category is None or self.category == target_category

    def get_policy_summary(self) -> str:
        """
        Get a summary of the policy for display purposes.

        Returns:
            Truncated policy text suitable for list displays
        """
        if len(self.policy_text) <= 100:
            return self.policy_text
        return self.policy_text[:97] + "..."

    def validate_factors_structure(self) -> bool:
        """
        Validate that the factors_json has the expected structure.

        Returns:
            True if the factors structure is valid, False otherwise
        """
        if not isinstance(self.factors_json, dict):
            return False

        # Check for required top-level keys
        required_keys = ["calculation_type"]
        for key in required_keys:
            if key not in self.factors_json:
                return False

        # Validate calculation_type is one of the expected values
        valid_calculation_types = [
            "fixed_charge",
            "per_transaction",
            "tiered_pricing",
            "percentage_based",
            "hybrid",
        ]

        if self.factors_json.get("calculation_type") not in valid_calculation_types:
            return False

        return True

    def create_new_version(
        self,
        new_policy_text: str,
        new_factors: Dict[str, Any],
        changes: List[str],
        description: Optional[str] = None,
    ) -> PolicyTemplateVersion:
        """
        Create a new version of this template.

        Args:
            new_policy_text: New policy text
            new_factors: New factors JSON
            changes: List of changes made
            description: New description (optional)

        Returns:
            New PolicyTemplateVersion instance
        """
        new_version = PolicyTemplateVersion(
            template_id=self.template_id,
            version=self.total_versions + 1,
            policy_text=new_policy_text,
            factors_json=new_factors,
            description=description or self.description,
            changes=changes,
            is_active=True,
        )

        # Update template metadata
        self.policy_text = new_policy_text
        self.factors_json = new_factors
        if description:
            self.description = description
        self.current_version = new_version.version
        self.total_versions += 1

        return new_version

    def get_current_version(self) -> Optional[PolicyTemplateVersion]:
        """
        Get the current active version.

        Returns:
            Current PolicyTemplateVersion instance or None
        """
        for version in self.versions:
            if version.version == self.current_version:
                return version
        return None

    def get_version_history(self) -> List[PolicyTemplateVersion]:
        """
        Get the complete version history.

        Returns:
            List of all PolicyTemplateVersion instances ordered by version
        """
        return sorted(self.versions, key=lambda v: v.version, reverse=True)

    def activate_version(self, version_number: int) -> bool:
        """
        Activate a specific version.

        Args:
            version_number: Version number to activate

        Returns:
            True if successful, False if version not found
        """
        for version in self.versions:
            if version.version == version_number:
                # Deactivate all versions
                for v in self.versions:
                    v.deactivate()

                # Activate the specified version
                version.activate()
                self.current_version = version_number
                self.policy_text = version.policy_text
                self.factors_json = version.factors_json
                self.description = version.description
                return True

        return False

    @classmethod
    def get_by_template_id(
        cls, session, template_id: str
    ) -> Optional["PolicyTemplate"]:
        """
        Get a PolicyTemplate by its template_id.

        Args:
            session: SQLAlchemy session
            template_id: The template_id to search for

        Returns:
            PolicyTemplate instance if found, None otherwise
        """
        return session.query(cls).filter(cls.template_id == template_id).first()

    @classmethod
    def get_by_category(cls, session, category: str) -> List["PolicyTemplate"]:
        """
        Get all PolicyTemplates in a specific category.

        Args:
            session: SQLAlchemy session
            category: The category to filter by

        Returns:
            List of PolicyTemplate instances in the specified category
        """
        return session.query(cls).filter(cls.category == category).all()

    @classmethod
    def get_all_categories(cls, session) -> List[str]:
        """
        Get all unique categories from existing templates.

        Args:
            session: SQLAlchemy session

        Returns:
            List of unique category names
        """
        result = (
            session.query(cls.category)
            .distinct()
            .filter(cls.category.isnot(None))
            .all()
        )
        return [row[0] for row in result]


# Export the models
__all__ = ["PolicyTemplate", "PolicyTemplateVersion"]
