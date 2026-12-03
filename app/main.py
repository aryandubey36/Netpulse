from __future__ import annotations

import os
from uuid import UUID

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, IPvAnyAddress

from app.sagas.models import SagaExecution, create_session_factory
from app.sagas.orchestrator import TargetOnboardingSaga
from app.sagas.steps import SagaStepError


class OnboardingRequest(BaseModel):
    target_ip: IPvAnyAddress
    correlation_id: UUID | None = None


def create_app(session_factory=None) -> FastAPI:
    session_factory = session_factory or create_session_factory(
        os.getenv("NETPULSE_DATABASE_URL", "sqlite+pysqlite:///:memory:")
    )
    saga_service = TargetOnboardingSaga(session_factory)
    application = FastAPI(title="NetPulse Saga API", version="1.0.0")
    application.state.session_factory = session_factory
    application.state.saga_service = saga_service

    @application.get("/health")
    def health():
        return {"status": "ok"}

    @application.post("/sagas/onboarding")
    def start_onboarding(request: OnboardingRequest):
        saga_id = saga_service.execute(
            target_ip=str(request.target_ip),
            correlation_id=str(request.correlation_id) if request.correlation_id else None,
        )
        return get_saga(saga_id)

    @application.get("/sagas/{saga_id}")
    def get_saga(saga_id: str):
        with session_factory() as session:
            execution = session.get(SagaExecution, saga_id)
            if execution is None:
                raise HTTPException(status_code=404, detail="Saga not found")
            return {
                "saga_id": execution.saga_id,
                "correlation_id": execution.correlation_id,
                "workflow_type": execution.workflow_type,
                "status": execution.status,
                "current_step_index": execution.current_step_index,
                "error_reason": execution.error_reason,
            }

    @application.post("/sagas/{saga_id}/resume")
    def resume_compensation(saga_id: str):
        try:
            saga_service.resume_failed_compensation(saga_id)
        except SagaStepError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        return get_saga(saga_id)

    return application


app = create_app()