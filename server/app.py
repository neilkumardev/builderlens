"""BuilderLens API."""
from __future__ import annotations

import secrets
from typing import Literal

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as DB

from . import auth, models as m, service
from .crypto import unseal
from .db import get_db
from .jobs import enqueue_recompute
from .payload import ReportIn

MAX_BODY = 25 * 1024 * 1024
app = FastAPI(title="BuilderLens API", version="0.1.0")


@app.middleware("http")
async def limit_and_harden(request: Request, call_next):
    length = request.headers.get("content-length")
    if request.method in ("POST", "PUT", "PATCH"):
        if not length or not length.isdigit():
            return JSONResponse({"detail": "Content-Length required"}, 411)
        if int(length) > MAX_BODY:
            return JSONResponse({"detail": "Report too large"}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


class Credentials(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=320)
    password: str = Field(min_length=10, max_length=200)


class SettingsIn(BaseModel):
    benchmark_opt_in: bool
    experience_level: Literal["student", "junior", "mid", "senior", "staff"] | None = None
    retention_days: int | None = Field(default=None, ge=1, le=3650)


class Password(BaseModel):
    password: str = Field(max_length=200)


def _session(user: m.User) -> dict:
    return {"token": auth.web_token(user), "id": user.id, "email": user.email}


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/auth/register", status_code=201)
def register(body: Credentials, request: Request, db: DB = Depends(get_db)):
    auth.throttle(f"register:{request.client.host}", limit=20)
    email = body.email.lower()
    if db.scalar(select(m.User).where(m.User.email == email)):
        raise HTTPException(409, "That email is already registered")
    user = m.User(email=email, password_hash=auth.hasher.hash(body.password))
    db.add(user)
    db.commit()
    return _session(user)


@app.post("/auth/login")
def login(body: Credentials, db: DB = Depends(get_db)):
    email = body.email.lower()
    auth.throttle(f"login:{email}")
    user = db.scalar(select(m.User).where(m.User.email == email))
    if not auth.check_password(user, body.password):
        raise HTTPException(401, "Wrong email or password")
    return _session(user)


@app.get("/me")
def me(user: m.User = Depends(auth.any_user)):
    return {"email": user.email, "benchmark_opt_in": user.benchmark_opt_in, "experience_level": user.experience_level,
            "retention_days": user.retention_days, "has_api_token": bool(user.api_token_hash)}


@app.put("/me/settings")
def update_settings(body: SettingsIn, user: m.User = Depends(auth.web_user), db: DB = Depends(get_db)):
    if body.benchmark_opt_in != user.benchmark_opt_in:
        db.add(m.ConsentRecord(user_id=user.id, kind="benchmark", granted=body.benchmark_opt_in))
    for key, value in body.model_dump().items():
        setattr(user, key, value)
    db.commit()
    service.apply_retention(db, user)
    return me(user)


@app.post("/me/api-token")
def create_token(user: m.User = Depends(auth.web_user), db: DB = Depends(get_db)):
    token, user.api_token_hash = auth.new_api_token()
    db.commit()
    return {"token": token}


@app.delete("/me/api-token", status_code=204)
def revoke_token(user: m.User = Depends(auth.web_user), db: DB = Depends(get_db)):
    user.api_token_hash = None
    db.commit()


@app.post("/me/delete", status_code=204)
def delete_account(body: Password, user: m.User = Depends(auth.web_user), db: DB = Depends(get_db)):
    auth.throttle(f"delete:{user.id}")
    if not auth.check_password(user, body.password):
        raise HTTPException(403, "Wrong password")
    db.delete(user)  # every user-owned table cascades
    db.commit()


@app.post("/reports")
def upload(body: ReportIn, tasks: BackgroundTasks, user: m.User = Depends(auth.any_user), db: DB = Depends(get_db)):
    try:
        snap, created = service.ingest(db, user, body)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if created:
        service.apply_retention(db, user)
        row = db.get(m.BuilderProfile, user.id)
        if row:
            db.delete(row)  # stale; rebuilt by the job or on next read
            db.commit()
        tasks.add_task(enqueue_recompute, user.id)
    return {"id": snap.id if snap else None, "created": created}


@app.get("/profile")
def get_profile(user: m.User = Depends(auth.web_user), db: DB = Depends(get_db)):
    return {"profile": service.profile(db, user.id)}


@app.get("/reports")
def list_reports(user: m.User = Depends(auth.web_user), db: DB = Depends(get_db)):
    return {"reports": service.history(db, user.id)}


def _owned(db: DB, user: m.User, report_id: str) -> m.ReportSnapshot:
    snap = db.get(m.ReportSnapshot, report_id)
    if not snap or snap.user_id != user.id:
        raise HTTPException(404, "Report not found")
    return snap


@app.get("/reports/{report_id}")
def get_report(report_id: str, user: m.User = Depends(auth.web_user), db: DB = Depends(get_db)):
    return unseal(_owned(db, user, report_id).payload_encrypted)


@app.delete("/reports/{report_id}", status_code=204)
def remove_report(report_id: str, user: m.User = Depends(auth.web_user), db: DB = Depends(get_db)):
    if not service.delete_report(db, user.id, report_id):
        raise HTTPException(404, "Report not found")


@app.post("/reports/{report_id}/share")
def share(report_id: str, user: m.User = Depends(auth.web_user), db: DB = Depends(get_db)):
    snap = _owned(db, user, report_id)
    if not snap.share_id:
        snap.share_id = "bl_" + secrets.token_urlsafe(24)
        db.add(m.ConsentRecord(user_id=user.id, kind="share_report", granted=True, subject_id=snap.id))
        db.commit()
    return {"share_id": snap.share_id}


@app.delete("/reports/{report_id}/share", status_code=204)
def unshare(report_id: str, user: m.User = Depends(auth.web_user), db: DB = Depends(get_db)):
    snap = _owned(db, user, report_id)
    if snap.share_id:
        snap.share_id = None
        db.add(m.ConsentRecord(user_id=user.id, kind="share_report", granted=False, subject_id=snap.id))
        db.commit()


@app.get("/shared/{share_id}")
def shared(share_id: str, db: DB = Depends(get_db)):
    snap = db.scalar(select(m.ReportSnapshot).where(m.ReportSnapshot.share_id == share_id))
    if not snap:
        raise HTTPException(404, "This link does not exist or was revoked")
    return service.shared_view(unseal(snap.payload_encrypted))


@app.get("/benchmarks")
def get_benchmarks(agent: str | None = None, language: str | None = None, experience: str | None = None,
                   user: m.User = Depends(auth.web_user), db: DB = Depends(get_db)):
    return service.benchmarks(db, user, agent, language, experience)
