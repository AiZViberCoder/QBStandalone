"""
Template versioning service for policy templates.

This module provides a service for managing versioned policy templates
with comprehensive version control and tracking capabilities.
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

from app.config.settings import get_llm_config
from app.database.connection import get_db_session
from app.models.policy_templates import PolicyTemplate, PolicyTemplateVersion

from .client import VLLMClient
from .policy_parser import PolicyParser
from .types import TemplateVersion

logger = logging.getLogger(__name__)


class TemplateVersioningService:
    """
    Service for managing versioned policy templates.

    This service provides comprehensive version control for policy templates
    including creation, updating, activation, and tracking of template versions.
    """

    def __init__(self, client: Optional[VLLMClient] = None) -> None:
        """
        Initialize template versioning service.

        Args:
            client: vLLM client instance, creates new one if not provided
        """
        self.client = client or VLLMClient()
        self.parser = PolicyParser(client)
        self.config = get_llm_config()

    async def create_template_version(
        self,
        template_id: str,
        new_policy_text: str,
        changes: List[str],
        description: Optional[str] = None,
        author: Optional[str] = None,
    ) -> Tuple[bool, Optional[PolicyTemplateVersion], str]:
        """
        Create a new version of an existing template.

        Args:
            template_id: Template identifier
            new_policy_text: New policy text for the version
            changes: List of changes made in this version
            description: New description (optional)
            author: Author of the version (optional)

        Returns:
            Tuple of (success, new_version, message)
        """
        try:
            async with get_db_session() as session:
                # Get existing template
                template = PolicyTemplate.get_by_template_id(session, template_id)
                if not template:
                    return False, None, f"Template not found: {template_id}"

                # Parse the new policy text
                success, parsed_rules, _, message = await self.parser.parse_policy_text(
                    policy_text=new_policy_text, include_templates=False
                )

                if not success:
                    return False, None, f"Failed to parse new policy: {message}"

                # Validate parsed rules
                is_valid, errors, warnings = await self.parser.validate_parsed_rules(
                    parsed_rules
                )

                if not is_valid:
                    return False, None, f"Invalid parsed rules: {', '.join(errors)}"

                # Create new version
                new_version = template.create_new_version(
                    new_policy_text=new_policy_text,
                    new_factors=parsed_rules,
                    changes=changes,
                    description=description,
                )

                # Add author information if provided
                if author:
                    new_version.changes = changes + [f"Author: {author}"]

                # Save to database
                session.add(new_version)
                session.commit()

                logger.info(
                    f"Created new version {new_version.version} for template {template_id}"
                )

                return (
                    True,
                    new_version,
                    f"Version {new_version.version} created successfully",
                )

        except Exception as e:
            logger.error(f"Error creating template version for {template_id}: {e}")
            return False, None, f"Version creation error: {str(e)}"

    async def update_template_version(
        self,
        template_id: str,
        version: int,
        new_policy_text: str,
        changes: List[str],
        description: Optional[str] = None,
    ) -> Tuple[bool, Optional[PolicyTemplateVersion], str]:
        """
        Update an existing template version.

        Args:
            template_id: Template identifier
            version: Version number to update
            new_policy_text: New policy text
            changes: List of changes made
            description: New description (optional)

        Returns:
            Tuple of (success, updated_version, message)
        """
        try:
            async with get_db_session() as session:
                # Get the specific version
                template_version = PolicyTemplateVersion.get_version(
                    session, template_id, version
                )
                if not template_version:
                    return (
                        False,
                        None,
                        f"Version {version} not found for template {template_id}",
                    )

                # Parse the new policy text
                success, parsed_rules, _, message = await self.parser.parse_policy_text(
                    policy_text=new_policy_text, include_templates=False
                )

                if not success:
                    return False, None, f"Failed to parse new policy: {message}"

                # Validate parsed rules
                is_valid, errors, warnings = await self.parser.validate_parsed_rules(
                    parsed_rules
                )

                if not is_valid:
                    return False, None, f"Invalid parsed rules: {', '.join(errors)}"

                # Update version
                template_version.policy_text = new_policy_text
                template_version.factors_json = parsed_rules
                template_version.changes = changes
                if description:
                    template_version.description = description

                session.commit()

                logger.info(f"Updated version {version} for template {template_id}")

                return True, template_version, f"Version {version} updated successfully"

        except Exception as e:
            logger.error(
                f"Error updating template version {version} for {template_id}: {e}"
            )
            return False, None, f"Version update error: {str(e)}"

    async def activate_template_version(
        self, template_id: str, version: int
    ) -> Tuple[bool, str]:
        """
        Activate a specific version of a template.

        Args:
            template_id: Template identifier
            version: Version number to activate

        Returns:
            Tuple of (success, message)
        """
        try:
            async with get_db_session() as session:
                # Get template
                template = PolicyTemplate.get_by_template_id(session, template_id)
                if not template:
                    return False, f"Template not found: {template_id}"

                # Get the specific version
                template_version = PolicyTemplateVersion.get_version(
                    session, template_id, version
                )
                if not template_version:
                    return (
                        False,
                        f"Version {version} not found for template {template_id}",
                    )

                # Activate the version
                success = template.activate_version(version)

                if success:
                    session.commit()
                    logger.info(
                        f"Activated version {version} for template {template_id}"
                    )
                    return True, f"Version {version} activated successfully"
                else:
                    return False, f"Failed to activate version {version}"

        except Exception as e:
            logger.error(
                f"Error activating template version {version} for {template_id}: {e}"
            )
            return False, f"Version activation error: {str(e)}"

    async def deactivate_template_version(
        self, template_id: str, version: int
    ) -> Tuple[bool, str]:
        """
        Deactivate a specific version of a template.

        Args:
            template_id: Template identifier
            version: Version number to deactivate

        Returns:
            Tuple of (success, message)
        """
        try:
            async with get_db_session() as session:
                # Get the specific version
                template_version = PolicyTemplateVersion.get_version(
                    session, template_id, version
                )
                if not template_version:
                    return (
                        False,
                        f"Version {version} not found for template {template_id}",
                    )

                # Check if this is the current active version
                template = PolicyTemplate.get_by_template_id(session, template_id)
                if template and template.current_version == version:
                    return False, f"Cannot deactivate current active version {version}"

                # Deactivate the version
                template_version.deactivate()
                session.commit()

                logger.info(f"Deactivated version {version} for template {template_id}")
                return True, f"Version {version} deactivated successfully"

        except Exception as e:
            logger.error(
                f"Error deactivating template version {version} for {template_id}: {e}"
            )
            return False, f"Version deactivation error: {str(e)}"

    async def get_template_version_history(
        self, template_id: str
    ) -> List[TemplateVersion]:
        """
        Get the complete version history for a template.

        Args:
            template_id: Template identifier

        Returns:
            List of template versions with metadata
        """
        try:
            async with get_db_session() as session:
                versions = PolicyTemplateVersion.get_all_versions(session, template_id)

                result = []
                for version in versions:
                    template_version = TemplateVersion(
                        template_id=version.template_id,
                        version=version.version,
                        created_at=version.created_at.isoformat(),
                        changes=version.get_changes(),
                        is_active=version.is_active,
                        usage_count=version.usage_count,
                    )
                    result.append(template_version)

                return result

        except Exception as e:
            logger.error(
                f"Error getting version history for template {template_id}: {e}"
            )
            return []

    async def get_template_version(
        self, template_id: str, version: Optional[int] = None
    ) -> Optional[PolicyTemplateVersion]:
        """
        Get a specific version of a template.

        Args:
            template_id: Template identifier
            version: Version number, uses current active version if not specified

        Returns:
            Template version instance or None
        """
        try:
            async with get_db_session() as session:
                if version is None:
                    # Get current active version
                    return PolicyTemplateVersion.get_active_version(
                        session, template_id
                    )
                else:
                    # Get specific version
                    return PolicyTemplateVersion.get_version(
                        session, template_id, version
                    )

        except Exception as e:
            logger.error(
                f"Error getting template version {version} for {template_id}: {e}"
            )
            return None

    async def compare_template_versions(
        self, template_id: str, version1: int, version2: int
    ) -> Dict[str, Any]:
        """
        Compare two versions of a template.

        Args:
            template_id: Template identifier
            version1: First version number
            version2: Second version number

        Returns:
            Comparison results
        """
        try:
            async with get_db_session() as session:
                # Get both versions
                v1 = PolicyTemplateVersion.get_version(session, template_id, version1)
                v2 = PolicyTemplateVersion.get_version(session, template_id, version2)

                if not v1:
                    return {"error": f"Version {version1} not found"}
                if not v2:
                    return {"error": f"Version {version2} not found"}

                # Compare policy text
                text_diff = await self._compare_text(v1.policy_text, v2.policy_text)

                # Compare factors
                factors_diff = await self._compare_factors(
                    v1.get_factors(), v2.get_factors()
                )

                # Compare metadata
                metadata_diff = {
                    "description_changed": v1.description != v2.description,
                    "changes": {"v1": v1.get_changes(), "v2": v2.get_changes()},
                    "usage_count_diff": v2.usage_count - v1.usage_count,
                    "created_at_diff": (v2.created_at - v1.created_at).total_seconds(),
                }

                return {
                    "template_id": template_id,
                    "version1": version1,
                    "version2": version2,
                    "text_diff": text_diff,
                    "factors_diff": factors_diff,
                    "metadata_diff": metadata_diff,
                }

        except Exception as e:
            logger.error(
                f"Error comparing template versions {version1} and {version2} for {template_id}: {e}"
            )
            return {"error": str(e)}

    async def _compare_text(self, text1: str, text2: str) -> Dict[str, Any]:
        """
        Compare two text strings and identify differences.

        Args:
            text1: First text
            text2: Second text

        Returns:
            Text comparison results
        """
        lines1 = text1.split("\n")
        lines2 = text2.split("\n")

        # Simple line-by-line comparison
        added_lines = []
        removed_lines = []
        changed_lines = []

        max_lines = max(len(lines1), len(lines2))

        for i in range(max_lines):
            line1 = lines1[i] if i < len(lines1) else None
            line2 = lines2[i] if i < len(lines2) else None

            if line1 is None:
                added_lines.append((i + 1, line2))
            elif line2 is None:
                removed_lines.append((i + 1, line1))
            elif line1 != line2:
                changed_lines.append((i + 1, line1, line2))

        return {
            "identical": len(added_lines) == 0
            and len(removed_lines) == 0
            and len(changed_lines) == 0,
            "added_lines": added_lines,
            "removed_lines": removed_lines,
            "changed_lines": changed_lines,
            "total_changes": len(added_lines) + len(removed_lines) + len(changed_lines),
        }

    async def _compare_factors(
        self, factors1: Dict[str, Any], factors2: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Compare two factor dictionaries and identify differences.

        Args:
            factors1: First factors dictionary
            factors2: Second factors dictionary

        Returns:
            Factors comparison results
        """
        # Get all keys from both dictionaries
        all_keys = set(factors1.keys()) | set(factors2.keys())

        added_keys = []
        removed_keys = []
        changed_values = []

        for key in all_keys:
            if key not in factors1:
                added_keys.append(key)
            elif key not in factors2:
                removed_keys.append(key)
            elif factors1[key] != factors2[key]:
                changed_values.append(
                    {"key": key, "old_value": factors1[key], "new_value": factors2[key]}
                )

        return {
            "identical": len(added_keys) == 0
            and len(removed_keys) == 0
            and len(changed_values) == 0,
            "added_keys": added_keys,
            "removed_keys": removed_keys,
            "changed_values": changed_values,
            "total_changes": len(added_keys) + len(removed_keys) + len(changed_values),
        }

    async def track_template_usage(
        self, template_id: str, version: Optional[int] = None
    ) -> bool:
        """
        Track usage of a template version.

        Args:
            template_id: Template identifier
            version: Version number, uses current active version if not specified

        Returns:
            True if tracking was successful
        """
        try:
            async with get_db_session() as session:
                if version is None:
                    # Track usage of current active version
                    template_version = PolicyTemplateVersion.get_active_version(
                        session, template_id
                    )
                else:
                    # Track usage of specific version
                    template_version = PolicyTemplateVersion.get_version(
                        session, template_id, version
                    )

                if template_version:
                    template_version.increment_usage()
                    session.commit()
                    return True
                else:
                    return False

        except Exception as e:
            logger.error(
                f"Error tracking template usage for {template_id} version {version}: {e}"
            )
            return False

    async def get_template_usage_statistics(self, template_id: str) -> Dict[str, Any]:
        """
        Get usage statistics for a template.

        Args:
            template_id: Template identifier

        Returns:
            Usage statistics
        """
        try:
            async with get_db_session() as session:
                # Get all versions
                versions = PolicyTemplateVersion.get_all_versions(session, template_id)

                if not versions:
                    return {"error": f"Template {template_id} not found"}

                # Calculate statistics
                total_usage = sum(v.usage_count for v in versions)
                active_version = next((v for v in versions if v.is_active), None)
                most_used_version = max(versions, key=lambda v: v.usage_count)

                return {
                    "template_id": template_id,
                    "total_versions": len(versions),
                    "total_usage": total_usage,
                    "active_version": active_version.version
                    if active_version
                    else None,
                    "most_used_version": {
                        "version": most_used_version.version,
                        "usage_count": most_used_version.usage_count,
                    },
                    "version_usage": [
                        {
                            "version": v.version,
                            "usage_count": v.usage_count,
                            "is_active": v.is_active,
                        }
                        for v in versions
                    ],
                }

        except Exception as e:
            logger.error(
                f"Error getting usage statistics for template {template_id}: {e}"
            )
            return {"error": str(e)}

    async def cleanup_old_versions(
        self, template_id: str, keep_versions: int = 5
    ) -> Tuple[bool, str]:
        """
        Clean up old versions of a template, keeping only the specified number.

        Args:
            template_id: Template identifier
            keep_versions: Number of recent versions to keep

        Returns:
            Tuple of (success, message)
        """
        try:
            async with get_db_session() as session:
                # Get all versions
                versions = PolicyTemplateVersion.get_all_versions(session, template_id)

                if len(versions) <= keep_versions:
                    return (
                        True,
                        f"No cleanup needed, only {len(versions)} versions exist",
                    )

                # Sort by version number (descending)
                versions.sort(key=lambda v: v.version, reverse=True)

                # Keep the most recent versions and the active version
                active_version = next((v for v in versions if v.is_active), None)
                versions_to_keep = versions[:keep_versions]

                if active_version and active_version not in versions_to_keep:
                    versions_to_keep.append(active_version)

                # Delete old versions
                versions_to_delete = [v for v in versions if v not in versions_to_keep]

                for version in versions_to_delete:
                    session.delete(version)

                session.commit()

                logger.info(
                    f"Cleaned up {len(versions_to_delete)} old versions for template {template_id}"
                )
                return True, f"Cleaned up {len(versions_to_delete)} old versions"

        except Exception as e:
            logger.error(
                f"Error cleaning up old versions for template {template_id}: {e}"
            )
            return False, f"Cleanup error: {str(e)}"
