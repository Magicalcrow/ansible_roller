from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from sqlalchemy import update

from roller import __version__
from roller.db import Base, SessionMaker, engine
from roller.models import Run, RunStatus, Target
from roller.routers import auth, roles, runs, targets


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Crash recovery: any pending/running rows are from a prior process.
    # Clear all target locks too so they can be acquired again.
    async with SessionMaker() as session:
        await session.execute(
            update(Run)
            .where(Run.status.in_([RunStatus.pending, RunStatus.running]))
            .values(status=RunStatus.failed, finished_at=datetime.now(UTC))
        )
        await session.execute(update(Target).values(current_run_id=None))
        await session.commit()
    yield


app = FastAPI(
    title="Ansible Roller", version=__version__, docs_url="/docs", redoc_url=None, lifespan=lifespan
)
for r in (auth.router, targets.router, roles.router, runs.router):
    app.include_router(r)


@app.get("/hc", tags=["meta"], summary="Liveness probe")
async def health_check() -> dict[str, str]:
    return {"status": "ok", "version": __version__}
