# NetPulse Saga Labs

This standalone lab implementation covers onboarding orchestration, transactional
idempotency and outbox events, alert-escalation choreography, and compensation
dead-letter recovery. The supplied workspace was empty, so these modules use a
small SQLAlchemy domain model rather than integrating with unavailable NetPulse
repositories or services.

## Run

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; interactive OpenAPI docs are at
`http://127.0.0.1:8000/docs`. Start an onboarding saga with
`POST /sagas/onboarding` and `{"target_ip":"192.0.2.10"}`, then inspect it at
`GET /sagas/{saga_id}`. `POST /sagas/{saga_id}/resume` retries failed compensation.

Run the automated workflow checks separately:

```bash
pytest tests/sagas -v
```

Tests use in-memory SQLite. For a MySQL-backed database, pass a SQLAlchemy URL
to `create_session_factory`, for example:

```python
create_session_factory("mysql+pymysql://user:password@localhost/netpulse")
```

The schema is created by `create_session_factory`; production deployments should
replace that startup behavior with the project's migration tooling. Compensation
backoff and jitter are configurable on `TargetOnboardingSaga`; tests inject a
no-op sleeper to stay fast.