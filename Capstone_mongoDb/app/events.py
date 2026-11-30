from datetime import datetime, timezone


def create_offline_alert(repository, device_id: str) -> None:
    """Record an alert after an existing device transitions online to offline."""
    repository.save_alert({
        "device_id": device_id,
        "message": f"Device {device_id} changed to offline",
        "timestamp": datetime.now(timezone.utc),
    })
