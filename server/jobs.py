"""Profile recomputation runs on an RQ worker when REDIS_URL is set, inline otherwise."""
from __future__ import annotations

from . import settings
from .db import SessionLocal
from .service import recompute_profile


def recompute(user_id: str):
    with SessionLocal() as db:
        recompute_profile(db, user_id)


def enqueue_recompute(user_id: str):
    if settings.REDIS_URL:
        from redis import Redis
        from redis.exceptions import RedisError
        from rq import Queue, Retry
        try:
            Queue("builderlens", connection=Redis.from_url(settings.REDIS_URL, socket_connect_timeout=2)).enqueue(
                recompute, user_id, retry=Retry(max=3, interval=[5, 30, 120]))
            return
        except RedisError:
            pass  # fall through and do it now
    recompute(user_id)
