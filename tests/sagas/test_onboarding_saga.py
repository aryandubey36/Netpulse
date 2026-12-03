import json

from sqlalchemy import func, select

from app.sagas.models import (
    AlertRule,
    Node,
    OutboxEvent,
    ProbeSlotReservation,
    SagaDeadLetter,
    SagaExecution,
)
from app.sagas.orchestrator import TargetOnboardingSaga
from app.sagas.steps import TargetOnboardingSteps


def test_happy_path_completes_all_onboarding_steps(session_factory):
    saga = TargetOnboardingSaga(session_factory, sleep=lambda _: None)
    saga_id = saga.execute("192.0.2.10", correlation_id="corr-happy")

    with session_factory() as session:
        assert session.get(SagaExecution, saga_id).status == "COMPLETED"
        assert session.get(Node, "192.0.2.10").status == "PROVISIONING"
        assert session.get(ProbeSlotReservation, "192.0.2.10") is not None
        assert session.get(AlertRule, "192.0.2.10").enabled is True


def test_step_three_failure_compensates_in_reverse_order(session_factory):
    steps = TargetOnboardingSteps(session_factory)
    steps.enable_alert_rule = lambda *_: (_ for _ in ()).throw(RuntimeError("alert service down"))
    saga = TargetOnboardingSaga(session_factory, steps=steps, sleep=lambda _: None)
    saga_id = saga.execute("192.0.2.11")

    with session_factory() as session:
        assert session.get(SagaExecution, saga_id).status == "ROLLED_BACK"
        assert session.get(ProbeSlotReservation, "192.0.2.11") is None
        assert session.get(Node, "192.0.2.11").status == "DEPROVISIONED"


def test_transient_compensation_failure_retries_then_rolls_back(session_factory):
    steps = TargetOnboardingSteps(session_factory)
    original_release = steps.release_probe_slot
    attempts = 0

    def flaky_release(saga_id, target_ip):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise RuntimeError("simulated database deadlock")
        return original_release(saga_id, target_ip)

    steps.release_probe_slot = flaky_release
    steps.enable_alert_rule = lambda *_: (_ for _ in ()).throw(RuntimeError("alert service down"))
    saga = TargetOnboardingSaga(session_factory, steps=steps, sleep=lambda _: None)
    saga_id = saga.execute("192.0.2.12")

    with session_factory() as session:
        assert attempts == 3
        assert session.get(SagaExecution, saga_id).status == "ROLLED_BACK"


def test_persistent_compensation_failure_can_be_resumed(session_factory):
    steps = TargetOnboardingSteps(session_factory)
    original_release = steps.release_probe_slot
    steps.release_probe_slot = lambda *_: (_ for _ in ()).throw(RuntimeError("database locked"))
    steps.enable_alert_rule = lambda *_: (_ for _ in ()).throw(RuntimeError("alert service down"))
    saga = TargetOnboardingSaga(session_factory, steps=steps, sleep=lambda _: None)
    saga_id = saga.execute("192.0.2.13")

    with session_factory() as session:
        execution = session.get(SagaExecution, saga_id)
        dead_letter = session.get(SagaDeadLetter, saga_id)
        assert execution.status == "COMPENSATION_FAILED"
        assert json.loads(dead_letter.compensation_queue_json) == ["assign_probe_slot", "register_node"]
        assert "database locked" in dead_letter.exception_trace
        intervention_count = session.scalar(
            select(func.count())
            .select_from(OutboxEvent)
            .where(OutboxEvent.event_type == "SagaInterventionRequired")
        )
        assert intervention_count == 1
        intervention = session.scalar(
            select(OutboxEvent).where(OutboxEvent.event_type == "SagaInterventionRequired")
        )
        assert intervention.priority == "HIGH"

    steps.release_probe_slot = lambda *_: (_ for _ in ()).throw(RuntimeError("still locked"))
    saga.resume_failed_compensation(saga_id)
    steps.release_probe_slot = original_release
    saga.resume_failed_compensation(saga_id)
    with session_factory() as session:
        assert session.get(SagaExecution, saga_id).status == "ROLLED_BACK"
        assert session.get(SagaDeadLetter, saga_id) is None