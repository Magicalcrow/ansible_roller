from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt import InvalidTokenError

from roller.config import get_settings

_settings = get_settings()
_oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=True)
_BAD = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="invalid or expired credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def issue_access_token(subject: str) -> str:
    now = datetime.now(UTC)
    token: str = jwt.encode(
        {
            "sub": subject,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(seconds=_settings.jwt_ttl_seconds)).timestamp()),
        },
        _settings.jwt_secret.get_secret_value(),
        algorithm=_settings.jwt_algorithm,
    )
    return token


def require_auth(token: Annotated[str, Depends(_oauth2)]) -> str:
    """FastAPI dependency: verifies the JWT and returns the subject."""
    try:
        claims = jwt.decode(
            token, _settings.jwt_secret.get_secret_value(), algorithms=[_settings.jwt_algorithm]
        )
        subject: str = claims["sub"]
        return subject
    except (InvalidTokenError, KeyError) as exc:
        raise _BAD from exc
