"""Application-level encryption at rest for report payloads and excerpts."""
from __future__ import annotations

import json
from functools import lru_cache

from cryptography.fernet import Fernet

from . import settings


@lru_cache
def _fernet() -> Fernet:
    return Fernet(settings.secret("DATA_KEY").encode())


def seal(value) -> str:
    return _fernet().encrypt(json.dumps(value).encode()).decode()


def unseal(token: str):
    return json.loads(_fernet().decrypt(token.encode()))
