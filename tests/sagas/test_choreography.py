from app.sagas.choreography import (
    EscalationFailed,
    Incident,
    IncidentService,
    InProcessEventBus,
    NotificationService,
    ProbeMarkedOffline,
)


def test_failed_notification_compensates_incident_and_deduplicates(session_factory):
    bus = InProcessEventBus()
    IncidentService(session_factory, bus)
    NotificationService(
        bus,
        dispatch=lambda _: (_ for _ in ()).throw(RuntimeError("webhook unavailable")),
        max_attempts=2,
    )
    source = ProbeMarkedOffline(target_ip="192.0.2.30", correlation_id="corr-30")

    bus.publish(source)

    failure = next(event for event in bus.events if isinstance(event, EscalationFailed))
    assert all(event.correlation_id == source.correlation_id for event in bus.events)
    assert failure.causation_id is not None
    assert bus.publish(failure) is False
    with session_factory() as session:
        incident = session.query(Incident).filter_by(target_ip="192.0.2.30").one()
        assert incident.status == "ESCALATION_UNDELIVERED"
        assert incident.paging_active is False