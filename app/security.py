from __future__ import annotations

import ipaddress
import re
import socket
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from urllib.parse import urlsplit

from fastapi import Header, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models import ApiKey, AuditLog
from app.provenance import sha256_text, utcnow, utcnow_iso

_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_SAFE_SCOPES = {"analyze", "read", "admin", "review", "keys", "watch", "jobs"}


@dataclass(frozen=True)
class Principal:
    name: str
    scopes: frozenset[str]
    key_id: int | None = None

    def has(self, scope: str) -> bool:
        return "admin" in self.scopes or scope in self.scopes


def new_request_id() -> str:
    return uuid.uuid4().hex


def clean_request_id(value: str | None) -> str:
    if value and _REQUEST_ID.fullmatch(value):
        return value
    return new_request_id()


def _redis_rate_allowed(identity: str, limit: int) -> bool | None:
    if not settings.redis_url:
        return None
    try:
        import redis  # type: ignore[import-not-found]

        client = redis.from_url(settings.redis_url)
        window = int(time.time() // 60)
        key = f"zoningiq:rate:{identity}:{window}"
        count = int(client.incr(key))
        if count == 1:
            client.expire(key, 120)
        return count <= limit
    except Exception:
        return None


def _local_rate_allowed(identity: str, limit: int) -> bool:
    bucket = _RATE_BUCKETS[identity]
    now = time.monotonic()
    while bucket and now - bucket[0] > 60.0:
        bucket.popleft()
    if len(bucket) >= max(1, limit):
        return False
    bucket.append(now)
    return True


def rate_allowed(identity: str, limit: int) -> bool:
    result = _redis_rate_allowed(identity, limit)
    if result is not None:
        return result
    return _local_rate_allowed(identity, limit)


def authenticate(
    db: Session,
    x_api_key: str | None,
    request_id: str,
    require_key: bool | None = None,
    client_ip: str | None = None,
    required_scope: str | None = None,
) -> Principal:
    required = settings.require_api_key if require_key is None else require_key
    if not x_api_key:
        if required:
            raise HTTPException(status_code=401, detail="X-API-Key header required")
        identity = f"anon:{client_ip or 'unknown'}"
        if not rate_allowed(identity, settings.rate_limit_per_minute):
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        anonymous = Principal("anonymous", frozenset({"analyze", "read"}))
        if required_scope and not anonymous.has(required_scope):
            raise HTTPException(status_code=403, detail=f"Scope '{required_scope}' required")
        return anonymous
    digest = sha256_text(x_api_key)
    key_row = db.query(ApiKey).filter(ApiKey.key_hash == digest).first()
    if key_row is None or not key_row.active or key_row.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Invalid API key")
    if key_row.expires_at is not None:
        expires = key_row.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=utcnow().tzinfo)
        if expires <= utcnow():
            raise HTTPException(status_code=401, detail="API key expired")
    if not rate_allowed(f"key:{key_row.id}", key_row.rate_limit_per_minute):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    scopes = frozenset(scope for scope in (key_row.scopes or []) if scope in _SAFE_SCOPES)
    principal = Principal(key_row.name, scopes, key_row.id)
    if required_scope and not principal.has(required_scope):
        raise HTTPException(status_code=403, detail=f"Scope '{required_scope}' required")
    return principal


def issue_api_key(
    db: Session,
    name: str,
    rate_limit: int = 60,
    scopes: list[str] | None = None,
    expires_in_days: int | None = None,
) -> tuple[int, str]:
    rate_limit = max(1, min(int(rate_limit), settings.rate_limit_per_minute))
    granted = sorted(set(scopes or ["analyze", "read"]) & _SAFE_SCOPES)
    if not granted:
        granted = ["read"]
    raw = uuid.uuid4().hex + uuid.uuid4().hex
    expiry = utcnow() + timedelta(days=expires_in_days) if expires_in_days else None
    row = ApiKey(
        name=name,
        key_hash=sha256_text(raw),
        active=1,
        rate_limit_per_minute=rate_limit,
        scopes=granted,
        expires_at=expiry,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row.id, raw


def revoke_api_key(db: Session, key_id: int) -> bool:
    row = db.query(ApiKey).filter(ApiKey.id == key_id).first()
    if row is None:
        return False
    row.active = 0
    row.revoked_at = utcnow()
    db.commit()
    return True


def record_audit(
    db: Session,
    event: str,
    *,
    principal: str | None = None,
    request_id: str | None = None,
    detail: dict[str, Any] | None = None,
    analysis_id: int | None = None,
) -> str:
    previous = db.query(AuditLog).order_by(AuditLog.id.desc()).with_for_update().first()
    prev_hash = previous.entry_hash if previous and previous.entry_hash else "0" * 64
    principal_name = principal or "anonymous"
    at = utcnow_iso()
    payload = {
        "event": event,
        "request_id": request_id,
        "principal": principal_name,
        "detail": detail or {},
        "prev_hash": prev_hash,
        "at": at,
    }
    entry_hash = sha256_text(f"{prev_hash}|{event}|{request_id}|{principal_name}|{at}")
    db.add(
        AuditLog(
            event=event,
            request_id=request_id,
            principal=principal_name,
            analysis_id=analysis_id,
            detail_json=payload,
            prev_hash=prev_hash,
            entry_hash=entry_hash,
        )
    )
    db.flush()
    return entry_hash


def audit(request: Request, event: str, detail: dict[str, Any] | None = None) -> str:
    request_id = getattr(request.state, "request_id", None)
    principal_obj = getattr(request.state, "principal", None)
    principal_name = getattr(principal_obj, "name", principal_obj) or "anonymous"
    with SessionLocal() as db:
        entry_hash = record_audit(
            db,
            event,
            principal=principal_name,
            request_id=request_id,
            detail=detail,
        )
        db.commit()
    return entry_hash


def _is_private_host(host: str) -> bool:
    lowered = host.strip("[]").lower()
    if lowered in {"localhost", "metadata.google.internal"} or lowered.endswith(".local"):
        return True
    try:
        address = ipaddress.ip_address(lowered)
        return (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_reserved
            or address.is_multicast
            or address.is_unspecified
        )
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(lowered, None)
    except OSError as exc:
        raise HTTPException(status_code=400, detail="Webhook host does not resolve") from exc
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        if (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_reserved
            or address.is_multicast
            or address.is_unspecified
        ):
            return True
    return False


def validate_webhook_url(url: str | None) -> str | None:
    if not url:
        return None
    parts = urlsplit(url.strip())
    if parts.scheme.lower() != "https":
        raise HTTPException(status_code=400, detail="Webhook URL must use https://")
    if parts.username or parts.password:
        raise HTTPException(status_code=400, detail="Webhook URL must not contain credentials")
    if not parts.hostname:
        raise HTTPException(status_code=400, detail="Webhook URL must contain a host")
    if parts.port not in (None, 443):
        raise HTTPException(status_code=400, detail="Webhook URL must use port 443")
    if _is_private_host(parts.hostname):
        raise HTTPException(status_code=400, detail="Webhook host is not publicly routable")
    return url.strip()


async def security_middleware(request: Request, call_next):
    request.state.request_id = clean_request_id(request.headers.get("X-Request-ID"))
    request.state.csp_nonce = uuid.uuid4().hex
    if request.url.path == "/api/analyze/stream":
        declared = request.headers.get("content-length", "")
        if declared.isdigit() and int(declared) > settings.max_request_bytes:
            return JSONResponse(status_code=413, content={"detail": "Request body too large"})
    else:
        body = await request.body()
        if len(body) > settings.max_request_bytes:
            return JSONResponse(status_code=413, content={"detail": "Request body too large"})

        async def limited_receive():
            return {"type": "http.request", "body": body, "more_body": False}

        request._receive = limited_receive
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    nonce = getattr(request.state, "csp_nonce", "")
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; "
        f"style-src 'self' 'nonce-{nonce}'; script-src 'self' 'nonce-{nonce}'; "
        "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    )
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return response


def key_header(x_api_key: str | None = Header(default=None)) -> str | None:
    return x_api_key
