from copy import deepcopy


def device_document(device: dict) -> dict:
    document = deepcopy(device)
    document.setdefault("location", None)
    return document


def serialize_device(document: dict) -> dict:
    if document is None:
        return None
    result = deepcopy(document)
    result.pop("_id", None)
    result.setdefault("location", None)
    return result


def serialize_alert(document: dict) -> dict:
    if document is None:
        return None
    result = deepcopy(document)
    result.pop("_id", None)
    return result


def ensure_indexes(db) -> None:
    db.devices.create_index("device_id", unique=True, name="device_id_1")
    db.alerts.create_index("device_id", name="alerts_device_id_1")
    db.alerts.create_index("timestamp", name="alerts_timestamp_1")
