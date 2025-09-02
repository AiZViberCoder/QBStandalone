"""
Models package for the UFlow Invoicing System.

This module imports and exports all SQLAlchemy model classes for easy access
throughout the application. The models represent the core database schema
for the local PostgreSQL database that stores client policies, interpreted
rules, policy templates, invoice previews, and external transaction data.

Models included:
- ClientPolicy: Client-specific billing policies and configurations
- InterpretedRule: MCP-interpreted rules from natural language policies
- PolicyTemplate: Predefined policy templates for common billing scenarios
- InvoicePreview: Invoice previews for validation and approval workflow
- InvoiceLineItem: Structured line items for invoice previews
- ApprovalHistory: Audit trail for invoice approval workflow
- ExternalTransaction: Read-only access to external transaction data
- TransactionMetadata: Structured metadata for external transactions
- ProcessingLog: Transaction processing status and history tracking

This module ensures all models are properly registered with SQLAlchemy metadata
for Alembic migration detection and provides a centralized import location
for all database models throughout the application.
"""

# Import the declarative base and utilities
from app.database.base import (
    Base,
    BaseModel,
    DatabaseUtilities,
    PrimaryKeyMixin,
    TimestampMixin,
)

# Import core local database models
from .client_policies import ClientPolicy

# Import external database models
from .external_transactions import (
    ExternalBase,
    ExternalTransaction,
    ExternalTransactionUtils,
    ProcessingLog,
    TransactionMetadata,
)
from .interpreted_rules import InterpretedRule

# Import invoice preview and workflow models
from .invoice_previews import (
    ApprovalAction,
    ApprovalHistory,
    InvoiceLineItem,
    InvoicePreview,
    InvoiceStatus,
)
from .policy_templates import PolicyTemplate


# Ensure all models are registered with SQLAlchemy metadata
# This is crucial for Alembic to detect all models during migration generation
def _register_models():
    """
    Ensure all models are properly registered with SQLAlchemy metadata.

    This function forces the import and registration of all model classes
    with their respective declarative bases, ensuring that Alembic can
    detect all tables when generating migrations.
    """
    # Local database models (using Base from app.database.base)
    local_models = [
        ClientPolicy,
        InterpretedRule,
        PolicyTemplate,
        InvoicePreview,
        InvoiceLineItem,
        ApprovalHistory,
    ]

    # External database models (using ExternalBase)
    external_models = [ExternalTransaction, TransactionMetadata, ProcessingLog]

    # Verify all models are registered
    local_table_names = list(Base.metadata.tables.keys())
    external_table_names = list(ExternalBase.metadata.tables.keys())

    return {
        "local_models": len(local_models),
        "external_models": len(external_models),
        "local_tables": local_table_names,
        "external_tables": external_table_names,
    }


# Register models on import
_model_registration_info = _register_models()

# Export all models and utilities for easy importing
__all__ = [
    # Declarative bases and utilities
    "Base",
    "BaseModel",
    "TimestampMixin",
    "PrimaryKeyMixin",
    "DatabaseUtilities",
    "ExternalBase",
    # Core local database models
    "ClientPolicy",
    "InterpretedRule",
    "PolicyTemplate",
    # Invoice preview and workflow models
    "InvoicePreview",
    "InvoiceLineItem",
    "ApprovalHistory",
    "InvoiceStatus",
    "ApprovalAction",
    # External database models
    "ExternalTransaction",
    "TransactionMetadata",
    "ProcessingLog",
    "ExternalTransactionUtils",
    # Model registration info (for debugging)
    "_model_registration_info",
]

# Model relationship documentation
"""
Model Relationships:

Local Database (PostgreSQL):
- ClientPolicy (1) -> (N) InterpretedRule
- ClientPolicy (1) -> (N) InvoicePreview  
- InterpretedRule (1) -> (N) InvoicePreview
- InvoicePreview (1) -> (N) InvoiceLineItem
- InvoicePreview (1) -> (N) ApprovalHistory

External Database (Read-only):
- ExternalTransaction (1) -> (N) TransactionMetadata
- ExternalTransaction (1) -> (N) ProcessingLog

Cross-database relationships are handled at the application layer
through client_id foreign key references and business logic.
"""

# Configuration constants
MODEL_CONSTANTS = {
    "DEFAULT_CURRENCY": "USD",
    "DEFAULT_POLICY_VERSION": 1,
    "DEFAULT_CONFIDENCE_THRESHOLD": 0.7,
    "MAX_CLIENT_ID_LENGTH": 100,
    "MAX_INVOICE_NUMBER_LENGTH": 50,
    "DECIMAL_PRECISION": 12,
    "DECIMAL_SCALE": 2,
    "CONFIDENCE_PRECISION": 3,
    "CONFIDENCE_SCALE": 2,
}


# Validation utilities
def validate_client_id(client_id: str) -> bool:
    """
    Validate client ID format and length.

    Args:
        client_id: Client identifier to validate

    Returns:
        True if valid, False otherwise
    """
    if not client_id or not isinstance(client_id, str):
        return False

    if len(client_id) > MODEL_CONSTANTS["MAX_CLIENT_ID_LENGTH"]:
        return False

    # Add additional validation rules as needed
    return True


def validate_currency_code(currency: str) -> bool:
    """
    Validate currency code format (ISO 4217).

    Args:
        currency: Currency code to validate

    Returns:
        True if valid, False otherwise
    """
    if not currency or not isinstance(currency, str):
        return False

    return len(currency) == 3 and currency.isalpha() and currency.isupper()


def get_model_by_name(model_name: str):
    """
    Get model class by name.

    Args:
        model_name: Name of the model class

    Returns:
        Model class if found, None otherwise
    """
    model_map = {
        "ClientPolicy": ClientPolicy,
        "InterpretedRule": InterpretedRule,
        "PolicyTemplate": PolicyTemplate,
        "InvoicePreview": InvoicePreview,
        "InvoiceLineItem": InvoiceLineItem,
        "ApprovalHistory": ApprovalHistory,
        "ExternalTransaction": ExternalTransaction,
        "TransactionMetadata": TransactionMetadata,
        "ProcessingLog": ProcessingLog,
    }

    return model_map.get(model_name)


# Add validation utilities to exports
__all__.extend(
    [
        "MODEL_CONSTANTS",
        "validate_client_id",
        "validate_currency_code",
        "get_model_by_name",
    ]
)
