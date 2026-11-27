"""Remove redundant device ID index.

Revision ID: 0003_device_id_index
Revises: 0002_location
"""

from typing import Sequence, Union

from alembic import op


revision: str = "0003_device_id_index"
down_revision: Union[str, None] = "0002_location"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index("ix_devices_device_id", table_name="devices")


def downgrade() -> None:
    op.create_index(
        "ix_devices_device_id", "devices", ["device_id"], unique=True
    )