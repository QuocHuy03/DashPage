"""Module 5 — Fanpages. Module kho nhat, logic coi o services/gates.py va workflow.py.

Router o day chi lo: doc tham so, kiem quyen, goi service, tra ket qua.
Moi luat nghiep vu nam trong service de con test duoc khong can HTTP.
"""

from __future__ import annotations

from fastapi import BackgroundTasks, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import aliased

from app.api.deps import (
    Db,
    Me,
    RequireLeader,
    RequireManager,
    client_ip,
    ensure_visible,
    visible_ids,
)
from app.api.route import CommitRouter
from app.core.clock import now_utc, period_of
from app.models import (
    Fanpage,
    FanpageDaily,
    LimitRequest,
    LimitRequestItem,
    PageHolding,
    Post,
    StatusRequest,
    TokenSource,
    User,
)
from app.schemas import (
    AssignPagesIn,
    BulkPagesIn,
    FanpageCreate,
    FanpageOut,
    FanpageUpdate,
    HoldingHistoryOut,
    HoldingOut,
    LimitRequestIn,
    LimitRequestOut,
    LockStatusOut,
    Ok,
    PageHolderIn,
    ReviewIn,
    StatusRequestIn,
    StatusRequestOut,
    TokenSourceOut,
)
from app.services import audit, config_store, gates, holdings, notify, stats, tokens, workflow
from app.services.rbac import at_least, effective_role

router = CommitRouter(prefix="/fanpages", tags=["fanpages"])


async def _get_page(db, fanpage_id: int) -> Fanpage:
    page = (
        await db.execute(
            select(Fanpage).where(Fanpage.id == fanpage_id, Fanpage.is_deleted.is_(False))
        )
    ).scalar_one_or_none()
    if page is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Fanpage không tồn tại.")
    return page


# ------------------------------------------------------------------ danh sach


@router.get("", response_model=list[FanpageOut])
async def list_pages(
    db: Db,
    user: Me,
    period: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    engagement: str | None = None,
    website_id: int | None = None,
    niche_id: int | None = None,
    country_id: int | None = None,
    language_id: int | None = None,
    search: str | None = None,
) -> list[FanpageOut]:
    """F-05-01, F-05-02. Tra mang tran — frontend phan trang phia client.

    Doi sang Paged khi so page that vuot ~800; luc do doi ca hai ben cung luc.
    """
    ids = await visible_ids(db, user)
    rows = await stats.list_fanpages(
        db,
        period=period,
        user_ids=ids,
        status=status_filter,
        engagement=engagement,
        website_id=website_id,
        niche_id=niche_id,
        country_id=country_id,
        language_id=language_id,
        search=search,
    )
    return [FanpageOut(**r) for r in rows]


@router.get("/lock-statuses", response_model=list[LockStatusOut])
async def lock_statuses(db: Db, user: Me) -> list[LockStatusOut]:
    """F-05-10 — cot khoa tren UI: trong / minh dang giu / nguoi khac giu."""
    locker = aliased(User)
    rows = (
        await db.execute(
            select(Fanpage, locker.full_name)
            .outerjoin(locker, locker.id == Fanpage.locked_by_id)
            .where(Fanpage.is_deleted.is_(False))
        )
    ).all()
    out = []
    for page, holder_name in rows:
        state = workflow.lock_state(page, user.id)
        out.append(
            LockStatusOut(
                fanpage_id=page.id,
                state=state,
                locked_by=holder_name if state == "other" else None,
                locked_until=page.locked_until if state != "free" else None,
            )
        )
    return out


@router.get("/holdings/history", response_model=list[HoldingHistoryOut])
async def holding_history(db: Db, user: RequireLeader, limit: int = 300) -> list[HoldingHistoryOut]:
    """F-05-27 — lich su cam page, sort theo luc go gan nhat."""
    rows = (
        await db.execute(
            select(PageHolding, Fanpage.name, User.full_name)
            .outerjoin(Fanpage, Fanpage.id == PageHolding.fanpage_id)
            .outerjoin(User, User.id == PageHolding.user_id)
            .where(PageHolding.removed_at.is_not(None))
            .order_by(PageHolding.removed_at.desc())
            .limit(limit)
        )
    ).all()
    return [
        HoldingHistoryOut(
            fanpage_id=h.fanpage_id,
            fanpage_name=page_name,
            user_id=h.user_id,
            user_name=user_name,
            daily_post_limit=h.daily_post_limit,
            assigned_at=h.assigned_at,
            removed_at=h.removed_at,
            removed_reason=h.removed_reason,
            views_at_removal=h.views_at_removal,
            traffic_at_removal=h.traffic_at_removal,
        )
        for h, page_name, user_name in rows
    ]


@router.get("/suspended-overview")
async def suspended_overview(db: Db, user: RequireLeader) -> dict:
    """F-05-32 — page bi dinh chi nhin theo 3 chieu: quoc gia / ngon ngu / chu de."""
    out: dict[str, list[dict]] = {}
    for key, col in (
        ("country", Fanpage.country_id),
        ("language", Fanpage.language_id),
        ("niche", Fanpage.niche_id),
    ):
        from app.models import CatalogItem

        rows = (
            await db.execute(
                select(CatalogItem.name, func.count(Fanpage.id))
                .outerjoin(CatalogItem, CatalogItem.id == col)
                .where(Fanpage.status == "restricted", Fanpage.is_deleted.is_(False))
                .group_by(CatalogItem.name)
                .order_by(func.count(Fanpage.id).desc())
            )
        ).all()
        out[key] = [{"name": name or "Chưa phân loại", "count": int(c or 0)} for name, c in rows]
    return out


@router.get("/{fanpage_id}", response_model=FanpageOut)
async def get_page(db: Db, user: Me, fanpage_id: int) -> FanpageOut:
    row = await stats.get_fanpage(db, fanpage_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Fanpage không tồn tại.")
    return FanpageOut(**row)


@router.get("/{fanpage_id}/stats")
async def page_stats(db: Db, user: RequireLeader, fanpage_id: int, days: int = 30) -> dict:
    """F-05-33 — modal thong ke page: nhan su, token, bieu do."""
    page = await _get_page(db, fanpage_id)
    holders = (
        await db.execute(
            select(PageHolding, User.full_name)
            .join(User, User.id == PageHolding.user_id)
            .where(PageHolding.fanpage_id == fanpage_id, PageHolding.removed_at.is_(None))
        )
    ).all()
    series = (
        await db.execute(
            select(FanpageDaily.date, FanpageDaily.views, FanpageDaily.followers)
            .where(FanpageDaily.fanpage_id == fanpage_id)
            .order_by(FanpageDaily.date.desc())
            .limit(days)
        )
    ).all()
    token_rows = await tokens.list_tokens(db, fanpage_id=fanpage_id)
    wrap_domain = None
    if page.website_id:
        from app.models import Website

        wrap_domain = (
            await db.execute(select(Website.wrap_domain).where(Website.id == page.website_id))
        ).scalar_one_or_none()
    posts_total = (
        await db.execute(
            select(func.count(Post.id)).where(
                Post.fanpage_id == fanpage_id, Post.is_deleted.is_(False)
            )
        )
    ).scalar_one()
    return {
        "fanpage": await stats.get_fanpage(db, fanpage_id),
        "holders": [
            {
                "user_id": h.user_id,
                "user_name": name,
                "daily_post_limit": h.daily_post_limit,
                "role_on_page": h.role_on_page,
            }
            for h, name in holders
        ],
        "tokens": token_rows,
        "series": [
            {"date": d, "views": v, "followers": f} for d, v, f in reversed(series)
        ],
        "posts_total": int(posts_total or 0),
        "wrap_domain": wrap_domain,
    }


# ------------------------------------------------------------------ CRUD


@router.post("", response_model=FanpageOut, status_code=status.HTTP_201_CREATED)
async def create_page(
    db: Db, user: RequireManager, request: Request, payload: FanpageCreate
) -> FanpageOut:
    """F-05-05 — tich hop fanpage moi."""
    dup = (
        await db.execute(select(Fanpage.id).where(Fanpage.page_id == payload.page_id))
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail=f"Page ID {payload.page_id} đã có trong hệ thống."
        )

    default_target = await config_store.get_int(db, "default_page_monthly_target", 20)
    page = Fanpage(
        page_id=payload.page_id,
        name=payload.name,
        category=payload.category,
        status=payload.status,
        engagement_status=payload.engagement_status,
        followers=payload.followers,
        target_this_month=payload.target_this_month or default_target,
        website_id=payload.website_id,
        niche_id=payload.niche_id,
        country_id=payload.country_id,
        language_id=payload.language_id,
        owner_business_id=payload.owner_business_id,
        note=payload.note,
    )
    db.add(page)
    await db.flush()

    if payload.assignee_id:
        default_limit = await config_store.get_int(db, "default_page_daily_limit", 4)
        await holdings.assign(
            db,
            fanpage_id=page.id,
            user_id=payload.assignee_id,
            daily_post_limit=payload.daily_post_limit or default_limit,
            actor_id=user.id,
        )
    if payload.token:
        await tokens.add_token(
            db,
            label=f"Page token: {page.name}",
            token=payload.token,
            kind="page",
            fanpage_id=page.id,
            actor=user,
        )

    await audit.log(
        db, actor=user, action="fanpage.create", entity="fanpage", entity_id=page.id,
        summary=f"Thêm fanpage {page.name} ({page.page_id})", ip=client_ip(request),
    )
    await db.flush()
    return FanpageOut(**await stats.get_fanpage(db, page.id))


@router.patch("/{fanpage_id}", response_model=FanpageOut)
async def update_page(
    db: Db, user: RequireManager, fanpage_id: int, payload: FanpageUpdate
) -> FanpageOut:
    page = await _get_page(db, fanpage_id)
    changes = payload.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(page, k, v)
    await audit.log(
        db, actor=user, action="fanpage.update", entity="fanpage", entity_id=page.id,
        summary=f"Sửa fanpage {page.name}", payload=changes,
    )
    await db.flush()
    return FanpageOut(**await stats.get_fanpage(db, page.id))


@router.delete("/{fanpage_id}", response_model=Ok)
async def delete_page(db: Db, user: RequireManager, fanpage_id: int) -> Ok:
    """Soft-delete (F-05-07, F-X3-02). Giu lai du lieu de bang luong cu khong lech."""
    page = await _get_page(db, fanpage_id)
    views = await _views_this_month(db, page.id)
    page.is_deleted = True
    page.status = "removed"
    page.removed_at = now_utc()
    page.views_at_removal = views
    await holdings.remove(
        db, fanpage_id=page.id, reason="deleted", actor_id=user.id, views_snapshot=views
    )
    await audit.log(
        db, actor=user, action="fanpage.delete", entity="fanpage", entity_id=page.id,
        summary=f"Xóa (ẩn) fanpage {page.name}", level="warning",
    )
    return Ok(message="Đã xóa fanpage (dữ liệu vẫn giữ để đối chiếu).")


async def _views_this_month(db, fanpage_id: int) -> int:
    from app.core.clock import parse_period

    start, end = parse_period(period_of())
    total = (
        await db.execute(
            select(func.coalesce(func.sum(FanpageDaily.views), 0)).where(
                FanpageDaily.fanpage_id == fanpage_id,
                FanpageDaily.date >= start,
                FanpageDaily.date < end,
            )
        )
    ).scalar_one()
    return int(total or 0)


# ------------------------------------------------------------------ khoa bien tap


@router.post("/{fanpage_id}/lock", response_model=LockStatusOut)
async def lock_page(db: Db, user: Me, fanpage_id: int) -> LockStatusOut:
    """F-05-08 — nguoi dung TU BAM khoa, khong tu dong khi dang bai."""
    page = await _get_page(db, fanpage_id)
    await workflow.acquire_lock(db, page=page, user=user)
    return LockStatusOut(
        fanpage_id=page.id, state="mine", locked_by=user.full_name, locked_until=page.locked_until
    )


@router.post("/{fanpage_id}/unlock", response_model=LockStatusOut)
async def unlock_page(db: Db, user: Me, fanpage_id: int) -> LockStatusOut:
    page = await _get_page(db, fanpage_id)
    await workflow.release_lock(db, page=page, user=user)
    return LockStatusOut(fanpage_id=page.id, state="free")


# ------------------------------------------------------------------ token


@router.post("/bulk/sync-status")
async def bulk_sync_status(db: Db, user: RequireManager, payload: BulkPagesIn) -> dict:
    """Hoi Facebook trang thai that cua NHIEU page.

    Quyen manager giong nut tren tung dong — khong tu nghi ra luat moi chi vi
    day la thao tac hang loat.
    """
    from app.services import facebook

    out = []
    for fanpage_id in payload.fanpage_ids:
        page = (
            await db.execute(select(Fanpage).where(Fanpage.id == fanpage_id))
        ).scalar_one_or_none()
        if page is None:
            out.append({"fanpage_id": fanpage_id, "name": None, "error": "Page không tồn tại."})
            continue
        try:
            res = await facebook.sync_page_status(db, page, actor=user)
            out.append({"fanpage_id": fanpage_id, "name": page.name, **res})
        except Exception as exc:  # noqa: BLE001 — loi cua MOT page, khong dung ca lo
            out.append({"fanpage_id": fanpage_id, "name": page.name, "error": str(exc)[:200]})
    changed = sum(1 for r in out if r.get("changed"))
    ok = sum(1 for r in out if r.get("ok"))
    return {"total": len(out), "ok": ok, "changed": changed, "results": out}


@router.post("/bulk/check-token")
async def bulk_check_token(db: Db, user: RequireLeader, payload: BulkPagesIn) -> dict:
    """Kiem token cua NHIEU page trong mot lan bam.

    Cung ham `tokens.check_fanpage_tokens` nhu nut tren tung dong — khong viet
    lai logic kiem token lan thu hai, neu khong hai duong se lech nhau.

    Mot page loi KHONG lam hong ca lo: bat loi tung page va tra ve nguyen nhan
    cua rieng page do, de nguoi dung biet con lai van da duoc kiem.
    """
    out = []
    for fanpage_id in payload.fanpage_ids:
        page = (
            await db.execute(select(Fanpage).where(Fanpage.id == fanpage_id))
        ).scalar_one_or_none()
        if page is None:
            out.append({"fanpage_id": fanpage_id, "name": None, "error": "Page không tồn tại."})
            continue
        try:
            res = await tokens.check_fanpage_tokens(db, fanpage_id)
            out.append(
                {
                    "fanpage_id": fanpage_id,
                    "name": page.name,
                    "checked": res["checked"],
                    "health": res["health"],
                }
            )
        except Exception as exc:  # noqa: BLE001 — loi cua MOT page, khong dung ca lo
            out.append({"fanpage_id": fanpage_id, "name": page.name, "error": str(exc)[:200]})
    await audit.log(
        db, actor=user, action="fanpage.bulk_check_token", entity="fanpage",
        summary=f"Kiểm token hàng loạt {len(payload.fanpage_ids)} page",
    )
    ok = sum(1 for r in out if not r.get("error"))
    return {"total": len(out), "ok": ok, "failed": len(out) - ok, "results": out}


@router.post("/{fanpage_id}/check-token")
async def check_token(db: Db, user: RequireLeader, fanpage_id: int) -> dict:
    """F-05-06 — kiem token cua page bang debug_token (F-5B-11)."""
    await _get_page(db, fanpage_id)
    return await tokens.check_fanpage_tokens(db, fanpage_id)


@router.get("/{fanpage_id}/tokens", response_model=list[TokenSourceOut])
async def page_tokens(db: Db, user: RequireManager, fanpage_id: int) -> list[TokenSourceOut]:
    return [TokenSourceOut(**t) for t in await tokens.list_tokens(db, fanpage_id=fanpage_id)]


# ------------------------------------------------------------------ phan quyen page


@router.get("/{fanpage_id}/holders", response_model=list[dict])
async def page_holders(db: Db, user: RequireLeader, fanpage_id: int) -> list[dict]:
    """Ai dang cam page nay. Cung hinh dang voi khoa "holders" trong /stats."""
    await _get_page(db, fanpage_id)
    return await holdings.list_page_holders(db, fanpage_id)


@router.post("/{fanpage_id}/holders", response_model=list[dict])
async def add_holder(
    db: Db, user: RequireLeader, fanpage_id: int, payload: PageHolderIn
) -> list[dict]:
    """F-05-35 — gan MOT nhan su vao MOT page, ngay tu modal thong ke page.

    Khac /assign: cho do nhan ca danh sach page cua mot nguoi va thay the toan
    bo. Muon them mot nguoi vao mot page thi phai doc danh sach cu cua ho, chen
    them roi gui lai — hai nguoi cung thao tac mot luc la mat cua nguoi gui truoc.
    """
    await _get_page(db, fanpage_id)
    await holdings.assign(
        db,
        fanpage_id=fanpage_id,
        user_id=payload.user_id,
        daily_post_limit=payload.daily_post_limit,
        role_on_page=payload.role_on_page,
        actor_id=user.id,
    )
    await audit.log(
        db, actor=user, action="fanpage.add_holder", entity="fanpage", entity_id=fanpage_id,
        summary=f"Gán nhân sự #{payload.user_id} vào page",
    )
    return await holdings.list_page_holders(db, fanpage_id)


@router.delete("/{fanpage_id}/holders/{user_id}", response_model=list[dict])
async def remove_holder(
    db: Db, user: RequireLeader, fanpage_id: int, user_id: int
) -> list[dict]:
    """F-05-35 — go mot nhan su khoi mot page.

    Di qua holdings.remove nen van chot `views_at_removal` vao lich su cam page
    (F-05-28) — go tay o day va go do duyet archived deu de lai cung mot vet.
    """
    await _get_page(db, fanpage_id)
    await holdings.remove(
        db, fanpage_id=fanpage_id, user_id=user_id, reason="unassigned", actor_id=user.id
    )
    await audit.log(
        db, actor=user, action="fanpage.remove_holder", entity="fanpage", entity_id=fanpage_id,
        summary=f"Gỡ nhân sự #{user_id} khỏi page",
    )
    return await holdings.list_page_holders(db, fanpage_id)


@router.get("/holdings/of/{user_id}", response_model=list[HoldingOut])
async def user_holdings(db: Db, user: RequireLeader, user_id: int) -> list[HoldingOut]:
    await ensure_visible(db, user, user_id)
    return [HoldingOut(**h) for h in await holdings.list_holdings(db, user_id)]


@router.post("/assign", response_model=list[HoldingOut])
async def assign_pages(db: Db, user: RequireLeader, payload: AssignPagesIn) -> list[HoldingOut]:
    """F-03-09, F-03-10, F-03-11 — phan quyen fanpage + chi tieu rieng tung page."""
    wanted = {i.fanpage_id: i.daily_post_limit for i in payload.fanpages}
    current = set(await holdings.held_page_ids(db, payload.user_id))

    for fanpage_id, limit in wanted.items():
        await _get_page(db, fanpage_id)
        await holdings.assign(
            db,
            fanpage_id=fanpage_id,
            user_id=payload.user_id,
            daily_post_limit=limit,
            role_on_page=payload.role_on_page,
            actor_id=user.id,
        )
    if payload.replace:
        for fanpage_id in current - set(wanted):
            await holdings.remove(
                db,
                fanpage_id=fanpage_id,
                user_id=payload.user_id,
                reason="reassigned",
                actor_id=user.id,
                views_snapshot=await _views_this_month(db, fanpage_id),
            )
    await audit.log(
        db, actor=user, action="fanpage.assign", entity="user", entity_id=payload.user_id,
        summary=f"Phân {len(wanted)} fanpage", payload={"fanpages": list(wanted)},
    )
    await db.flush()
    return [HoldingOut(**h) for h in await holdings.list_holdings(db, payload.user_id)]


# ------------------------------------------------------------------ yeu cau doi trang thai


@router.get("/requests/status", response_model=list[StatusRequestOut])
async def list_status_requests(
    db: Db, user: Me, status_filter: str | None = Query(default=None, alias="status")
) -> list[StatusRequestOut]:
    requester = aliased(User)
    q = (
        select(StatusRequest, Fanpage.name, requester.full_name)
        .outerjoin(Fanpage, Fanpage.id == StatusRequest.fanpage_id)
        .outerjoin(requester, requester.id == StatusRequest.requested_by_id)
        .order_by(StatusRequest.id.desc())
    )
    if status_filter:
        q = q.where(StatusRequest.status == status_filter)
    # Nhan vien: chi yeu cau cua minh. Leader: nguoi trong team. A/M: tat ca.
    ids = await visible_ids(db, user)
    if ids is not None:
        q = q.where(StatusRequest.requested_by_id.in_(ids))
    rows = (await db.execute(q)).all()
    return [
        StatusRequestOut(
            **{
                **{c.name: getattr(r, c.name) for c in StatusRequest.__table__.columns},
                "fanpage_name": page_name,
                "requested_by_name": req_name,
            }
        )
        for r, page_name, req_name in rows
    ]


@router.post("/requests/status", response_model=StatusRequestOut, status_code=201)
async def create_status_request(
    db: Db, user: Me, payload: StatusRequestIn, tasks: BackgroundTasks
) -> StatusRequestOut:
    """F-05-18 + CONG CHAN F-05-14/15."""
    page = await _get_page(db, payload.fanpage_id)
    target = await config_store.company_daily_post_target(db)
    gate = await gates.check_status_request(
        db, user=user, requested_status=payload.requested_status, company_daily_target=target
    )
    if not gate.allowed:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": gate.code, "message": gate.message, **(gate.detail or {})},
        )

    row = StatusRequest(
        fanpage_id=page.id,
        requested_by_id=user.id,
        from_status=page.status,
        requested_status=payload.requested_status,
        requested_engagement=payload.requested_engagement,
        reason=payload.reason,
    )
    db.add(row)
    await audit.log(
        db, actor=user, action="status_request.create", entity="fanpage", entity_id=page.id,
        summary=f"Xin đổi {page.name}: {page.status} → {payload.requested_status}",
    )
    await db.flush()
    tasks.add_task(
        notify.announce_request,
        "Yêu cầu đổi trạng thái fanpage",
        user.full_name,
        f"{page.name}: {page.status} → {payload.requested_status}"
        + (f" — {payload.reason}" if payload.reason else ""),
    )
    return StatusRequestOut(
        **{c.name: getattr(row, c.name) for c in StatusRequest.__table__.columns},
        fanpage_name=page.name,
        requested_by_name=user.full_name,
    )


@router.post("/requests/status/{request_id}/review", response_model=StatusRequestOut)
async def review_status_request(
    db: Db, user: RequireLeader, request_id: int, payload: ReviewIn
) -> StatusRequestOut:
    """F-05-19, F-05-20, F-05-29.

    Duyet archived/suspended la MOT TRANSACTION gom ba viec: doi trang thai page,
    go quyen cam page, chot so vao lich su. Lam le ba buoc la co luc page doi
    trang thai nhung van con nguoi cam, hoac lich su thieu so.
    """
    row = (
        await db.execute(select(StatusRequest).where(StatusRequest.id == request_id))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Yêu cầu không tồn tại.")
    if row.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Yêu cầu đã được xử lý.")
    await ensure_visible(db, user, row.requested_by_id)
    if row.requested_by_id == user.id and not at_least(user, "manager"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Không tự duyệt yêu cầu của mình.")

    page = await _get_page(db, row.fanpage_id)
    row.reviewed_by_id = user.id
    row.reviewed_at = now_utc()

    if not payload.approve:
        if not (payload.note or "").strip():
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Từ chối phải ghi lý do."
            )
        row.status = "rejected"
        row.rejection_note = payload.note
    else:
        row.status = "approved"
        page.status = row.requested_status
        if row.requested_engagement:
            page.engagement_status = row.requested_engagement
        if row.requested_status in ("paused", "restricted", "removed"):
            views = await _views_this_month(db, page.id)
            page.views_at_removal = views
            page.removed_at = now_utc()
            page.removed_reason = row.requested_status
            await holdings.remove(
                db,
                fanpage_id=page.id,
                reason=row.requested_status,
                actor_id=user.id,
                views_snapshot=views,
            )

    await audit.log(
        db,
        actor=user,
        action="status_request.review",
        entity="fanpage",
        entity_id=page.id,
        summary=f"{'Duyệt' if payload.approve else 'Từ chối'} đổi trạng thái {page.name}",
        payload={"note": payload.note},
    )
    await notify.notify_review(
        db,
        user_id=row.requested_by_id,
        actor=user,
        what=f"Yêu cầu đổi trạng thái {page.name}",
        approved=payload.approve,
        note=payload.note,
        href="/fanpages?tab=requests",
    )
    await db.flush()
    return StatusRequestOut(
        **{c.name: getattr(row, c.name) for c in StatusRequest.__table__.columns},
        fanpage_name=page.name,
    )


# ------------------------------------------------------------------ yeu cau doi chi tieu


@router.get("/requests/limit", response_model=list[LimitRequestOut])
async def list_limit_requests(
    db: Db, user: Me, status_filter: str | None = Query(default=None, alias="status")
) -> list[LimitRequestOut]:
    q = select(LimitRequest).order_by(LimitRequest.id.desc())
    if status_filter:
        q = q.where(LimitRequest.status == status_filter)
    ids = await visible_ids(db, user)
    if ids is not None:
        q = q.where(LimitRequest.requested_by_id.in_(ids))
    rows = list((await db.execute(q)).scalars())
    names = {
        uid: name
        for uid, name in (
            await db.execute(
                select(User.id, User.full_name).where(
                    User.id.in_([r.requested_by_id for r in rows] or [0])
                )
            )
        ).all()
    }
    page_names = {
        pid: name
        for pid, name in (await db.execute(select(Fanpage.id, Fanpage.name))).all()
    }
    return [
        LimitRequestOut(
            id=r.id,
            requested_by_id=r.requested_by_id,
            requested_by_name=names.get(r.requested_by_id),
            reason=r.reason,
            status=r.status,
            total_new_limit=r.total_new_limit,
            reviewed_by_id=r.reviewed_by_id,
            reviewed_at=r.reviewed_at,
            rejection_note=r.rejection_note,
            created_at=r.created_at,
            items=[
                {
                    "fanpage_id": i.fanpage_id,
                    "fanpage_name": page_names.get(i.fanpage_id),
                    "old_limit": i.old_limit,
                    "new_limit": i.new_limit,
                }
                for i in r.items
            ],
        )
        for r in rows
    ]


@router.post("/requests/limit", response_model=LimitRequestOut, status_code=201)
async def create_limit_request(
    db: Db, user: Me, payload: LimitRequestIn, tasks: BackgroundTasks
) -> LimitRequestOut:
    """F-05-21..25 — bon validation theo dung thu tu, o services/gates.py."""
    current = {h["fanpage_id"]: h["daily_post_limit"] for h in await holdings.list_holdings(db, user.id)}
    items = [
        {
            "fanpage_id": i.fanpage_id,
            "old_limit": current.get(i.fanpage_id, i.old_limit),
            "new_limit": i.new_limit,
        }
        for i in payload.items
    ]
    target = await config_store.company_daily_post_target(db)
    gate = gates.check_limit_request(items, target)
    if not gate.allowed:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": gate.code, "message": gate.message, **(gate.detail or {})},
        )

    row = LimitRequest(
        requested_by_id=user.id,
        reason=payload.reason,
        total_new_limit=(gate.detail or {}).get("total_new_limit", 0),
    )
    row.items = [
        LimitRequestItem(
            fanpage_id=i["fanpage_id"], old_limit=i["old_limit"], new_limit=i["new_limit"]
        )
        for i in items
    ]
    db.add(row)
    await audit.log(
        db, actor=user, action="limit_request.create", entity="user", entity_id=user.id,
        summary=f"Xin đổi chỉ tiêu {len(items)} page → tổng {row.total_new_limit}/ngày",
    )
    await db.flush()
    tasks.add_task(
        notify.announce_request,
        "Yêu cầu đổi chỉ tiêu bài/ngày",
        user.full_name,
        f"{len(items)} page → tổng {row.total_new_limit} bài/ngày",
    )
    return LimitRequestOut(
        id=row.id,
        requested_by_id=row.requested_by_id,
        requested_by_name=user.full_name,
        reason=row.reason,
        status=row.status,
        total_new_limit=row.total_new_limit,
        reviewed_by_id=None,
        reviewed_at=None,
        rejection_note=None,
        created_at=row.created_at,
        items=[
            {"fanpage_id": i.fanpage_id, "old_limit": i.old_limit, "new_limit": i.new_limit}
            for i in row.items
        ],
    )


@router.post("/requests/limit/{request_id}/review", response_model=Ok)
async def review_limit_request(
    db: Db, user: RequireLeader, request_id: int, payload: ReviewIn
) -> Ok:
    """F-05-26 — duyet thi cap nhat daily_post_limit TUNG PAGE trong items."""
    row = (
        await db.execute(select(LimitRequest).where(LimitRequest.id == request_id))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Yêu cầu không tồn tại.")
    if row.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Yêu cầu đã được xử lý.")
    await ensure_visible(db, user, row.requested_by_id)
    if row.requested_by_id == user.id and not at_least(user, "manager"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Không tự duyệt yêu cầu của mình.")

    row.reviewed_by_id = user.id
    row.reviewed_at = now_utc()
    if not payload.approve:
        if not (payload.note or "").strip():
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Từ chối phải ghi lý do."
            )
        row.status = "rejected"
        row.rejection_note = payload.note
        await notify.notify_review(
            db, user_id=row.requested_by_id, actor=user, what="Yêu cầu đổi chỉ tiêu",
            approved=False, note=payload.note, href="/fanpages?tab=requests",
        )
        return Ok(message="Đã từ chối yêu cầu.")

    row.status = "approved"
    await holdings.set_limits(
        db, row.requested_by_id, {i.fanpage_id: i.new_limit for i in row.items}
    )
    await audit.log(
        db, actor=user, action="limit_request.approve", entity="user",
        entity_id=row.requested_by_id,
        summary=f"Duyệt chỉ tiêu mới cho {len(row.items)} page",
    )
    await notify.notify_review(
        db, user_id=row.requested_by_id, actor=user, what="Yêu cầu đổi chỉ tiêu",
        approved=True, href="/fanpages?tab=requests",
    )
    return Ok(message=f"Đã cập nhật chỉ tiêu cho {len(row.items)} page.")
