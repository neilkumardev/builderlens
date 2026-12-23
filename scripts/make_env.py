"""Write .env with fresh random secrets. Never overwrites an existing file."""
import base64
import os
import secrets
from pathlib import Path

path = Path(__file__).resolve().parent.parent / ".env"
if path.exists():
    raise SystemExit(".env already exists; leaving it alone")
values = {
    "POSTGRES_PASSWORD": secrets.token_hex(24),
    "JWT_SECRET": secrets.token_urlsafe(48),
    "AUTH_SECRET": secrets.token_urlsafe(48),
    "DATA_KEY": base64.urlsafe_b64encode(os.urandom(32)).decode(),  # Fernet key; losing it loses reports
    "HOST_UID": str(os.getuid()) if hasattr(os, "getuid") else "1000",
}
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as fh:
    fh.write("".join(f"{k}={v}\n" for k, v in values.items()))
print("wrote .env")
