from datetime import datetime
from ipaddress import ip_address
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DeviceCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"device_id": "RTR-101", "name": "Branch Router", "device_type": "router", "ip_address": "192.168.10.1", "status": "online", "location": "Branch 101"}})

    device_id: str
    name: str
    device_type: Literal["router", "switch", "server"]
    ip_address: str
    status: Literal["online", "offline"] = "online"
    location: str | None = None

    @field_validator("ip_address")
    @classmethod
    def validate_ipv4(cls, value: str) -> str:
        parsed = ip_address(value)
        if parsed.version != 4:
            raise ValueError("ip_address must be a valid IPv4 address")
        return str(parsed)


class DeviceResponse(BaseModel):
    device_id: str
    name: str
    device_type: Literal["router", "switch", "server"]
    ip_address: str
    status: Literal["online", "offline"]
    location: str | None = None


class StatusUpdate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"status": "offline"}})

    status: Literal["online", "offline"]


class AlertResponse(BaseModel):
    device_id: str
    message: str
    timestamp: datetime
