"""Add Saga execution, idempotency, outbox, and domain tables.

Revision ID: 0004_saga_workflows
Revises: 0003_device_id_index
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0004_saga_workflows"
down_revision: Union[str, None] = "0003_device_id_index"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "saga_executions",
        sa.Column("saga_id", sa.String(36), primary_key=True),
        sa.Column("correlation_id", sa.String(36), nullable=False),
        sa.Column("workflow_type", sa.String(100), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("current_step_index", sa.Integer(), nullable=False),
        sa.Column("compensation_queue_json", sa.Text(), nullable=False),
        sa.Column("error_reason", sa.Text(), nullable=True),
    )
    op.create_index("ix_saga_executions_correlation_id", "saga_executions", ["correlation_id"])
    op.create_table(
        "saga_step_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
        sa.Column("saga_id", sa.String(36), sa.ForeignKey("saga_executions.saga_id"), nullable=False),
        sa.Column("step_name", sa.String(100), nullable=False),
        sa.Column("direction", sa.String(16), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_saga_step_logs_saga_id", "saga_step_logs", ["saga_id"])
    op.create_table(
        "idempotency_records",
        sa.Column("idempotency_key", sa.String(200), primary_key=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("result_json", sa.Text(), nullable=False),
    )
    op.create_table(
        "outbox_events",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
        sa.Column("event_id", sa.String(200), nullable=False, unique=True),
        sa.Column("idempotency_key", sa.String(200), nullable=False, unique=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("priority", sa.String(16), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_outbox_events_event_type", "outbox_events", ["event_type"])
    op.create_table(
        "saga_dead_letters",
        sa.Column(
            "saga_id",
            sa.String(36),
            sa.ForeignKey("saga_executions.saga_id"),
            primary_key=True,
        ),
        sa.Column("failed_step_index", sa.Integer(), nullable=False),
        sa.Column("exception_trace", sa.Text(), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("compensation_queue_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "nodes",
        sa.Column("target_ip", sa.String(64), primary_key=True),
        sa.Column("status", sa.String(32), nullable=False),
    )
    op.create_table(
        "probe_slot_reservations",
        sa.Column("target_ip", sa.String(64), primary_key=True),
        sa.Column("slot_name", sa.String(100), nullable=False),
    )
    op.create_table(
        "alert_rules",
        sa.Column("target_ip", sa.String(64), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
    )
    op.create_table(
        "incidents",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
        sa.Column("target_ip", sa.String(64), nullable=False, unique=True),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("paging_active", sa.Boolean(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("incidents")
    op.drop_table("alert_rules")
    op.drop_table("probe_slot_reservations")
    op.drop_table("nodes")
    op.drop_table("saga_dead_letters")
    op.drop_index("ix_outbox_events_event_type", table_name="outbox_events")
    op.drop_table("outbox_events")
    op.drop_table("idempotency_records")
    op.drop_index("ix_saga_step_logs_saga_id", table_name="saga_step_logs")
    op.drop_table("saga_step_logs")
    op.drop_index("ix_saga_executions_correlation_id", table_name="saga_executions")
    op.drop_table("saga_executions")