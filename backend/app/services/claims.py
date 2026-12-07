"""Hang doi claim page vao Business Manager, CO THROTTLE (F-5B-06, F-5B-07).

VI SAO PHAI CO HANG DOI, khong goi truc tiep:
Facebook coi viec claim hang loat la hanh vi bat thuong. Claim o at -> KHOA BM ->
mat quyen quan ly TOAN BO page trong BM do. Mat BM dau hon mat mot page nhieu.

Nen: moi fanpage toi da N lan/ngay (settings.claim_daily_limit), va job nen chay
gian deu trong ngay chu khong dot mot luc.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import as_utc, local_day_bounds, now_utc
from app.models import ClaimJob, Fanpage, TokenSource, User
from app.services import audit, config_store, facebook
from app.core.security import decrypt

log = logging.getLogger("dashpage.claims")

# Facebook khong cho claim lai ngay; cho 7 ngay (F-5B-06).
CLAIM_COOLDOWN_DAYS = 7


async def enqueue(
    db: AsyncSession,
    *,
    fanpage_ids: list[int],
    business_id: str,
    actor: User,
) -> dict:
    """Dat page vao hang doi. Khong goi Facebook o day."""
    daily_limit = await config_store.get_int(db, "claim_daily_limit", 3)
    day_start, day_end = local_day_bounds()
    now = now_utc()

    queued: list[int] = []
    skipped: list[dict] = []

    pages = list(
        (await db.execute(select(Fanpage).where(Fanpage.id.in_(fanpage_ids)))).scalars()
    )
    found = {p.id: p for p in pages}

    for pid in fanpage_ids:
        page = found.get(pid)
        if page is None:
            skipped.append({"fanpage_id": pid, "reason": "không tồn tại"})
            continue
        if page.claim_status == "confirmed":
            skipped.append({"fanpage_id": pid, "reason": "đã claim xong"})
            continue
        eligible = as_utc(page.claim_eligible_at)
        if eligible and eligible > now:
            skipped.append(
                {"fanpage_id": pid, "reason": f"chờ tới {eligible:%d/%m} mới claim lại được"}
            )
            continue
        today_count = (
            await db.execute(
                select(func.count(ClaimJob.id)).where(
                    ClaimJob.fanpage_id == pid,
                    ClaimJob.created_at >= day_start,
                    ClaimJob.created_at < day_end,
                )
            )
        ).scalar_one()
        if int(today_count or 0) >= daily_limit:
            skipped.append(
                {"fanpage_id": pid, "reason": f"đã thử {today_count}/{daily_limit} lần hôm nay"}
            )
            continue

        db.add(
            ClaimJob(
                fanpage_id=pid,
                business_id=business_id,
                status="queued",
                requested_by_id=actor.id,
                attempt=int(today_count or 0) + 1,
            )
        )
        page.claim_status = "queued"
        queued.append(pid)

    await audit.log(
        db,
        actor=actor,
        action="claim.enqueue",
        entity="fanpage",
        summary=f"Đặt {len(queued)} page vào hàng đợi claim BM {business_id}",
        payload={"queued": queued, "skipped": skipped},
    )
    return {"queued": queued, "skipped": skipped, "daily_limit": daily_limit}


async def _bm_token(db: AsyncSession, business_id: str) -> str | None:
    """Token co quyen tren BM do. Uu tien System User token (ben nhat)."""
    row = (
        await db.execute(
            select(TokenSource)
            .where(
                TokenSource.business_id == business_id,
                TokenSource.is_active.is_(True),
                TokenSource.is_dead.is_(False),
                TokenSource.kind.in_(("system_user", "user", "partner_bm")),
            )
            .order_by(
                func.length(TokenSource.kind).desc(),  # system_user dai hon user
                TokenSource.id.desc(),
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    return decrypt(row.token_encrypted) if row else None


async def process_queue(db: AsyncSession, limit: int | None = None) -> dict:
    """Worker: lay cac job dang xep hang roi goi Facebook, co throttle.

    Chay duoc nhieu lan trong ngay; moi lan chi xu ly toi da `limit` job de
    khong tao dot bien request.
    """
    batch = limit or await config_store.get_int(db, "claim_daily_limit", 3)
    jobs = list(
        (
            await db.execute(
                select(ClaimJob)
                .where(ClaimJob.status == "queued")
                .order_by(ClaimJob.id)
                .limit(batch)
            )
        ).scalars()
    )
    done = 0
    failed = 0
    for job in jobs:
        page = (
            await db.execute(select(Fanpage).where(Fanpage.id == job.fanpage_id))
        ).scalar_one_or_none()
        if page is None:
            job.status = "failed"
            job.error_message = "Fanpage đã bị xóa."
            job.finished_at = now_utc()
            failed += 1
            continue

        token = await _bm_token(db, job.business_id)
        if not token:
            job.status = "failed"
            job.error_code = "no_token"
            job.error_message = f"Không có token nào có quyền trên BM {job.business_id}."
            job.finished_at = now_utc()
            page.claim_status = "failed"
            failed += 1
            continue

        res = await facebook.claim_page(job.business_id, page.page_id, token)
        job.finished_at = now_utc()
        page.last_claim_at = now_utc()
        page.claim_attempts_today = (page.claim_attempts_today or 0) + 1

        if res.ok:
            # Facebook nhan yeu cau; xac nhan that con cho nguoi o dau ben kia dong y.
            job.status = "pending"
            job.fb_request_id = str((res.data or {}).get("id") or "")
            page.claim_status = "pending"
            page.owner_business_id = job.business_id
            page.claim_eligible_at = now_utc() + timedelta(days=CLAIM_COOLDOWN_DAYS)
            done += 1
        else:
            job.status = "failed"
            job.error_code = str(res.error_code or "")
            job.error_message = res.message[:500]
            page.claim_status = "failed"
            page.claim_eligible_at = now_utc() + timedelta(days=CLAIM_COOLDOWN_DAYS)
            failed += 1

    return {"processed": len(jobs), "accepted": done, "failed": failed}


async def confirm(db: AsyncSession, *, job: ClaimJob, actor: User) -> ClaimJob:
    """Danh dau claim da duoc ben kia chap nhan."""
    job.status = "confirmed"
    job.finished_at = now_utc()
    page = (
        await db.execute(select(Fanpage).where(Fanpage.id == job.fanpage_id))
    ).scalar_one_or_none()
    if page is not None:
        page.claim_status = "confirmed"
        page.owner_business_id = job.business_id
    await audit.log(
        db, actor=actor, action="claim.confirm", entity="fanpage", entity_id=job.fanpage_id,
        summary=f"Claim BM {job.business_id} đã xác nhận",
    )
    return job
