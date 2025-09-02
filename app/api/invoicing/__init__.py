"""
Invoice Preview API module.

This module provides REST API endpoints for invoice preview management,
approval workflows, and invoice generation.
"""

from fastapi import APIRouter

from app.api.invoicing.approval import router as approval_router
from app.api.invoicing.generation import router as generation_router
from app.api.invoicing.preview import router as preview_router

# Create main invoicing router
router = APIRouter(prefix="/invoicing", tags=["invoicing"])

# Include sub-routers
router.include_router(preview_router, prefix="/preview", tags=["invoice-preview"])
router.include_router(approval_router, prefix="/approval", tags=["approval-workflow"])
router.include_router(
    generation_router, prefix="/generation", tags=["invoice-generation"]
)
