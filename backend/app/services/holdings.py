"""Ai cam page nao, chi tieu bai/ngay tung page.

LUAT QUAN TRONG NHAT O FILE NAY (F-02-03):
    bai_con_thieu = SUM( max(0, limit_cua_page - da_dang_page_do) )
chu KHONG phai max(0, SUM(limit) - SUM(da_dang)).

Vi sao: nguoi cam 3 page, limit 4/page = 12 bai. Neu ho dang 12 bai nhung dang
het vao mot page thi hai page kia khong co bai nao — cong thuc sai se bao "da du
chi tieu", cong thuc dung bao "con thieu 8". Day la ly do cong thuc phai tinh
tung page roi moi cong.
"""

from __future__ import annotations

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from datetime import timedelta

from app.core.clock import local_day_bounds, now_utc, today_local
from app.models import Fanpage, PageHolding, Post, User


def primary_holder_subquery():
    """Page -> nguoi phu trach CHINH (role_on_page='owner', cu nhat).

    Mot page co the duoc gan nhieu nguoi; cot "Phu trach" tren UI chi hien mot,
    nen phai co luat chon on dinh — khong duoc lan nhau giua hai lan tai trang.
    """
    ranked = (
        select(
            PageHolding.fanpage_id.label("fanpage_id"),
            PageHolding.user_id.label("user_id"),
            PageHolding.daily_post_limit.label("daily_post_limit"),
            func.row_number()
            .over(
                partition_by=PageHolding.fanpage_id,
                order_by=[
                    case((PageHolding.role_on_page == "owner", 0), else_=1),
                    PageHolding.id,
                ],
            )
            .label("rn"),
        )
        .where(PageHolding.removed_at.is_(None))
        .subquery()
    )
    return (
        select(
            ranked.c.fanpage_id,
            ranked.c.user_id,
            ranked.c.daily_post_limit,
        )
        .where(ranked.c.rn == 1)
        .subquery()
    )


async def holder_user_ids(db: AsyncSession, fanpage_id: int) -> list[int]:
    rows = (
        await db.execute(
            select(PageHolding.user_id).where(
                PageHolding.fanpage_id == fanpage_id, PageHolding.removed_at.is_(None)
            )
        )
    ).scalars()
    return list(rows)


async def held_page_ids(db: AsyncSession, user_id: int) -> list[int]:
    rows = (
        await db.execute(
            select(PageHolding.fanpage_id).where(
                PageHolding.user_id == user_id, PageHolding.removed_at.is_(None)
            )
        )
    ).scalars()
    return list(rows)


async def list_holdings(db: AsyncSession, user_id: int) -> list[dict]:
    """Cac page mot nguoi dang cam, kem chi tieu va so bai da dang hom nay /
    tuan nay / thang nay (F-02-06). Moc tinh theo gio cong ty."""
    today = today_local()
    day_start, day_end = local_day_bounds(today)
    week_start = local_day_bounds(today - timedelta(days=today.weekday()))[0]
    month_start = local_day_bounds(today.replace(day=1))[0]

    def posted_since(start):
        return (
            select(func.count(Post.id))
            .where(
                Post.fanpage_id == PageHolding.fanpage_id,
                Post.author_id == PageHolding.user_id,
                Post.status == "published",
                Post.published_at >= start,
                Post.published_at < day_end,
                Post.is_deleted.is_(False),
            )
            .correlate(PageHolding)
            .scalar_subquery()
        )

    posted_today = posted_since(day_start)
    q = (
        select(
            PageHolding.id,
            PageHolding.fanpage_id,
            PageHolding.daily_post_limit,
            PageHolding.role_on_page,
            PageHolding.assigned_at,
            Fanpage.name.label("fanpage_name"),
            Fanpage.page_id,
            Fanpage.status,
            posted_today.label("posted_today"),
            posted_since(week_start).label("posted_week"),
            posted_since(month_start).label("posted_month"),
        )
        .join(Fanpage, Fanpage.id == PageHolding.fanpage_id)
        .where(PageHolding.user_id == user_id, PageHolding.removed_at.is_(None))
        .order_by(Fanpage.name)
    )
    rows = (await db.execute(q)).all()
    return [
        {
            "holding_id": r.id,
            "fanpage_id": r.fanpage_id,
            "fanpage_name": r.fanpage_name,
            "page_id": r.page_id,
            "page_status": r.status,
            "daily_post_limit": r.daily_post_limit,
            "posted_today": int(r.posted_today or 0),
            "missing_today": max(0, r.daily_post_limit - int(r.posted_today or 0)),
            "posted_week": int(r.posted_week or 0),
            "posted_month": int(r.posted_month or 0),
            "role_on_page": r.role_on_page,
            "assigned_at": r.assigned_at,
        }
        for r in rows
    ]


async def daily_target(db: AsyncSession, user_id: int) -> int:
    """Tong chi tieu bai/ngay = SUM limit cua cac page dang cam."""
    total = (
        await db.execute(
            select(func.coalesce(func.sum(PageHolding.daily_post_limit), 0)).where(
                PageHolding.user_id == user_id, PageHolding.removed_at.is_(None)
            )
        )
    ).scalar_one()
    return int(total or 0)


async def posted_today_count(db: AsyncSession, user_id: int) -> int:
    day_start, day_end = local_day_bounds()
    total = (
        await db.execute(
            select(func.count(Post.id)).where(
                Post.author_id == user_id,
                Post.status == "published",
                Post.published_at >= day_start,
                Post.published_at < day_end,
                Post.is_deleted.is_(False),
            )
        )
    ).scalar_one()
    return int(total or 0)


async def missing_posts_today(db: AsyncSession, user_id: int) -> int:
    """Xem docstring dau file — cong tung page, khong cong tong roi tru."""
    rows = await list_holdings(db, user_id)
    return sum(r["missing_today"] for r in rows)


# ------------------------------------------------------------------ ghi


async def list_page_holders(db: AsyncSession, fanpage_id: int) -> list[dict]:
    """Nhung ai dang cam page nay. Cung hinh dang voi khoa "holders" cua
    GET /fanpages/{id}/stats, de modal thong ke page dung mot kieu du lieu."""
    rows = (
        await db.execute(
            select(PageHolding, User.full_name)
            .join(User, User.id == PageHolding.user_id)
            .where(PageHolding.fanpage_id == fanpage_id, PageHolding.removed_at.is_(None))
            .order_by(PageHolding.assigned_at)
        )
    ).all()
    return [
        {
            "user_id": h.user_id,
            "user_name": name,
            "daily_post_limit": h.daily_post_limit,
            "role_on_page": h.role_on_page,
        }
        for h, name in rows
    ]


async def assign(
    db: AsyncSession,
    *,
    fanpage_id: int,
    user_id: int,
    daily_post_limit: int = 4,
    role_on_page: str = "owner",
    actor_id: int | None = None,
) -> PageHolding:
    """Gan page cho nguoi. Da cam roi thi chi cap nhat chi tieu, khong tao dong moi."""
    existing = (
        await db.execute(
            select(PageHolding).where(
                PageHolding.fanpage_id == fanpage_id,
                PageHolding.user_id == user_id,
                PageHolding.removed_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if existing:
        existing.daily_post_limit = daily_post_limit
        existing.role_on_page = role_on_page
        return existing
    row = PageHolding(
        fanpage_id=fanpage_id,
        user_id=user_id,
        daily_post_limit=daily_post_limit,
        role_on_page=role_on_page,
        assigned_at=now_utc(),
        assigned_by_id=actor_id,
    )
    db.add(row)
    return row


async def remove(
    db: AsyncSession,
    *,
    fanpage_id: int,
    user_id: int | None = None,
    reason: str = "manual",
    actor_id: int | None = None,
    views_snapshot: int | None = None,
    traffic_snapshot: int | None = None,
) -> int:
    """Go quyen cam page + CHOT SO luc go (F-05-28).

    Khong chot thi query lai sau se ra so cua nguoi dang cam page, va bang
    lich su se tu doi so moi lan mo — thanh ra vo nghia.
    """
    q = select(PageHolding).where(
        PageHolding.fanpage_id == fanpage_id, PageHolding.removed_at.is_(None)
    )
    if user_id is not None:
        q = q.where(PageHolding.user_id == user_id)
    rows = list((await db.execute(q)).scalars())
    now = now_utc()
    for r in rows:
        r.removed_at = now
        r.removed_by_id = actor_id
        r.removed_reason = reason
        r.views_at_removal = views_snapshot
        r.traffic_at_removal = traffic_snapshot
    return len(rows)


async def set_limits(
    db: AsyncSession, user_id: int, limits: dict[int, int]
) -> int:
    """Cap nhat chi tieu bai/ngay tung page cho mot nguoi (F-05-26)."""
    rows = list(
        (
            await db.execute(
                select(PageHolding).where(
                    PageHolding.user_id == user_id,
                    PageHolding.removed_at.is_(None),
                    PageHolding.fanpage_id.in_(list(limits)),
                )
            )
        ).scalars()
    )
    for r in rows:
        r.daily_post_limit = limits[r.fanpage_id]
    return len(rows)
