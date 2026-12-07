"""Module 5B — Graph API: token, claim BM, heartbeat permission.

Khong endpoint nao o day tra token dang go. Them token thi gui len mot lan,
he thong ma hoa luu, tu do ve sau chi thay ban che.
"""

from __future__ import annotations

from fastapi import HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import Db, Me, RequireAdmin, RequireManager
from app.api.route import CommitRouter
from app.core.clock import now_utc
from app.models import ClaimJob, Fanpage, PermissionHeartbeat, TokenSource
from app.schemas import (
    ClaimJobOut,
    ClaimRequestIn,
    HarvestIn,
    Ok,
    TokenSourceCreate,
    TokenSourceOut,
)
from app.services import audit, claims, facebook, tokens
from app.core.security import decrypt

router = CommitRouter(prefix="/graph", tags=["graph-api"])


# ------------------------------------------------------------------ token


@router.get("/tokens", response_model=list[TokenSourceOut])
async def list_tokens(
    db: Db, user: RequireManager, fanpage_id: int | None = None, kind: str | None = None
) -> list[TokenSourceOut]:
    return [
        TokenSourceOut(**t) for t in await tokens.list_tokens(db, fanpage_id=fanpage_id, kind=kind)
    ]


@router.post("/tokens", response_model=TokenSourceOut, status_code=201)
async def add_token(db: Db, user: RequireManager, payload: TokenSourceCreate) -> TokenSourceOut:
    """F-05-34, F-5B-02, F-5B-04."""
    if payload.fanpage_id:
        exists = (
            await db.execute(select(Fanpage.id).where(Fanpage.id == payload.fanpage_id))
        ).scalar_one_or_none()
        if not exists:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Fanpage không tồn tại.")
    row = await tokens.add_token(
        db,
        label=payload.label,
        token=payload.token,
        kind=payload.kind,
        fanpage_id=payload.fanpage_id,
        business_id=payload.business_id,
        scopes=payload.scopes,
        expires_at=payload.expires_at,
        actor=user,
    )
    row.rotate_mode = payload.rotate_mode
    await db.flush()
    return TokenSourceOut(**tokens.to_public(row))


@router.post("/tokens/{token_id}/check", response_model=dict)
async def check_token(db: Db, user: RequireManager, token_id: int) -> dict:
    """F-5B-11 — kiem bang debug_token, khong goi thu endpoint khac."""
    row = (
        await db.execute(select(TokenSource).where(TokenSource.id == token_id))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Token không tồn tại.")
    return await tokens.check_token(db, row)


@router.post("/tokens/check-all")
async def check_all_tokens(db: Db, user: RequireManager, limit: int = 100) -> dict:
    """F-X2-03 — cron kiem token dinh ky."""
    rows = list(
        (
            await db.execute(
                select(TokenSource)
                .where(TokenSource.is_active.is_(True))
                .order_by(TokenSource.last_checked_at.asc().nullsfirst())
                .limit(limit)
            )
        ).scalars()
    )
    results = [await tokens.check_token(db, r) for r in rows]
    dead = sum(1 for r in results if not r["ok"])
    return {"checked": len(rows), "dead_or_error": dead}


@router.delete("/tokens/{token_id}", response_model=Ok)
async def revoke_token(db: Db, user: RequireManager, token_id: int) -> Ok:
    row = (
        await db.execute(select(TokenSource).where(TokenSource.id == token_id))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Token không tồn tại.")
    await tokens.deactivate(db, row, actor=user)
    return Ok(message="Đã thu hồi token.")


@router.post("/tokens/harvest")
async def harvest(db: Db, user: RequireAdmin, payload: HarvestIn) -> dict:
    """F-5B-03 — lay page token tu mot user token qua /me/accounts."""
    return await tokens.harvest(
        db, user_token=payload.user_token, actor=user, create_pages=payload.create_pages
    )


@router.get("/tokens/rotation-due")
async def rotation_due(db: Db, user: RequireAdmin) -> list[dict]:
    """F-5B-05 — System User token den han rotate (ngay thu 50/60)."""
    rows = await tokens.due_for_rotation(db)
    return [tokens.to_public(r) for r in rows]


# ------------------------------------------------------------------ claim BM


@router.get("/claims", response_model=list[ClaimJobOut])
async def list_claims(
    db: Db, user: RequireManager, status_filter: str | None = Query(default=None, alias="status")
) -> list[ClaimJobOut]:
    q = (
        select(ClaimJob, Fanpage.name)
        .outerjoin(Fanpage, Fanpage.id == ClaimJob.fanpage_id)
        .order_by(ClaimJob.id.desc())
        .limit(300)
    )
    if status_filter:
        q = q.where(ClaimJob.status == status_filter)
    rows = (await db.execute(q)).all()
    return [
        ClaimJobOut(
            **{c.name: getattr(j, c.name) for c in ClaimJob.__table__.columns},
            fanpage_name=name,
        )
        for j, name in rows
    ]


@router.post("/claims", response_model=dict, status_code=202)
async def request_claim(db: Db, user: RequireAdmin, payload: ClaimRequestIn) -> dict:
    """F-5B-06 + F-5B-07 — dat vao HANG DOI co throttle, khong goi Facebook ngay.

    Claim o at bi Facebook khoa BM va mat sach page trong BM do.
    """
    return await claims.enqueue(
        db, fanpage_ids=payload.fanpage_ids, business_id=payload.business_id, actor=user
    )


@router.post("/claims/process")
async def process_claims(db: Db, user: RequireAdmin, limit: int | None = None) -> dict:
    """Worker xu ly hang doi claim. Cron goi dinh ky, moi lan mot it."""
    return await claims.process_queue(db, limit)


@router.post("/claims/{job_id}/confirm", response_model=Ok)
async def confirm_claim(db: Db, user: RequireAdmin, job_id: int) -> Ok:
    job = (await db.execute(select(ClaimJob).where(ClaimJob.id == job_id))).scalar_one_or_none()
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Claim job không tồn tại.")
    await claims.confirm(db, job=job, actor=user)
    return Ok(message="Đã xác nhận claim.")


# ------------------------------------------------------------------ page integrity


@router.post("/page-status/{fanpage_id}")
async def sync_page_status(db: Db, user: RequireManager, fanpage_id: int) -> dict:
    """F-5B-09 — Page Integrity API -> tu map sang trang thai hoat dong.

    Tu biet page bi han che thay vi cho nhan vien bao. Khong doi trang thai
    ngam: tra ve de nguoi dung thay he thong suy ra gi, roi moi ghi.
    """
    page = (
        await db.execute(select(Fanpage).where(Fanpage.id == fanpage_id))
    ).scalar_one_or_none()
    if page is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Fanpage không tồn tại.")
    from app.services import publishing

    token = await publishing.page_token(db, page.id)
    if not token:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Page không còn token sống.")

    res = await facebook.page_status(page.page_id, token)
    if not res.ok:
        return {"ok": False, "message": res.message}

    data = res.data or {}
    raw = str((data.get("data") or [{}])[0].get("status", "") if isinstance(data.get("data"), list) else data.get("status", ""))
    mapped = "restricted" if raw and raw.upper() not in ("OK", "ACTIVE", "NORMAL") else "active"
    old = page.status
    if page.status not in ("removed", "paused"):
        page.status = mapped
    await audit.log(
        db, actor=user, action="page_status.sync", entity="fanpage", entity_id=page.id,
        summary=f"Integrity API: {raw or 'OK'} → {page.status} (trước: {old})",
    )
    return {"ok": True, "raw": raw, "mapped": mapped, "status": page.status}


# ------------------------------------------------------------------ heartbeat


@router.post("/heartbeat")
async def heartbeat(db: Db, user: RequireAdmin, limit: int = 50) -> dict:
    """F-5B-08 — dung nhe vao moi permission de khong rung sau 90 ngay.

    Permission khong dung 90 ngay bi Facebook thu hoi. Mat permission nghia la
    mot ngay nao do dang bai bao loi ma khong ai doi gi ca.
    """
    rows = list(
        (
            await db.execute(
                select(TokenSource)
                .where(TokenSource.is_active.is_(True), TokenSource.is_dead.is_(False))
                .limit(limit)
            )
        ).scalars()
    )
    now = now_utc()
    touched = 0
    for row in rows:
        token = decrypt(row.token_encrypted)
        if not token:
            continue
        scope_id = str(row.fanpage_id or row.business_id or row.id)
        res = await facebook.touch_permission(scope_id if row.fanpage_id is None else "me", token)
        hb = (
            await db.execute(
                select(PermissionHeartbeat).where(
                    PermissionHeartbeat.scope == row.kind,
                    PermissionHeartbeat.scope_id == scope_id,
                    PermissionHeartbeat.permission == "read",
                )
            )
        ).scalar_one_or_none()
        if hb is None:
            hb = PermissionHeartbeat(scope=row.kind, scope_id=scope_id, permission="read")
            db.add(hb)
        hb.last_touched_at = now
        hb.ok = res.ok
        hb.last_result = (res.message or "ok")[:200]
        touched += 1
    return {"touched": touched}


@router.get("/heartbeat")
async def heartbeat_status(db: Db, user: RequireAdmin) -> list[dict]:
    rows = list(
        (
            await db.execute(
                select(PermissionHeartbeat).order_by(
                    PermissionHeartbeat.last_touched_at.asc().nullsfirst()
                )
            )
        ).scalars()
    )
    return [
        {
            "scope": r.scope,
            "scope_id": r.scope_id,
            "permission": r.permission,
            "last_touched_at": r.last_touched_at,
            "ok": r.ok,
            "last_result": r.last_result,
        }
        for r in rows
    ]
