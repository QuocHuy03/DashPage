"""Hang doi "viec can xu ly" cho dashboard (Module 2).

Khac voi stat card: stat card tra loi "he thong dang the nao", hang doi tra loi
"hom nay toi phai lam gi". Nen moi dong BUOC phai co cho bam sang (href) va
dem duoc — dong khong ai xu ly duoc thi khong dua vao day.

Muc do nghiem trong quyet dinh thu tu hien va badge o sidebar:
  critical — mat quyen dang bai ngay (token chet)
  serious  — mat page / mat quyen quan ly (bi han che, claim that bai)
  warning  — tre viec (bai cho duyet, page thieu bai)
  good     — don dep (khoa treo)
"""

from __future__ import annotations

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import now_utc, parse_period, period_of
from app.models import (
    ClaimJob,
    Explanation,
    Fanpage,
    LimitRequest,
    PageHolding,
    Post,
    StatusRequest,
    TokenSource,
    Website,
)

SEVERITY_ORDER = {"critical": 0, "serious": 1, "warning": 2, "good": 3}


async def build(db: AsyncSession, *, user_ids: list[int] | None = None) -> list[dict]:
    """user_ids=None -> toan cong ty. Nguoc lai chi dem trong pham vi duoc xem."""
    period = period_of()
    start, end = parse_period(period)
    now = now_utc()

    page_scope = [Fanpage.is_deleted.is_(False)]
    if user_ids is not None:
        held = (
            select(PageHolding.fanpage_id)
            .where(PageHolding.removed_at.is_(None), PageHolding.user_id.in_(user_ids))
            .scalar_subquery()
        )
        page_scope.append(Fanpage.id.in_(held))

    # --- token chet hoac thieu ---
    tok_alive = (
        select(func.count(TokenSource.id))
        .where(
            TokenSource.fanpage_id == Fanpage.id,
            TokenSource.is_active.is_(True),
            TokenSource.is_dead.is_(False),
        )
        .correlate(Fanpage)
        .scalar_subquery()
    )
    token_bad = (
        await db.execute(
            select(func.count(Fanpage.id)).where(
                *page_scope, Fanpage.status != "removed", tok_alive == 0
            )
        )
    ).scalar_one()

    # --- page bi han che ---
    restricted = (
        await db.execute(
            select(func.count(Fanpage.id)).where(*page_scope, Fanpage.status == "restricted")
        )
    ).scalar_one()

    # --- page thieu bai so voi chi tieu thang ---
    posts_month = (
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
    missing_posts = (
        await db.execute(
            select(func.count(Fanpage.id)).where(
                *page_scope,
                Fanpage.status == "active",
                posts_month < Fanpage.target_this_month,
            )
        )
    ).scalar_one()

    # --- bai cho duyet ---
    pending_q = select(func.count(Post.id)).where(
        Post.status == "pending", Post.is_deleted.is_(False)
    )
    if user_ids is not None:
        pending_q = pending_q.where(Post.author_id.in_(user_ids))
    pending_posts = (await db.execute(pending_q)).scalar_one()

    # --- claim that bai ---
    claim_failed = (
        await db.execute(
            select(func.count(ClaimJob.id))
            .join(Fanpage, Fanpage.id == ClaimJob.fanpage_id)
            .where(*page_scope, ClaimJob.status == "failed")
        )
    ).scalar_one()

    # --- khoa het han nhung chua ai mo ---
    lock_stale = (
        await db.execute(
            select(func.count(Fanpage.id)).where(
                *page_scope,
                Fanpage.locked_by_id.is_not(None),
                or_(Fanpage.locked_until.is_(None), Fanpage.locked_until <= now),
            )
        )
    ).scalar_one()

    # --- yeu cau cho duyet (chi nguoi co quyen duyet thay) ---
    # Trong pham vi duoc xem: leader chi dem yeu cau cua nguoi trong team.
    def scoped(model, col):
        q = select(func.count(model.id)).where(model.status == "pending")
        return q.where(col.in_(user_ids)) if user_ids is not None else q

    status_reqs = (
        await db.execute(scoped(StatusRequest, StatusRequest.requested_by_id))
    ).scalar_one()
    limit_reqs = (
        await db.execute(scoped(LimitRequest, LimitRequest.requested_by_id))
    ).scalar_one()
    explanations = (
        await db.execute(
            select(func.count(Explanation.id)).where(Explanation.status == "pending")
        )
    ).scalar_one()

    # --- website down ---
    sites_down = (
        await db.execute(
            select(func.count(Website.id)).where(
                Website.status == "down", Website.is_deleted.is_(False)
            )
        )
    ).scalar_one()

    raw = [
        ("token_dead", "Fanpage không còn token sống", token_bad, "/graph-api", "critical"),
        ("page_restricted", "Fanpage bị hạn chế", restricted, "/fanpages?status=restricted", "serious"),
        ("claim_failed", "Claim Business Manager thất bại", claim_failed, "/graph-api", "serious"),
        ("site_down", "Website đang DOWN", sites_down, "/websites?status=down", "serious"),
        ("post_pending", "Bài chờ duyệt", pending_posts, "/bai-viet?status=pending", "warning"),
        ("status_request", "Yêu cầu đổi trạng thái chờ duyệt", status_reqs, "/fanpages?tab=requests", "warning"),
        ("limit_request", "Yêu cầu đổi chỉ tiêu chờ duyệt", limit_reqs, "/fanpages?tab=requests", "warning"),
        ("explanation", "Đơn giải trình chờ duyệt", explanations, "/cham-cong?tab=explanations", "warning"),
        ("page_missing_posts", "Fanpage chưa đủ bài tháng này", missing_posts, "/fanpages", "warning"),
        ("lock_stale", "Khóa biên tập đã hết hạn, cần dọn", lock_stale, "/fanpages", "good"),
    ]

    items = [
        {
            "id": kind,
            "kind": kind,
            "label": label,
            "count": int(count or 0),
            "href": href,
            "severity": severity,
        }
        for kind, label, count, href, severity in raw
        if int(count or 0) > 0
    ]
    items.sort(key=lambda i: (SEVERITY_ORDER[i["severity"]], -i["count"]))
    return items
