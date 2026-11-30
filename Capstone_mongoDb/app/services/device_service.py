from app.events import create_offline_alert


class DeviceAlreadyExistsError(Exception):
    pass


class DeviceNotFoundError(Exception):
    pass


class DeviceService:
    def __init__(self, repository):
        self.repository = repository

    def register(self, device):
        if self.repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(f"Device {device.device_id} already exists")
        return self.repository.add_device(device.model_dump())

    def list(self):
        return self.repository.list_devices()

    def get(self, device_id: str):
        device = self.repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(f"Device {device_id} was not found")
        return device

    def update_status(self, device_id: str, status: str):
        device = self.repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(f"Device {device_id} was not found")

        previous_status = device["status"]
        updated = self.repository.update_status(device_id, status)
        if previous_status == "online" and status == "offline":
            create_offline_alert(self.repository, device_id)
        return updated
