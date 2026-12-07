"""Module 10 — Traffic, GA4, Revenue.

GA4 sessions la con so tinh luong. FB clicks chi de chan doan. Xem services/traffic.py.
"""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import Db, Me, RequireLeader, RequireManager, visible_ids
from app.api.route import CommitRouter
from app.core.clock import now_utc, parse_period, period_of, today_local
from app.models import Fanpage, RevenueDaily, TrafficDaily, TrafficRecord, User, Website
from app.schemas import (
    Ok,
    RevenueRowIn,
    RevenueRowOut,
    TrafficIngestIn,
    TrafficPointOut,
    TrafficRecordIn,
    TrafficRecordOut,
)
from app.services import audit, config_store, ga4, traffic as traffic_svc

router = CommitRouter(prefix="/traffic", tags=["traffic"])


@router.get("", response_model=list[TrafficPointOut])
async def series(db: Db, user: Me, days: int = Query(default=30, ge=1, le=365)) -> list[TrafficPointOut]:
    """Chuoi traffic toan cong ty. Ngay thieu duoc dien 0 (xem services/traffic.py)."""
    return [TrafficPointOut(**p) for p in await traffic_svc.get_company_series(db, days)]


@router.get("/by-website")
async def by_website(db: Db, user: Me, days: int = 30) -> list[dict]:
    """Bang pivot domain x ngay (F-10-07)."""
    start = today_local() - timedelta(days=days - 1)
    rows = (
        await db.execute(
            select(
                Website.id,
                Website.domain,
                TrafficDaily.date,
                TrafficDaily.ga4_sessions,
                TrafficDaily.page_views,
                TrafficDaily.fb_clicks,
            )
            .join(TrafficDaily, TrafficDaily.website_id == Website.id)
            .where(TrafficDaily.date >= start)
            .order_by(Website.domain, TrafficDaily.date)
        )
    ).all()
    pivot: dict[int, dict] = {}
    for wid, domain, d, ses, pv, fb in rows:
        entry = pivot.setdefault(
            wid, {"website_id": wid, "domain": domain, "days": {}, "total": 0}
        )
        entry["days"][d.isoformat()] = {"ga4_sessions": ses, "page_views": pv, "fb_clicks": fb}
        entry["total"] += ses
    return sorted(pivot.values(), key=lambda e: -e["total"])


@router.get("/of-user/{user_id}")
async def of_user(db: Db, user: Me, user_id: int, months: int = 12) -> list[dict]:
    """Bang traffic mot nguoi 12 thang + danh dau thang dinh (F-11-05)."""
    from app.services import stats

    ids = await visible_ids(db, user)
    if ids is not None and user_id not in ids:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Không được xem người này.")
    return await stats.monthly_series(db, user_id, months)


# ------------------------------------------------------------------ ghi nhan


@router.post("/ingest", response_model=Ok)
async def ingest(db: Db, user: RequireManager, payload: TrafficIngestIn) -> Ok:
    """Cho tool ngoai day traffic vao (X-API-Key dung duoc). Idempotent."""
    rows = [r.model_dump() for r in payload.rows]
    n = await traffic_svc.upsert_traffic_daily(db, rows, source=payload.source)
    # Quy lai traffic ve tung nguoi cho khoang bi anh huong.
    dates = [r["date"] for r in rows]
    await traffic_svc.recompute_user_traffic(db, min(dates), max(dates) + timedelta(days=1))
    await audit.log(
        db, actor=user, action="traffic.ingest", entity="traffic",
        summary=f"Nhận {n} dòng traffic từ {payload.source}",
    )
    return Ok(message=f"Đã ghi {n} dòng.")


@router.post("/sync-ga4")
async def sync_ga4(db: Db, user: RequireManager, days: int | None = None) -> dict:
    """F-10-05, F-10-15 — dong bo GA4 thu cong.

    Luon ghi lai N ngay gan nhat vi GA4 tre du lieu ~48h. Chay lai khong nhan doi so.
    """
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
    if not sites:
        return {"ok": False, "message": "Chưa website nào gắn GA4 Property ID."}

    start, end = ga4.resync_window(days)
    synced = 0
    failed: list[dict] = []
    for site in sites:
        res = await ga4.run_report(
            site.ga4_property_id, start=start, end=end, raw_json=creds
        )
        if not res.ok:
            failed.append({"domain": site.domain, "message": res.message})
            continue
        rows = [{**r, "website_id": site.id} for r in (res.rows or [])]
        synced += await traffic_svc.upsert_traffic_daily(db, rows, source="ga4")

    await traffic_svc.recompute_user_traffic(db, start, end + timedelta(days=1))
    await audit.log(
        db, actor=user, action="traffic.sync_ga4", entity="traffic",
        summary=f"Sync GA4 {start}..{end}: {synced} dòng, {len(failed)} site lỗi",
        payload={"failed": failed},
    )
    return {
        "ok": not failed or synced > 0,
        "window": {"from": start, "to": end},
        "rows": synced,
        "sites": len(sites),
        "failed": failed,
    }


@router.post("/recompute", response_model=Ok)
async def recompute(db: Db, user: RequireManager, period: str | None = None) -> Ok:
    """Quy lai traffic ve tung nguoi cho mot thang (F-X2-05)."""
    start, end = parse_period(period or period_of())
    n = await traffic_svc.recompute_user_traffic(db, start, end)
    return Ok(message=f"Đã quy lại {n} dòng traffic theo người.")


# ------------------------------------------------------------------ ghi nhan thu cong


@router.get("/records", response_model=list[TrafficRecordOut])
async def list_records(
    db: Db,
    user: Me,
    website_id: int | None = None,
    fanpage_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 300,
) -> list[TrafficRecordOut]:
    """F-10-03 — bang traffic ads ghi nhan tay."""
    q = (
        select(TrafficRecord, Website.domain, Fanpage.name, User.full_name)
        .outerjoin(Website, Website.id == TrafficRecord.website_id)
        .outerjoin(Fanpage, Fanpage.id == TrafficRecord.fanpage_id)
        .outerjoin(User, User.id == TrafficRecord.recorded_by_id)
        .order_by(TrafficRecord.recorded_on.desc(), TrafficRecord.id.desc())
        .limit(limit)
    )
    if website_id:
        q = q.where(TrafficRecord.website_id == website_id)
    if fanpage_id:
        q = q.where(TrafficRecord.fanpage_id == fanpage_id)
    if date_from:
        q = q.where(TrafficRecord.recorded_on >= date_from)
    if date_to:
        q = q.where(TrafficRecord.recorded_on <= date_to)
    rows = (await db.execute(q)).all()
    return [
        TrafficRecordOut(
            **{c.name: getattr(rec, c.name) for c in TrafficRecord.__table__.columns},
            website_domain=domain,
            fanpage_name=page,
            recorded_by_name=who,
        )
        for rec, domain, page, who in rows
    ]


@router.post("/records", response_model=TrafficRecordOut, status_code=201)
async def create_record(db: Db, user: RequireLeader, payload: TrafficRecordIn) -> TrafficRecordOut:
    """F-10-04 — modal "Ghi Nhan Traffic Ads Moi"."""
    row = TrafficRecord(
        **payload.model_dump(exclude={"recorded_on"}),
        recorded_on=payload.recorded_on or today_local(),
        recorded_by_id=user.id,
    )
    db.add(row)
    await db.flush()
    await audit.log(
        db, actor=user, action="traffic_record.create", entity="traffic_record", entity_id=row.id,
        summary=f"Ghi nhận {row.views} views cho {row.slug or row.url or 'link'}",
    )
    return TrafficRecordOut(
        **{c.name: getattr(row, c.name) for c in TrafficRecord.__table__.columns},
        recorded_by_name=user.full_name,
    )


@router.delete("/records/{record_id}", response_model=Ok)
async def delete_record(db: Db, user: RequireLeader, record_id: int) -> Ok:
    row = (
        await db.execute(select(TrafficRecord).where(TrafficRecord.id == record_id))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Bản ghi không tồn tại.")
    await db.delete(row)
    return Ok(message="Đã xóa bản ghi.")


# ------------------------------------------------------------------ doanh thu


@router.get("/revenue", response_model=list[RevenueRowOut])
async def list_revenue(
    db: Db,
    user: RequireManager,
    days: int = 30,
    website_id: int | None = None,
    country_code: str | None = None,
) -> list[RevenueRowOut]:
    start = today_local() - timedelta(days=days - 1)
    q = (
        select(RevenueDaily, Website.domain)
        .outerjoin(Website, Website.id == RevenueDaily.website_id)
        .where(RevenueDaily.date >= start)
        .order_by(RevenueDaily.date.desc())
    )
    if website_id:
        q = q.where(RevenueDaily.website_id == website_id)
    if country_code:
        q = q.where(RevenueDaily.country_code == country_code)
    rows = (await db.execute(q)).all()
    return [
        RevenueRowOut(
            website_id=r.website_id,
            website_domain=domain,
            date=r.date,
            country_code=r.country_code,
            revenue_usd=float(r.revenue_usd or 0),
            impressions=r.impressions,
            clicks=r.clicks,
            # F-10-12: eCPM tinh ra, khong luu — mot cho luu la mot cho lech.
            ecpm=round(float(r.revenue_usd or 0) / r.impressions * 1000, 4)
            if r.impressions
            else 0.0,
            note=r.note,
        )
        for r, domain in rows
    ]


@router.put("/revenue", response_model=Ok)
async def upsert_revenue(db: Db, user: RequireManager, rows: list[RevenueRowIn]) -> Ok:
    """F-10-11 — sua inline roi bam "Luu Thay Doi". Upsert theo (site, ngay, quoc gia)."""
    now = now_utc()
    for r in rows:
        existing = (
            await db.execute(
                select(RevenueDaily).where(
                    RevenueDaily.website_id == r.website_id,
                    RevenueDaily.date == r.date,
                    RevenueDaily.country_code == r.country_code,
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            existing = RevenueDaily(
                website_id=r.website_id, date=r.date, country_code=r.country_code
            )
            db.add(existing)
        existing.revenue_usd = r.revenue_usd
        existing.impressions = r.impressions
        existing.clicks = r.clicks
        existing.note = r.note
        existing.updated_by_id = user.id
        existing.updated_at = now
    await audit.log(
        db, actor=user, action="revenue.update", entity="revenue",
        summary=f"Cập nhật {len(rows)} dòng doanh thu",
    )
    return Ok(message=f"Đã lưu {len(rows)} dòng.")


@router.get("/revenue/summary")
async def revenue_summary(db: Db, user: RequireManager, days: int = 30) -> dict:
    """F-10-14 — dong tong: doanh thu, impressions, eCPM trung binh."""
    start = today_local() - timedelta(days=days - 1)
    rev, imp, clicks = (
        await db.execute(
            select(
                func.coalesce(func.sum(RevenueDaily.revenue_usd), 0),
                func.coalesce(func.sum(RevenueDaily.impressions), 0),
                func.coalesce(func.sum(RevenueDaily.clicks), 0),
            ).where(RevenueDaily.date >= start)
        )
    ).one()
    rev = float(rev or 0)
    imp = int(imp or 0)
    return {
        "days": days,
        "revenue_usd": round(rev, 4),
        "impressions": imp,
        "clicks": int(clicks or 0),
        # eCPM trung binh = tong doanh thu / tong impressions, KHONG phai trung binh
        # cua tung dong eCPM — trung binh cua ty le la con so vo nghia.
        "ecpm": round(rev / imp * 1000, 4) if imp else 0.0,
    }
