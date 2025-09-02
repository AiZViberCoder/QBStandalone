"""
QuickBooks Invoice Service for sending invoices to QuickBooks API
"""

import logging
from datetime import datetime
from typing import Any, Dict, Optional

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config.settings import settings
from app.database.connection import get_redis_client
from app.models.invoice_previews import InvoicePreview
from app.services.quickbooks.oauth_service import QuickBooksOAuthService

logger = logging.getLogger(__name__)


class QuickBooksInvoiceError(Exception):
    """Base exception for QuickBooks invoice operations"""

    pass


class QuickBooksInvoiceService:
    """Service for managing QuickBooks invoice operations"""

    def __init__(self):
        self.oauth_service = None  # Lazy initialization
        self.base_url = settings.quickbooks.base_url
        self.timeout = settings.quickbooks.request_timeout

    def _get_oauth_service(self):
        """Lazy initialization of OAuth service"""
        if self.oauth_service is None:
            self.oauth_service = QuickBooksOAuthService()
        return self.oauth_service

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError)),
    )
    async def send_invoice(self, invoice_preview: InvoicePreview) -> Dict[str, Any]:
        """
        Send invoice to QuickBooks API

        Args:
            invoice_preview: InvoicePreview object to send

        Returns:
            Dict containing QuickBooks invoice response
        """
        try:
            # Get valid access token
            oauth_service = self._get_oauth_service()
            access_token = await oauth_service.get_valid_access_token()
            if not access_token:
                raise QuickBooksInvoiceError("No valid access token available")

            # Get company ID (stored during OAuth flow)
            company_id = await self._get_company_id()
            if not company_id:
                raise QuickBooksInvoiceError("No company ID available")

            # Convert invoice to QuickBooks format
            qb_invoice_data = self._convert_to_quickbooks_format(invoice_preview)

            # Send to QuickBooks
            url = f"{self.base_url}/v3/company/{company_id}/invoice"
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            }

            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, headers=headers, json=qb_invoice_data)

                response.raise_for_status()
                result = response.json()

                logger.info(
                    f"Successfully sent invoice {invoice_preview.preview_id} to QuickBooks"
                )
                return result

        except httpx.HTTPStatusError as e:
            error_msg = (
                f"QuickBooks API error: {e.response.status_code} - {e.response.text}"
            )
            logger.error(error_msg)
            raise QuickBooksInvoiceError(error_msg)

        except Exception as e:
            error_msg = f"Failed to send invoice to QuickBooks: {str(e)}"
            logger.error(error_msg)
            raise QuickBooksInvoiceError(error_msg)

    async def get_invoice(self, quickbooks_invoice_id: str) -> Dict[str, Any]:
        """
        Retrieve invoice from QuickBooks API
        """
        try:
            access_token = await self.oauth_service.get_valid_access_token()
            if not access_token:
                raise QuickBooksInvoiceError("No valid access token available")

            company_id = await self._get_company_id()
            if not company_id:
                raise QuickBooksInvoiceError("No company ID available")

            url = f"{self.base_url}/v3/company/{company_id}/invoice/{quickbooks_invoice_id}"
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
            }

            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(url, headers=headers)
                response.raise_for_status()
                return response.json()

        except httpx.HTTPStatusError as e:
            error_msg = (
                f"Failed to get invoice from QuickBooks: {e.response.status_code}"
            )
            logger.error(error_msg)
            raise QuickBooksInvoiceError(error_msg)

    async def get_customer(self, customer_name: str) -> Optional[Dict[str, Any]]:
        """
        Get or create customer in QuickBooks
        """
        try:
            access_token = await self.oauth_service.get_valid_access_token()
            company_id = await self._get_company_id()

            # Search for existing customer
            query = f"SELECT * FROM Customer WHERE Name = '{customer_name}'"
            url = f"{self.base_url}/v3/company/{company_id}/query"

            headers = {
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
            }

            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    url, headers=headers, params={"query": query}
                )

                if response.status_code == 200:
                    result = response.json()
                    customers = result.get("QueryResponse", {}).get("Customer", [])
                    if customers:
                        return customers[0]

            # Customer not found, create new one
            return await self._create_customer(customer_name)

        except Exception as e:
            logger.error(f"Failed to get/create customer: {str(e)}")
            return None

    async def _create_customer(self, customer_name: str) -> Dict[str, Any]:
        """Create new customer in QuickBooks"""
        try:
            access_token = await self.oauth_service.get_valid_access_token()
            company_id = await self._get_company_id()

            customer_data = {"Customer": {"Name": customer_name, "Active": True}}

            url = f"{self.base_url}/v3/company/{company_id}/customer"
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            }

            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, headers=headers, json=customer_data)

                response.raise_for_status()
                result = response.json()
                return result.get("QueryResponse", {}).get("Customer", [{}])[0]

        except Exception as e:
            logger.error(f"Failed to create customer: {str(e)}")
            raise QuickBooksInvoiceError(f"Failed to create customer: {str(e)}")

    def _convert_to_quickbooks_format(
        self, invoice_preview: InvoicePreview
    ) -> Dict[str, Any]:
        """
        Convert InvoicePreview to QuickBooks invoice format
        """
        # This is a simplified conversion - in production you'd want more comprehensive mapping
        line_items = []

        for line_item in invoice_preview.line_items or []:
            line_items.append(
                {
                    "Amount": float(line_item.amount),
                    "DetailType": "SalesItemLineDetail",
                    "SalesItemLineDetail": {
                        "ItemRef": {
                            "value": "1",  # Default item - should be mapped properly
                            "name": line_item.description or "Service",
                        },
                        "UnitPrice": float(line_item.unit_price)
                        if line_item.unit_price
                        else float(line_item.amount),
                        "Qty": int(line_item.quantity) if line_item.quantity else 1,
                    },
                }
            )

        invoice_data = {
            "Invoice": {
                "CustomerRef": {
                    "value": "1",  # Should be resolved from customer lookup
                    "name": invoice_preview.client_id,  # Using client_id as customer name
                },
                "TxnDate": invoice_preview.invoice_date.strftime("%Y-%m-%d")
                if invoice_preview.invoice_date
                else datetime.now().strftime("%Y-%m-%d"),
                "DueDate": invoice_preview.due_date.strftime("%Y-%m-%d")
                if invoice_preview.due_date
                else None,
                "DocNumber": invoice_preview.preview_id,
                "Line": line_items,
                "TotalAmt": float(invoice_preview.total_amount)
                if invoice_preview.total_amount
                else 0.0,
            }
        }

        return invoice_data

    async def _get_company_id(self) -> Optional[str]:
        """Get stored company ID from OAuth flow"""
        try:
            redis_client = get_redis_client()
            company_id = await redis_client.get("quickbooks:company_id")
            return company_id.decode() if company_id else None
        except Exception as e:
            logger.error(f"Failed to get company ID: {str(e)}")
            return None

    async def test_connection(self) -> Dict[str, Any]:
        """
        Test QuickBooks API connection
        """
        try:
            access_token = await self.oauth_service.get_valid_access_token()
            if not access_token:
                return {"status": "error", "message": "No valid access token available"}

            company_id = await self._get_company_id()
            if not company_id:
                return {"status": "error", "message": "No company ID available"}

            # Test with a simple query
            url = f"{self.base_url}/v3/company/{company_id}/companyinfo/{company_id}"
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
            }

            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(url, headers=headers)

                if response.status_code == 200:
                    return {
                        "status": "connected",
                        "message": "QuickBooks connection successful",
                        "company_id": company_id,
                    }
                else:
                    return {
                        "status": "error",
                        "message": f"QuickBooks API returned status {response.status_code}",
                    }

        except Exception as e:
            return {"status": "error", "message": f"Connection test failed: {str(e)}"}


# Create singleton instance
quickbooks_invoice_service = QuickBooksInvoiceService()
