import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes.sagas import get_saga_service
from app.sagas.models import Base, create_session_factory
from app.sagas.orchestrator import TargetOnboardingSaga


@pytest.fixture
def saga_client():
    factory = create_session_factory()
    app.dependency_overrides[get_saga_service] = lambda: TargetOnboardingSaga(
        factory,
        sleep=lambda _: None,
    )
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(factory.kw["bind"])


def test_saga_api_starts_and_reports_onboarding(saga_client: TestClient):
    response = saga_client.post(
        "/sagas/onboarding",
        json={
            "target_ip": "192.0.2.40",
            "correlation_id": "7dc2a638-309b-41e3-90ee-c57388e7e738",
        },
    )

    assert response.status_code == 200
    saga = response.json()
    assert saga["status"] == "COMPLETED"
    assert saga["correlation_id"] == "7dc2a638-309b-41e3-90ee-c57388e7e738"
    assert saga_client.get(f"/sagas/{saga['saga_id']}").json() == saga


def test_saga_api_reports_missing_and_invalid_sagas(saga_client: TestClient):
    assert saga_client.get("/sagas/missing").status_code == 404
    assert saga_client.post("/sagas/missing/resume").status_code == 409
    assert saga_client.post(
        "/sagas/onboarding", json={"target_ip": "not-an-ip"}
    ).status_code == 422