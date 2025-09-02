"""
Invoice Approval Workflow API endpoints.

This module provides REST API endpoints for managing invoice approval workflows,
including multi-level approval, escalations, and approval history.
"""

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field

from app.services.invoicing.approval_workflow import (
    ApprovalLevel,
    ApprovalStep,
    ApprovalWorkflowConfig,
    ApprovalWorkflowService,
)
from app.services.invoicing.preview_service import InvoicePreviewService

logger = logging.getLogger(__name__)
router = APIRouter()


# Pydantic models for request/response
class ApprovalStepRequest(BaseModel):
    """Request model for approval step configuration"""

    level: ApprovalLevel
    approver_role: str
    required: bool = True
    auto_approve: bool = False
    timeout_hours: Optional[int] = None
    escalation_role: Optional[str] = None


class ApprovalWorkflowConfigRequest(BaseModel):
    """Request model for approval workflow configuration"""

    steps: List[ApprovalStepRequest]
    auto_approve_threshold: Optional[float] = None
    require_manual_approval_above: Optional[float] = None
    escalation_timeout_hours: int = 24
    max_approval_levels: int = 3


class SubmitForApprovalRequest(BaseModel):
    """Request model for submitting invoice for approval"""

    submitted_by: str = Field(..., description="User submitting for approval")
    workflow_config: Optional[ApprovalWorkflowConfigRequest] = Field(
        None, description="Custom workflow configuration"
    )
    notes: Optional[str] = Field(None, description="Submission notes")


class ApprovalActionRequest(BaseModel):
    """Request model for approval actions"""

    approved_by: str = Field(..., description="User performing the action")
    approver_role: str = Field(..., description="Role of the approver")
    notes: Optional[str] = Field(None, description="Action notes")


class EscalationRequest(BaseModel):
    """Request model for escalation actions"""

    escalated_by: str = Field(..., description="User escalating the approval")
    escalation_reason: str = Field(..., description="Reason for escalation")
    target_role: Optional[str] = Field(None, description="Target role for escalation")


class WorkflowStatusResponse(BaseModel):
    """Response model for workflow status"""

    preview_id: str
    has_workflow: bool
    status: Optional[str]
    current_step: Optional[int]
    current_level: Optional[str]
    current_approver_role: Optional[str]
    approval_history: List[Dict[str, Any]]
    escalations: List[Dict[str, Any]]
    submitted_by: Optional[str]
    submitted_at: Optional[str]


class PendingApprovalResponse(BaseModel):
    """Response model for pending approvals"""

    preview_id: str
    invoice_number: str
    client_id: str
    total_amount: float
    currency: str
    invoice_date: str
    due_date: str
    current_step: int
    current_level: str
    submitted_by: str
    submitted_at: str


class PendingApprovalListResponse(BaseModel):
    """Response model for pending approval lists"""

    pending_approvals: List[PendingApprovalResponse]
    total_count: int


# Dependency injection
def get_approval_workflow_service() -> ApprovalWorkflowService:
    """Get approval workflow service instance."""
    return ApprovalWorkflowService()


def get_preview_service() -> InvoicePreviewService:
    """Get invoice preview service instance."""
    return InvoicePreviewService()


# API Endpoints
@router.post("/{preview_id}/submit", response_model=Dict[str, Any])
async def submit_for_approval(
    request: SubmitForApprovalRequest,
    preview_id: str = Path(..., description="Invoice preview ID"),
    approval_service: ApprovalWorkflowService = Depends(get_approval_workflow_service),
):
    """
    Submit an invoice preview for approval workflow.

    Initiates the approval workflow for an invoice preview, either using
    the default workflow or a custom configuration.
    """
    try:
        # Convert request to service models if custom config provided
        workflow_config = None
        if request.workflow_config:
            steps = [
                ApprovalStep(
                    level=step.level,
                    approver_role=step.approver_role,
                    required=step.required,
                    auto_approve=step.auto_approve,
                    timeout_hours=step.timeout_hours,
                    escalation_role=step.escalation_role,
                )
                for step in request.workflow_config.steps
            ]

            workflow_config = ApprovalWorkflowConfig(
                steps=steps,
                auto_approve_threshold=request.workflow_config.auto_approve_threshold,
                require_manual_approval_above=request.workflow_config.require_manual_approval_above,
                escalation_timeout_hours=request.workflow_config.escalation_timeout_hours,
                max_approval_levels=request.workflow_config.max_approval_levels,
            )

        result = approval_service.submit_for_approval(
            preview_id=preview_id,
            submitted_by=request.submitted_by,
            workflow_config=workflow_config,
            notes=request.notes,
        )

        return result

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Error submitting for approval: {e}")
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.post("/{preview_id}/approve", response_model=Dict[str, Any])
async def approve_step(
    request: ApprovalActionRequest,
    preview_id: str = Path(..., description="Invoice preview ID"),
    approval_service: ApprovalWorkflowService = Depends(get_approval_workflow_service),
):
    """
    Approve a specific step in the approval workflow.

    Approves the current step in the approval workflow and moves to the next step
    if applicable, or marks the invoice as fully approved.
    """
    try:
        result = approval_service.approve_step(
            preview_id=preview_id,
            approved_by=request.approved_by,
            approver_role=request.approver_role,
            notes=request.notes,
        )

        return result

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error approving step: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/{preview_id}/reject", response_model=Dict[str, Any])
async def reject_step(
    request: ApprovalActionRequest,
    preview_id: str = Path(..., description="Invoice preview ID"),
    approval_service: ApprovalWorkflowService = Depends(get_approval_workflow_service),
):
    """
    Reject a specific step in the approval workflow.

    Rejects the current step in the approval workflow and marks the invoice
    as rejected, requiring resubmission.
    """
    try:
        result = approval_service.reject_step(
            preview_id=preview_id,
            rejected_by=request.approved_by,  # Using approved_by field for rejector
            approver_role=request.approver_role,
            notes=request.notes,
        )

        return result

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error rejecting step: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/{preview_id}/escalate", response_model=Dict[str, Any])
async def escalate_approval(
    request: EscalationRequest,
    preview_id: str = Path(..., description="Invoice preview ID"),
    approval_service: ApprovalWorkflowService = Depends(get_approval_workflow_service),
):
    """
    Escalate an approval to a higher level.

    Escalates the current approval step to a higher-level approver,
    either using the configured escalation role or a custom target role.
    """
    try:
        result = approval_service.escalate_approval(
            preview_id=preview_id,
            escalated_by=request.escalated_by,
            escalation_reason=request.escalation_reason,
            target_role=request.target_role,
        )

        return result

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error escalating approval: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/{preview_id}/status", response_model=WorkflowStatusResponse)
async def get_workflow_status(
    preview_id: str = Path(..., description="Invoice preview ID"),
    approval_service: ApprovalWorkflowService = Depends(get_approval_workflow_service),
):
    """
    Get current workflow status for an invoice preview.

    Returns the current status of the approval workflow including
    current step, approver role, and complete approval history.
    """
    try:
        status = approval_service.get_workflow_status(preview_id)
        return WorkflowStatusResponse(**status)

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting workflow status: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/pending/{approver_role}", response_model=PendingApprovalListResponse)
async def get_pending_approvals_by_role(
    approver_role: str = Path(..., description="Role to check for pending approvals"),
    approval_service: ApprovalWorkflowService = Depends(get_approval_workflow_service),
):
    """
    Get all pending approvals for a specific role.

    Returns a list of all invoice previews that are pending approval
    by the specified role.
    """
    try:
        pending_approvals = approval_service.get_pending_approvals_by_role(
            approver_role
        )

        return PendingApprovalListResponse(
            pending_approvals=[
                PendingApprovalResponse(**approval) for approval in pending_approvals
            ],
            total_count=len(pending_approvals),
        )

    except Exception as e:
        logger.error(f"Error getting pending approvals: {e}")
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.get("/pending", response_model=PendingApprovalListResponse)
async def get_all_pending_approvals(
    preview_service: InvoicePreviewService = Depends(get_preview_service),
):
    """
    Get all pending approvals across all roles.

    Returns a list of all invoice previews that are currently pending approval.
    """
    try:
        pending_previews = preview_service.get_pending_approval_previews()

        pending_approvals = []
        for preview in pending_previews:
            workflow_data = preview.metadata.get("approval_workflow", {})
            if workflow_data:
                pending_approvals.append(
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

        return PendingApprovalListResponse(
            pending_approvals=[
                PendingApprovalResponse(**approval) for approval in pending_approvals
            ],
            total_count=len(pending_approvals),
        )

    except Exception as e:
        logger.error(f"Error getting all pending approvals: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/workflow-config/default")
async def get_default_workflow_config(
    approval_service: ApprovalWorkflowService = Depends(get_approval_workflow_service),
):
    """
    Get the default approval workflow configuration.

    Returns the default workflow configuration that is used when
    no custom configuration is provided.
    """
    try:
        default_config = approval_service.default_workflow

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
                for step in default_config.steps
            ],
            "auto_approve_threshold": default_config.auto_approve_threshold,
            "require_manual_approval_above": default_config.require_manual_approval_above,
            "escalation_timeout_hours": default_config.escalation_timeout_hours,
            "max_approval_levels": default_config.max_approval_levels,
        }

    except Exception as e:
        logger.error(f"Error getting default workflow config: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/workflow-config/validate")
async def validate_workflow_config(request: ApprovalWorkflowConfigRequest):
    """
    Validate a custom approval workflow configuration.

    Validates that the provided workflow configuration is valid and
    can be used for approval workflows.
    """
    try:
        # Validate steps
        if not request.steps:
            raise HTTPException(
                status_code=400, detail="At least one approval step is required"
            )

        # Check for duplicate roles in steps
        roles = [step.approver_role for step in request.steps]
        if len(roles) != len(set(roles)):
            raise HTTPException(
                status_code=400, detail="Duplicate approver roles are not allowed"
            )

        # Validate thresholds
        if (
            request.auto_approve_threshold is not None
            and request.auto_approve_threshold < 0
        ):
            raise HTTPException(
                status_code=400, detail="Auto-approve threshold must be non-negative"
            )

        if (
            request.require_manual_approval_above is not None
            and request.require_manual_approval_above < 0
        ):
            raise HTTPException(
                status_code=400, detail="Manual approval threshold must be non-negative"
            )

        # Validate timeouts
        if request.escalation_timeout_hours <= 0:
            raise HTTPException(
                status_code=400, detail="Escalation timeout must be positive"
            )

        if request.max_approval_levels <= 0:
            raise HTTPException(
                status_code=400, detail="Maximum approval levels must be positive"
            )

        return {
            "is_valid": True,
            "message": "Workflow configuration is valid",
            "steps_count": len(request.steps),
            "estimated_max_duration_hours": sum(
                step.timeout_hours or 24 for step in request.steps
            ),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error validating workflow config: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
