from sqlalchemy import func, select

from app.sagas.models import OutboxEvent, ProbeSlotReservation
from app.sagas.steps import TargetOnboardingSteps


def test_duplicate_step_call_mutates_and_publishes_once(session_factory):
    steps = TargetOnboardingSteps(session_factory)
    steps.assign_probe_slot("saga-idempotent", "192.0.2.20")
    steps.assign_probe_slot("saga-idempotent", "192.0.2.20")

    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(ProbeSlotReservation)) == 1
        assert session.scalar(
            select(func.count()).select_from(OutboxEvent).where(
                OutboxEvent.event_type == "ProbeSlotAssigned"
            )
        ) == 1
        assert session.scalar(
            select(func.count()).select_from(OutboxEvent).where(
                OutboxEvent.event_type == "StepCompleted"
            )
        ) == 1


def test_compensating_a_missing_reservation_is_a_no_op(session_factory):
    steps = TargetOnboardingSteps(session_factory)
    result = steps.release_probe_slot("saga-no-op", "192.0.2.21")

    assert result["status"] == "NO_OP_COMPENSATED"
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(ProbeSlotReservation)) == 0