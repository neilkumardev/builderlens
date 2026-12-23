from __future__ import annotations

import os
from pathlib import Path

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./builderlens.db")
REDIS_URL = os.environ.get("REDIS_URL")
BENCHMARK_MIN_USERS = int(os.environ.get("BENCHMARK_MIN_USERS", "50"))
ENV = os.environ.get("BUILDERLENS_ENV", "development")


def secret(name: str) -> str:
    """Production must supply secrets. Development generates and persists them locally."""
    value = os.environ.get(name)
    if value:
        return value
    if ENV == "production":
        raise RuntimeError(f"{name} must be set")
    path = Path(os.environ.get("BUILDERLENS_SECRETS", ".secrets")) / name.lower()
    if not path.exists():
        from cryptography.fernet import Fernet
        path.parent.mkdir(mode=0o700, exist_ok=True)
        path.write_text(Fernet.generate_key().decode())
        path.chmod(0o600)
    return path.read_text().strip()
