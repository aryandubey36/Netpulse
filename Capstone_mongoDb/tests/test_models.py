import pytest
from pydantic import ValidationError

from app.models import DeviceCreate


def test_ipv4_validation():
    with pytest.raises(ValidationError):
        DeviceCreate(device_id="S1", name="Server", device_type="server", ip_address="999.1.1.1")


def test_optional_location_defaults_for_backward_compatibility():
    payload = DeviceCreate(device_id="S1", name="Server", device_type="server", ip_address="10.0.0.1")
    assert payload.location is None
