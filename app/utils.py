from datetime import timedelta

from flask import request
from sqlalchemy import func

from .models import AuditLog, RateLimitEvent, utcnow


def format_bytes(value: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    amount = float(value)
    for unit in units:
        if amount < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(amount)} {unit}"
            return f"{amount:.1f} {unit}"
        amount /= 1024
    return f"{value} B"


def get_client_ip() -> str:
    return request.headers.get("CF-Connecting-IP") or request.remote_addr or "unknown"


def fqdn_for_slug(slug: str, sites_domain: str) -> str:
    return f"{slug}.{sites_domain}"


def record_audit(db, event_type: str, target_type: str, target_id: str | None, message: str, actor=None) -> None:
    db.add(
        AuditLog(
            actor_user_id=getattr(actor, "id", None),
            actor_email=getattr(actor, "email", None),
            event_type=event_type,
            target_type=target_type,
            target_id=target_id,
            message=message,
            ip_address=get_client_ip(),
        )
    )


def record_rate_limit_event(db, action: str, key: str, success: bool) -> None:
    db.add(RateLimitEvent(action=action, key=key, success=success))


def is_rate_limited(db, action: str, key: str, limit: int, window_seconds: int) -> bool:
    cutoff = utcnow() - timedelta(seconds=window_seconds)
    count = (
        db.query(func.count(RateLimitEvent.id))
        .filter(
            RateLimitEvent.action == action,
            RateLimitEvent.key == key,
            RateLimitEvent.created_at >= cutoff,
        )
        .scalar()
    )
    return int(count or 0) >= limit
