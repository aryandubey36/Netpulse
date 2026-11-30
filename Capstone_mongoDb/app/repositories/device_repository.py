from copy import deepcopy


class InMemoryDeviceRepository:
    def __init__(self):
        self.devices = {}
        self.alerts = []

    def add_device(self, device):
        stored = deepcopy(device)
        self.devices[stored["device_id"]] = stored
        return deepcopy(stored)

    def list_devices(self):
        return deepcopy(list(self.devices.values()))

    def get_device(self, device_id):
        stored = self.devices.get(device_id)
        return deepcopy(stored) if stored is not None else None

    def update_status(self, device_id, status):
        if device_id not in self.devices:
            return None
        self.devices[device_id]["status"] = status
        return deepcopy(self.devices[device_id])

    def save_alert(self, alert):
        stored = deepcopy(alert)
        self.alerts.append(stored)
        return deepcopy(stored)

    def list_alerts(self):
        return deepcopy(self.alerts)
