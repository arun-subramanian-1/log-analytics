"""external_tickets — portal case to Jira/SF keys

Revision ID: 003
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "external_tickets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("external_key", sa.String(64), nullable=False),
        sa.Column("external_url", sa.Text(), nullable=False),
        sa.Column("product", sa.String(128), nullable=False),
        sa.Column("error_id", sa.String(256), nullable=False),
        sa.Column("idempotency_key", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("case_id", "provider", name="uq_external_ticket_case_provider"),
        sa.UniqueConstraint("tenant_id", "provider", "product", "error_id", name="uq_external_ticket_error"),
    )


def downgrade() -> None:
    op.drop_table("external_tickets")
