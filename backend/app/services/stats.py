"""Gop so lieu cho cac bang danh sach.

LUAT: moi ham o day tra ve danh sach DA DU field cho frontend trong MOT cau SQL.
Khong bao gio vong lap goi DB tung dong (N+1) — 240 fanpage se thanh 241 query.
Cac so cong don (posts_this_month, views_this_month...) la subquery tuong quan.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.clock import as_utc, now_utc, parse_period, period_of, prev_period
from app.models import (
    CatalogItem,
    Fanpage,
    FanpageDaily,
    PageHolding,
    Post,
    Team,
    TokenSource,
    User,
    UserTrafficDaily,
    Website,
)
from app.services.holdings import primary_holder_subquery
from app.services.traffic import get_team_monthly_traffic, get_user_monthly_traffic

# Token con <= bao nhieu ngay thi coi la sap het han.
TOKEN_EXPIRING_DAYS = 7


def derive_token_health(
    active_count: int, dead_count: int, nearest_expiry: Any | None
) -> tuple[str, Any | None]:
    """token_health KHONG phai cot trong DB — suy ra tu token_sources (truc 1/3).

    Thu tu uu tien co y: khong co token thi khong the biet token song hay chet,
    nen "missing" phai dung truoc "dead".
    """
    if active_count == 0:
        return "missing", None
    if dead_count > 0:
        return "dead", nearest_expiry
    exp = as_utc(nearest_expiry)
    if exp is not None and exp <= now_utc() + timedelta(days=TOKEN_EXPIRING_DAYS):
        return "expiring", nearest_expiry
    return "ok", nearest_expiry


# ------------------------------------------------------------------ fanpage


def fanpage_query(period: str | None = None) -> Select:
    """Cau SQL dung cho GET /fanpages. Tra ra dung bo field cua FanpageOut."""
    period = period or period_of()
    start, end = parse_period(period)
    pstart, pend = parse_period(prev_period(period))

    holder = primary_holder_subquery()
    assignee = aliased(User)
    locker = aliased(User)
    # Ba bang danh muc deu la catalog_items, nen phai alias rieng tung cai —
    # join thang CatalogItem ba lan se bi SQLAlchemy gop thanh mot.
    niche = aliased(CatalogItem)
    country = aliased(CatalogItem)
    language = aliased(CatalogItem)

    posts_this_month = (
        select(func.count(Post.id))
        .where(
            Post.fanpage_id == Fanpage.id,
            Post.status == "published",
            Post.published_at >= start,
            Post.published_at < end,
            Post.is_deleted.is_(False),
        )
        .correlate(Fanpage)
        .scalar_subquery()
    )
    views_this_month = (
        select(func.coalesce(func.sum(FanpageDaily.views), 0))
        .where(
            FanpageDaily.fanpage_id == Fanpage.id,
            FanpageDaily.date >= start,
            FanpageDaily.date < end,
        )
        .correlate(Fanpage)
        .scalar_subquery()
    )
    views_last_month = (
        select(func.coalesce(func.sum(FanpageDaily.views), 0))
        .where(
            FanpageDaily.fanpage_id == Fanpage.id,
            FanpageDaily.date >= pstart,
            FanpageDaily.date < pend,
        )
        .correlate(Fanpage)
        .scalar_subquery()
    )
    tok_active = (
        select(func.count(TokenSource.id))
        .where(TokenSource.fanpage_id == Fanpage.id, TokenSource.is_active.is_(True))
        .correlate(Fanpage)
        .scalar_subquery()
    )
    tok_dead = (
        select(func.count(TokenSource.id))
        .where(
            TokenSource.fanpage_id == Fanpage.id,
            TokenSource.is_active.is_(True),
            TokenSource.is_dead.is_(True),
        )
        .correlate(Fanpage)
        .scalar_subquery()
    )
    tok_expiry = (
        select(func.min(TokenSource.expires_at))
        .where(
            TokenSource.fanpage_id == Fanpage.id,
            TokenSource.is_active.is_(True),
            TokenSource.is_dead.is_(False),
        )
        .correlate(Fanpage)
        .scalar_subquery()
    )

    return (
        select(
            Fanpage.id,
            Fanpage.page_id,
            Fanpage.name,
            Fanpage.category,
            Fanpage.status,
            Fanpage.engagement_status,
            Fanpage.followers,
            Fanpage.target_this_month,
            Fanpage.claim_status,
            Fanpage.owner_business_id,
            Fanpage.website_id,
            Fanpage.locked_until,
            Fanpage.views_at_removal,
            Fanpage.created_at,
            Website.domain.label("website_domain"),
            holder.c.user_id.label("assignee_id"),
            holder.c.daily_post_limit.label("daily_post_limit"),
            assignee.full_name.label("assignee_name"),
            Team.name.label("team_name"),
            locker.full_name.label("locked_by"),
            Fanpage.niche_id,
            Fanpage.country_id,
            Fanpage.language_id,
            niche.name.label("niche"),
            country.name.label("country"),
            language.name.label("language"),
            posts_this_month.label("posts_this_month"),
            views_this_month.label("views_this_month"),
            views_last_month.label("views_last_month"),
            tok_active.label("tok_active"),
            tok_dead.label("tok_dead"),
            tok_expiry.label("tok_expiry"),
        )
        .select_from(Fanpage)
        .outerjoin(Website, Website.id == Fanpage.website_id)
        .outerjoin(holder, holder.c.fanpage_id == Fanpage.id)
        .outerjoin(assignee, assignee.id == holder.c.user_id)
        .outerjoin(Team, Team.id == assignee.team_id)
        .outerjoin(locker, locker.id == Fanpage.locked_by_id)
        .outerjoin(niche, niche.id == Fanpage.niche_id)
        .outerjoin(country, country.id == Fanpage.country_id)
        .outerjoin(language, language.id == Fanpage.language_id)
        .where(Fanpage.is_deleted.is_(False))
    )


def fanpage_row_to_dict(r: Any) -> dict:
    health, expires = derive_token_health(
        int(r.tok_active or 0), int(r.tok_dead or 0), r.tok_expiry
    )
    locked_until = as_utc(r.locked_until)
    lock_alive = locked_until is not None and locked_until > now_utc()
    views = int(r.views_this_month or 0)
    # Page da mat thi chot lai luot xem luc mat, de bang luong thang do khong ve 0.
    if r.status == "removed" and r.views_at_removal:
        views = int(r.views_at_removal)
    return {
        "id": r.id,
        "page_id": r.page_id,
        "name": r.name,
        "category": r.category,
        # F-05-02 — ba chieu phan loai. Model co tu dau nhung FanpageOut khong
        # tra ra, nen UI khong the loc theo chu de/quoc gia/ngon ngu du backend
        # da nhan du ba tham so loc.
        "niche_id": r.niche_id,
        "country_id": r.country_id,
        "language_id": r.language_id,
        "niche": r.niche,
        "country": r.country,
        "language": r.language,
        "status": r.status,
        "engagement_status": r.engagement_status,
        "followers": r.followers,
        "posts_this_month": int(r.posts_this_month or 0),
        "target_this_month": r.target_this_month,
        "daily_post_limit": int(r.daily_post_limit or 0),
        "views_this_month": views,
        "views_last_month": int(r.views_last_month or 0),
        "token_health": health,
        "token_expires_at": expires,
        "claim_status": r.claim_status,
        "owner_business_id": r.owner_business_id,
        "website_id": r.website_id,
        "website_domain": r.website_domain,
        "assignee_id": r.assignee_id,
        "assignee_name": r.assignee_name,
        "team_name": r.team_name,
        # Het han thi coi nhu khong ai khoa — khong de khoa treo chan nguoi khac mai.
        "locked_by": r.locked_by if lock_alive else None,
        "locked_until": r.locked_until if lock_alive else None,
        "created_at": r.created_at,
    }


async def list_fanpages(
    db: AsyncSession,
    *,
    period: str | None = None,
    user_ids: list[int] | None = None,
    status: str | None = None,
    engagement: str | None = None,
    website_id: int | None = None,
    niche_id: int | None = None,
    country_id: int | None = None,
    language_id: int | None = None,
    search: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    q = fanpage_query(period)
    if user_ids is not None:
        # Nhan vien/leader: thay page minh (hoac team) dang cam + page chua ai cam.
        held = (
            select(PageHolding.fanpage_id)
            .where(PageHolding.removed_at.is_(None), PageHolding.user_id.in_(user_ids))
            .scalar_subquery()
        )
        q = q.where(or_(Fanpage.id.in_(held), Fanpage.id.not_in(_all_held_subquery())))
    if status:
        q = q.where(Fanpage.status == status)
    if engagement:
        q = q.where(Fanpage.engagement_status == engagement)
    if website_id:
        q = q.where(Fanpage.website_id == website_id)
    if niche_id:
        q = q.where(Fanpage.niche_id == niche_id)
    if country_id:
        q = q.where(Fanpage.country_id == country_id)
    if language_id:
        q = q.where(Fanpage.language_id == language_id)
    if search:
        like = f"%{search.strip()}%"
        # F-05-02: search tim theo ten HOAC fb_page_id.
        q = q.where(or_(Fanpage.name.ilike(like), Fanpage.page_id.ilike(like)))
    q = q.order_by(Fanpage.id.desc())
    if limit:
        q = q.limit(limit).offset(offset)
    rows = (await db.execute(q)).all()
    return [fanpage_row_to_dict(r) for r in rows]


def _all_held_subquery():
    return select(PageHolding.fanpage_id).where(PageHolding.removed_at.is_(None)).scalar_subquery()


async def get_fanpage(db: AsyncSession, fanpage_id: int) -> dict | None:
    q = fanpage_query().where(Fanpage.id == fanpage_id)
    row = (await db.execute(q)).first()
    return fanpage_row_to_dict(row) if row else None


# ------------------------------------------------------------------ post


def post_query() -> Select:
    return (
        select(
            Post,
            Fanpage.name.label("fanpage_name"),
            User.full_name.label("author_name"),
        )
        .select_from(Post)
        .outerjoin(Fanpage, Fanpage.id == Post.fanpage_id)
        .outerjoin(User, User.id == Post.author_id)
        .where(Post.is_deleted.is_(False))
    )


def post_row_to_dict(post: Post, fanpage_name: str | None, author_name: str | None) -> dict:
    return {
        "id": post.id,
        "title": post.title,
        "fanpage_title": post.fanpage_title,
        "slug": post.slug,
        "status": post.status,
        "fanpage_id": post.fanpage_id,
        "fanpage_name": fanpage_name,
        "website_id": post.website_id,
        "author_id": post.author_id,
        "author_name": author_name or "—",
        "has_video": bool(post.video_url),
        "has_thumbnail": bool(post.thumbnail_url),
        "word_count": post.word_count,
        "views": post.views,
        "publish_type": post.publish_type,
        "reject_reason": post.reject_reason,
        "scheduled_at": post.scheduled_at,
        "published_at": post.published_at,
        "created_at": post.created_at,
        "updated_at": post.updated_at,
    }


async def list_posts(
    db: AsyncSession,
    *,
    user_ids: list[int] | None = None,
    status: str | None = None,
    fanpage_id: int | None = None,
    website_id: int | None = None,
    date_from: Any | None = None,
    date_to: Any | None = None,
    search: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    q = post_query()
    if user_ids is not None:
        q = q.where(Post.author_id.in_(user_ids))
    if status:
        q = q.where(Post.status == status)
    if fanpage_id:
        q = q.where(Post.fanpage_id == fanpage_id)
    if website_id:
        q = q.where(Post.website_id == website_id)
    if date_from:
        q = q.where(Post.created_at >= date_from)
    if date_to:
        q = q.where(Post.created_at < date_to)
    if search:
        like = f"%{search.strip()}%"
        # F-07-01: tim trong ca tieu de va noi dung.
        q = q.where(or_(Post.title.ilike(like), Post.body.ilike(like)))
    q = q.order_by(Post.created_at.desc(), Post.id.desc())
    if limit:
        q = q.limit(limit).offset(offset)
    rows = (await db.execute(q)).all()
    return [post_row_to_dict(p, fn, an) for p, fn, an in rows]


# ------------------------------------------------------------------ website


async def list_websites(db: AsyncSession, *, team_id: int | None = None) -> list[dict]:
    from app.services.traffic import get_website_sessions
    country_item = aliased(CatalogItem)

    fanpages_count = (
        select(func.count(Fanpage.id))
        .where(
            Fanpage.website_id == Website.id,
            Fanpage.status != "removed",
            Fanpage.is_deleted.is_(False),
        )
        .correlate(Website)
        .scalar_subquery()
    )
    posts_count = (
        select(func.count(Post.id))
        .where(Post.website_id == Website.id, Post.is_deleted.is_(False))
        .correlate(Website)
        .scalar_subquery()
    )
    q = (
        select(
            Website.id,
            Website.domain,
            Website.wrap_domain,
            Website.ads_domain,
            Website.ga4_property_id,
            Website.advertiser,
            Website.country_id,
            country_item.name.label("country_name"),
            Website.status,
            Website.static_pages_count,
            Website.last_ping_at,
            Website.last_ping_ok,
            Website.created_at,
            fanpages_count.label("fanpages_count"),
            posts_count.label("posts_count"),
        )
        .select_from(Website)
        .outerjoin(country_item, country_item.id == Website.country_id)
        .where(Website.is_deleted.is_(False))
        .order_by(Website.domain)
    )
    if team_id:
        q = q.where(Website.team_id == team_id)
    rows = (await db.execute(q)).all()
    sessions = await get_website_sessions(db, 30)
    return [
        {
            "id": r.id,
            "domain": r.domain,
            "wrap_domain": r.wrap_domain,
            "ads_domain": r.ads_domain,
            "ga4_property_id": r.ga4_property_id,
            "advertiser": r.advertiser,
            "country_id": r.country_id,
            "country_name": r.country_name,
            "status": r.status,
            # So fanpage dang tro ve site — con so cho biet site nao dang duoc nuoi.
            "pages_count": int(r.fanpages_count or 0),
            "posts_count": int(r.posts_count or 0),
            "sessions_30d": sessions.get(r.id, 0),
            "last_ping_at": r.last_ping_at,
            "last_ping_ok": r.last_ping_ok,
            "created_at": r.created_at,
        }
        for r in rows
    ]


# ------------------------------------------------------------------ nhan su


async def list_employees(
    db: AsyncSession,
    *,
    period: str | None = None,
    user_ids: list[int] | None = None,
    include_inactive: bool = True,
    search: str | None = None,
) -> list[dict]:
    period = period or period_of()
    start, end = parse_period(period)

    pages_count = (
        select(func.count(PageHolding.id))
        .where(PageHolding.user_id == User.id, PageHolding.removed_at.is_(None))
        .correlate(User)
        .scalar_subquery()
    )
    posts_count = (
        select(func.count(Post.id))
        .where(
            Post.author_id == User.id,
            Post.created_at >= start,
            Post.created_at < end,
            Post.is_deleted.is_(False),
        )
        .correlate(User)
        .scalar_subquery()
    )
    q = (
        select(
            User.id,
            User.full_name,
            User.email,
            User.username,
            User.employee_code,
            User.role,
            User.position,
            User.team_id,
            User.is_active,
            User.requires_review,
            User.joined_at,
            Team.name.label("team_name"),
            pages_count.label("pages_count"),
            posts_count.label("posts_this_month"),
        )
        .select_from(User)
        .outerjoin(Team, Team.id == User.team_id)
        .order_by(User.full_name)
    )
    if user_ids is not None:
        q = q.where(User.id.in_(user_ids))
    if not include_inactive:
        q = q.where(User.is_active.is_(True))
    if search:
        like = f"%{search.strip()}%"
        q = q.where(
            or_(User.full_name.ilike(like), User.email.ilike(like), User.username.ilike(like))
        )
    rows = (await db.execute(q)).all()

    # Traffic lay tu DUNG MOT ham, khong tu SUM lai o day.
    traffic = await get_user_monthly_traffic(db, period, [r.id for r in rows] or None)
    return [
        {
            "id": r.id,
            "full_name": r.full_name,
            "email": r.email,
            "username": r.username,
            "employee_code": r.employee_code,
            "role": r.role,
            "position": r.position,
            "team_id": r.team_id,
            "team_name": r.team_name,
            "pages_count": int(r.pages_count or 0),
            "posts_this_month": int(r.posts_this_month or 0),
            "traffic_this_month": traffic.get(r.id, 0),
            "is_active": bool(r.is_active),
            "requires_review": bool(r.requires_review),
            "joined_at": r.joined_at,
        }
        for r in rows
    ]


async def list_teams(db: AsyncSession, *, period: str | None = None) -> list[dict]:
    period = period or period_of()
    leader = aliased(User)

    members_count = (
        select(func.count(User.id))
        .where(User.team_id == Team.id, User.is_active.is_(True))
        .correlate(Team)
        .scalar_subquery()
    )
    member_ids = select(User.id).where(User.team_id == Team.id).correlate(Team).scalar_subquery()
    pages_count = (
        select(func.count(PageHolding.id))
        .where(PageHolding.user_id.in_(member_ids), PageHolding.removed_at.is_(None))
        .correlate(Team)
        .scalar_subquery()
    )
    q = (
        select(
            Team.id,
            Team.name,
            Team.leader_id,
            leader.full_name.label("leader_name"),
            members_count.label("members_count"),
            pages_count.label("pages_count"),
        )
        .select_from(Team)
        .outerjoin(leader, leader.id == Team.leader_id)
        .where(Team.is_active.is_(True))
        .order_by(Team.name)
    )
    rows = (await db.execute(q)).all()
    traffic = await get_team_monthly_traffic(db, period)
    return [
        {
            "id": r.id,
            "name": r.name,
            "leader_id": r.leader_id,
            "leader_name": r.leader_name,
            "members_count": int(r.members_count or 0),
            "pages_count": int(r.pages_count or 0),
            "traffic_this_month": traffic.get(r.id, 0),
        }
        for r in rows
    ]


# ------------------------------------------------------------------ tong quan


async def overview(db: AsyncSession, period: str | None = None) -> dict:
    from app.services.traffic import get_company_month_totals

    period = period or period_of()
    start, end = parse_period(period)

    pages_total, pages_active, pages_restricted = (
        await db.execute(
            select(
                func.count(Fanpage.id),
                func.coalesce(func.sum(case((Fanpage.status == "active", 1), else_=0)), 0),
                func.coalesce(func.sum(case((Fanpage.status == "restricted", 1), else_=0)), 0),
            ).where(Fanpage.is_deleted.is_(False))
        )
    ).one()

    posts_month, posts_pending = (
        await db.execute(
            select(
                func.coalesce(
                    func.sum(
                        case(((Post.created_at >= start) & (Post.created_at < end), 1), else_=0)
                    ),
                    0,
                ),
                func.coalesce(func.sum(case((Post.status == "pending", 1), else_=0)), 0),
            ).where(Post.is_deleted.is_(False))
        )
    ).one()

    employees_active = (
        await db.execute(select(func.count(User.id)).where(User.is_active.is_(True)))
    ).scalar_one()

    websites_total, websites_down = (
        await db.execute(
            select(
                func.count(Website.id),
                func.coalesce(func.sum(case((Website.status == "down", 1), else_=0)), 0),
            ).where(Website.is_deleted.is_(False))
        )
    ).one()

    tokens_bad = (
        await db.execute(
            select(func.count(TokenSource.id)).where(
                TokenSource.is_active.is_(True),
                or_(
                    TokenSource.is_dead.is_(True),
                    TokenSource.expires_at <= now_utc() + timedelta(days=TOKEN_EXPIRING_DAYS),
                ),
            )
        )
    ).scalar_one()

    this_month = await get_company_month_totals(db, period)
    last_month = await get_company_month_totals(db, prev_period(period))

    return {
        "pages_total": int(pages_total or 0),
        "pages_active": int(pages_active or 0),
        "pages_restricted": int(pages_restricted or 0),
        "posts_this_month": int(posts_month or 0),
        "posts_pending": int(posts_pending or 0),
        "ga4_sessions_this_month": this_month["ga4_sessions"],
        "ga4_sessions_last_month": last_month["ga4_sessions"],
        "fb_clicks_this_month": this_month["fb_clicks"],
        "employees_active": int(employees_active or 0),
        "websites_total": int(websites_total or 0),
        "websites_down": int(websites_down or 0),
        "tokens_bad": int(tokens_bad or 0),
    }


# ------------------------------------------------------------------ bao cao


async def leaderboard(
    db: AsyncSession, period: str | None = None, team_id: int | None = None
) -> list[dict]:
    period = period or period_of()
    emps = await list_employees(db, period=period, include_inactive=False)
    if team_id:
        emps = [e for e in emps if e["team_id"] == team_id]
    ids = [e["id"] for e in emps]
    targets: dict[int, int] = {}
    if ids:
        rows = (
            await db.execute(
                select(User.id, User.monthly_traffic_target).where(User.id.in_(ids))
            )
        ).all()
        targets = {uid: int(t or 0) for uid, t in rows}

    ranked = sorted(emps, key=lambda e: e["traffic_this_month"], reverse=True)
    out = []
    for i, e in enumerate(ranked, start=1):
        target = targets.get(e["id"], 0)
        out.append(
            {
                "rank": i,
                "user_id": e["id"],
                "user_name": e["full_name"],
                "team_name": e["team_name"],
                "ga4_sessions": e["traffic_this_month"],
                "posts_count": e["posts_this_month"],
                "pages_count": e["pages_count"],
                "target": target,
                "achieved_pct": round(e["traffic_this_month"] / target * 100, 1) if target else 0.0,
            }
        )
    return out


async def team_report(db: AsyncSession, period: str | None = None) -> list[dict]:
    period = period or period_of()
    start, end = parse_period(period)
    teams = await list_teams(db, period=period)

    posts_rows = (
        await db.execute(
            select(User.team_id, func.count(Post.id))
            .join(Post, Post.author_id == User.id)
            .where(
                Post.created_at >= start,
                Post.created_at < end,
                Post.is_deleted.is_(False),
                User.team_id.is_not(None),
            )
            .group_by(User.team_id)
        )
    ).all()
    posts_by_team = {tid: int(c or 0) for tid, c in posts_rows}

    fb_rows = (
        await db.execute(
            select(User.team_id, func.sum(UserTrafficDaily.fb_clicks))
            .join(User, User.id == UserTrafficDaily.user_id)
            .where(
                UserTrafficDaily.date >= start,
                UserTrafficDaily.date < end,
                User.team_id.is_not(None),
            )
            .group_by(User.team_id)
        )
    ).all()
    fb_by_team = {tid: int(c or 0) for tid, c in fb_rows}

    return [
        {
            "team_id": t["id"],
            "team_name": t["name"],
            "members_count": t["members_count"],
            "pages_count": t["pages_count"],
            "posts_count": posts_by_team.get(t["id"], 0),
            "ga4_sessions": t["traffic_this_month"],
            "fb_clicks": fb_by_team.get(t["id"], 0),
        }
        for t in teams
    ]


async def monthly_series(db: AsyncSession, user_id: int, months: int = 12) -> list[dict]:
    """Traffic mot nguoi 12 thang gan nhat (F-11-05), de UI danh dau thang dinh."""
    out: list[dict] = []
    p = period_of()
    periods = [p]
    for _ in range(months - 1):
        p = prev_period(p)
        periods.append(p)
    for period in reversed(periods):
        traffic = await get_user_monthly_traffic(db, period, [user_id])
        out.append({"period": period, "ga4_sessions": traffic.get(user_id, 0)})
    peak = max((r["ga4_sessions"] for r in out), default=0)
    for r in out:
        r["is_peak"] = bool(peak and r["ga4_sessions"] == peak)
    return out
