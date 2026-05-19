from __future__ import annotations

from cryptography.fernet import Fernet

from roller.config import get_settings

_fernet = Fernet(get_settings().fernet_key.get_secret_value().encode())


def encrypt(plaintext: str) -> str:
    return _fernet.encrypt(plaintext.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet.decrypt(token.encode()).decode()
