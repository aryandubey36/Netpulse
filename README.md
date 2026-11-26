# NetPulse

A small FastAPI device-monitoring exercise. It does not contact devices or persist data.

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
python -m pytest -q
```

## Architecture

- **Routes** validate HTTP requests and translate service errors to HTTP responses.
- **Service** enforces uniqueness, missing-device checks, and status-transition rules.
- **Repository** owns the in-memory device dictionary and alert list, returning copies.
- **Events** create UTC-stamped offline alerts and save them through the repository.

These modules run together as one deployable modular monolith. Data is held in one process and disappears on restart; separate worker processes do not share it. A future database-backed repository can implement the same methods and be injected into the service, leaving its business rules unchanged. A production implementation would also need appropriate transactional and concurrency guarantees.