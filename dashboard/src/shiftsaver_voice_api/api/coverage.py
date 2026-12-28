from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request

from shiftsaver_voice_api.database.connection import Database
from shiftsaver_voice_api.schemas.coverage import (
    CallOffListResponse,
    CoverageCaseDetail,
    CoverageCaseListResponse,
    CoverageCaseState,
)
from shiftsaver_voice_api.security.dependencies import (
    ActorRole,
    require_service_or_administrator,
)
from shiftsaver_voice_api.services.coverage import (
    get_coverage_case,
    list_call_offs,
    list_coverage_cases,
)

router = APIRouter(
    tags=["Coverage"],
    responses={
        401: {"description": "Missing or invalid API key."},
        422: {"description": "Invalid filter or request value."},
        503: {"description": "The database read could not be completed."},
    },
)


@router.get(
    "/coverage-cases",
    operation_id="listCoverageCases",
    response_model=CoverageCaseListResponse,
)
def get_coverage_cases(
    request: Request,
    state: list[CoverageCaseState] | None = Query(default=None),
    opened_from: datetime | None = Query(default=None),
    opened_to: datetime | None = Query(default=None),
    actor_role: ActorRole = Depends(require_service_or_administrator),
) -> CoverageCaseListResponse:
    database: Database = request.app.state.database
    return list_coverage_cases(
        database,
        states=state,
        opened_from=opened_from,
        opened_to=opened_to,
        actor_role=actor_role,
    )


@router.get(
    "/coverage-cases/{case_id}",
    operation_id="getCoverageCase",
    response_model=CoverageCaseDetail,
    responses={404: {"description": "Coverage case not found."}},
)
def get_coverage_case_detail(
    case_id: str,
    request: Request,
    actor_role: ActorRole = Depends(require_service_or_administrator),
) -> CoverageCaseDetail:
    database: Database = request.app.state.database
    return get_coverage_case(
        database,
        case_id,
        actor_role=actor_role,
    )


@router.get(
    "/call-offs",
    operation_id="listCallOffs",
    response_model=CallOffListResponse,
)
def get_call_offs(
    request: Request,
    confirmed_from: datetime | None = Query(default=None),
    confirmed_to: datetime | None = Query(default=None),
    actor_role: ActorRole = Depends(require_service_or_administrator),
) -> CallOffListResponse:
    database: Database = request.app.state.database
    return list_call_offs(
        database,
        confirmed_from=confirmed_from,
        confirmed_to=confirmed_to,
        actor_role=actor_role,
    )
