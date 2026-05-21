"""device_events table and unique hostname per tenant

Revision ID: 004
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Keep one row per (tenant_id, hostname); re-point cases to the survivor.
    op.execute(
        """
        WITH ranked AS (
            SELECT id, tenant_id, hostname,
                   ROW_NUMBER() OVER (
                       PARTITION BY tenant_id, hostname
                       ORDER BY last_seen_at DESC NULLS LAST, created_at DESC
                   ) AS rn
            FROM devices
            WHERE hostname IS NOT NULL
        ),
        dupes AS (SELECT id AS drop_id, tenant_id, hostname FROM ranked WHERE rn > 1),
        keepers AS (SELECT id AS keep_id, tenant_id, hostname FROM ranked WHERE rn = 1)
        UPDATE cases c
        SET device_id = k.keep_id
        FROM dupes d
        JOIN keepers k ON k.tenant_id = d.tenant_id AND k.hostname = d.hostname
        WHERE c.device_id = d.drop_id
        """
    )
    op.execute(
        """
        WITH ranked AS (
            SELECT id, tenant_id, hostname,
                   ROW_NUMBER() OVER (
                       PARTITION BY tenant_id, hostname
                       ORDER BY last_seen_at DESC NULLS LAST, created_at DESC
                   ) AS rn
            FROM devices
            WHERE hostname IS NOT NULL
        )
        DELETE FROM devices
        WHERE id IN (SELECT id FROM ranked WHERE rn > 1)
        """
    )
    op.create_index(
        "uq_devices_tenant_hostname",
        "devices",
        ["tenant_id", "hostname"],
        unique=True,
        postgresql_where=sa.text("hostname IS NOT NULL"),
    )
    op.create_table(
        "device_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("device_id", sa.String(36), sa.ForeignKey("devices.id"), nullable=True),
        sa.Column("hostname", sa.String(255), nullable=True),
        sa.Column("product", sa.String(128), nullable=True),
        sa.Column("error_id", sa.String(256), nullable=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id"), nullable=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("app_version", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_device_events_tenant_created", "device_events", ["tenant_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_device_events_tenant_created", table_name="device_events")
    op.drop_table("device_events")
    op.drop_index("uq_devices_tenant_hostname", table_name="devices")
