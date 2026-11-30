import pytest

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


def device(status="online"):
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
        status=status,
    )


def test_register():
    service = DeviceService(InMemoryDeviceRepository())
    registered = service.register(device())
    assert registered["device_id"] == "RTR-101"


def test_duplicate_id():
    service = DeviceService(InMemoryDeviceRepository())
    service.register(device())
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device())


def test_missing_device():
    service = DeviceService(InMemoryDeviceRepository())
    with pytest.raises(DeviceNotFoundError):
        service.get("missing")


def test_initial_offline_has_no_alert():
    repository = InMemoryDeviceRepository()
    service = DeviceService(repository)
    service.register(device("offline"))
    assert repository.list_alerts() == []


def test_online_to_offline_creates_one_alert():
    repository = InMemoryDeviceRepository()
    service = DeviceService(repository)
    service.register(device())
    service.update_status("RTR-101", "offline")
    assert len(repository.list_alerts()) == 1


def test_repeated_offline_keeps_one_alert():
    repository = InMemoryDeviceRepository()
    service = DeviceService(repository)
    service.register(device())
    service.update_status("RTR-101", "offline")
    service.update_status("RTR-101", "offline")
    assert len(repository.list_alerts()) == 1
