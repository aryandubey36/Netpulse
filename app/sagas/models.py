from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class SagaExecution(Base):
    __tablename__ = "saga_executions"

    saga_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    correlation_id: Mapped[str] = mapped_column(String(36), index=True)
    workflow_type: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(32), default="PENDING")
    payload_json: Mapped[str] = mapped_column(Text)
    current_step_index: Mapped[int] = mapped_column(Integer, default=0)
    compensation_queue_json: Mapped[str] = mapped_column(Text, default="[]")
    error_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class SagaStepLog(Base):
    __tablename__ = "saga_step_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    saga_id: Mapped[str] = mapped_column(ForeignKey("saga_executions.saga_id"), index=True)
    step_name: Mapped[str] = mapped_column(String(100))
    direction: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"

    idempotency_key: Mapped[str] = mapped_column(String(200), primary_key=True)
    status: Mapped[str] = mapped_column(String(32))
    result_json: Mapped[str] = mapped_column(Text)


class OutboxEvent(Base):
    __tablename__ = "outbox_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(200), unique=True)
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True)
    event_type: Mapped[str] = mapped_column(String(100), index=True)
    priority: Mapped[str] = mapped_column(String(16), default="NORMAL")
    payload_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class SagaDeadLetter(Base):
    __tablename__ = "saga_dead_letters"

    saga_id: Mapped[str] = mapped_column(ForeignKey("saga_executions.saga_id"), primary_key=True)
    failed_step_index: Mapped[int] = mapped_column(Integer)
    exception_trace: Mapped[str] = mapped_column(Text)
    payload_json: Mapped[str] = mapped_column(Text)
    compensation_queue_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class Node(Base):
    __tablename__ = "nodes"

    target_ip: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(32))


class ProbeSlotReservation(Base):
    __tablename__ = "probe_slot_reservations"

    target_ip: Mapped[str] = mapped_column(String(64), primary_key=True)
    slot_name: Mapped[str] = mapped_column(String(100))


class AlertRule(Base):
    __tablename__ = "alert_rules"

    target_ip: Mapped[str] = mapped_column(String(64), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (UniqueConstraint("target_ip", name="uq_incident_target"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target_ip: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(40))
    paging_active: Mapped[bool] = mapped_column(Boolean, default=True)


def create_session_factory(database_url: str = "sqlite+pysqlite:///:memory:"):
    engine_options = {}
    if database_url.endswith(":memory:"):
        engine_options = {
            "connect_args": {"check_same_thread": False},
            "poolclass": StaticPool,
        }
    engine = create_engine(database_url, **engine_options)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)