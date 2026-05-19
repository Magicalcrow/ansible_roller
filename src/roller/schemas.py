from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from roller.models import RunStatus


class LoginRequest(BaseModel):
    username: str
    password: SecretStr


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 — OAuth2 token_type, not a password


class TargetUpsert(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    hostname: str = Field(min_length=1, max_length=255)
    username: str = Field(min_length=1, max_length=64)
    password: SecretStr | None = None
    ssh_private_key: SecretStr | None = None

    @model_validator(mode="after")
    def _one_credential_at_most(self) -> TargetUpsert:
        if self.password is not None and self.ssh_private_key is not None:
            raise ValueError("provide either `password` or `ssh_private_key`, not both")
        return self


class TargetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    hostname: str
    username: str
    has_password: bool
    has_ssh_key: bool
    created_at: datetime
    updated_at: datetime


class RoleUpsert(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    tasks_yaml: str = Field(min_length=1)
    depends_on: list[str] = Field(default_factory=list)


class RoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    tasks_yaml: str
    depends_on: list[str]
    created_at: datetime
    updated_at: datetime


class RunRequest(BaseModel):
    target_name: str
    role_name: str


class RunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    target_name: str
    role_name: str
    status: RunStatus
    rc: int | None
    started_at: datetime
    finished_at: datetime | None


class RunLogLine(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    seq: int
    stream: str
    line: str
    ts: datetime
