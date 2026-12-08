"""Module 6 — Websites, domain boc, uptime."""

from __future__ import annotations

from fastapi import HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import Db, Me, RequireManager
from app.api.route import CommitRouter
from app.core.security import encrypt
from app.models import CatalogItem, CloakedDomain, UptimeLog, Website
from app.schemas import (
    CloakedDomainIn,
    CloakedDomainOut,
    Ok,
    UptimeLogOut,
    WebsiteCreate,
    WebsiteOut,
    WebsiteUpdate,
)
from app.services import audit, stats, uptime

router = CommitRouter(prefix="/websites", tags=["websites"])


async def _get_site(db, website_id: int) -> Website:
    site = (
        await db.execute(
            select(Website).where(Website.id == website_id, Website.is_deleted.is_(False))
        )
    ).scalar_one_or_none()
    if site is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Website không tồn tại.")
    return site


@router.get("", response_model=list[WebsiteOut])
async def list_sites(db: Db, user: Me, team_id: int | None = None) -> list[WebsiteOut]:
    return [WebsiteOut(**r) for r in await stats.list_websites(db, team_id=team_id)]


# --- domain boc: khai bao TRUOC /{website_id} de khong bi hieu la id ---


async def _catalog_names(db: Db, ids: set[int | None]) -> dict[int, str]:
    wanted = {i for i in ids if i}
    if not wanted:
        return {}
    rows = await db.execute(select(CatalogItem.id, CatalogItem.name).where(CatalogItem.id.in_(wanted)))
    return {i: name for i, name in rows.all()}


def _cloaked_out(c: CloakedDomain, site_domain: str | None, names: dict[int, str]) -> CloakedDomainOut:
    return CloakedDomainOut(
        id=c.id,
        domain=c.domain,
        website_id=c.website_id,
        website_domain=site_domain,
        niche_id=c.niche_id,
        niche_name=names.get(c.niche_id or 0),
        country_id=c.country_id,
        country_name=names.get(c.country_id or 0),
        language_id=c.language_id,
        language_name=names.get(c.language_id or 0),
        is_active=c.is_active,
        note=c.note,
        created_at=c.created_at,
    )


@router.get("/cloaked", response_model=list[CloakedDomainOut])
async def list_cloaked(
    db: Db,
    user: Me,
    website_id: int | None = None,
    search: str | None = None,
    niche_id: int | None = None,
    country_id: int | None = None,
    language_id: int | None = None,
) -> list[CloakedDomainOut]:
    """F-06-08/09 — search + loc theo niche / quoc gia / ngon ngu."""
    q = (
        select(CloakedDomain, Website.domain)
        .outerjoin(Website, Website.id == CloakedDomain.website_id)
        .order_by(CloakedDomain.domain)
    )
    if website_id:
        q = q.where(CloakedDomain.website_id == website_id)
    if search:
        q = q.where(CloakedDomain.domain.ilike(f"%{search.strip()}%"))
    if niche_id:
        q = q.where(CloakedDomain.niche_id == niche_id)
    if country_id:
        q = q.where(CloakedDomain.country_id == country_id)
    if language_id:
        q = q.where(CloakedDomain.language_id == language_id)
    rows = (await db.execute(q)).all()
    names = await _catalog_names(
        db, {i for c, _ in rows for i in (c.niche_id, c.country_id, c.language_id)}
    )
    return [_cloaked_out(c, site_domain, names) for c, site_domain in rows]


@router.post("/cloaked", response_model=CloakedDomainOut, status_code=201)
async def create_cloaked(
    db: Db, user: RequireManager, payload: CloakedDomainIn
) -> CloakedDomainOut:
    site = await _get_site(db, payload.website_id)
    row = CloakedDomain(**payload.model_dump())
    db.add(row)
    await db.flush()
    await audit.log(
        db, actor=user, action="cloaked.create", entity="cloaked_domain", entity_id=row.id,
        summary=f"Thêm domain bọc {row.domain}",
    )
    names = await _catalog_names(db, {row.niche_id, row.country_id, row.language_id})
    return _cloaked_out(row, site.domain, names)


@router.delete("/cloaked/{cloaked_id}", response_model=Ok)
async def delete_cloaked(db: Db, user: RequireManager, cloaked_id: int) -> Ok:
    row = (
        await db.execute(select(CloakedDomain).where(CloakedDomain.id == cloaked_id))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Domain bọc không tồn tại.")
    await db.delete(row)
    await audit.log(
        db, actor=user, action="cloaked.delete", entity="cloaked_domain", entity_id=cloaked_id,
        summary=f"Xóa domain bọc {row.domain}",
    )
    return Ok(message="Đã xóa domain bọc.")


@router.get("/uptime-logs", response_model=list[UptimeLogOut])
async def uptime_logs(
    db: Db, user: Me, website_id: int | None = None, limit: int = 200
) -> list[UptimeLogOut]:
    q = (
        select(UptimeLog, Website.domain)
        .outerjoin(Website, Website.id == UptimeLog.website_id)
        .order_by(UptimeLog.id.desc())
        .limit(limit)
    )
    if website_id:
        q = q.where(UptimeLog.website_id == website_id)
    rows = (await db.execute(q)).all()
    return [
        UptimeLogOut(
            id=log.id,
            website_id=log.website_id,
            website_domain=domain,
            is_up=log.is_up,
            status_code=log.status_code,
            response_ms=log.response_ms,
            error=log.error,
            checked_at=log.checked_at,
        )
        for log, domain in rows
    ]


@router.post("/check-all")
async def check_all(db: Db, user: RequireManager) -> dict:
    """F-06-10 — ping toan bo website (cron goi endpoint nay hoac services/uptime)."""
    return await uptime.check_all(db)


@router.post("", response_model=WebsiteOut, status_code=201)
async def create_site(db: Db, user: RequireManager, payload: WebsiteCreate) -> WebsiteOut:
    data = payload.model_dump()
    wp_password = data.pop("wp_app_password", None)
    dup = (
        await db.execute(select(Website.id).where(Website.domain == data["domain"]))
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Domain đã có trong hệ thống.")
    site = Website(**data)
    # Application Password cua WordPress la bi mat -> ma hoa, khong bao gio tra ve.
    site.wp_app_password_encrypted = encrypt(wp_password)
    db.add(site)
    await db.flush()
    await audit.log(
        db, actor=user, action="website.create", entity="website", entity_id=site.id,
        summary=f"Thêm website {site.domain}",
    )
    rows = await stats.list_websites(db)
    return WebsiteOut(**next(r for r in rows if r["id"] == site.id))


@router.patch("/{website_id}", response_model=WebsiteOut)
async def update_site(
    db: Db, user: RequireManager, website_id: int, payload: WebsiteUpdate
) -> WebsiteOut:
    site = await _get_site(db, website_id)
    changes = payload.model_dump(exclude_unset=True)
    wp_password = changes.pop("wp_app_password", None)
    for k, v in changes.items():
        setattr(site, k, v)
    if wp_password is not None:
        site.wp_app_password_encrypted = encrypt(wp_password) if wp_password else None
    await audit.log(
        db, actor=user, action="website.update", entity="website", entity_id=site.id,
        summary=f"Sửa website {site.domain}", payload=changes,
    )
    await db.flush()
    rows = await stats.list_websites(db)
    return WebsiteOut(**next(r for r in rows if r["id"] == site.id))


@router.delete("/{website_id}", response_model=Ok)
async def delete_site(db: Db, user: RequireManager, website_id: int) -> Ok:
    site = await _get_site(db, website_id)
    site.is_deleted = True
    await audit.log(
        db, actor=user, action="website.delete", entity="website", entity_id=site.id,
        summary=f"Xóa website {site.domain}", level="warning",
    )
    return Ok(message="Đã xóa website.")


@router.post("/{website_id}/ping")
async def ping_site(db: Db, user: Me, website_id: int) -> dict:
    """F-06-07 — nut ping ngay tren bang."""
    site = await _get_site(db, website_id)
    return await uptime.check_website(db, site, alert=False)
