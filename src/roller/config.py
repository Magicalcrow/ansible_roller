from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    database_url: str = Field(alias="DATABASE_URL")
    admin_username: str = Field(alias="ROLLER_ADMIN_USERNAME")
    admin_password: SecretStr = Field(alias="ROLLER_ADMIN_PASSWORD")
    jwt_secret: SecretStr = Field(alias="ROLLER_JWT_SECRET")
    jwt_algorithm: str = "HS256"
    jwt_ttl_seconds: int = 3600
    fernet_key: SecretStr = Field(alias="ROLLER_FERNET_KEY")


@lru_cache
def get_settings() -> Settings:
    return Settings()
