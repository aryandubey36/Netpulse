from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.sagas.models import (
    AlertRule,
    IdempotencyRecord,
    Node,
    OutboxEvent,
    ProbeSlotReservation,
    SagaStepLog,
)


class SagaStepError(RuntimeError):
    pass


class TargetOnboardingSteps:
    def __init__(self, session_factory: sessionmaker):
        self.session_factory = session_factory

    def _run(
        self,
        saga_id: str,
        step_name: str,
        direction: str,
        target_ip: str,
        action: Callable[[Any], dict[str, Any]],
        event_type: str,
    ) -> dict[str, Any]:
        key = f"{saga_id}:{step_name}:{direction}"
        with self.session_factory.begin() as session:
            cached = session.get(IdempotencyRecord, key)
            if cached is not None and cached.status == "SUCCEEDED":
                return json.loads(cached.result_json)

            result = action(session)
            session.add(
                IdempotencyRecord(
                    idempotency_key=key,
                    status="SUCCEEDED",
                    result_json=json.dumps(result),
                )
            )
            session.add(
                OutboxEvent(
                    event_id=key,
                    idempotency_key=key,
                    event_type=event_type,
                    payload_json=json.dumps(
                        {"saga_id": saga_id, "target_ip": target_ip, **result}
                    ),
                )
            )
            transition_type = "StepCompensated" if direction == "COMPENSATE" else "StepCompleted"
            transition_key = f"{key}:{transition_type}"
            session.add(
                OutboxEvent(
                    event_id=transition_key,
                    idempotency_key=transition_key,
                    event_type=transition_type,
                    payload_json=json.dumps(
                        {
                            "saga_id": saga_id,
                            "step_name": step_name,
                            "direction": direction,
                            "target_ip": target_ip,
                            **result,
                        }
                    ),
                )
            )
            session.add(
                SagaStepLog(
                    saga_id=saga_id,
                    step_name=step_name,
                    direction=direction,
                    status=result.get("status", "SUCCEEDED"),
                )
            )
            return result

    def register_node(self, saga_id: str, target_ip: str) -> dict[str, Any]:
        def action(session):
            node = session.get(Node, target_ip)
            if node is None:
                session.add(Node(target_ip=target_ip, status="PROVISIONING"))
            else:
                node.status = "PROVISIONING"
            return {"status": "SUCCEEDED"}

        return self._run(saga_id, "register_node", "FORWARD", target_ip, action, "NodeRegistered")

    def assign_probe_slot(self, saga_id: str, target_ip: str) -> dict[str, Any]:
        def action(session):
            reservation = session.get(ProbeSlotReservation, target_ip)
            if reservation is None:
                session.add(ProbeSlotReservation(target_ip=target_ip, slot_name="poller-default"))
            return {"status": "SUCCEEDED", "slot_name": "poller-default"}

        return self._run(
            saga_id, "assign_probe_slot", "FORWARD", target_ip, action, "ProbeSlotAssigned"
        )

    def enable_alert_rule(self, saga_id: str, target_ip: str) -> dict[str, Any]:
        def action(session):
            rule = session.get(AlertRule, target_ip)
            if rule is None:
                session.add(AlertRule(target_ip=target_ip, enabled=True))
            else:
                rule.enabled = True
            return {"status": "SUCCEEDED"}

        return self._run(
            saga_id, "enable_alert_rule", "FORWARD", target_ip, action, "AlertRuleEnabled"
        )

    def disable_alert_rule(self, saga_id: str, target_ip: str) -> dict[str, Any]:
        def action(session):
            rule = session.get(AlertRule, target_ip)
            if rule is None or not rule.enabled:
                return {"status": "NO_OP_COMPENSATED"}
            rule.enabled = False
            return {"status": "SUCCEEDED"}

        return self._run(
            saga_id, "enable_alert_rule", "COMPENSATE", target_ip, action, "StepCompensated"
        )

    def release_probe_slot(self, saga_id: str, target_ip: str) -> dict[str, Any]:
        def action(session):
            reservation = session.get(ProbeSlotReservation, target_ip)
            if reservation is None:
                return {"status": "NO_OP_COMPENSATED"}
            session.delete(reservation)
            return {"status": "SUCCEEDED"}

        return self._run(
            saga_id, "assign_probe_slot", "COMPENSATE", target_ip, action, "StepCompensated"
        )

    def deactivate_node(self, saga_id: str, target_ip: str) -> dict[str, Any]:
        def action(session):
            node = session.get(Node, target_ip)
            if node is None or node.status == "DEPROVISIONED":
                return {"status": "NO_OP_COMPENSATED"}
            node.status = "DEPROVISIONED"
            return {"status": "SUCCEEDED"}

        return self._run(
            saga_id, "register_node", "COMPENSATE", target_ip, action, "StepCompensated"
        )