from __future__ import annotations

import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Callable, TypeVar

from pydantic import BaseModel, Field
from sqlalchemy import select

from app.sagas.models import Incident


class EventEnvelope(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    correlation_id: str
    causation_id: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ProbeMarkedOffline(EventEnvelope):
    target_ip: str


class IncidentOpened(EventEnvelope):
    target_ip: str
    incident_id: int


class EscalationNotified(EventEnvelope):
    target_ip: str
    incident_id: int


class EscalationFailed(EventEnvelope):
    target_ip: str
    incident_id: int
    error_reason: str


EventType = TypeVar("EventType", bound=EventEnvelope)


class InProcessEventBus:
    def __init__(self):
        self._handlers: dict[type[EventEnvelope], list[Callable]] = defaultdict(list)
        self._seen_event_ids: set[str] = set()
        self.events: list[EventEnvelope] = []
        self._pending: deque[EventEnvelope] = deque()

    def subscribe(self, event_type: type[EventType], handler: Callable[[EventType], None]) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: EventEnvelope) -> bool:
        if event.event_id in self._seen_event_ids:
            return False
        self._seen_event_ids.add(event.event_id)
        self.events.append(event)
        self._pending.append(event)
        while self._pending:
            current = self._pending.popleft()
            for handler in self._handlers[type(current)]:
                handler(current)
        return True


class IncidentService:
    def __init__(self, session_factory, bus: InProcessEventBus):
        self.session_factory = session_factory
        self.bus = bus
        bus.subscribe(ProbeMarkedOffline, self.open_incident)
        bus.subscribe(EscalationFailed, self.compensate_failed_escalation)

    def open_incident(self, event: ProbeMarkedOffline) -> None:
        with self.session_factory.begin() as session:
            incident = session.scalar(
                select(Incident).where(Incident.target_ip == event.target_ip)
            )
            if incident is None:
                incident = Incident(
                    target_ip=event.target_ip,
                    status="OPEN",
                    paging_active=True,
                )
                session.add(incident)
                session.flush()
            incident_id = incident.id
        self.bus.publish(
            IncidentOpened(
                target_ip=event.target_ip,
                incident_id=incident_id,
                correlation_id=event.correlation_id,
                causation_id=event.event_id,
            )
        )

    def compensate_failed_escalation(self, event: EscalationFailed) -> None:
        with self.session_factory.begin() as session:
            incident = session.get(Incident, event.incident_id)
            if incident is not None:
                incident.status = "ESCALATION_UNDELIVERED"
                incident.paging_active = False


class NotificationService:
    def __init__(
        self,
        bus: InProcessEventBus,
        dispatch: Callable[[IncidentOpened], None],
        max_attempts: int = 3,
    ):
        self.bus = bus
        self.dispatch = dispatch
        self.max_attempts = max_attempts
        bus.subscribe(IncidentOpened, self.notify)

    def notify(self, event: IncidentOpened) -> None:
        for _ in range(self.max_attempts):
            try:
                self.dispatch(event)
            except Exception:
                continue
            self.bus.publish(
                EscalationNotified(
                    target_ip=event.target_ip,
                    incident_id=event.incident_id,
                    correlation_id=event.correlation_id,
                    causation_id=event.event_id,
                )
            )
            return
        self.bus.publish(
            EscalationFailed(
                target_ip=event.target_ip,
                incident_id=event.incident_id,
                error_reason="Notification delivery failed after retries",
                correlation_id=event.correlation_id,
                causation_id=event.event_id,
            )
        )