"""MUOI JOB CRON (nhom X2). Moi job o day phai chay lai duoc nhieu lan an toan.

Day la hop dong cua moi job trong file nay:
  - idempotent: chay hai lan khong nhan doi du lieu
  - khong raise ra ngoai: mot job chet khong duoc lam cac job khac khong chay
  - tra ve dict co so luong, de log va de nguoi dung thay job vua lam gi
"""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import now_utc, parse_period, period_of, today_local
from app.db.session import SessionLocal
from app.models import Post, User, Website
from app.services import (
    attendance as att_svc,
    audit,
    claims,
    config_store,
    facebook,
    ga4,
    notify,
    publishing,
    spy,
    tokens,
    traffic as traffic_svc,
    uptime,
    workflow,
)

log = logging.getLogger("dashpage.jobs")


async def _with_session(fn):
    async with SessionLocal() as db:
        try:
            result = await fn(db)
            await db.commit()
            return result
        except Exception as exc:  # job chet khong duoc keo ca he thong
            await db.rollback()
            log.exception("job that bai: %s", exc)
            return {"ok": False, "error": str(exc)}


# ------------------------------------------------------------------ X2-01


async def sync_ga4(db: AsyncSession, days: int | None = None) -> dict:
    """F-X2-01 + F-10-15. Luon ghi lai N ngay gan nhat vi GA4 tre ~48h."""
    creds = await config_store.get(db, "ga4_service_account_json")
    sites = list(
        (
            await db.execute(
                select(Website).where(
                    Website.ga4_property_id.is_not(None), Website.is_deleted.is_(False)
                )
            )
        ).scalars()
    )
    start, end = ga4.resync_window(days)
    rows_written = 0
    page_rows = 0
    failed = []
    for site in sites:
        res = await ga4.run_report(site.ga4_property_id, start=start, end=end, raw_json=creds)
        if not res.ok:
            failed.append({"domain": site.domain, "message": res.message})
            continue
        rows_written += await traffic_svc.upsert_traffic_daily(
            db, [{**r, "website_id": site.id} for r in (res.rows or [])]
        )
        # F-G-01: theo duong dan de quy ve tac gia. Tong website o tren van la so goc.
        pages = await ga4.run_page_report(
            site.ga4_property_id, start=start, end=end, raw_json=creds
        )
        if not pages.ok:
            failed.append({"domain": site.domain, "message": f"Theo bài: {pages.message}"})
            continue
        page_rows += await traffic_svc.upsert_traffic_page_daily(db, site.id, pages.rows or [])
    await traffic_svc.recompute_user_traffic(db, start, end + timedelta(days=1))
    return {
        "sites": len(sites),
        "rows": rows_written,
        "page_rows": page_rows,
        "failed": failed,
        "window": {"from": start, "to": end},
    }


# ------------------------------------------------------------------ X2-02


async def uptime_check(db: AsyncSession) -> dict:
    """F-X2-02 + F-06-12 (ban Telegram khi DOWN)."""
    return await uptime.check_all(db)


# ------------------------------------------------------------------ X2-03


async def check_tokens(db: AsyncSession, limit: int = 100) -> dict:
    """F-X2-03 — kiem token bang debug_token, uu tien token lau chua kiem."""
    from app.models import TokenSource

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
    dead_before = sum(1 for r in rows if r.is_dead)
    for r in rows:
        await tokens.check_token(db, r)
    dead_after = sum(1 for r in rows if r.is_dead)
    newly_dead = max(0, dead_after - dead_before)
    if newly_dead:
        await notify.send(
            db, "morning", f"⚠️ {newly_dead} token Facebook vừa chuyển sang trạng thái chết."
        )
    return {"checked": len(rows), "newly_dead": newly_dead}


# ------------------------------------------------------------------ X2-04


async def publish_scheduled(db: AsyncSession) -> dict:
    """F-X2-04 — dang bai da hen gio.

    Chi lay bai DA DUYET va den gio. Bai chua duyet ma den gio thi KHONG dang —
    hen gio khong duoc vuot cong duyet.
    """
    now = now_utc()
    posts = list(
        (
            await db.execute(
                select(Post).where(
                    Post.status == "approved",
                    Post.scheduled_at.is_not(None),
                    Post.scheduled_at <= now,
                    Post.is_deleted.is_(False),
                )
            )
        ).scalars()
    )
    system_user = (
        await db.execute(
            select(User).where(User.role == "admin", User.is_active.is_(True)).limit(1)
        )
    ).scalar_one_or_none()

    done = 0
    failed = []
    for post in posts:
        if post.website_id:
            await publishing.push_to_wordpress(db, post)
        if post.publish_type == "manual":
            # Khong tu dang ho bai dat che do dang tay.
            continue
        res = await publishing.publish_to_facebook(db, post)
        if res.get("ok") and system_user is not None:
            await workflow.transition_post(
                db, post=post, to="published", actor=system_user, note="Cron đăng theo hẹn giờ"
            )
            done += 1
        else:
            failed.append({"post_id": post.id, "message": res.get("message")})
    return {"due": len(posts), "published": done, "failed": failed}


# ------------------------------------------------------------------ X2-05


async def rollup_traffic(db: AsyncSession, period: str | None = None) -> dict:
    """F-X2-05 — quy traffic website ve tung nguoi cho ca thang."""
    start, end = parse_period(period or period_of())
    n = await traffic_svc.recompute_user_traffic(db, start, end)
    return {"rows": n, "period": period or period_of()}


# ------------------------------------------------------------------ X2-06


async def recompute_kpi(db: AsyncSession, period: str | None = None) -> dict:
    """F-X2-06 — tinh lai % dat KPI va chot vao monthly_stats."""
    from app.models import MonthlyStat
    from app.services import kpi

    period = period or period_of()
    rows = await kpi.rows(db, period=period)
    now = now_utc()
    for r in rows:
        existing = (
            await db.execute(
                select(MonthlyStat).where(
                    MonthlyStat.scope == "user",
                    MonthlyStat.scope_id == r["employee_id"],
                    MonthlyStat.period == period,
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            existing = MonthlyStat(scope="user", scope_id=r["employee_id"], period=period)
            db.add(existing)
        if existing.locked:
            # Thang da chot thi khong ghi lai — so cu phai dung yen.
            continue
        existing.ga4_sessions = r["traffic"]
        existing.salary = r["salary"]
        existing.extra = {"target": r["target"], "achieved_pct": r["achieved_pct"]}
        existing.computed_at = now
    return {"rows": len(rows), "period": period}


# ------------------------------------------------------------------ X2-07


async def analyze_attendance(db: AsyncSession, period: str | None = None) -> dict:
    """F-X2-07 — sinh lai bang cong tu log quet the tho."""
    n = await att_svc.analyze_period(db, period=period or period_of())
    return {"days_analyzed": n}


# ------------------------------------------------------------------ X2-08


async def snapshot_pages(db: AsyncSession, limit: int = 100) -> dict:
    """F-5B-13 / F-X2-08 — chup fan_count & followers hang ngay de tu dung time-series."""
    from app.models import Fanpage, FanpageDaily

    pages = list(
        (
            await db.execute(
                select(Fanpage)
                .where(Fanpage.is_deleted.is_(False), Fanpage.status != "removed")
                .limit(limit)
            )
        ).scalars()
    )
    rows = []
    today = today_local()
    checked = 0
    for page in pages:
        token = await publishing.page_token(db, page.id)
        if not token:
            continue
        res = await facebook.page_info(page.page_id, token)
        checked += 1
        if not res.ok:
            continue
        data = res.data or {}
        followers = int(data.get("followers_count") or data.get("fan_count") or 0)
        if followers:
            page.followers = followers
        rows.append({"fanpage_id": page.id, "date": today, "followers": followers})
    written = await traffic_svc.upsert_fanpage_daily(db, rows)
    return {"pages": len(pages), "checked": checked, "rows": written}


async def _read_token(db: AsyncSession) -> str | None:
    """Token doc page cong khai: app token neu co App ID/Secret, khong thi
    muon tam mot page token con song cua minh."""
    from app.core.config import settings
    from app.core.security import decrypt
    from app.models import TokenSource

    app_id = await config_store.get(db, "fb_app_id") or settings.fb_app_id
    secret = await config_store.get(db, "fb_app_secret") or settings.fb_app_secret
    if app_id and secret:
        return f"{app_id}|{secret}"
    row = (
        await db.execute(
            select(TokenSource.token_encrypted)
            .where(TokenSource.is_active.is_(True), TokenSource.is_dead.is_(False))
            .order_by(TokenSource.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    return decrypt(row) if row else None


async def snapshot_spy_pages(db: AsyncSession, limit: int = 200) -> dict:
    """F-5B-13 — chup fan_count / followers / talking_about cua cac page DOI THU
    (nguon cua spy ideas) moi ngay vao spy_page_snapshots. Graph khong tra lich su
    follower, nen muon co time-series thi phai tu chup. Idempotent: mot page mot
    dong moi ngay, chay lai thi ghi de."""
    from app.models import SpyIdea, SpyPageSnapshot

    refs: dict[str, str] = {}
    for url, name in (
        await db.execute(
            select(SpyIdea.source_url, SpyIdea.source_page_name).where(
                SpyIdea.source_url.is_not(None)
            )
        )
    ).all():
        ref = spy.page_ref_from_url(url)
        if ref and ref not in refs:
            refs[ref] = name
    if not refs:
        return {"pages": 0, "checked": 0, "rows": 0}

    token = await _read_token(db)
    if not token:
        return {"pages": len(refs), "checked": 0, "rows": 0, "skipped": "no_token"}

    today = today_local()
    checked = written = 0
    for ref, name in list(refs.items())[:limit]:
        res = await facebook.page_info(ref, token)
        checked += 1
        if not res.ok:
            continue
        data = res.data or {}
        row = await db.get(SpyPageSnapshot, (ref, today))
        if row is None:
            row = SpyPageSnapshot(page_ref=ref, date=today)
            db.add(row)
        row.page_name = data.get("name") or name
        row.fan_count = int(data.get("fan_count") or 0)
        row.followers_count = int(data.get("followers_count") or 0)
        row.talking_about = int(data.get("talking_about_count") or 0)
        row.captured_at = now_utc()
        written += 1
    await db.flush()
    return {"pages": len(refs), "checked": checked, "rows": written}


# ------------------------------------------------------------------ X2-09


async def rotate_tokens(db: AsyncSession) -> dict:
    """F-X2-09 / F-5B-05 — System User token den han rotate ngay thu 50.

    CHUA TU DOI TOKEN: doi token System User can quyen cap app va buoc deploy
    token moi di moi noi. Job nay BAO ra de nguoi lam co y thuc; tu dong doi ma
    deploy that bai thi mat quyen toan bo page. Khi da co quy trinh deploy thi
    noi tiep vao day.
    """
    due = await tokens.due_for_rotation(db)
    if due:
        names = ", ".join(t.label for t in due[:5])
        await notify.send(
            db,
            "morning",
            f"🔑 {len(due)} System User token đến hạn rotate (ngày thứ 50): {names}",
        )
    return {"due": len(due), "labels": [t.label for t in due]}


# ------------------------------------------------------------------ X2-10


async def permission_heartbeat(db: AsyncSession, limit: int = 50) -> dict:
    """F-X2-10 / F-5B-08 — dung vao permission de khong rung sau 90 ngay."""
    from app.models import PermissionHeartbeat, TokenSource
    from app.core.security import decrypt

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
        res = await facebook.touch_permission("me", token)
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


# ------------------------------------------------------------------ bao cao


async def morning_report(db: AsyncSession) -> dict:
    """F-X1-01."""
    return await notify.send(db, "morning", await notify.morning_report(db))


async def missing_posts_report(db: AsyncSession) -> dict:
    """F-X1-02."""
    return await notify.send(db, "missing_posts", await notify.missing_posts_report(db))


async def traffic_report(db: AsyncSession) -> dict:
    """F-X1-03."""
    return await notify.send(db, "traffic", await notify.traffic_report(db, 3))


async def process_claims(db: AsyncSession) -> dict:
    """Hang doi claim BM, co throttle (F-5B-07)."""
    return await claims.process_queue(db)


# Mo ta hien tren man "Telegram & Cron". Tach khoi docstring co chu dich:
# docstring viet cho nguoi sua code (quy uoc khong dau), con day la chu nguoi
# van hanh doc hang ngay.
DESCRIPTIONS = {
    "sync_ga4": "Kéo GA4 về. Luôn ghi lại 3 ngày gần nhất vì GA4 trễ ~48h, chạy lại không nhân đôi số.",
    "uptime_check": "Ping toàn bộ website vệ tinh, site nào không vào được thì báo ngay.",
    "check_tokens": "Kiểm token bằng debug_token, ưu tiên token lâu chưa kiểm.",
    "publish_scheduled": "Đăng các bài đã duyệt và đã tới giờ hẹn.",
    "rollup_traffic": "Quy traffic của website về từng người cho cả tháng.",
    "recompute_kpi": "Tính lại % đạt KPI và chốt vào bảng thống kê tháng.",
    "analyze_attendance": "Dựng lại bảng công từ log quẹt thẻ thô.",
    "snapshot_pages": "Chụp số fan và follower mỗi ngày để về sau còn so được tốc độ.",
    "rotate_tokens": "Nhắc đổi System User token trước khi hết hạn.",
    "permission_heartbeat": "Giữ quyền trên page: quyền không dùng 90 ngày sẽ bị Meta thu hồi.",
    "morning_report": "Báo cáo tình hình 8h sáng qua Telegram.",
    "missing_posts_report": "Cuối giờ chiều, báo ai còn thiếu bài ở page nào.",
    "traffic_report": "Báo traffic 3 ngày gần nhất qua Telegram.",
    "process_claims": "Chạy hàng đợi claim Business Manager, có giới hạn số lần mỗi ngày.",
}

# Ten job -> ham. Endpoint /cron/{name} va scheduler dung chung bang nay, nen
# them job moi chi can them mot dong.
REGISTRY = {
    "sync_ga4": sync_ga4,
    "uptime_check": uptime_check,
    "check_tokens": check_tokens,
    "publish_scheduled": publish_scheduled,
    "rollup_traffic": rollup_traffic,
    "recompute_kpi": recompute_kpi,
    "analyze_attendance": analyze_attendance,
    "snapshot_pages": snapshot_pages,
    "snapshot_spy_pages": snapshot_spy_pages,
    "rotate_tokens": rotate_tokens,
    "permission_heartbeat": permission_heartbeat,
    "morning_report": morning_report,
    "missing_posts_report": missing_posts_report,
    "traffic_report": traffic_report,
    "process_claims": process_claims,
}

# Lich chay mac dinh (gio Viet Nam). Scheduler doc tu day.
SCHEDULE = [
    ("sync_ga4", {"hour": 6, "minute": 10}),
    ("rollup_traffic", {"hour": 6, "minute": 40}),
    ("recompute_kpi", {"hour": 7, "minute": 0}),
    ("morning_report", {"hour": 8, "minute": 0}),
    ("publish_scheduled", {"minute": "*/5"}),
    ("uptime_check", {"minute": "*/15"}),
    ("check_tokens", {"hour": "*/6", "minute": 20}),
    ("process_claims", {"hour": "*/4", "minute": 5}),
    ("analyze_attendance", {"hour": 1, "minute": 0}),
    ("snapshot_pages", {"hour": 2, "minute": 0}),
    ("snapshot_spy_pages", {"hour": 2, "minute": 30}),
    ("missing_posts_report", {"hour": 17, "minute": 30}),
    ("traffic_report", {"hour": 9, "minute": 0}),
    ("rotate_tokens", {"day": 1, "hour": 9, "minute": 30}),
    ("permission_heartbeat", {"day": 2, "hour": 3, "minute": 0}),
]


async def run_named(name: str) -> dict:
    fn = REGISTRY.get(name)
    if fn is None:
        return {"ok": False, "error": f"Không có job '{name}'."}
    return await _with_session(fn)
