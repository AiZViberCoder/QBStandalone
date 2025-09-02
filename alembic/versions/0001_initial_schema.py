"""Initial schema

Revision ID: 0001
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    Create initial database schema for the UFlow Invoicing System.

    Creates tables in dependency order:
    1. policy_templates (no dependencies)
    2. client_policies (no dependencies)
    3. interpreted_rules (depends on client_policies)
    4. invoice_previews (depends on client_policies and interpreted_rules)
    """

    # Create policy_templates table
    op.create_table(
        "policy_templates",
        sa.Column(
            "id",
            sa.Integer(),
            autoincrement=True,
            nullable=False,
            comment="Primary key identifier",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Timestamp when the record was created",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Timestamp when the record was last updated",
        ),
        sa.Column(
            "template_id",
            sa.String(length=50),
            nullable=False,
            comment="Unique identifier for the policy template",
        ),
        sa.Column(
            "policy_text",
            sa.Text(),
            nullable=False,
            comment="Human-readable policy description in natural language",
        ),
        sa.Column(
            "factors_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="JSON structure containing policy parameters, rules, and calculation factors",
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
            comment="Detailed description of the template's purpose, usage, and applicability",
        ),
        sa.Column(
            "category",
            sa.String(length=50),
            nullable=True,
            comment="Category classification for organizing and filtering templates",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("template_id"),
        comment="Stores predefined policy templates for creating client-specific billing policies",
    )

    # Create indexes for policy_templates
    op.create_index(
        "ix_policy_templates_template_id", "policy_templates", ["template_id"]
    )
    op.create_index("ix_policy_templates_category", "policy_templates", ["category"])

    # Create client_policies table
    op.create_table(
        "client_policies",
        sa.Column(
            "id",
            sa.Integer(),
            autoincrement=True,
            nullable=False,
            comment="Primary key identifier",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Timestamp when the record was created",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Timestamp when the record was last updated",
        ),
        sa.Column(
            "client_id",
            sa.String(length=100),
            nullable=False,
            comment="Unique identifier for the client",
        ),
        sa.Column(
            "policy_text",
            sa.Text(),
            nullable=False,
            comment="Natural language description of the billing policy",
        ),
        sa.Column(
            "factors_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="JSONB field containing extracted billing factors and parameters",
        ),
        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            default=1,
            comment="Version number of the policy",
        ),
        sa.Column(
            "policy_history",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="JSONB field containing historical policy changes and audit trail",
        ),
        sa.Column(
            "active",
            sa.Boolean(),
            nullable=False,
            default=True,
            comment="Whether this policy is currently active",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("client_id"),
        comment="Stores client-specific billing policies and MCP formulas",
    )

    # Create indexes for client_policies
    op.create_index("idx_client_policies_client_id", "client_policies", ["client_id"])
    op.create_index("idx_client_policies_active", "client_policies", ["active"])
    op.create_index("idx_client_policies_version", "client_policies", ["version"])

    # Create interpreted_rules table
    op.create_table(
        "interpreted_rules",
        sa.Column(
            "id",
            sa.Integer(),
            autoincrement=True,
            nullable=False,
            comment="Primary key identifier",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Timestamp when the record was created",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Timestamp when the record was last updated",
        ),
        sa.Column(
            "client_id",
            sa.String(length=100),
            nullable=False,
            comment="Foreign key reference to client_policies.client_id",
        ),
        sa.Column(
            "policy_version",
            sa.Integer(),
            nullable=False,
            comment="Version of the policy that was interpreted",
        ),
        sa.Column(
            "parsed_rules",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="JSONB field containing the executable billing rules generated by MCP",
        ),
        sa.Column(
            "last_interpreted",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Timestamp when the rules were last interpreted by MCP",
        ),
        sa.Column(
            "confidence_score",
            sa.Numeric(precision=3, scale=2),
            nullable=True,
            comment="AI confidence score for the interpretation (0.00-1.00)",
        ),
        sa.Column(
            "validation_status",
            sa.String(length=20),
            nullable=False,
            default="pending",
            comment="Status of rule validation ('pending', 'validated', 'failed')",
        ),
        sa.ForeignKeyConstraint(
            ["client_id"], ["client_policies.client_id"], 
            ondelete="CASCADE", onupdate="CASCADE", name="fk_interpreted_rules_client_id"
        ),
        sa.PrimaryKeyConstraint("id"),
        comment="Stores MCP-interpreted billing rules from client policies",
    )

    # Create indexes for interpreted_rules
    op.create_index(
        "idx_interpreted_rules_client_id", "interpreted_rules", ["client_id"]
    )
    op.create_index(
        "idx_interpreted_rules_policy_version", "interpreted_rules", ["policy_version"]
    )
    op.create_index(
        "idx_interpreted_rules_validation_status",
        "interpreted_rules",
        ["validation_status"],
    )
    op.create_index(
        "idx_interpreted_rules_last_interpreted",
        "interpreted_rules",
        ["last_interpreted"],
    )
    op.create_index(
        "idx_interpreted_rules_client_version",
        "interpreted_rules",
        ["client_id", "policy_version"],
    )

    # Create invoice_previews table
    op.create_table(
        "invoice_previews",
        sa.Column(
            "id",
            sa.Integer(),
            autoincrement=True,
            nullable=False,
            comment="Primary key identifier",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Timestamp when the record was created",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Timestamp when the record was last updated",
        ),
        sa.Column(
            "preview_id",
            sa.String(length=100),
            nullable=False,
            comment="Unique identifier for the invoice preview",
        ),
        sa.Column(
            "client_id",
            sa.String(length=100),
            nullable=False,
            comment="Foreign key reference to client_policies.client_id",
        ),
        sa.Column(
            "interpreted_rule_id",
            sa.Integer(),
            nullable=True,
            comment="Foreign key reference to interpreted_rules.id",
        ),
        sa.Column(
            "invoice_date", sa.Date(), nullable=False, comment="Date of the invoice"
        ),
        sa.Column(
            "due_date", sa.Date(), nullable=True, comment="Due date for the invoice"
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            default="draft",
            comment="Status of the invoice preview (draft, pending_approval, approved, rejected, sent)",
        ),
        sa.Column(
            "line_items",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="JSONB field containing invoice line items",
        ),
        sa.Column(
            "calculation_details",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="JSONB field containing detailed calculation breakdown",
        ),
        sa.Column(
            "applied_policy",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="JSONB field containing the policy applied to generate this invoice",
        ),
        sa.Column(
            "subtotal",
            sa.Numeric(precision=10, scale=2),
            nullable=False,
            comment="Subtotal amount before discounts and taxes",
        ),
        sa.Column(
            "discount_amount",
            sa.Numeric(precision=10, scale=2),
            nullable=True,
            default=0.00,
            comment="Total discount amount applied",
        ),
        sa.Column(
            "tax_amount",
            sa.Numeric(precision=10, scale=2),
            nullable=True,
            default=0.00,
            comment="Total tax amount",
        ),
        sa.Column(
            "total_amount",
            sa.Numeric(precision=10, scale=2),
            nullable=False,
            comment="Final total amount for the invoice",
        ),
        sa.Column(
            "approved_by",
            sa.String(length=100),
            nullable=True,
            comment="User who approved the invoice preview",
        ),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp when the invoice was approved",
        ),
        sa.Column(
            "approval_notes",
            sa.Text(),
            nullable=True,
            comment="Notes from the approval process",
        ),
        sa.Column(
            "quickbooks_invoice_id",
            sa.String(length=100),
            nullable=True,
            comment="QuickBooks invoice ID after sending to QB",
        ),
        sa.Column(
            "sent_to_quickbooks_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp when invoice was sent to QuickBooks",
        ),
        sa.ForeignKeyConstraint(
            ["client_id"], ["client_policies.client_id"], 
            ondelete="CASCADE", onupdate="CASCADE", name="fk_invoice_previews_client_id"
        ),
        sa.ForeignKeyConstraint(
            ["interpreted_rule_id"], ["interpreted_rules.id"], 
            ondelete="SET NULL", onupdate="CASCADE", name="fk_invoice_previews_interpreted_rule_id"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("preview_id"),
        comment="Stores invoice previews before they are sent to QuickBooks",
    )

    # Create indexes for invoice_previews
    op.create_index(
        "idx_invoice_previews_preview_id", "invoice_previews", ["preview_id"]
    )
    op.create_index("idx_invoice_previews_client_id", "invoice_previews", ["client_id"])
    op.create_index("idx_invoice_previews_status", "invoice_previews", ["status"])
    op.create_index(
        "idx_invoice_previews_invoice_date", "invoice_previews", ["invoice_date"]
    )
    op.create_index("idx_invoice_previews_due_date", "invoice_previews", ["due_date"])
    op.create_index(
        "idx_invoice_previews_approved_by", "invoice_previews", ["approved_by"]
    )
    op.create_index(
        "idx_invoice_previews_quickbooks_invoice_id",
        "invoice_previews",
        ["quickbooks_invoice_id"],
    )

    # Create GIN indexes for JSONB columns for efficient querying
    op.create_index(
        "idx_policy_templates_factors_json_gin",
        "policy_templates",
        ["factors_json"],
        postgresql_using="gin",
    )
    op.create_index(
        "idx_client_policies_factors_json_gin",
        "client_policies",
        ["factors_json"],
        postgresql_using="gin",
    )
    op.create_index(
        "idx_client_policies_policy_history_gin",
        "client_policies",
        ["policy_history"],
        postgresql_using="gin",
    )
    op.create_index(
        "idx_interpreted_rules_parsed_rules_gin",
        "interpreted_rules",
        ["parsed_rules"],
        postgresql_using="gin",
    )
    op.create_index(
        "idx_invoice_previews_line_items_gin",
        "invoice_previews",
        ["line_items"],
        postgresql_using="gin",
    )
    op.create_index(
        "idx_invoice_previews_calculation_details_gin",
        "invoice_previews",
        ["calculation_details"],
        postgresql_using="gin",
    )
    op.create_index(
        "idx_invoice_previews_applied_policy_gin",
        "invoice_previews",
        ["applied_policy"],
        postgresql_using="gin",
    )


def downgrade() -> None:
    """
    Drop all tables in reverse dependency order.

    Drops tables in reverse order to handle foreign key constraints:
    1. invoice_previews (has foreign keys to client_policies and interpreted_rules)
    2. interpreted_rules (has foreign key to client_policies)
    3. client_policies (no dependencies)
    4. policy_templates (no dependencies)
    """

    # Drop GIN indexes first
    op.drop_index(
        "idx_invoice_previews_applied_policy_gin", table_name="invoice_previews"
    )
    op.drop_index(
        "idx_invoice_previews_calculation_details_gin", table_name="invoice_previews"
    )
    op.drop_index("idx_invoice_previews_line_items_gin", table_name="invoice_previews")
    op.drop_index(
        "idx_interpreted_rules_parsed_rules_gin", table_name="interpreted_rules"
    )
    op.drop_index(
        "idx_client_policies_policy_history_gin", table_name="client_policies"
    )
    op.drop_index("idx_client_policies_factors_json_gin", table_name="client_policies")
    op.drop_index(
        "idx_policy_templates_factors_json_gin", table_name="policy_templates"
    )

    # Drop invoice_previews table and its indexes
    op.drop_index(
        "idx_invoice_previews_quickbooks_invoice_id", table_name="invoice_previews"
    )
    op.drop_index("idx_invoice_previews_approved_by", table_name="invoice_previews")
    op.drop_index("idx_invoice_previews_due_date", table_name="invoice_previews")
    op.drop_index("idx_invoice_previews_invoice_date", table_name="invoice_previews")
    op.drop_index("idx_invoice_previews_status", table_name="invoice_previews")
    op.drop_index("idx_invoice_previews_client_id", table_name="invoice_previews")
    op.drop_index("idx_invoice_previews_preview_id", table_name="invoice_previews")
    op.drop_table("invoice_previews")

    # Drop interpreted_rules table and its indexes
    op.drop_index(
        "idx_interpreted_rules_last_interpreted", table_name="interpreted_rules"
    )
    op.drop_index(
        "idx_interpreted_rules_validation_status", table_name="interpreted_rules"
    )
    op.drop_index(
        "idx_interpreted_rules_policy_version", table_name="interpreted_rules"
    )
    op.drop_index("idx_interpreted_rules_client_id", table_name="interpreted_rules")
    op.drop_table("interpreted_rules")

    # Drop client_policies table and its indexes
    op.drop_index("idx_client_policies_version", table_name="client_policies")
    op.drop_index("idx_client_policies_active", table_name="client_policies")
    op.drop_index("idx_client_policies_client_id", table_name="client_policies")
    op.drop_table("client_policies")

    # Drop policy_templates table and its indexes
    op.drop_index("ix_policy_templates_category", table_name="policy_templates")
    op.drop_index("ix_policy_templates_template_id", table_name="policy_templates")
    op.drop_table("policy_templates")
