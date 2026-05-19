from __future__ import annotations

import hmac

from fastapi import APIRouter, HTTPException, status

from roller.auth import issue_access_token
from roller.config import get_settings
from roller.schemas import LoginRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])

_BAD = HTTPException(
    status.HTTP_401_UNAUTHORIZED, "invalid credentials", headers={"WWW-Authenticate": "Bearer"}
)


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest) -> TokenResponse:
    settings = get_settings()
    user_ok = hmac.compare_digest(body.username, settings.admin_username)
    pw_ok = hmac.compare_digest(
        body.password.get_secret_value(), settings.admin_password.get_secret_value()
    )
    if not (user_ok and pw_ok):
        raise _BAD
    return TokenResponse(access_token=issue_access_token(body.username))
