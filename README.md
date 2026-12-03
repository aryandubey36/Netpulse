# NetPulse

A FastAPI device-monitoring API. It uses an in-memory repository by default and can use MySQL for persistent storage.

## Start

From the project root, create and activate a virtual environment, install dependencies, and start the server:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

On Windows, activate with `.venv\Scripts\activate` instead. Open http://127.0.0.1:8000/docs for Swagger UI, or http://127.0.0.1:8000/openapi.json for the generated API schema. FastAPI builds this schema from the routes, response declarations, and Pydantic models.

## Swagger walkthrough

Restart the server for a clean in-memory state, then use **Try it out** and **Execute** for each request:

1. `POST /devices` with the following body; expect 201:

   ```json
   {"device_id":"RTR-101","name":"Branch Router","device_type":"router","ip_address":"192.168.10.1","status":"online"}
   ```

2. `PATCH /devices/{device_id}/status` with `RTR-101` as the ID and `{"status":"offline"}` as the body; expect 200.
3. Execute `GET /alerts`; expect one alert. Repeat the same PATCH and GET; the alert count remains one. Registering `RTR-101` again returns 409. Use a different ID or restart if it already exists.

Run the automated tests from the project root:

```bash
python -m pytest -q tests
```

## MySQL

Copy `.env.example` to `.env`, set the MySQL credentials, and make sure MySQL is running and the configured database and user already exist. Install dependencies and apply the included migrations from the project root:

```bash
python -m pip install -r requirements.txt
alembic upgrade head
alembic current
```

The checked-in initial migration creates `devices` and `alerts`; the second adds the nullable `devices.location` column. The current revision should be `0002_location (head)`. Start the API with `NETPULSE_REPOSITORY=mysql` in `.env`:

```bash
uvicorn app.main:app --reload
```

For later model changes, update the ORM model, then generate and apply a migration:

```bash
alembic revision --autogenerate -m "describe schema change"
alembic upgrade head
alembic current
alembic downgrade -1
alembic upgrade head
```

The initial migration is already included, so do not generate `create devices and alerts tables` a second time. An in-memory test run does not require MySQL.

## Architecture

- **Routes** validate HTTP requests and translate service errors to HTTP responses.
- **Service** enforces uniqueness, missing-device checks, and status-transition rules.
- **Repository contract** (`DeviceRepository`) describes storage operations. `InMemoryDeviceRepository` and `MySqlDeviceRepository` implement that same interface and return Pydantic domain objects, not ORM sessions or rows.
- **Events** create UTC-stamped offline alerts and save them through the repository.
- **Database models and Alembic** define persisted tables and version schema changes independently from API schemas.

`DeviceService` depends on the repository contract, not either storage implementation. The route dependency injects the configured repository; replacing storage therefore changes wiring and persistence code, while registration, missing-device checks, status transitions, and alert rules remain in the service. In-memory mode is useful for isolated tests; MySQL mode persists devices and alerts across restarts. Production deployments should also account for transaction boundaries and concurrent duplicate registrations.

## React + Vite

The React + TypeScript frontend lives in `frontend/` beside the FastAPI `app/` package. The API allows the Vite origin `http://localhost:5173` through CORS. Start the backend from the repository root:

```bash
source .venv/bin/activate
uvicorn app.main:app --reload
```

In a second terminal, configure and run the frontend:

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open http://localhost:5173. The dashboard reads health, device, and alert data; it supports device registration and status updates with loading and error feedback. The API currently has no delete route, so the UI does not offer a delete action. API requests are centralized in `frontend/src/api/client.ts` and use `VITE_API_BASE_URL`.

## Copilot Workflow

Repository-wide guidance is in `.github/copilot-instructions.md`. For contract-first changes, attach `#file:app/models.py` and `#file:app/routes/devices.py`, then build API helpers before the UI slice. Verify the complete client with `python -m pytest -q tests` and `cd frontend && npm run build`. Navigation currently links to the overview, device inventory, and alerts sections on the dashboard.

The root `VERSION` and frontend package metadata are both `1.1.0`; the existing `v1.0.0` tag is the backend baseline. Tag the integrated release as `v1.1.0` after verification.

## Saga workflows

The API includes an onboarding orchestrator with LIFO compensation, transactional
idempotency and outbox records, an offline-alert choreography event bus, and
bounded compensation retries with dead-letter recovery. Saga records use the
project's SQLAlchemy metadata and MySQL database configuration.

Start onboarding with `POST /sagas/onboarding` and `{"target_ip":"192.0.2.10"}`.
Inspect progress with `GET /sagas/{saga_id}`. Retry a failed compensation with
`POST /sagas/{saga_id}/resume`. Apply the Saga schema migration with
`alembic upgrade head` before using these endpoints against MySQL.

Run the Saga tests with `python -m pytest -q tests/sagas`; they use in-memory
SQLite and do not require a running MySQL server.
