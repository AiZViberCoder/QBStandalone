"""Add vLLM services and template versioning

Revision ID: 001
Revises:
Create Date: 2024-01-15 10:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create policy_template_versions table
    op.create_table(
        "policy_template_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("template_id", sa.String(length=50), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("policy_text", sa.Text(), nullable=False),
        sa.Column(
            "factors_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("changes", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("usage_count", sa.Integer(), nullable=False, default=0),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.Index("idx_policy_template_versions_template_id", "template_id"),
        sa.Index("idx_policy_template_versions_version", "version"),
        sa.Index("idx_policy_template_versions_is_active", "is_active"),
        sa.Index("idx_policy_template_versions_created_at", "created_at"),
        comment="Stores versioned policy templates with versioning information",
    )

    # Add versioning columns to policy_templates table
    op.add_column(
        "policy_templates",
        sa.Column("current_version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "policy_templates",
        sa.Column("total_versions", sa.Integer(), nullable=False, server_default="1"),
    )

    # Add indexes for versioning columns
    op.create_index(
        "idx_policy_templates_current_version", "policy_templates", ["current_version"]
    )
    op.create_index(
        "idx_policy_templates_total_versions", "policy_templates", ["total_versions"]
    )

    # Add unique constraint for template_id and version combination
    op.create_unique_constraint(
        "uq_policy_template_versions_template_version",
        "policy_template_versions",
        ["template_id", "version"],
    )


def downgrade() -> None:
    # Remove unique constraint
    op.drop_constraint(
        "uq_policy_template_versions_template_version",
        "policy_template_versions",
        type_="unique",
    )

    # Remove indexes
    op.drop_index("idx_policy_templates_total_versions", table_name="policy_templates")
    op.drop_index("idx_policy_templates_current_version", table_name="policy_templates")

    # Remove versioning columns from policy_templates table
    op.drop_column("policy_templates", "total_versions")
    op.drop_column("policy_templates", "current_version")

    # Drop policy_template_versions table
    op.drop_table("policy_template_versions")
