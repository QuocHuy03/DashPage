"""Module 12 — KPI Traffic."""

from __future__ import annotations

from fastapi import BackgroundTasks, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import Db, Me, RequireAdmin, visible_ids
from app.api.route import CommitRouter
from app.core.clock import period_of
from app.models import KpiRegistration, Team, User
from app.schemas import (
    KpiApproveIn,
    KpiRegistrationIn,
    KpiRegistrationPatchIn,
    KpiRegistrationOut,
    KpiRowOut,
    Ok,
)
from app.services import audit, notify, kpi as kpi_svc
from app.services.rbac import at_least

router = CommitRouter(prefix="/kpi", tags=["kpi"])


@router.get("", response_model=list[KpiRowOut])
async def rows(
    db: Db, user: Me, period: str | None = None, team_id: int | None = None
) -> list[KpiRowOut]:
    ids = await visible_ids(db, user)
    data = await kpi_svc.rows(db, period=period, user_ids=ids, team_id=team_id)
    return [KpiRowOut(**r) for r in data]


@router.get("/registrations", response_model=list[KpiRegistrationOut])
async def list_registrations(
    db: Db,
    user: Me,
    period: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    team_id: int | None = None,
    search: str | None = None,
) -> list[KpiRegistrationOut]:
    """F-12-06, F-12-07."""
    q = (
        select(KpiRegistration, User.full_name, Team.name)
        .join(User, User.id == KpiRegistration.user_id)
        .outerjoin(Team, Team.id == User.team_id)
        .order_by(KpiRegistration.period.desc(), KpiRegistration.id.desc())
    )
    if period:
        q = q.where(KpiRegistration.period == period)
    if status_filter:
        q = q.where(KpiRegistration.status == status_filter)
    if team_id:
        q = q.where(User.team_id == team_id)
    if search:
        q = q.where(User.full_name.ilike(f"%{search.strip()}%"))
    if not at_least(user, "leader"):
        q = q.where(KpiRegistration.user_id == user.id)
    rows_ = (await db.execute(q)).all()
    return [
        KpiRegistrationOut(
            **{c.name: getattr(r, c.name) for c in KpiRegistration.__table__.columns},
            user_name=name,
            team_name=team,
        )
        for r, name, team in rows_
    ]


@router.get("/registrations/stats")
async def registration_stats(db: Db, user: RequireAdmin, period: str | None = None) -> dict:
    """4 stat card cua man quan ly KPI (F-12-06)."""
    period = period or period_of()
    total, pending, approved = (
        await db.execute(
            select(
                func.count(KpiRegistration.id),
                func.count(KpiRegistration.id).filter(KpiRegistration.status == "pending"),
                func.count(KpiRegistration.id).filter(KpiRegistration.status == "approved"),
            ).where(KpiRegistration.period == period)
        )
    ).one()
    rows_ = await kpi_svc.rows(db, period=period)
    achieved = sum(1 for r in rows_ if r["target"] and r["traffic"] >= r["target"])
    return {
        "period": period,
        "total": int(total or 0),
        "pending": int(pending or 0),
        "approved": int(approved or 0),
        "achieved": achieved,
    }


@router.post("/registrations", response_model=KpiRegistrationOut, status_code=201)
async def register(
    db: Db, user: Me, payload: KpiRegistrationIn, tasks: BackgroundTasks
) -> KpiRegistrationOut:
    """F-12-01. Nguoi khac chi dang ky ho duoc khi la leader tro len."""
    target_user_id = user.id
    if payload.user_id and payload.user_id != user.id:
        if not at_least(user, "leader"):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, detail="Không đăng ký KPI hộ người khác."
            )
        target_user_id = payload.user_id

    # Da duyet thi khong tu ghi de (service truoc day van ghi de so de xuat).
    existing = (
        await db.execute(
            select(KpiRegistration.status).where(
                KpiRegistration.user_id == target_user_id,
                KpiRegistration.period == payload.period,
            )
        )
    ).scalar_one_or_none()
    if existing == "approved":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Đăng ký KPI {payload.period} đã được duyệt, phải nhờ admin mở lại mới sửa được.",
        )

    row = await kpi_svc.register(
        db,
        user_id=target_user_id,
        period=payload.period,
        target_traffic=payload.target_traffic,
        desired_base_salary=payload.desired_base_salary,
        commitment=payload.commitment,
        note=payload.note,
    )
    await db.flush()
    await audit.log(
        db, actor=user, action="kpi.register", entity="kpi", entity_id=row.id,
        summary=f"Đăng ký KPI {payload.period}: {payload.target_traffic:,} views",
    )
    tasks.add_task(
        notify.announce_request,
        f"Đăng ký KPI {payload.period} chờ duyệt",
        user.full_name,
        f"Mục tiêu {payload.target_traffic:,} views".replace(",", "."),
    )
    return KpiRegistrationOut(
        **{c.name: getattr(row, c.name) for c in KpiRegistration.__table__.columns}
    )


@router.patch("/registrations/{reg_id}", response_model=KpiRegistrationOut)
async def update_registration(
    db: Db, user: Me, reg_id: int, payload: KpiRegistrationPatchIn
) -> KpiRegistrationOut:
    """F-G-10 — nhan vien tu sua dang ky KPI cua MINH khi con cho duyet.

    Bi tu choi thi sua lai duoc va quay ve cho duyet. Da duyet thi phai admin mo lai.
    """
    row = await db.get(KpiRegistration, reg_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Đăng ký KPI không tồn tại.")
    if row.user_id != user.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="Chỉ người đăng ký mới sửa được đăng ký KPI này."
        )
    if row.status == "approved":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Đăng ký đã được duyệt, phải nhờ admin mở lại mới sửa được.",
        )
    changes = payload.model_dump(exclude_unset=True)
    for key in ("target_traffic", "desired_base_salary"):
        if key in changes and changes[key] is None:
            changes.pop(key)
    for key, value in changes.items():
        setattr(row, key, value)
    was = row.status
    row.status = "pending"
    await db.flush()
    await audit.log(
        db, actor=user, action="kpi.update", entity="kpi", entity_id=row.id,
        summary=f"Sửa đăng ký KPI {row.period}: {row.target_traffic:,} views"
        + (" (gửi lại sau khi bị từ chối)" if was == "rejected" else ""),
    )
    return KpiRegistrationOut(
        **{c.name: getattr(row, c.name) for c in KpiRegistration.__table__.columns}
    )


@router.post("/registrations/{reg_id}/review", response_model=KpiRegistrationOut)
async def review(
    db: Db, user: RequireAdmin, reg_id: int, payload: KpiApproveIn
) -> KpiRegistrationOut:
    """F-12-08, F-12-09, F-12-10 — duyet CO SUA, co the day luong vao ho so."""
    row = (
        await db.execute(select(KpiRegistration).where(KpiRegistration.id == reg_id))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Đăng ký KPI không tồn tại.")

    if payload.approve:
        await kpi_svc.approve(
            db,
            reg=row,
            approver=user,
            approved_target_traffic=payload.approved_target_traffic,
            approved_base_salary=payload.approved_base_salary,
            coefficient=payload.coefficient,
            apply_to_user_profile=payload.apply_to_user_profile,
            feedback=payload.feedback,
        )
        summary = f"Duyệt KPI {row.period}: {row.approved_target_traffic:,} views"
        if payload.apply_to_user_profile:
            summary += " + đẩy lương vào hồ sơ"
    else:
        if not (payload.feedback or "").strip():
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Từ chối KPI phải ghi lý do."
            )
        await kpi_svc.reject(db, reg=row, approver=user, feedback=payload.feedback)
        summary = f"Từ chối KPI {row.period}"

    await audit.log(
        db, actor=user, action="kpi.review", entity="kpi", entity_id=row.id, summary=summary
    )
    await notify.notify_review(
        db,
        user_id=row.user_id,
        actor=user,
        what=f"Đăng ký KPI tháng {row.period}",
        approved=payload.approve,
        note=payload.feedback,
        href="/kpi",
    )
    await db.flush()
    return KpiRegistrationOut(
        **{c.name: getattr(row, c.name) for c in KpiRegistration.__table__.columns}
    )


@router.delete("/registrations/{reg_id}", response_model=Ok)
async def reopen(db: Db, user: RequireAdmin, reg_id: int) -> Ok:
    """Mo lai dang ky da duyet de nhan vien sua. Co ghi log vi doi lai cam ket."""
    row = (
        await db.execute(select(KpiRegistration).where(KpiRegistration.id == reg_id))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Đăng ký KPI không tồn tại.")
    row.status = "pending"
    row.approved_at = None
    row.approved_by_id = None
    await audit.log(
        db, actor=user, action="kpi.reopen", entity="kpi", entity_id=row.id,
        summary=f"Mở lại đăng ký KPI {row.period}", level="warning",
    )
    return Ok(message="Đã mở lại đăng ký KPI.")
