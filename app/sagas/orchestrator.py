from __future__ import annotations

import json
import logging
import random
import time
import traceback
import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy import select

from app.sagas.models import OutboxEvent, SagaDeadLetter, SagaExecution
from app.sagas.steps import SagaStepError, TargetOnboardingSteps

logger = logging.getLogger(__name__)


class TargetOnboardingSaga:
    forward_steps = ("register_node", "assign_probe_slot", "enable_alert_rule")
    compensation_steps = {
        "register_node": "deactivate_node",
        "assign_probe_slot": "release_probe_slot",
        "enable_alert_rule": "disable_alert_rule",
    }

    def __init__(
        self,
        session_factory,
        steps: TargetOnboardingSteps | None = None,
        max_compensation_attempts: int = 3,
        base_backoff_seconds: float = 0.1,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[float], float] | None = None,
    ):
        self.session_factory = session_factory
        self.steps = steps or TargetOnboardingSteps(session_factory)
        self.max_compensation_attempts = max_compensation_attempts
        self.base_backoff_seconds = base_backoff_seconds
        self.sleep = sleep
        self.jitter = jitter or (lambda ceiling: random.uniform(0, ceiling))

    def execute(
        self,
        target_ip: str,
        saga_id: str | None = None,
        correlation_id: str | None = None,
    ) -> str:
        saga_id = saga_id or str(uuid.uuid4())
        correlation_id = correlation_id or str(uuid.uuid4())
        payload = {"target_ip": target_ip}
        with self.session_factory.begin() as session:
            session.add(
                SagaExecution(
                    saga_id=saga_id,
                    correlation_id=correlation_id,
                    workflow_type="TARGET_ONBOARDING",
                    status="RUNNING",
                    payload_json=json.dumps(payload),
                )
            )

        completed: list[str] = []
        for index, step_name in enumerate(self.forward_steps):
            with self.session_factory.begin() as session:
                execution = session.get(SagaExecution, saga_id)
                execution.current_step_index = index
            logger.info(
                "Running saga step",
                extra={"saga_id": saga_id, "correlation_id": correlation_id, "step": step_name},
            )
            try:
                getattr(self.steps, step_name)(saga_id, target_ip)
                completed.append(step_name)
            except Exception as error:
                with self.session_factory.begin() as session:
                    execution = session.get(SagaExecution, saga_id)
                    execution.error_reason = str(error)
                    execution.status = "COMPENSATING"
                self._compensate(saga_id, target_ip, list(reversed(completed)))
                return saga_id

        with self.session_factory.begin() as session:
            session.get(SagaExecution, saga_id).status = "COMPLETED"
        return saga_id

    def _compensate(self, saga_id: str, target_ip: str, queue: list[str]) -> None:
        for queue_index, forward_step in enumerate(queue):
            method_name = self.compensation_steps[forward_step]
            failure: Exception | None = None
            for attempt in range(self.max_compensation_attempts):
                try:
                    getattr(self.steps, method_name)(saga_id, target_ip)
                    failure = None
                    break
                except Exception as error:
                    failure = error
                    if attempt + 1 < self.max_compensation_attempts:
                        ceiling = self.base_backoff_seconds * (2**attempt)
                        self.sleep(self.jitter(ceiling))
            if failure is not None:
                remaining = queue[queue_index:]
                trace = "".join(traceback.format_exception(failure))
                with self.session_factory.begin() as session:
                    execution = session.get(SagaExecution, saga_id)
                    execution.status = "COMPENSATION_FAILED"
                    execution.error_reason = str(failure)
                    execution.compensation_queue_json = json.dumps(remaining)
                    session.merge(
                        SagaDeadLetter(
                            saga_id=saga_id,
                            failed_step_index=queue_index,
                            exception_trace=trace,
                            payload_json=execution.payload_json,
                            compensation_queue_json=json.dumps(remaining),
                        )
                    )
                    intervention = self._intervention_event(saga_id, remaining, failure)
                    existing_event = session.scalar(
                        select(OutboxEvent).where(OutboxEvent.event_id == intervention.event_id)
                    )
                    if existing_event is None:
                        session.add(intervention)
                return

        with self.session_factory.begin() as session:
            execution = session.get(SagaExecution, saga_id)
            execution.status = "ROLLED_BACK"
            execution.compensation_queue_json = "[]"

    @staticmethod
    def _intervention_event(saga_id: str, remaining: list[str], failure: Exception):
        key = f"{saga_id}:SagaInterventionRequired"
        return OutboxEvent(
            event_id=key,
            idempotency_key=key,
            event_type="SagaInterventionRequired",
            priority="HIGH",
            payload_json=json.dumps(
                {"saga_id": saga_id, "remaining_compensations": remaining, "error": str(failure)}
            ),
        )

    def resume_failed_compensation(self, saga_id: str) -> str:
        with self.session_factory() as session:
            execution = session.get(SagaExecution, saga_id)
            dead_letter = session.get(SagaDeadLetter, saga_id)
            if execution is None or dead_letter is None or execution.status != "COMPENSATION_FAILED":
                raise SagaStepError(f"No failed compensation is available for saga {saga_id}")
            target_ip = json.loads(execution.payload_json)["target_ip"]
            queue = json.loads(dead_letter.compensation_queue_json)
            correlation_id = execution.correlation_id

        with self.session_factory.begin() as session:
            session.get(SagaExecution, saga_id).status = "COMPENSATING"
        logger.info(
            "Resuming saga compensation",
            extra={"saga_id": saga_id, "correlation_id": correlation_id},
        )
        self._compensate(saga_id, target_ip, queue)
        with self.session_factory.begin() as session:
            execution = session.get(SagaExecution, saga_id)
            if execution.status == "ROLLED_BACK":
                session.delete(session.get(SagaDeadLetter, saga_id))
        return saga_id