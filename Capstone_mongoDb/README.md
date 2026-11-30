# Netpulse Device API

A FastAPI modular monolith for registering network devices and recording offline-transition alerts. It uses an in-memory repository for local tests and PyMongo for persistent MongoDB storage.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

## Run

Start with in-memory storage:

```bash
REPOSITORY_BACKEND=memory uvicorn app.main:app --reload
```

Start with MongoDB:

```bash
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs and http://127.0.0.1:8000/openapi.json.

MongoDB must be available at `MONGODB_URI`. The app creates `netpulse_db.devices` and `netpulse_db.alerts` and ensures indexes at startup.

## Verify MongoDB and indexes

```bash
python -c "from app.db.mongo import get_db; from app.db.collections import ensure_indexes; db=get_db(); ensure_indexes(db); print(db.list_collection_names()); print(db.devices.index_information())"
```

## Tests

```bash
python -m pytest -q
```

## Swagger alert check

Register `RTR-101` as online, PATCH it to offline, and inspect `/alerts`. Repeat the offline PATCH: the count remains 1. Re-posting the same ID returns 409.

## Architecture

- Routes translate service exceptions to HTTP 404/409 responses.
- DeviceService owns duplicate, missing-device, and offline-transition rules.
- Repositories own storage details and can be swapped without changing service rules.
- Events creates offline alert payloads only through repository methods.
- MongoDB collections store persisted devices and alerts; indexes enforce unique device IDs and efficient alert lookups.
