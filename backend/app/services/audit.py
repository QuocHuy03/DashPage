"""Ghi log hoat dong va thong bao. Mot cho duy nhat, nen format log luon giong nhau.

KHONG BAO GIO truyen token / mat khau / API key vao payload. Ham nay khong loc ho.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import now_utc
from app.models import ActivityLog, Notification, User

# Khoa co ten giong bi mat -> thay bang dau sao truoc khi ghi.
_SECRET_HINTS = ("token", "password", "secret", "key", "credential", "authorization")


def _scrub(payload: dict[str, Any] | None) -> dict[str, Any] | None:
    if not payload:
        return payload
    out: dict[str, Any] = {}
    for k, v in payload.items():
        if any(h in k.lower() for h in _SECRET_HINTS):
            out[k] = "[redacted]"
        elif isinstance(v, dict):
            out[k] = _scrub(v)
        else:
            out[k] = v
    return out


async def log(
    db: AsyncSession,
    *,
    actor: User | None,
    action: str,
    entity: str,
    entity_id: Any | None = None,
    summary: str | None = None,
    payload: dict[str, Any] | None = None,
    level: str = "info",
    ip: str | None = None,
) -> ActivityLog:
    row = ActivityLog(
        actor_id=actor.id if actor else None,
        actor_name=actor.full_name if actor else None,
        action=action,
        entity=entity,
        entity_id=str(entity_id) if entity_id is not None else None,
        summary=summary,
        payload=_scrub(payload),
        level=level,
        ip=ip,
        created_at=now_utc(),
    )
    db.add(row)
    return row


async def notify(
    db: AsyncSession,
    *,
    user_id: int | None,
    title: str,
    body: str | None = None,
    href: str | None = None,
    severity: str = "warning",
) -> Notification:
    row = Notification(
        user_id=user_id,
        title=title,
        body=body,
        href=href,
        severity=severity,
        created_at=now_utc(),
    )
    db.add(row)
    return row
