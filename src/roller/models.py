from __future__ import annotations

import enum
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from roller.db import Base


class RunStatus(enum.StrEnum):
    pending = "pending"
    running = "running"
    successful = "successful"
    failed = "failed"


def _uuid_pk() -> Mapped[UUID]:
    return mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)


def _now_col() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def _enum_values(e: type[enum.Enum]) -> list[str]:
    return [m.value for m in e]


class Target(Base):
    __tablename__ = "targets"
    id: Mapped[UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    hostname: Mapped[str] = mapped_column(String(255))
    username: Mapped[str] = mapped_column(String(64))
    encrypted_password: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_ssh_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Atomic UPDATE ... WHERE current_run_id IS NULL provides per-target mutex.
    current_run_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("runs.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = _now_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class AnsibleRole(Base):
    __tablename__ = "roles"
    id: Mapped[UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    tasks_yaml: Mapped[str] = mapped_column(Text)
    depends_on: Mapped[list[str]] = mapped_column(JSONB, default=list)  # applied first, topologically
    created_at: Mapped[datetime] = _now_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[UUID] = _uuid_pk()
    target_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("targets.id", ondelete="RESTRICT"))
    role_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("roles.id", ondelete="RESTRICT"))
    status: Mapped[RunStatus] = mapped_column(
        Enum(RunStatus, name="run_status", values_callable=_enum_values), default=RunStatus.pending
    )
    rc: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = _now_col()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    target: Mapped[Target] = relationship(foreign_keys=[target_id], lazy="raise")
    role: Mapped[AnsibleRole] = relationship(lazy="raise")
    logs: Mapped[list[RunLog]] = relationship(back_populates="run", cascade="all, delete-orphan", order_by="RunLog.seq")


class RunLog(Base):
    __tablename__ = "run_logs"
    __table_args__ = (CheckConstraint("seq >= 0"),)
    id: Mapped[UUID] = _uuid_pk()
    run_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    stream: Mapped[str] = mapped_column(String(16))
    line: Mapped[str] = mapped_column(Text)
    ts: Mapped[datetime] = _now_col()
    run: Mapped[Run] = relationship(back_populates="logs")
