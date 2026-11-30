from pymongo.errors import DuplicateKeyError

from app.db.mongo import get_db
from app.db.collections import device_document, serialize_device, serialize_alert
from app.services.device_service import DeviceAlreadyExistsError


class MongoDeviceRepository:
    def __init__(self, db=None, devices_collection=None, alerts_collection=None):
        database = db if db is not None else get_db()
        self.devices = devices_collection if devices_collection is not None else database.devices
        self.alerts = alerts_collection if alerts_collection is not None else database.alerts

    def add_device(self, device):
        document = device_document(device)
        try:
            self.devices.insert_one(document)
        except DuplicateKeyError as exc:
            raise DeviceAlreadyExistsError(f"Device {device['device_id']} already exists") from exc
        return serialize_device(document)

    def list_devices(self):
        return [serialize_device(document) for document in self.devices.find({})]

    def get_device(self, device_id):
        document = self.devices.find_one({"device_id": device_id})
        return serialize_device(document)

    def update_status(self, device_id, status):
        document = self.devices.find_one_and_update(
            {"device_id": device_id},
            {"$set": {"status": status}},
            return_document=True,
        )
        return serialize_device(document)

    def save_alert(self, alert):
        document = dict(alert)
        self.alerts.insert_one(document)
        return serialize_alert(document)

    def list_alerts(self):
        return [serialize_alert(document) for document in self.alerts.find({})]
