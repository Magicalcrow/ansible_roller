from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from roller.auth import require_auth
from roller.crypto import encrypt
from roller.db import get_session
from roller.models import Target
from roller.routers import get_or_404
from roller.schemas import TargetResponse, TargetUpsert

router = APIRouter(prefix="/targets", tags=["targets"], dependencies=[Depends(require_auth)])


def _serialize(t: Target) -> TargetResponse:
    return TargetResponse(
        id=t.id,
        name=t.name,
        hostname=t.hostname,
        username=t.username,
        has_password=t.encrypted_password is not None,
        has_ssh_key=t.encrypted_ssh_key is not None,
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


@router.get("", response_model=list[TargetResponse])
async def list_targets(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[TargetResponse]:
    rows = (await session.execute(select(Target).order_by(Target.name))).scalars()
    return [_serialize(t) for t in rows]


@router.put("", response_model=TargetResponse)
async def upsert_target(
    body: TargetUpsert, session: Annotated[AsyncSession, Depends(get_session)]
) -> TargetResponse:
    target = (
        await session.execute(select(Target).where(Target.name == body.name))
    ).scalar_one_or_none()
    enc_pw = encrypt(body.password.get_secret_value()) if body.password else None
    enc_key = encrypt(body.ssh_private_key.get_secret_value()) if body.ssh_private_key else None

    if target is None:
        target = Target(
            name=body.name,
            hostname=body.hostname,
            username=body.username,
            encrypted_password=enc_pw,
            encrypted_ssh_key=enc_key,
        )
        session.add(target)
    else:
        target.hostname, target.username = body.hostname, body.username
        # Preserve existing credentials when the client doesn't supply a new one.
        if enc_pw is not None:
            target.encrypted_password = enc_pw
        if enc_key is not None:
            target.encrypted_ssh_key = enc_key

    await session.commit()
    await session.refresh(target)
    return _serialize(target)


@router.delete("/{name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_target(
    name: str, session: Annotated[AsyncSession, Depends(get_session)]
) -> None:
    target = await get_or_404(session, Target, name=name)
    await session.delete(target)
    await session.commit()
