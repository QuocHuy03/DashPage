"""Quan ly token Graph API: them, kiem tra, harvest, rotate, heartbeat.

API KHONG BAO GIO TRA TOKEN DANG GO. Moi ham tra ve ngoai deu di qua to_public().
Ban go chi ton tai trong bo nho khi goi Facebook (services/publishing.page_token).
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import as_utc, now_utc
from app.core.security import decrypt, encrypt, mask
from app.models import Fanpage, TokenSource, User
from app.services import audit, facebook
from app.services.stats import TOKEN_EXPIRING_DAYS, derive_token_health

log = logging.getLogger("dashpage.tokens")

# Rotate System User token vao ngay thu 50 trong vong 60 ngay (F-5B-05).
ROTATE_AFTER_DAYS = 50


def health_of(row: TokenSource) -> str:
    if not row.is_active:
        return "missing"
    if row.is_dead:
        return "dead"
    exp = as_utc(row.expires_at)
    if exp is not None and exp <= now_utc() + timedelta(days=TOKEN_EXPIRING_DAYS):
        return "expiring"
    return "ok"


def to_public(row: TokenSource, fanpage_name: str | None = None) -> dict:
    """Dang hien ra API — token da che, khong the ghep lai."""
    return {
        "id": row.id,
        "label": row.label,
        "kind": row.kind,
        "fanpage_id": row.fanpage_id,
        "fanpage_name": fanpage_name,
        "business_id": row.business_id,
        "token_masked": mask(decrypt(row.token_encrypted)),
        "scopes": row.scopes,
        "rotate_mode": row.rotate_mode,
        "expires_at": row.expires_at,
        "last_checked_at": row.last_checked_at,
        "last_error": row.last_error,
        "is_dead": row.is_dead,
        "is_active": row.is_active,
        "health": health_of(row),
    }


async def list_tokens(
    db: AsyncSession, *, fanpage_id: int | None = None, kind: str | None = None
) -> list[dict]:
    q = (
        select(TokenSource, Fanpage.name)
        .outerjoin(Fanpage, Fanpage.id == TokenSource.fanpage_id)
        .order_by(TokenSource.id.desc())
    )
    if fanpage_id:
        q = q.where(TokenSource.fanpage_id == fanpage_id)
    if kind:
        q = q.where(TokenSource.kind == kind)
    return [to_public(row, name) for row, name in (await db.execute(q)).all()]


async def add_token(
    db: AsyncSession,
    *,
    label: str,
    token: str,
    kind: str = "page",
    fanpage_id: int | None = None,
    business_id: str | None = None,
    scopes: list[str] | None = None,
    expires_at: datetime | None = None,
    actor: User | None = None,
    verify: bool = True,
) -> TokenSource:
    """Them token. MA HOA truoc khi luu, va kiem ngay bang debug_token neu duoc."""
    row = TokenSource(
        label=label,
        kind=kind,
        fanpage_id=fanpage_id,
        business_id=business_id,
        token_encrypted=encrypt(token),
        scopes=scopes,
        expires_at=expires_at,
    )
    db.add(row)
    await db.flush()

    if verify:
        await check_token(db, row, raw_token=token)

    await audit.log(
        db,
        actor=actor,
        action="token.add",
        entity="token_source",
        entity_id=row.id,
        summary=f"Thêm token {kind} '{label}'",
        # payload KHONG chua token — audit._scrub cung loc, nhung khong dua vao do.
        payload={"kind": kind, "fanpage_id": fanpage_id},
    )
    return row


async def check_token(
    db: AsyncSession, row: TokenSource, *, raw_token: str | None = None
) -> dict:
    """Kiem tra mot token bang debug_token (F-5B-11, F-X2-03)."""
    token = raw_token or decrypt(row.token_encrypted)
    row.last_checked_at = now_utc()
    if not token:
        row.is_dead = True
        row.last_error = "Không giải mã được token (FERNET_KEY đã đổi?)."
        return {"ok": False, "health": "dead", "message": row.last_error}

    res = await facebook.debug_token(token)
    if not res.ok:
        # Khong debug duoc vi thieu app secret -> KHONG ket luan token chet.
        if res.error_code is None:
            row.last_error = res.message
            return {"ok": False, "health": health_of(row), "message": res.message}
        row.is_dead = res.token_dead
        row.last_error = res.message
        return {"ok": False, "health": health_of(row), "message": res.message}

    data = ((res.data or {}).get("data")) or {}
    is_valid = bool(data.get("is_valid"))
    expires = data.get("data_access_expires_at") or data.get("expires_at") or 0
    row.is_dead = not is_valid
    row.scopes = data.get("scopes") or row.scopes
    row.expires_at = (
        datetime.fromtimestamp(int(expires), tz=UTC) if expires and int(expires) > 0 else None
    )
    row.last_error = None if is_valid else "Facebook báo token không còn hiệu lực."
    return {
        "ok": is_valid,
        "health": health_of(row),
        "expires_at": row.expires_at,
        "scopes": row.scopes,
        "message": "Token bình thường." if is_valid else row.last_error,
    }


async def check_fanpage_tokens(db: AsyncSession, fanpage_id: int) -> dict:
    rows = list(
        (
            await db.execute(
                select(TokenSource).where(
                    TokenSource.fanpage_id == fanpage_id, TokenSource.is_active.is_(True)
                )
            )
        ).scalars()
    )
    results = [await check_token(db, r) for r in rows]
    dead = sum(1 for r in rows if r.is_dead)
    expiry = min((as_utc(r.expires_at) for r in rows if not r.is_dead and r.expires_at), default=None)
    health, _ = derive_token_health(len(rows), dead, expiry)
    return {"checked": len(rows), "health": health, "results": results}


async def harvest(
    db: AsyncSession, *, user_token: str, actor: User | None = None, create_pages: bool = False
) -> dict:
    """Lay page token tu mot user token qua /me/accounts (F-5B-03).

    create_pages=True thi tao luon fanpage chua co trong he thong — tien khi
    onboard tai khoan moi, nhung mac dinh tat de khong tu nhien nhoi 200 page
    rac vao danh sach.
    """
    res = await facebook.harvest_pages(user_token)
    if not res.ok:
        return {"ok": False, "message": res.message}

    parent = TokenSource(
        label="Harvest nguồn",
        kind="user",
        token_encrypted=encrypt(user_token),
    )
    db.add(parent)
    await db.flush()

    pages = (res.data or {}).get("data") or []
    added = 0
    linked = 0
    created = 0
    for p in pages:
        page_id = str(p.get("id") or "")
        page_token = p.get("access_token")
        if not (page_id and page_token):
            continue
        fp = (
            await db.execute(select(Fanpage).where(Fanpage.page_id == page_id))
        ).scalar_one_or_none()
        if fp is None:
            if not create_pages:
                continue
            fp = Fanpage(
                page_id=page_id,
                name=p.get("name") or page_id,
                category=p.get("category"),
                followers=int(p.get("followers_count") or p.get("fan_count") or 0),
            )
            db.add(fp)
            await db.flush()
            created += 1
        else:
            linked += 1
        row = TokenSource(
            label=f"Page token: {fp.name}",
            kind="page",
            fanpage_id=fp.id,
            parent_id=parent.id,
            token_encrypted=encrypt(page_token),
            scopes=p.get("tasks"),
        )
        db.add(row)
        added += 1

    await audit.log(
        db,
        actor=actor,
        action="token.harvest",
        entity="token_source",
        summary=f"Harvest {added} page token ({created} page mới)",
        payload={"added": added, "created": created, "linked": linked},
    )
    return {"ok": True, "added": added, "created_pages": created, "linked_pages": linked}


async def due_for_rotation(db: AsyncSession) -> list[TokenSource]:
    """System User token den han rotate (F-5B-05)."""
    cutoff = now_utc() - timedelta(days=ROTATE_AFTER_DAYS)
    rows = list(
        (
            await db.execute(
                select(TokenSource).where(
                    TokenSource.kind == "system_user",
                    TokenSource.rotate_mode == "rotate_60d",
                    TokenSource.is_active.is_(True),
                )
            )
        ).scalars()
    )
    return [
        r for r in rows if (as_utc(r.last_rotated_at) or as_utc(r.created_at) or now_utc()) <= cutoff
    ]


async def deactivate(db: AsyncSession, row: TokenSource, *, actor: User | None = None) -> TokenSource:
    row.is_active = False
    await audit.log(
        db, actor=actor, action="token.revoke", entity="token_source", entity_id=row.id,
        summary=f"Thu hồi token '{row.label}'",
    )
    return row
