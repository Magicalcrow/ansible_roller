from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from roller.db import Base


async def get_or_404[T: Base](
    session: AsyncSession, model: type[T], **filters: Any
) -> T:
    row = (await session.execute(select(model).filter_by(**filters))).scalar_one_or_none()
    if row is None:
        key = next(iter(filters.values()))
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"'{key}' not found")
    return row
