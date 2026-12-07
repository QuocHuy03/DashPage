"""Traffic — NGUON SU THAT DUY NHAT cho moi con so luot truy cap.

LUAT 1: Dashboard, BXH, KPI, bang luong deu goi ham o file nay. Khong module nao
        duoc tu SUM lai tu dau, vi ba cho tinh ba kieu la bug mat long tin nhat.
LUAT 2: GA4 tre du lieu ~48h. Job dong bo luon ghi lai GA4_RESYNC_DAYS ngay gan nhat
        bang upsert -> chay bao nhieu lan cung ra mot ket qua.
LUAT 3: GA4 sessions la con so tinh tien. FB clicks chi de chan doan (luon cao hon).
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import now_utc, parse_period, period_of
from app.core.config import settings
from app.models import (
    Fanpage,
    FanpageDaily,
    PageHolding,
    TrafficDaily,
    User,
    UserTrafficDaily,
)


def _upsert(table):
    """INSERT ... ON CONFLICT DO UPDATE cho ca SQLite va Postgres."""
    return sqlite_insert(table) if settings.is_sqlite else pg_insert(table)


# Moi DB co tran so tham so trong mot cau lenh (SQLite ~32k, Postgres 65535).
# Ghi 90 ngay x 14 site la vuot ngay, nen LUON chia lo — khong phai toi uu som,
# la dieu kien de cau lenh chay duoc.
CHUNK_ROWS = 400


def _chunks(rows: list[dict], size: int = CHUNK_ROWS):
    for i in range(0, len(rows), size):
        yield rows[i : i + size]


# ------------------------------------------------------------------ ghi


async def upsert_traffic_daily(db: AsyncSession, rows: list[dict], source: str = "ga4") -> int:
    """Ghi traffic website theo ngay. Idempotent: goi lai ghi de chinh dong do."""
    if not rows:
        return 0
    now = now_utc()
    payload = [
        {
            "website_id": r["website_id"],
            "date": r["date"],
            "ga4_sessions": int(r.get("ga4_sessions", 0)),
            "ga4_users": int(r.get("ga4_users", 0)),
            "page_views": int(r.get("page_views", 0)),
            "fb_clicks": int(r.get("fb_clicks", 0)),
            "avg_duration_sec": float(r.get("avg_duration_sec", 0)),
            "bounce_rate": float(r.get("bounce_rate", 0)),
            "source": source,
            "synced_at": now,
        }
        for r in rows
    ]
    for chunk in _chunks(payload):
        stmt = _upsert(TrafficDaily).values(chunk)
        stmt = stmt.on_conflict_do_update(
            index_elements=[TrafficDaily.website_id, TrafficDaily.date],
            set_={
                "ga4_sessions": stmt.excluded.ga4_sessions,
                "ga4_users": stmt.excluded.ga4_users,
                "page_views": stmt.excluded.page_views,
                "fb_clicks": stmt.excluded.fb_clicks,
                "avg_duration_sec": stmt.excluded.avg_duration_sec,
                "bounce_rate": stmt.excluded.bounce_rate,
                "source": stmt.excluded.source,
                "synced_at": stmt.excluded.synced_at,
            },
        )
        await db.execute(stmt)
    return len(payload)


async def upsert_fanpage_daily(db: AsyncSession, rows: list[dict]) -> int:
    if not rows:
        return 0
    now = now_utc()
    payload = [
        {
            "fanpage_id": r["fanpage_id"],
            "date": r["date"],
            "views": int(r.get("views", 0)),
            "reach": int(r.get("reach", 0)),
            "followers": int(r.get("followers", 0)),
            "posts_count": int(r.get("posts_count", 0)),
            "synced_at": now,
        }
        for r in rows
    ]
    for chunk in _chunks(payload):
        stmt = _upsert(FanpageDaily).values(chunk)
        stmt = stmt.on_conflict_do_update(
            index_elements=[FanpageDaily.fanpage_id, FanpageDaily.date],
            set_={
                "views": stmt.excluded.views,
                "reach": stmt.excluded.reach,
                "followers": stmt.excluded.followers,
                "posts_count": stmt.excluded.posts_count,
                "synced_at": stmt.excluded.synced_at,
            },
        )
        await db.execute(stmt)
    return len(payload)


async def recompute_user_traffic(db: AsyncSession, start: date, end: date) -> int:
    """Quy traffic website ve tung nguoi cho khoang [start, end).

    Cach quy: moi website duoc chia theo so fanpage dang hoat dong tro ve no,
    moi fanpage tinh cho nguoi dang phu trach. Website khong co fanpage nao thi
    traffic khong thuoc ve ai (vao bao cao cong ty, khong vao luong ai).

    Goi lai nhieu lan an toan: xoa sach khoang do roi ghi lai.
    """
    # Trong so: so fanpage con song cua tung (website, nguoi dang cam page)
    weights = (
        select(
            Fanpage.website_id.label("website_id"),
            PageHolding.user_id.label("user_id"),
            func.count(Fanpage.id).label("pages"),
        )
        .join(PageHolding, PageHolding.fanpage_id == Fanpage.id)
        .where(
            Fanpage.website_id.is_not(None),
            Fanpage.status != "removed",
            Fanpage.is_deleted.is_(False),
            PageHolding.removed_at.is_(None),
        )
        .group_by(Fanpage.website_id, PageHolding.user_id)
        .subquery()
    )
    totals = (
        select(
            weights.c.website_id,
            func.sum(weights.c.pages).label("total_pages"),
        )
        .group_by(weights.c.website_id)
        .subquery()
    )

    q = (
        select(
            weights.c.user_id,
            TrafficDaily.date,
            # * 1.0 la bat buoc: SQLite chia nguyen se lam tron pages/total_pages ve 0
            func.sum(TrafficDaily.ga4_sessions * weights.c.pages * 1.0 / totals.c.total_pages),
            func.sum(TrafficDaily.page_views * weights.c.pages * 1.0 / totals.c.total_pages),
            func.sum(TrafficDaily.fb_clicks * weights.c.pages * 1.0 / totals.c.total_pages),
        )
        .join(weights, weights.c.website_id == TrafficDaily.website_id)
        .join(totals, totals.c.website_id == TrafficDaily.website_id)
        .where(TrafficDaily.date >= start, TrafficDaily.date < end)
        .group_by(weights.c.user_id, TrafficDaily.date)
    )
    rows = (await db.execute(q)).all()

    await db.execute(
        UserTrafficDaily.__table__.delete().where(
            UserTrafficDaily.date >= start, UserTrafficDaily.date < end
        )
    )
    if not rows:
        return 0
    now = now_utc()
    payload = [
        {
            "user_id": uid,
            "date": d,
            "ga4_sessions": int(ses or 0),
            "page_views": int(pv or 0),
            "fb_clicks": int(fb or 0),
            "posts_count": 0,
            "computed_at": now,
        }
        for uid, d, ses, pv, fb in rows
    ]
    for chunk in _chunks(payload):
        await db.execute(UserTrafficDaily.__table__.insert(), chunk)
    return len(payload)


# ------------------------------------------------------------------ doc


async def get_user_monthly_traffic(
    db: AsyncSession, period: str, user_ids: list[int] | None = None
) -> dict[int, int]:
    """GA4 sessions cua tung nguoi trong mot thang. HAM DUY NHAT tra con so nay.

    Tra dict {user_id: sessions}. Nguoi khong co du lieu khong xuat hien trong dict.
    """
    start, end = parse_period(period)
    q = (
        select(UserTrafficDaily.user_id, func.sum(UserTrafficDaily.ga4_sessions))
        .where(UserTrafficDaily.date >= start, UserTrafficDaily.date < end)
        .group_by(UserTrafficDaily.user_id)
    )
    if user_ids is not None:
        if not user_ids:
            return {}
        q = q.where(UserTrafficDaily.user_id.in_(user_ids))
    return {uid: int(total or 0) for uid, total in (await db.execute(q)).all()}


async def get_team_monthly_traffic(db: AsyncSession, period: str) -> dict[int, int]:
    start, end = parse_period(period)
    q = (
        select(User.team_id, func.sum(UserTrafficDaily.ga4_sessions))
        .join(User, User.id == UserTrafficDaily.user_id)
        .where(
            UserTrafficDaily.date >= start,
            UserTrafficDaily.date < end,
            User.team_id.is_not(None),
        )
        .group_by(User.team_id)
    )
    return {tid: int(total or 0) for tid, total in (await db.execute(q)).all()}


async def get_company_series(db: AsyncSession, days: int) -> list[dict]:
    """Chuoi traffic toan cong ty N ngay gan nhat, da dien ngay thieu bang 0.

    Dien ngay thieu la co y: duong bieu do khong duoc nhay doan khi mot ngay
    khong co du lieu — nhin se tuong traffic tang, thuc ra la mat du lieu.
    """
    from datetime import timedelta

    from app.core.clock import today_local

    end = today_local() + timedelta(days=1)
    start = end - timedelta(days=days)
    q = (
        select(
            TrafficDaily.date,
            func.sum(TrafficDaily.ga4_sessions),
            func.sum(TrafficDaily.fb_clicks),
            func.sum(TrafficDaily.page_views),
        )
        .where(TrafficDaily.date >= start, TrafficDaily.date < end)
        .group_by(TrafficDaily.date)
        .order_by(TrafficDaily.date)
    )
    found = {
        d: (int(s or 0), int(f or 0), int(p or 0)) for d, s, f, p in (await db.execute(q)).all()
    }
    out = []
    for i in range(days):
        d = start + timedelta(days=i)
        ses, fb, pv = found.get(d, (0, 0, 0))
        out.append({"date": d, "ga4_sessions": ses, "fb_clicks": fb, "page_views": pv})
    return out


async def get_website_sessions(db: AsyncSession, days: int = 30) -> dict[int, int]:
    from datetime import timedelta

    from app.core.clock import today_local

    start = today_local() - timedelta(days=days)
    q = (
        select(TrafficDaily.website_id, func.sum(TrafficDaily.ga4_sessions))
        .where(TrafficDaily.date >= start)
        .group_by(TrafficDaily.website_id)
    )
    return {wid: int(total or 0) for wid, total in (await db.execute(q)).all()}


async def get_company_month_totals(db: AsyncSession, period: str) -> dict[str, int]:
    start, end = parse_period(period)
    q = select(
        func.coalesce(func.sum(TrafficDaily.ga4_sessions), 0),
        func.coalesce(func.sum(TrafficDaily.fb_clicks), 0),
        func.coalesce(func.sum(TrafficDaily.page_views), 0),
    ).where(TrafficDaily.date >= start, TrafficDaily.date < end)
    ses, fb, pv = (await db.execute(q)).one()
    return {"ga4_sessions": int(ses), "fb_clicks": int(fb), "page_views": int(pv)}


async def resync_window_days() -> int:
    """So ngay job GA4 phai ghi lai moi lan chay (vi GA4 tre du lieu)."""
    return max(1, settings.ga4_resync_days)


async def current_period() -> str:
    return period_of()


__all__ = [
    "upsert_traffic_daily",
    "upsert_fanpage_daily",
    "recompute_user_traffic",
    "get_user_monthly_traffic",
    "get_team_monthly_traffic",
    "get_company_series",
    "get_website_sessions",
    "get_company_month_totals",
    "resync_window_days",
    "current_period",
]
