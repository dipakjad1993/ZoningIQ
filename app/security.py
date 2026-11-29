from __future__ import annotations

import re
import time
import uuid
from collections import defaultdict, deque
from typing import Any

from fastapi import Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models import ApiKey, AuditLog
from app.provenance import sha256_text

_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def new_request_id() -> str:
    return uuid.uuid4().hex


def _rate_allowed(principal: str, limit: int) -> bool:
    bucket = _RATE_BUCKETS[principal]
    now = time.monotonic()
    while bucket and now - bucket[0] > 60.0:
        bucket.popleft()
    if len(bucket) >= limit:
        return False
    bucket.append(now)
    return True


def authenticate(
    db: Session,
    x_api_key: str | None,
    request_id: str,
    require_key: bool | None = None,
) -> str:
    required = settings.require_api_key if require_key is None else require_key
    if not x_api_key:
        if required:
            raise HTTPException(status_code=401, detail="X-API-Key header required")
        return "anonymous"
    digest = sha256_text(x_api_key)
    key_row = db.query(ApiKey).filter(ApiKey.key_hash == digest).first()
    if key_row is None or not key_row.active:
        raise HTTPException(status_code=401, detail="Invalid API key")
    if not _rate_allowed(f"key:{key_row.id}", key_row.rate_limit_per_minute):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    return key_row.name


def issue_api_key(db: Session, name: str, rate_limit: int = 60) -> tuple[int, str]:
    raw = uuid.uuid4().hex + uuid.uuid4().hex
    row = ApiKey(
        name=name,
        key_hash=sha256_text(raw),
        active=1,
        rate_limit_per_minute=rate_limit,
        scopes=["analyze", "read"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row.id, raw


def audit(request: Request, event: str, detail: dict[str, Any] | None = None) -> None:
    request_id = getattr(request.state, "request_id", None)
    principal = getattr(request.state, "principal", "anonymous")
    with SessionLocal() as db:
        db.add(
            AuditLog(
                event=event,
                request_id=request_id,
                principal=principal,
                detail_json=detail or {},
            )
        )
        db.commit()


def validate_webhook_url(url: str | None) -> str | None:
    if not url:
        return None
    if not re.match(r"^https://", url, re.IGNORECASE):
        raise HTTPException(status_code=400, detail="Webhook URL must use https://")
    return url


async def security_middleware(request: Request, call_next):
    request.state.request_id = request.headers.get("X-Request-ID") or new_request_id()
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > settings.max_request_bytes:
                raise HTTPException(status_code=413, detail="Request body too large")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid content-length") from exc
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    )
    return response


def key_header(x_api_key: str | None = Header(default=None)) -> str | None:
    return x_api_key
