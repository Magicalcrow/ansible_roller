from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from roller.auth import require_auth
from roller.db import get_session
from roller.models import AnsibleRole, Run, RunLog, Target
from roller.routers import get_or_404
from roller.runner import execute_run
from roller.schemas import RunLogLine, RunRequest, RunResponse

router = APIRouter(tags=["runs"], dependencies=[Depends(require_auth)])


def _to_response(run: Run, target_name: str, role_name: str) -> RunResponse:
    return RunResponse(
        id=run.id,
        target_name=target_name,
        role_name=role_name,
        status=run.status,
        rc=run.rc,
        started_at=run.started_at,
        finished_at=run.finished_at,
    )


@router.post("/run", response_model=RunResponse, status_code=status.HTTP_202_ACCEPTED)
async def trigger_run(
    body: RunRequest,
    background: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RunResponse:
    target = await get_or_404(session, Target, name=body.target_name)
    role = await get_or_404(session, AnsibleRole, name=body.role_name)

    run = Run(target_id=target.id, role_id=role.id)
    session.add(run)
    await session.flush()

    acquired = await session.execute(
        update(Target)
        .where(Target.id == target.id, Target.current_run_id.is_(None))
        .values(current_run_id=run.id)
        .returning(Target.id)
    )
    if acquired.scalar_one_or_none() is None:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"target '{body.target_name}' is busy with another run"
        )

    await session.commit()
    background.add_task(execute_run, run.id)
    return _to_response(run, target.name, role.name)


@router.get("/status/{run_id}", response_model=RunResponse)
async def get_run(
    run_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RunResponse:
    run = (
        await session.execute(
            select(Run)
            .options(selectinload(Run.target), selectinload(Run.role))
            .where(Run.id == run_id)
        )
    ).scalar_one_or_none()
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "run not found")
    return _to_response(run, run.target.name, run.role.name)


@router.get("/status", response_model=list[RunResponse])
async def list_runs(
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: int = Query(50, ge=1, le=500),
) -> list[RunResponse]:
    rows = list(
        (
            await session.execute(
                select(Run)
                .options(selectinload(Run.target), selectinload(Run.role))
                .order_by(Run.started_at.desc())
                .limit(limit)
            )
        ).scalars()
    )
    rows.reverse()
    return [_to_response(r, r.target.name, r.role.name) for r in rows]


@router.get("/logs", response_model=list[RunLogLine])
async def get_logs(
    run_id: Annotated[UUID, Query()],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[RunLog]:
    if await session.get(Run, run_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "run not found")
    return list(
        (
            await session.execute(select(RunLog).where(RunLog.run_id == run_id).order_by(RunLog.seq))
        ).scalars()
    )
