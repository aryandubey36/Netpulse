from collections.abc import Callable
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, IPvAnyAddress

from app.db.session import SessionLocal
from app.sagas.models import SagaExecution
from app.sagas.orchestrator import TargetOnboardingSaga
from app.sagas.steps import SagaStepError


router = APIRouter(tags=["sagas"])


class OnboardingRequest(BaseModel):
    target_ip: IPvAnyAddress
    correlation_id: UUID | None = None


def get_saga_service() -> TargetOnboardingSaga:
    return TargetOnboardingSaga(SessionLocal)


SagaService = Annotated[TargetOnboardingSaga, Depends(get_saga_service)]


def _serialize_saga(saga_id: str, session_factory: Callable):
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


@router.post("/sagas/onboarding")
def start_onboarding(request: OnboardingRequest, service: SagaService):
    saga_id = service.execute(
        target_ip=str(request.target_ip),
        correlation_id=str(request.correlation_id) if request.correlation_id else None,
    )
    return _serialize_saga(saga_id, service.session_factory)


@router.get("/sagas/{saga_id}")
def get_saga(saga_id: str, service: SagaService):
    return _serialize_saga(saga_id, service.session_factory)


@router.post("/sagas/{saga_id}/resume")
def resume_compensation(saga_id: str, service: SagaService):
    try:
        service.resume_failed_compensation(saga_id)
    except SagaStepError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return _serialize_saga(saga_id, service.session_factory)