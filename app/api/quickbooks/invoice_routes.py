"""
QuickBooks Invoice API routes
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.models.auth import UserInfo
from app.services.auth.dependencies import (
    get_current_admin_user,
    require_write_permission,
)
from app.services.quickbooks.invoice_service import (
    QuickBooksInvoiceError,
    quickbooks_invoice_service,
)

router = APIRouter(prefix="/quickbooks", tags=["QuickBooks Invoices"])


class SendInvoiceRequest(BaseModel):
    """Request model for sending invoice to QuickBooks"""

    preview_id: str


class SendInvoiceResponse(BaseModel):
    """Response model for invoice sending"""

    success: bool
    message: str
    quickbooks_invoice_id: Optional[str] = None
    quickbooks_response: Optional[dict] = None


class CustomerRequest(BaseModel):
    """Request model for customer operations"""

    customer_name: str


@router.post("/send-invoice", response_model=SendInvoiceResponse)
async def send_invoice_to_quickbooks(
    request: SendInvoiceRequest,
    current_user: UserInfo = Depends(require_write_permission),
):
    """
    Send invoice preview to QuickBooks
    """
    try:
        # First, get the invoice preview from database
        from app.database.connection import get_local_session
        from app.database.repositories import InvoicePreviewRepository

        async with get_local_session() as session:
            repo = InvoicePreviewRepository(session)
            invoice_preview = await repo.get_by_preview_id_async(request.preview_id)

            if not invoice_preview:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Invoice preview {request.preview_id} not found",
                )

            # Send to QuickBooks
            result = await quickbooks_invoice_service.send_invoice(invoice_preview)

            # Extract QuickBooks invoice ID from response
            qb_invoice_id = None
            if result and "QueryResponse" in result:
                invoice_data = result.get("QueryResponse", {}).get("Invoice", [])
                if invoice_data:
                    qb_invoice_id = invoice_data[0].get("Id")

            return SendInvoiceResponse(
                success=True,
                message="Invoice successfully sent to QuickBooks",
                quickbooks_invoice_id=qb_invoice_id,
                quickbooks_response=result,
            )

    except QuickBooksInvoiceError as e:
        return SendInvoiceResponse(success=False, message=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send invoice: {str(e)}",
        )


@router.get("/invoice/{quickbooks_invoice_id}")
async def get_quickbooks_invoice(
    quickbooks_invoice_id: str, current_user: UserInfo = Depends(get_current_admin_user)
):
    """
    Retrieve invoice from QuickBooks by ID
    """
    try:
        invoice_data = await quickbooks_invoice_service.get_invoice(
            quickbooks_invoice_id
        )
        return {"success": True, "invoice": invoice_data}
    except QuickBooksInvoiceError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/customer")
async def get_or_create_customer(
    request: CustomerRequest, current_user: UserInfo = Depends(require_write_permission)
):
    """
    Get or create customer in QuickBooks
    """
    try:
        customer = await quickbooks_invoice_service.get_customer(request.customer_name)

        if customer:
            return {
                "success": True,
                "customer": customer,
                "message": "Customer found/created successfully",
            }
        else:
            return {"success": False, "message": "Failed to get or create customer"}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Customer operation failed: {str(e)}",
        )


@router.get("/connection-status")
async def get_quickbooks_connection_status(
    current_user: UserInfo = Depends(get_current_admin_user),
):
    """
    Test QuickBooks connection status
    """
    result = await quickbooks_invoice_service.test_connection()
    return result


@router.get("/company-info")
async def get_company_info(current_user: UserInfo = Depends(get_current_admin_user)):
    """
    Get QuickBooks company information
    """
    try:
        # This would use the existing OAuth service to get company info
        from app.services.quickbooks.oauth_service import QuickBooksOAuthService

        oauth_service = QuickBooksOAuthService()
        access_token = await oauth_service.get_valid_access_token()

        if not access_token:
            return {"status": "error", "message": "No valid access token available"}

        return {
            "status": "connected",
            "message": "QuickBooks integration is active",
            "has_access_token": True,
        }

    except Exception as e:
        return {"status": "error", "message": f"Failed to get company info: {str(e)}"}
