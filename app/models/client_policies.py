"""
ClientPolicy SQLAlchemy model for storing client-specific billing policies.

This module defines the ClientPolicy model that stores billing policies and formulas
for each client in the system. The policies are interpreted by the MCP (Model Context Protocol)
system to generate executable billing rules.
"""

from sqlalchemy import Boolean, Column, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.schema import Index

from app.database.base import BaseModel


class ClientPolicy(BaseModel):
    """
    SQLAlchemy model for client billing policies.

    This model stores the billing policies and formulas for each client,
    including the natural language policy text, extracted factors in JSON format,
    version tracking, and policy history for auditing purposes.

    Attributes:
        client_id (str): Unique identifier for the client (max 100 chars)
        policy_text (str): Natural language description of the billing policy
        factors_json (dict): JSONB field containing extracted billing factors and parameters
        version (int): Version number of the policy (defaults to 1)
        policy_history (dict): JSONB field containing historical policy changes
        active (bool): Whether this policy is currently active (defaults to True)
    """

    __tablename__ = "client_policies"
    __table_args__ = (
        Index("idx_client_policies_client_id", "client_id"),
        Index("idx_client_policies_active", "active"),
        Index("idx_client_policies_version", "version"),
        {"comment": "Stores client-specific billing policies and MCP formulas"},
    )

    # Client identifier - unique per client
    client_id = Column(
        String(100),
        unique=True,
        nullable=False,
        comment="Unique identifier for the client",
    )

    # Natural language policy text for MCP interpretation
    policy_text = Column(
        Text,
        nullable=False,
        comment="Natural language description of the billing policy",
    )

    # JSON field containing extracted billing factors
    factors_json = Column(
        JSONB,
        nullable=False,
        comment="JSONB field containing extracted billing factors and parameters",
    )

    # Policy version for tracking changes
    version = Column(
        Integer, nullable=False, default=1, comment="Version number of the policy"
    )

    # Historical policy changes for auditing
    policy_history = Column(
        JSONB,
        nullable=True,
        comment="JSONB field containing historical policy changes and audit trail",
    )

    # Active status flag
    active = Column(
        Boolean,
        nullable=False,
        default=True,
        comment="Whether this policy is currently active",
    )

    # Relationship to InterpretedRule
    interpreted_rules = relationship(
        "InterpretedRule",
        back_populates="client_policy",
        foreign_keys="InterpretedRule.client_id",
        cascade="all, delete-orphan",
        order_by="InterpretedRule.policy_version.desc(), InterpretedRule.last_interpreted.desc()",
    )

    def __repr__(self) -> str:
        """
        String representation of the ClientPolicy instance.

        Returns:
            String showing client_id, version, and active status.
        """
        return f"<ClientPolicy(client_id='{self.client_id}', version={self.version}, active={self.active})>"

    def to_dict(self) -> dict:
        """
        Convert ClientPolicy instance to dictionary representation.

        Returns:
            Dict containing all field values with proper JSON serialization.
        """
        result = super().to_dict()
        return result

    def get_current_factors(self) -> dict:
        """
        Get the current billing factors from the factors_json field.

        Returns:
            Dictionary containing the current billing factors, or empty dict if None.
        """
        return self.factors_json or {}

    def get_policy_history(self) -> list:
        """
        Get the policy history as a list of changes.

        Returns:
            List of historical policy changes, or empty list if None.
        """
        if self.policy_history is None:
            return []

        # Handle both list and dict formats for backward compatibility
        if isinstance(self.policy_history, list):
            return self.policy_history
        elif isinstance(self.policy_history, dict):
            return self.policy_history.get("changes", [])

        return []

    def add_to_history(
        self, change_description: str, old_values: dict = None, new_values: dict = None
    ) -> None:
        """
        Add a change entry to the policy history.

        Args:
            change_description: Description of what changed
            old_values: Previous values (optional)
            new_values: New values (optional)
        """
        from datetime import datetime

        if self.policy_history is None:
            self.policy_history = {"changes": []}
        elif isinstance(self.policy_history, list):
            # Convert old list format to new dict format
            self.policy_history = {"changes": self.policy_history}

        change_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "description": change_description,
            "version": self.version,
        }

        if old_values:
            change_entry["old_values"] = old_values
        if new_values:
            change_entry["new_values"] = new_values

        self.policy_history["changes"].append(change_entry)

    def increment_version(self) -> None:
        """
        Increment the policy version number.

        This should be called whenever the policy is updated to maintain
        proper version tracking.
        """
        self.version += 1

    def deactivate(self) -> None:
        """
        Deactivate this policy.

        Sets the active flag to False and adds an entry to the policy history.
        """
        if self.active:
            self.add_to_history("Policy deactivated")
            self.active = False

    def activate(self) -> None:
        """
        Activate this policy.

        Sets the active flag to True and adds an entry to the policy history.
        """
        if not self.active:
            self.add_to_history("Policy activated")
            self.active = True

    def get_latest_interpreted_rule(self):
        """
        Get the latest interpreted rule for this policy.

        Returns:
            InterpretedRule instance or None if no interpreted rules exist
        """
        if not self.interpreted_rules:
            return None

        # Rules are already ordered by policy_version desc, last_interpreted desc
        return self.interpreted_rules[0]

    def get_validated_interpreted_rules(self):
        """
        Get all validated interpreted rules for this policy.

        Returns:
            List of InterpretedRule instances with validation_status='validated'
        """
        return [rule for rule in self.interpreted_rules if rule.is_validated()]

    def get_latest_validated_interpreted_rule(self):
        """
        Get the latest validated interpreted rule for this policy.

        Returns:
            InterpretedRule instance or None if no validated rules exist
        """
        validated_rules = self.get_validated_interpreted_rules()
        return validated_rules[0] if validated_rules else None

    def has_valid_interpreted_rules(self) -> bool:
        """
        Check if this policy has any validated interpreted rules.

        Returns:
            True if there are validated interpreted rules, False otherwise
        """
        return len(self.get_validated_interpreted_rules()) > 0

    def has_pending_interpreted_rules(self) -> bool:
        """
        Check if this policy has any interpreted rules pending validation.

        Returns:
            True if there are pending interpreted rules, False otherwise
        """
        return any(rule.is_pending_validation() for rule in self.interpreted_rules)

    def get_interpreted_rules_for_version(self, version: int):
        """
        Get all interpreted rules for a specific policy version.

        Args:
            version: Policy version number

        Returns:
            List of InterpretedRule instances for the specified version
        """
        return [
            rule for rule in self.interpreted_rules if rule.policy_version == version
        ]

    def get_current_version_interpreted_rules(self):
        """
        Get all interpreted rules for the current policy version.

        Returns:
            List of InterpretedRule instances for the current version
        """
        return self.get_interpreted_rules_for_version(self.version)

    @classmethod
    def get_active_policy_for_client(cls, session, client_id: str):
        """
        Get the active policy for a specific client.

        Args:
            session: SQLAlchemy session
            client_id: Client identifier

        Returns:
            ClientPolicy instance or None if not found
        """
        return session.query(cls).filter(cls.client_id == client_id, cls.active).first()

    @classmethod
    def get_policy_versions_for_client(cls, session, client_id: str):
        """
        Get all policy versions for a specific client, ordered by version.

        Args:
            session: SQLAlchemy session
            client_id: Client identifier

        Returns:
            List of ClientPolicy instances ordered by version (newest first)
        """
        return (
            session.query(cls)
            .filter(cls.client_id == client_id)
            .order_by(cls.version.desc())
            .all()
        )
