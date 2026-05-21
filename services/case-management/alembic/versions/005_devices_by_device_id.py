"""Drop unique hostname constraint — fleet keyed by device id (PK)

Revision ID: 005
"""
from typing import Sequence, Union

from alembic import op

revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index("uq_devices_tenant_hostname", table_name="devices")


def downgrade() -> None:
    import sqlalchemy as sa

    op.create_index(
        "uq_devices_tenant_hostname",
        "devices",
        ["tenant_id", "hostname"],
        unique=True,
        postgresql_where=sa.text("hostname IS NOT NULL"),
    )
