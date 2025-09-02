"""
Approval Workflow Service for managing invoice preview approval processes.

This module provides comprehensive workflow management for invoice preview approvals,
including multi-level approval, notifications, and audit trail management.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from app.database.connection import get_db_session
from app.models.invoice_previews import (
    InvoicePreview,
)
from app.services.invoicing.preview_service import InvoicePreviewService

logger = logging.getLogger(__name__)


class ApprovalLevel(str, Enum):
    """Enumeration for approval levels"""

    DRAFT = "draft"
    MANAGER = "manager"
    DIRECTOR = "director"
    FINANCE = "finance"
    FINAL = "final"


class ApprovalStatus(str, Enum):
    """Enumeration for approval status"""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"
    CANCELLED = "cancelled"


@dataclass
class ApprovalStep:
    """Represents a single step in the approval workflow"""

    level: ApprovalLevel
    approver_role: str
    required: bool = True
    auto_approve: bool = False
    timeout_hours: Optional[int] = None
    escalation_role: Optional[str] = None


@dataclass
class ApprovalWorkflowConfig:
    """Configuration for approval workflow"""

    steps: List[ApprovalStep] = field(default_factory=list)
    auto_approve_threshold: Optional[float] = None
    require_manual_approval_above: Optional[float] = None
    escalation_timeout_hours: int = 24
    max_approval_levels: int = 3


class ApprovalWorkflowService:
    """
    Service for managing invoice preview approval workflows.

    This service handles multi-level approval processes, notifications,
    escalations, and audit trail management for invoice previews.
    """

    def __init__(self):
        """Initialize the approval workflow service."""
        self.preview_service = InvoicePreviewService()
        self.default_workflow = self._create_default_workflow()

    def _create_default_workflow(self) -> ApprovalWorkflowConfig:
        """Create default approval workflow configuration."""
        return ApprovalWorkflowConfig(
            steps=[
                ApprovalStep(
                    level=ApprovalLevel.MANAGER,
                    approver_role="manager",
                    required=True,
                    auto_approve=False,
                    timeout_hours=24,
                    escalation_role="director",
                ),
                ApprovalStep(
                    level=ApprovalLevel.FINANCE,
                    approver_role="finance",
                    required=True,
                    auto_approve=False,
                    timeout_hours=48,
                    escalation_role="director",
                ),
            ],
            auto_approve_threshold=100.00,
            require_manual_approval_above=1000.00,
            escalation_timeout_hours=24,
            max_approval_levels=3,
        )

    def submit_for_approval(
        self,
        preview_id: str,
        submitted_by: str,
        workflow_config: Optional[ApprovalWorkflowConfig] = None,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Submit an invoice preview for approval workflow.

        Args:
            preview_id: Preview identifier
            submitted_by: User submitting for approval
            workflow_config: Custom workflow configuration
            notes: Optional submission notes

        Returns:
            Dictionary with approval workflow details

        Raises:
            ValueError: If preview cannot be submitted
        """
        # Get the invoice preview
        invoice_preview = self.preview_service.get_invoice_preview(preview_id)
        if not invoice_preview:
            raise ValueError(f"Invoice preview {preview_id} not found")

        # Use default workflow if none provided
        if workflow_config is None:
            workflow_config = self.default_workflow

        # Check if auto-approval applies
        if self._should_auto_approve(invoice_preview, workflow_config):
            return self._auto_approve_preview(invoice_preview, submitted_by, notes)

        # Submit for manual approval
        with get_db_session() as session:
            # Update preview status
            invoice_preview.submit_for_approval(submitted_by, notes)

            # Create approval workflow tracking
            workflow_data = {
                "workflow_config": self._serialize_workflow_config(workflow_config),
                "current_step": 0,
                "current_level": ApprovalLevel.MANAGER.value,
                "status": ApprovalStatus.PENDING.value,
                "submitted_by": submitted_by,
                "submitted_at": datetime.now().isoformat(),
                "approval_history": [],
                "escalations": [],
            }

            invoice_preview.metadata["approval_workflow"] = workflow_data
            session.commit()

            # Send notifications for first approval step
            self._send_approval_notifications(invoice_preview, workflow_config.steps[0])

            logger.info(
                f"Invoice preview {invoice_preview.invoice_number} submitted for approval workflow"
            )

            return {
                "preview_id": preview_id,
                "status": ApprovalStatus.PENDING.value,
                "current_level": ApprovalLevel.MANAGER.value,
                "next_approver_role": workflow_config.steps[0].approver_role,
                "workflow_config": workflow_data,
            }

    def _should_auto_approve(
        self, invoice_preview: InvoicePreview, workflow_config: ApprovalWorkflowConfig
    ) -> bool:
        """Check if preview should be auto-approved."""
        if workflow_config.auto_approve_threshold is None:
            return False

        return (
            float(invoice_preview.total_amount)
            <= workflow_config.auto_approve_threshold
        )

    def _auto_approve_preview(
        self,
        invoice_preview: InvoicePreview,
        approved_by: str,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Auto-approve a preview."""
        with get_db_session() as session:
            invoice_preview.approve(
                approved_by, f"Auto-approved: {notes or 'Amount below threshold'}"
            )

            workflow_data = {
                "status": ApprovalStatus.APPROVED.value,
                "auto_approved": True,
                "approved_by": approved_by,
                "approved_at": datetime.now().isoformat(),
                "notes": notes,
            }

            invoice_preview.metadata["approval_workflow"] = workflow_data
            session.commit()

            logger.info(
                f"Invoice preview {invoice_preview.invoice_number} auto-approved"
            )

            return {
                "preview_id": invoice_preview.preview_id,
                "status": ApprovalStatus.APPROVED.value,
                "auto_approved": True,
                "approved_by": approved_by,
            }

    def approve_step(
        self,
        preview_id: str,
        approved_by: str,
        approver_role: str,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Approve a specific step in the approval workflow.

        Args:
            preview_id: Preview identifier
            approved_by: User approving the step
            approver_role: Role of the approver
            notes: Optional approval notes

        Returns:
            Dictionary with approval result

        Raises:
            ValueError: If approval cannot be processed
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            workflow_data = invoice_preview.metadata.get("approval_workflow", {})
            if not workflow_data:
                raise ValueError(f"No approval workflow found for preview {preview_id}")

            # Validate approver role
            current_step = workflow_data.get("current_step", 0)
            workflow_config = self._deserialize_workflow_config(
                workflow_data.get("workflow_config", {})
            )

            if current_step >= len(workflow_config.steps):
                raise ValueError(
                    f"All approval steps completed for preview {preview_id}"
                )

            current_approval_step = workflow_config.steps[current_step]
            if current_approval_step.approver_role != approver_role:
                raise ValueError(
                    f"Approver role {approver_role} does not match current step"
                )

            # Record approval
            approval_entry = {
                "step": current_step,
                "level": current_approval_step.level.value,
                "approver_role": approver_role,
                "approved_by": approved_by,
                "approved_at": datetime.now().isoformat(),
                "notes": notes,
            }

            workflow_data["approval_history"].append(approval_entry)

            # Check if this is the final step
            if current_step + 1 >= len(workflow_config.steps):
                # Final approval
                invoice_preview.approve(approved_by, notes)
                workflow_data["status"] = ApprovalStatus.APPROVED.value
                workflow_data["final_approved_by"] = approved_by
                workflow_data["final_approved_at"] = datetime.now().isoformat()

                logger.info(
                    f"Invoice preview {invoice_preview.invoice_number} fully approved"
                )

                return {
                    "preview_id": preview_id,
                    "status": ApprovalStatus.APPROVED.value,
                    "final_approval": True,
                    "approved_by": approved_by,
                }
            else:
                # Move to next step
                next_step = current_step + 1
                next_approval_step = workflow_config.steps[next_step]

                workflow_data["current_step"] = next_step
                workflow_data["current_level"] = next_approval_step.level.value

                invoice_preview.metadata["approval_workflow"] = workflow_data
                session.commit()

                # Send notifications for next step
                self._send_approval_notifications(invoice_preview, next_approval_step)

                logger.info(
                    f"Invoice preview {invoice_preview.invoice_number} approved at step {current_step}, moving to step {next_step}"
                )

                return {
                    "preview_id": preview_id,
                    "status": ApprovalStatus.PENDING.value,
                    "current_step": next_step,
                    "current_level": next_approval_step.level.value,
                    "next_approver_role": next_approval_step.approver_role,
                }

    def reject_step(
        self,
        preview_id: str,
        rejected_by: str,
        approver_role: str,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Reject a specific step in the approval workflow.

        Args:
            preview_id: Preview identifier
            rejected_by: User rejecting the step
            approver_role: Role of the rejector
            notes: Optional rejection notes

        Returns:
            Dictionary with rejection result

        Raises:
            ValueError: If rejection cannot be processed
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            workflow_data = invoice_preview.metadata.get("approval_workflow", {})
            if not workflow_data:
                raise ValueError(f"No approval workflow found for preview {preview_id}")

            # Record rejection
            rejection_entry = {
                "step": workflow_data.get("current_step", 0),
                "level": workflow_data.get("current_level"),
                "rejector_role": approver_role,
                "rejected_by": rejected_by,
                "rejected_at": datetime.now().isoformat(),
                "notes": notes,
            }

            workflow_data["approval_history"].append(rejection_entry)
            workflow_data["status"] = ApprovalStatus.REJECTED.value
            workflow_data["rejected_by"] = rejected_by
            workflow_data["rejected_at"] = datetime.now().isoformat()

            # Update preview status
            invoice_preview.reject(rejected_by, notes)
            invoice_preview.metadata["approval_workflow"] = workflow_data
            session.commit()

            logger.info(
                f"Invoice preview {invoice_preview.invoice_number} rejected at step {workflow_data.get('current_step', 0)}"
            )

            return {
                "preview_id": preview_id,
                "status": ApprovalStatus.REJECTED.value,
                "rejected_by": rejected_by,
                "notes": notes,
            }

    def escalate_approval(
        self,
        preview_id: str,
        escalated_by: str,
        escalation_reason: str,
        target_role: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Escalate an approval to a higher level.

        Args:
            preview_id: Preview identifier
            escalated_by: User escalating the approval
            escalation_reason: Reason for escalation
            target_role: Target role for escalation (optional)

        Returns:
            Dictionary with escalation result

        Raises:
            ValueError: If escalation cannot be processed
        """
        with get_db_session() as session:
            invoice_preview = InvoicePreview.get_by_preview_id(session, preview_id)
            if not invoice_preview:
                raise ValueError(f"Invoice preview {preview_id} not found")

            workflow_data = invoice_preview.metadata.get("approval_workflow", {})
            if not workflow_data:
                raise ValueError(f"No approval workflow found for preview {preview_id}")

            current_step = workflow_data.get("current_step", 0)
            workflow_config = self._deserialize_workflow_config(
                workflow_data.get("workflow_config", {})
            )

            if current_step >= len(workflow_config.steps):
                raise ValueError("Cannot escalate: all approval steps completed")

            current_approval_step = workflow_config.steps[current_step]

            # Determine target role for escalation
            if target_role is None:
                target_role = current_approval_step.escalation_role

            if target_role is None:
                raise ValueError("No escalation role configured for current step")

            # Record escalation
            escalation_entry = {
                "step": current_step,
                "level": current_approval_step.level.value,
                "escalated_by": escalated_by,
                "escalated_at": datetime.now().isoformat(),
                "escalation_reason": escalation_reason,
                "from_role": current_approval_step.approver_role,
                "to_role": target_role,
            }

            workflow_data["escalations"].append(escalation_entry)
            workflow_data["status"] = ApprovalStatus.ESCALATED.value
            workflow_data["current_approver_role"] = target_role

            invoice_preview.metadata["approval_workflow"] = workflow_data
            session.commit()

            # Send escalation notifications
            self._send_escalation_notifications(
                invoice_preview, target_role, escalation_reason
            )

            logger.info(
                f"Invoice preview {invoice_preview.invoice_number} escalated to {target_role}"
            )

            return {
                "preview_id": preview_id,
                "status": ApprovalStatus.ESCALATED.value,
                "escalated_by": escalated_by,
                "target_role": target_role,
                "escalation_reason": escalation_reason,
            }

    def get_workflow_status(self, preview_id: str) -> Dict[str, Any]:
        """
        Get current workflow status for an invoice preview.

        Args:
            preview_id: Preview identifier

        Returns:
            Dictionary with workflow status details

        Raises:
            ValueError: If preview not found
        """
        invoice_preview = self.preview_service.get_invoice_preview(preview_id)
        if not invoice_preview:
            raise ValueError(f"Invoice preview {preview_id} not found")

        workflow_data = invoice_preview.metadata.get("approval_workflow", {})
        if not workflow_data:
            return {
                "preview_id": preview_id,
                "has_workflow": False,
                "status": invoice_preview.status.value,
            }

        return {
            "preview_id": preview_id,
            "has_workflow": True,
            "status": workflow_data.get("status"),
            "current_step": workflow_data.get("current_step", 0),
            "current_level": workflow_data.get("current_level"),
            "current_approver_role": workflow_data.get("current_approver_role"),
            "approval_history": workflow_data.get("approval_history", []),
            "escalations": workflow_data.get("escalations", []),
            "submitted_by": workflow_data.get("submitted_by"),
            "submitted_at": workflow_data.get("submitted_at"),
        }

    def get_pending_approvals_by_role(self, approver_role: str) -> List[Dict[str, Any]]:
        """
        Get all pending approvals for a specific role.

        Args:
            approver_role: Role to check for pending approvals

        Returns:
            List of pending approval details
        """
        pending_previews = self.preview_service.get_pending_approval_previews()
        pending_for_role = []

        for preview in pending_previews:
            workflow_data = preview.metadata.get("approval_workflow", {})
            if not workflow_data:
                continue

            current_approver_role = workflow_data.get("current_approver_role")
            if current_approver_role == approver_role:
                pending_for_role.append(
                    {
                        "preview_id": preview.preview_id,
                        "invoice_number": preview.invoice_number,
                        "client_id": preview.client_id,
                        "total_amount": float(preview.total_amount),
                        "currency": preview.currency,
                        "invoice_date": preview.invoice_date.isoformat(),
                        "due_date": preview.due_date.isoformat(),
                        "current_step": workflow_data.get("current_step", 0),
                        "current_level": workflow_data.get("current_level"),
                        "submitted_by": workflow_data.get("submitted_by"),
                        "submitted_at": workflow_data.get("submitted_at"),
                    }
                )

        return pending_for_role

    def _send_approval_notifications(
        self, invoice_preview: InvoicePreview, approval_step: ApprovalStep
    ) -> None:
        """Send notifications for approval step."""
        # This would integrate with notification service
        logger.info(
            f"Notification sent for approval step {approval_step.level.value} for invoice {invoice_preview.invoice_number}"
        )

    def _send_escalation_notifications(
        self, invoice_preview: InvoicePreview, target_role: str, reason: str
    ) -> None:
        """Send escalation notifications."""
        # This would integrate with notification service
        logger.info(
            f"Escalation notification sent to {target_role} for invoice {invoice_preview.invoice_number}"
        )

    def _serialize_workflow_config(
        self, config: ApprovalWorkflowConfig
    ) -> Dict[str, Any]:
        """Serialize workflow configuration to dictionary."""
        return {
            "steps": [
                {
                    "level": step.level.value,
                    "approver_role": step.approver_role,
                    "required": step.required,
                    "auto_approve": step.auto_approve,
                    "timeout_hours": step.timeout_hours,
                    "escalation_role": step.escalation_role,
                }
                for step in config.steps
            ],
            "auto_approve_threshold": config.auto_approve_threshold,
            "require_manual_approval_above": config.require_manual_approval_above,
            "escalation_timeout_hours": config.escalation_timeout_hours,
            "max_approval_levels": config.max_approval_levels,
        }

    def _deserialize_workflow_config(
        self, data: Dict[str, Any]
    ) -> ApprovalWorkflowConfig:
        """Deserialize workflow configuration from dictionary."""
        steps = [
            ApprovalStep(
                level=ApprovalLevel(step_data["level"]),
                approver_role=step_data["approver_role"],
                required=step_data.get("required", True),
                auto_approve=step_data.get("auto_approve", False),
                timeout_hours=step_data.get("timeout_hours"),
                escalation_role=step_data.get("escalation_role"),
            )
            for step_data in data.get("steps", [])
        ]

        return ApprovalWorkflowConfig(
            steps=steps,
            auto_approve_threshold=data.get("auto_approve_threshold"),
            require_manual_approval_above=data.get("require_manual_approval_above"),
            escalation_timeout_hours=data.get("escalation_timeout_hours", 24),
            max_approval_levels=data.get("max_approval_levels", 3),
        )
