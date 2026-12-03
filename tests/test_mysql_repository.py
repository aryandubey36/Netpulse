from datetime import timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.models import Base
from app.models import DeviceCreate
from app.repositories.mysql_device_repository import MySqlDeviceRepository
from app.services.errors import DeviceAlreadyExistsError
from app.services.device_service import DeviceService


@pytest.fixture
def repository():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield MySqlDeviceRepository(session)
    engine.dispose()


@pytest.fixture
def device() -> DeviceCreate:
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
    )


def test_mysql_repository_round_trip(repository, device: DeviceCreate) -> None:
    service = DeviceService(repository)
    registered = service.register(device)
    assert service.get(device.device_id) == registered
    assert service.list() == [registered]
    assert service.update_status(device.device_id, "offline").status == "offline"
    service.update_status(device.device_id, "offline")
    alerts = service.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id
    assert alerts[0].timestamp.tzinfo == timezone.utc


def test_mysql_repository_translates_duplicate_device_id(
    repository, device: DeviceCreate
) -> None:
    repository.add_device(device)
    with pytest.raises(DeviceAlreadyExistsError):
        repository.add_device(device)