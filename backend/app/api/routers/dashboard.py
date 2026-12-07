"""Module 2 — Dashboard.

Hai dashboard khac nhau han nhau, khong gop:
  - /dashboard/me        nhan vien & writer: hom nay toi phai dang bao nhieu bai
  - /dashboard/overview  admin/manager/leader: he thong dang the nao
Gop lam mot thi mot ben luon thay so khong lien quan den minh.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select

from app.api.deps import Db, Me, RequireLeader, visible_ids
from app.api.route import CommitRouter
from app.core.clock import days_ago, period_of
from app.models import KpiRegistration, UserTrafficDaily
from app.schemas import MyDashboardOut, OverviewOut, QueueItemOut
from app.services import holdings, kpi, queues, stats

router = CommitRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview", response_model=OverviewOut)
async def overview(db: Db, user: RequireLeader, period: str | None = None) -> OverviewOut:
    return OverviewOut(**await stats.overview(db, period))


@router.get("/queues", response_model=list[QueueItemOut])
async def queue_list(db: Db, user: Me) -> list[QueueItemOut]:
    ids = await visible_ids(db, user)
    return [QueueItemOut(**q) for q in await queues.build(db, user_ids=ids)]


@router.get("/me", response_model=MyDashboardOut)
async def my_dashboard(db: Db, user: Me) -> MyDashboardOut:
    """F-02-01..10. Con so "con thieu" dung cong thuc per-page cua F-02-03."""
    pages = await holdings.list_holdings(db, user.id)
    daily_target = sum(p["daily_post_limit"] for p in pages)
    posted_today = sum(p["posted_today"] for p in pages)
    missing_today = sum(p["missing_today"] for p in pages)

    async def views_since(days: int) -> int:
        total = (
            await db.execute(
                select(func.coalesce(func.sum(UserTrafficDaily.ga4_sessions), 0)).where(
                    UserTrafficDaily.user_id == user.id,
                    UserTrafficDaily.date >= days_ago(days),
                )
            )
        ).scalar_one()
        return int(total or 0)

    period = period_of()
    rows = await kpi.rows(db, period=period, user_ids=[user.id])
    row = rows[0] if rows else None
    reg = (
        await db.execute(
            select(KpiRegistration).where(
                KpiRegistration.user_id == user.id, KpiRegistration.period == period
            )
        )
    ).scalar_one_or_none()

    month_views = 0
    if row:
        month_views = row["traffic"]

    return MyDashboardOut(
        pages_count=len(pages),
        daily_target=daily_target,
        posted_today=posted_today,
        missing_today=missing_today,
        views_3d=await views_since(3),
        views_10d=await views_since(10),
        views_month=month_views,
        kpi_target=row["target"] if row else 0,
        kpi_traffic=month_views,
        kpi_pct=row["achieved_pct"] if row else 0.0,
        kpi_status=kpi.kpi_state(reg, month_views, row["target"] if row else 0),
        kpi_salary=row["salary"] if row else 0.0,
        pages=pages,
    )
