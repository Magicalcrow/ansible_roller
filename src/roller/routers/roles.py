from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from roller.auth import require_auth
from roller.db import get_session
from roller.models import AnsibleRole
from roller.routers import get_or_404
from roller.schemas import RoleResponse, RoleUpsert

router = APIRouter(prefix="/roles", tags=["roles"], dependencies=[Depends(require_auth)])


@router.get("", response_model=list[RoleResponse])
async def list_roles(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[AnsibleRole]:
    return list((await session.execute(select(AnsibleRole).order_by(AnsibleRole.name))).scalars())


@router.put("", response_model=RoleResponse)
async def upsert_role(
    body: RoleUpsert, session: Annotated[AsyncSession, Depends(get_session)]
) -> AnsibleRole:
    role = (
        await session.execute(select(AnsibleRole).where(AnsibleRole.name == body.name))
    ).scalar_one_or_none()
    if role is None:
        role = AnsibleRole(**body.model_dump())
        session.add(role)
    else:
        role.tasks_yaml = body.tasks_yaml
        role.depends_on = body.depends_on
    await session.commit()
    await session.refresh(role)
    return role


@router.delete("/{name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_role(
    name: str, session: Annotated[AsyncSession, Depends(get_session)]
) -> None:
    role = await get_or_404(session, AnsibleRole, name=name)
    await session.delete(role)
    await session.commit()
