"""Add foreign key constraints

Revision ID: 0002
Revises: 0001
Create Date: 2024-01-01 12:00:00.000000

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    Add foreign key constraints to ensure referential integrity.
    
    This migration adds explicit foreign key constraints that may have been
    missed in the initial schema creation, ensuring proper relationships
    between tables and preventing orphaned records.
    """
    
    # Add foreign key constraints if they don't already exist
    # Note: Some constraints may already exist from the initial migration
    
    # Ensure interpreted_rules has proper foreign key to client_policies
    try:
        op.create_foreign_key(
            "fk_interpreted_rules_client_id_v2",
            "interpreted_rules",
            "client_policies",
            ["client_id"],
            ["client_id"],
            ondelete="CASCADE",
            onupdate="CASCADE"
        )
    except Exception:
        # Constraint may already exist
        pass
    
    # Ensure invoice_previews has proper foreign keys
    try:
        op.create_foreign_key(
            "fk_invoice_previews_client_id_v2",
            "invoice_previews",
            "client_policies",
            ["client_id"],
            ["client_id"],
            ondelete="CASCADE",
            onupdate="CASCADE"
        )
    except Exception:
        # Constraint may already exist
        pass
    
    try:
        op.create_foreign_key(
            "fk_invoice_previews_interpreted_rule_id_v2",
            "invoice_previews",
            "interpreted_rules",
            ["interpreted_rule_id"],
            ["id"],
            ondelete="SET NULL",
            onupdate="CASCADE"
        )
    except Exception:
        # Constraint may already exist
        pass
    
    # Add check constraints for data integrity
    try:
        op.create_check_constraint(
            "chk_invoice_previews_amounts_positive",
            "invoice_previews",
            "subtotal >= 0 AND total_amount >= 0 AND COALESCE(discount_amount, 0) >= 0 AND COALESCE(tax_amount, 0) >= 0"
        )
    except Exception:
        # Constraint may already exist
        pass
    
    try:
        op.create_check_constraint(
            "chk_invoice_previews_total_calculation",
            "invoice_previews",
            "total_amount = subtotal - COALESCE(discount_amount, 0) + COALESCE(tax_amount, 0)"
        )
    except Exception:
        # Constraint may already exist
        pass
    
    try:
        op.create_check_constraint(
            "chk_interpreted_rules_confidence_range",
            "interpreted_rules",
            "confidence_score IS NULL OR (confidence_score >= 0.00 AND confidence_score <= 1.00)"
        )
    except Exception:
        # Constraint may already exist
        pass
    
    try:
        op.create_check_constraint(
            "chk_client_policies_version_positive",
            "client_policies",
            "version > 0"
        )
    except Exception:
        # Constraint may already exist
        pass


def downgrade() -> None:
    """
    Remove foreign key constraints added in this migration.
    """
    
    # Drop check constraints
    try:
        op.drop_constraint("chk_client_policies_version_positive", "client_policies", type_="check")
    except Exception:
        pass
    
    try:
        op.drop_constraint("chk_interpreted_rules_confidence_range", "interpreted_rules", type_="check")
    except Exception:
        pass
    
    try:
        op.drop_constraint("chk_invoice_previews_total_calculation", "invoice_previews", type_="check")
    except Exception:
        pass
    
    try:
        op.drop_constraint("chk_invoice_previews_amounts_positive", "invoice_previews", type_="check")
    except Exception:
        pass
    
    # Drop foreign key constraints
    try:
        op.drop_constraint("fk_invoice_previews_interpreted_rule_id_v2", "invoice_previews", type_="foreignkey")
    except Exception:
        pass
    
    try:
        op.drop_constraint("fk_invoice_previews_client_id_v2", "invoice_previews", type_="foreignkey")
    except Exception:
        pass
    
    try:
        op.drop_constraint("fk_interpreted_rules_client_id_v2", "interpreted_rules", type_="foreignkey")
    except Exception:
        pass