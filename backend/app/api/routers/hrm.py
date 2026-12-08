"""Module 13 — Cham cong, giai trinh, bang luong. Module nang nhat, 25 chuc nang."""

from __future__ import annotations

from datetime import date

from fastapi import BackgroundTasks, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import Db, Me, RequireAdmin, RequireManager, ensure_visible, visible_ids
from app.api.route import CommitRouter
from app.core.clock import now_utc, parse_period, period_of, today_local
from app.models import (
    Attendance,
    AttendanceLog,
    Explanation,
    PayrollItem,
    PayrollRun,
    SalaryRule,
    StandardHours,
    Team,
    User,
)
from app.schemas import (
    AttendanceIn,
    AttendanceLogBatchIn,
    AttendanceLogOut,
    AttendanceOut,
    AttendanceSummaryOut,
    ExplanationIn,
    ExplanationOut,
    ExplanationQuotaOut,
    Ok,
    PayrollAdjustIn,
    PayrollItemOut,
    PayrollRunOut,
    PayrollStatusIn,
    ReviewIn,
    SalaryRuleIn,
    SalaryRuleOut,
    StandardHoursIn,
    StandardHoursOut,
    AttendancePatchIn,
)
from app.services import attendance as att_svc
from app.services import audit, config_store, gates, notify, payroll as payroll_svc
from app.services.rbac import at_least

EXPLANATION_LABEL = {
    "late": "Giải trình đi muộn",
    "forgot_checkin": "Quên quẹt thẻ vào",
    "forgot_checkout": "Quên quẹt thẻ ra",
    "leave": "Xin nghỉ phép",
}

router = CommitRouter(tags=["hrm"])

# ================================================================== cham cong

attendance = CommitRouter(prefix="/attendance")


@attendance.get("", response_model=list[AttendanceOut])
async def list_attendance(
    db: Db,
    user: Me,
    period: str | None = None,
    user_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[AttendanceOut]:
    """F-13-03 — view chi tiet tung ngay."""
    start, end = parse_period(period or period_of())
    ids = await visible_ids(db, user)
    q = (
        select(Attendance, User.full_name, User.employee_code)
        .join(User, User.id == Attendance.user_id)
        .where(
            Attendance.date >= (date_from or start), Attendance.date < (date_to or end)
        )
        .order_by(Attendance.date.desc(), User.full_name)
    )
    if user_id:
        # Loc theo nguoi cu the van phai nam trong pham vi duoc xem.
        await ensure_visible(db, user, user_id)
        q = q.where(Attendance.user_id == user_id)
    elif ids is not None:
        q = q.where(Attendance.user_id.in_(ids))
    rows = (await db.execute(q)).all()
    return [
        AttendanceOut(
            **{c.name: getattr(a, c.name) for c in Attendance.__table__.columns},
            user_name=name,
            employee_code=code,
        )
        for a, name, code in rows
    ]


@attendance.get("/summary", response_model=list[AttendanceSummaryOut])
async def summary(db: Db, user: Me, period: str | None = None) -> list[AttendanceSummaryOut]:
    """F-13-02 — view tong hop nhan su."""
    ids = await visible_ids(db, user)
    rows = await att_svc.summary(db, period=period or period_of(), user_ids=ids)
    return [AttendanceSummaryOut(**r) for r in rows]


@attendance.get("/logs", response_model=list[AttendanceLogOut])
async def list_logs(
    db: Db, user: RequireManager, user_id: int | None = None, limit: int = 300
) -> list[AttendanceLogOut]:
    """F-13-08 — nhat ky quet the tho."""
    q = (
        select(AttendanceLog, User.full_name)
        .outerjoin(User, User.id == AttendanceLog.user_id)
        .order_by(AttendanceLog.punched_at.desc())
        .limit(limit)
    )
    if user_id:
        q = q.where(AttendanceLog.user_id == user_id)
    rows = (await db.execute(q)).all()
    return [
        AttendanceLogOut(
            id=log.id,
            employee_code=log.employee_code,
            user_id=log.user_id,
            user_name=name,
            punched_at=log.punched_at,
            device=log.device,
            created_at=log.created_at,
        )
        for log, name in rows
    ]


@attendance.post("/publish")
async def publish_logs(db: Db, user: Me, payload: AttendanceLogBatchIn) -> dict:
    """F-13-07 — may cham cong day log tho (dung X-API-Key).

    Bo qua dong trung thay vi bao loi: may cham cong hay gui lai ca lo.
    """
    result = await att_svc.ingest_logs(db, [log.model_dump() for log in payload.logs])
    await audit.log(
        db, actor=user, action="attendance.publish", entity="attendance_log",
        summary=f"Nhận {result['inserted']} log quẹt thẻ ({result['skipped']} trùng)",
        payload=result,
    )
    return result


@attendance.post("", response_model=AttendanceOut, status_code=201)
async def upsert_attendance(db: Db, user: RequireAdmin, payload: AttendanceIn) -> AttendanceOut:
    """F-13-04 — tao/sua ban ghi cham cong thu cong."""
    await payroll_svc.ensure_period_open(db, period_of(payload.date), "sửa chấm công")
    row = (
        await db.execute(
            select(Attendance).where(
                Attendance.user_id == payload.user_id, Attendance.date == payload.date
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = Attendance(user_id=payload.user_id, date=payload.date)
        db.add(row)
    row.check_in = payload.check_in
    row.check_out = payload.check_out
    row.status = payload.status
    row.work_days = payload.work_days
    row.note = payload.note
    row.source = "manual"
    att_svc.apply_times(row, await att_svc.shift_config(db))
    await audit.log(
        db, actor=user, action="attendance.manual", entity="attendance", entity_id=payload.user_id,
        summary=f"Chấm công tay {payload.date} cho #{payload.user_id}",
    )
    await db.flush()
    return AttendanceOut(
        **{c.name: getattr(row, c.name) for c in Attendance.__table__.columns}
    )


async def _attendance_or_404(db: Db, attendance_id: int) -> Attendance:
    row = await db.get(Attendance, attendance_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Bản ghi chấm công không tồn tại.")
    return row


def _attendance_out(row: Attendance) -> AttendanceOut:
    return AttendanceOut(**{c.name: getattr(row, c.name) for c in Attendance.__table__.columns})


@attendance.patch("/{attendance_id}", response_model=AttendanceOut)
async def update_attendance(
    db: Db, user: RequireAdmin, attendance_id: int, payload: AttendancePatchIn
) -> AttendanceOut:
    """F-G-08 — sua ban ghi. Doi gio vao/ra thi tre / som / tong gio tu tinh lai.

    Ban ghi thanh "nhap tay": chay lai phan tich tu log tho van ghi de no (log tho
    la nguon su that, F-13-09).
    """
    row = await _attendance_or_404(db, attendance_id)
    await payroll_svc.ensure_period_open(db, period_of(row.date), "sửa chấm công")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return _attendance_out(row)
    before = {k: str(getattr(row, k)) for k in changes}
    for key, value in changes.items():
        if key == "status" and value is None:
            continue
        if key == "work_days" and value is None:
            continue
        setattr(row, key, value)
    row.source = "manual"
    att_svc.apply_times(row, await att_svc.shift_config(db))
    await audit.log(
        db, actor=user, action="attendance.update", entity="attendance", entity_id=row.id,
        summary=f"Sửa chấm công {row.date} của #{row.user_id}",
        payload={"before": before, "after": {k: str(getattr(row, k)) for k in changes}},
    )
    await db.flush()
    return _attendance_out(row)


@attendance.delete("/{attendance_id}", response_model=Ok)
async def delete_attendance(db: Db, user: RequireAdmin, attendance_id: int) -> Ok:
    """F-G-08 — xoa ban ghi. Log quet the tho KHONG bi xoa, phan tich lai se sinh lai ngay do."""
    row = await _attendance_or_404(db, attendance_id)
    await payroll_svc.ensure_period_open(db, period_of(row.date), "xóa chấm công")
    await audit.log(
        db, actor=user, action="attendance.delete", entity="attendance", entity_id=row.id,
        summary=f"Xóa chấm công {row.date} của #{row.user_id}",
        level="warning",
        payload={
            "date": str(row.date),
            "check_in": str(row.check_in),
            "check_out": str(row.check_out),
            "status": row.status,
            "work_days": row.work_days,
        },
    )
    await db.delete(row)
    return Ok(message=f"Đã xóa chấm công ngày {row.date}.")


@attendance.post("/analyze")
async def analyze(
    db: Db,
    user: RequireAdmin,
    user_id: int | None = None,
    day: date | None = None,
    period: str | None = None,
) -> dict:
    """F-13-05, F-13-09 — phan tich lai tu log tho. Log tho la nguon su that."""
    if user_id and day:
        await att_svc.analyze_day(db, user_id=user_id, day=day, keep_explained=False)
        return {"ok": True, "message": f"Đã phân tích lại ngày {day} cho #{user_id}."}
    n = await att_svc.analyze_period(db, period=period or period_of())
    return {"ok": True, "message": f"Đã phân tích lại {n} ngày công."}


# ================================================================== giai trinh

explanations = CommitRouter(prefix="/explanations")


@explanations.get("", response_model=list[ExplanationOut])
async def list_explanations(
    db: Db,
    user: Me,
    status_filter: str | None = Query(default=None, alias="status"),
    kind: str | None = None,
    period: str | None = None,
) -> list[ExplanationOut]:
    """F-13-20 — filter theo trang thai + loai vi pham."""
    q = (
        select(Explanation, User.full_name)
        .join(User, User.id == Explanation.user_id)
        .order_by(Explanation.id.desc())
    )
    if status_filter:
        q = q.where(Explanation.status == status_filter)
    if kind:
        q = q.where(Explanation.kind == kind)
    if period:
        q = q.where(Explanation.period == period)
    if not at_least(user, "leader"):
        q = q.where(Explanation.user_id == user.id)
    rows = (await db.execute(q)).all()
    return [
        ExplanationOut(
            **{c.name: getattr(e, c.name) for c in Explanation.__table__.columns},
            user_name=name,
        )
        for e, name in rows
    ]


@explanations.get("/quota", response_model=ExplanationQuotaOut)
async def my_quota(db: Db, user: Me, period: str | None = None) -> ExplanationQuotaOut:
    """F-13-10 — 4 stat card: con bao nhieu luot, phep nam con bao nhieu."""
    period = period or period_of()
    quota = user.explanation_quota or await config_store.get_int(db, "explanation_quota", 3)
    used = await att_svc.quota_used(db, user.id, period)
    leave_quota = user.annual_leave_quota or await config_store.get_float(
        db, "annual_leave_quota", 12
    )
    month_cap = await config_store.get_float(db, "monthly_leave_cap", 1)
    pending = (
        await db.execute(
            select(func.count(Explanation.id)).where(
                Explanation.user_id == user.id, Explanation.status == "pending"
            )
        )
    ).scalar_one()
    return ExplanationQuotaOut(
        period=period,
        explanation_quota=quota,
        explanation_used=used,
        explanation_left=max(0, quota - used),
        annual_leave_quota=leave_quota,
        annual_leave_used=await att_svc.leave_used(db, user.id, today_local().year),
        monthly_leave_cap=month_cap,
        monthly_leave_used=await att_svc.leave_used_month(db, user.id, period),
        pending_count=int(pending or 0),
    )


@explanations.post("", response_model=ExplanationOut, status_code=201)
async def create_explanation(
    db: Db, user: Me, payload: ExplanationIn, tasks: BackgroundTasks
) -> ExplanationOut:
    """F-13-11..17 — bon loai don, co han muc thang va han muc phep nam."""
    period = period_of(payload.target_date)
    quota = user.explanation_quota or await config_store.get_int(db, "explanation_quota", 3)
    used = await att_svc.quota_used(db, user.id, period)
    gate = gates.check_explanation_quota(used, quota)
    if not gate.allowed:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": gate.code, "message": gate.message, **(gate.detail or {})},
        )

    portion = payload.leave_portion
    if payload.kind == "leave":
        if portion is None:
            portion = 1.0 if payload.leave_slot in (None, "full") else 0.5
        leave_quota = user.annual_leave_quota or await config_store.get_float(
            db, "annual_leave_quota", 12
        )
        month_cap = await config_store.get_float(db, "monthly_leave_cap", 1)
        leave_gate = gates.check_annual_leave(
            used_year=await att_svc.leave_used(db, user.id, payload.target_date.year),
            quota_year=leave_quota,
            used_month=await att_svc.leave_used_month(db, user.id, period),
            cap_month=month_cap,
            requesting=portion,
        )
        if not leave_gate.allowed:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"code": leave_gate.code, "message": leave_gate.message},
            )
    if payload.kind in ("forgot_checkin", "forgot_checkout") and payload.proposed_time is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Đơn quên quẹt thẻ phải nhập giờ đề xuất bổ sung.",
        )

    row = Explanation(
        user_id=user.id,
        kind=payload.kind,
        target_date=payload.target_date,
        to_date=payload.to_date,
        period=period,
        proposed_time=payload.proposed_time,
        leave_portion=portion,
        leave_slot=payload.leave_slot,
        reason=payload.reason,
    )
    db.add(row)
    await db.flush()
    await audit.log(
        db, actor=user, action="explanation.create", entity="explanation", entity_id=row.id,
        summary=f"Gửi đơn {payload.kind} ngày {payload.target_date}",
    )
    tasks.add_task(
        notify.announce_request,
        "Đơn giải trình / nghỉ phép mới",
        user.full_name,
        f"{EXPLANATION_LABEL.get(payload.kind, payload.kind)} ngày "
        f"{payload.target_date:%d/%m/%Y}",
    )
    return ExplanationOut(
        **{c.name: getattr(row, c.name) for c in Explanation.__table__.columns},
        user_name=user.full_name,
    )


@explanations.post("/{expl_id}/review", response_model=ExplanationOut)
async def review_explanation(
    db: Db, user: RequireManager, expl_id: int, payload: ReviewIn
) -> ExplanationOut:
    """F-13-19 — duyet thi tu sua cong, xoa phat, tinh lai gio TRONG MOT transaction.
    F-13-16 — tu choi thi hoan lai luot."""
    row = (
        await db.execute(select(Explanation).where(Explanation.id == expl_id))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Đơn không tồn tại.")
    if row.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Đơn đã được xử lý.")

    if payload.approve:
        await att_svc.approve_explanation(db, expl=row, approver=user, note=payload.note)
        summary = f"Duyệt đơn {row.kind} ngày {row.target_date}"
    else:
        if not (payload.note or "").strip():
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Từ chối đơn phải ghi lý do."
            )
        await att_svc.reject_explanation(db, expl=row, approver=user, note=payload.note)
        summary = f"Từ chối đơn {row.kind} (đã hoàn lượt)"

    await audit.log(
        db, actor=user, action="explanation.review", entity="explanation", entity_id=row.id,
        summary=summary,
    )
    await notify.notify_review(
        db,
        user_id=row.user_id,
        actor=user,
        what=f"Đơn {EXPLANATION_LABEL.get(row.kind, row.kind).lower()} ngày {row.target_date:%d/%m}",
        approved=payload.approve,
        note=payload.note,
        href="/cham-cong?tab=explanations",
    )
    await db.flush()
    return ExplanationOut(
        **{c.name: getattr(row, c.name) for c in Explanation.__table__.columns}
    )


# ================================================================== bang luong

payroll = CommitRouter(prefix="/payroll")


@payroll.get("/runs", response_model=list[PayrollRunOut])
async def list_runs(db: Db, user: RequireManager) -> list[PayrollRunOut]:
    rows = list(
        (await db.execute(select(PayrollRun).order_by(PayrollRun.period.desc()))).scalars()
    )
    return [
        PayrollRunOut(
            **{c.name: getattr(r, c.name) for c in PayrollRun.__table__.columns}, items=[]
        )
        for r in rows
    ]


# Khai bao TRUOC "/{period}", neu khong "standard-hours" bi hieu la mot period.
@payroll.get("/standard-hours", response_model=StandardHoursOut)
async def get_standard_hours(
    db: Db, user: RequireManager, month: str | None = None
) -> StandardHoursOut:
    """F-G-07 — gio cong chuan cua thang (dat rieng, hoac mac dinh dang dung)."""
    period = month or period_of()
    parse_period(period)
    return StandardHoursOut(**await payroll_svc.standard_for(db, period))


@payroll.put("/standard-hours", response_model=StandardHoursOut)
async def set_standard_hours(
    db: Db, user: RequireAdmin, payload: StandardHoursIn, month: str | None = None
) -> StandardHoursOut:
    """F-G-07 — dat gio cong chuan rieng cho thang. Thang da tra luong thi khoa."""
    period = month or period_of()
    parse_period(period)
    await payroll_svc.ensure_period_open(db, period, "đổi giờ công chuẩn")
    row = await db.get(StandardHours, period)
    if row is None:
        row = StandardHours(period=period, work_days=payload.work_days)
        db.add(row)
    row.work_days = payload.work_days
    row.hours_per_day = payload.hours_per_day
    row.note = payload.note
    row.updated_by_id = user.id
    await audit.log(
        db, actor=user, action="payroll.standard_hours", entity="standard_hours",
        entity_id=period,
        summary=f"Giờ công chuẩn {period}: {payload.work_days} ngày × {payload.hours_per_day} giờ",
    )
    await db.flush()
    return StandardHoursOut(**await payroll_svc.standard_for(db, period))


@payroll.delete("/standard-hours", response_model=StandardHoursOut)
async def reset_standard_hours(
    db: Db, user: RequireAdmin, month: str | None = None
) -> StandardHoursOut:
    """Bo gio cong chuan rieng, quay ve mac dinh (salary_rules / cau hinh)."""
    period = month or period_of()
    parse_period(period)
    await payroll_svc.ensure_period_open(db, period, "đổi giờ công chuẩn")
    row = await db.get(StandardHours, period)
    if row is not None:
        await db.delete(row)
        await audit.log(
            db, actor=user, action="payroll.standard_hours", entity="standard_hours",
            entity_id=period, summary=f"Bỏ giờ công chuẩn riêng của {period}",
        )
        await db.flush()
    return StandardHoursOut(**await payroll_svc.standard_for(db, period))


@payroll.get("/{period}", response_model=PayrollRunOut)
async def get_run(db: Db, user: RequireManager, period: str) -> PayrollRunOut:
    run = (
        await db.execute(select(PayrollRun).where(PayrollRun.period == period))
    ).scalar_one_or_none()
    if run is None:
        # "Thang nay chua tinh luong" la TRANG THAI BINH THUONG, khong phai loi.
        # Tra 404 se lam console cua UI day loi do va lam nhieu log that.
        # id=0 la dau hieu bang chua ton tai — frontend hien huong dan bam Tinh luong.
        return PayrollRunOut(
            id=0,
            period=period,
            status="draft",
            total_amount=0,
            headcount=0,
            run_by_id=None,
            locked_at=None,
            created_at=now_utc(),
            items=[],
        )
    rows = (
        await db.execute(
            select(PayrollItem, User.full_name, User.employee_code, Team.name)
            .join(User, User.id == PayrollItem.user_id)
            .outerjoin(Team, Team.id == User.team_id)
            .where(PayrollItem.run_id == run.id)
            .order_by(PayrollItem.total.desc())
        )
    ).all()
    return PayrollRunOut(
        **{c.name: getattr(run, c.name) for c in PayrollRun.__table__.columns},
        items=[
            PayrollItemOut(
                **{c.name: getattr(it, c.name) for c in PayrollItem.__table__.columns},
                user_name=name,
                employee_code=code,
                team_name=team,
            )
            for it, name, code, team in rows
        ],
    )


@payroll.post("/compute", response_model=PayrollRunOut)
async def compute(
    db: Db, user: RequireAdmin, period: str | None = None, user_id: int | None = None
) -> PayrollRunOut:
    """F-13-06 — "Dong bo Luong Thang". GIU NGUYEN luong co ban da set.

    Co user_id: chi tinh lai dong cua nguoi do (F-G-06), dong nguoi khac giu nguyen.
    Chay lai cung mot thang khong nhan doi dong nao (xem luat o services/payroll.py).
    """
    target: User | None = None
    if user_id is not None:
        target = await db.get(User, user_id)
        if target is None or not target.is_active:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, detail="Nhân sự không tồn tại hoặc đã nghỉ."
            )
    run = await payroll_svc.compute(
        db, period=period, actor=user, user_ids=[user_id] if user_id is not None else None
    )
    await db.flush()
    summary = (
        f"Tính lại lương {run.period} cho {target.full_name}"
        if target is not None
        else f"Tính lương {run.period}: {run.headcount} người, tổng {run.total_amount:,.0f}đ"
    )
    await audit.log(
        db, actor=user, action="payroll.compute", entity="payroll", entity_id=run.id,
        summary=summary,
    )
    return await get_run(db, user, run.period)


@payroll.patch("/items/{item_id}", response_model=PayrollItemOut)
async def adjust_item(
    db: Db, user: RequireAdmin, item_id: int, payload: PayrollAdjustIn
) -> PayrollItemOut:
    """Nhap tam ung / ho tro / thuong tay. Tong tu tinh lai."""
    item = (
        await db.execute(select(PayrollItem).where(PayrollItem.id == item_id))
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Dòng lương không tồn tại.")
    run = (
        await db.execute(select(PayrollRun).where(PayrollRun.id == item.run_id))
    ).scalar_one()
    if run.status == "paid":
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Bảng lương đã trả, phải mở khóa trước khi sửa."
        )
    await payroll_svc.adjust_item(
        db, item=item, advance=payload.advance, support=payload.support, bonus=payload.bonus
    )
    await audit.log(
        db, actor=user, action="payroll.adjust", entity="payroll_item", entity_id=item.id,
        summary=f"Sửa dòng lương #{item.user_id}: {item.total:,.0f}đ",
        payload=payload.model_dump(exclude_none=True),
    )
    await db.flush()
    return PayrollItemOut(
        **{c.name: getattr(item, c.name) for c in PayrollItem.__table__.columns}
    )


@payroll.delete("/items/{item_id}", response_model=Ok)
async def delete_item(db: Db, user: RequireAdmin, item_id: int) -> Ok:
    """F-G-06 — xoa dong luong (vd nguoi nghi giua thang). Chi khi bang luong con Nhap."""
    item = await db.get(PayrollItem, item_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Dòng lương không tồn tại.")
    who = await db.get(User, item.user_id)
    name = who.full_name if who else f"#{item.user_id}"
    amount = float(item.total)
    run = await payroll_svc.delete_item(db, item=item)
    await audit.log(
        db, actor=user, action="payroll.delete_item", entity="payroll_item", entity_id=item_id,
        summary=f"Xóa dòng lương {run.period} của {name} ({amount:,.0f}đ)",
        level="warning",
    )
    return Ok(message=f"Đã xóa dòng lương của {name}.")


@payroll.post("/{period}/status", response_model=Ok)
async def set_status(
    db: Db, user: RequireAdmin, period: str, payload: PayrollStatusIn
) -> Ok:
    """F-13-25 — 3 trang thai Draft / Approved / Paid."""
    run = (
        await db.execute(select(PayrollRun).where(PayrollRun.period == period))
    ).scalar_one_or_none()
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Bảng lương không tồn tại.")
    old = run.status
    await payroll_svc.set_status(db, run=run, to=payload.status, actor=user)
    await audit.log(
        db, actor=user, action="payroll.status", entity="payroll", entity_id=run.id,
        summary=f"Bảng lương {period}: {old} → {payload.status}",
        level="warning" if payload.status == "paid" else "info",
    )
    return Ok(message=f"Bảng lương {period} chuyển sang '{payload.status}'.")


# ================================================================== rule luong

rules = CommitRouter(prefix="/salary-rules")


@rules.get("", response_model=list[SalaryRuleOut])
async def list_rules(db: Db, user: RequireAdmin) -> list[SalaryRuleOut]:
    rows = list(
        (
            await db.execute(
                select(SalaryRule).order_by(SalaryRule.effective_from.desc(), SalaryRule.id.desc())
            )
        ).scalars()
    )
    return [SalaryRuleOut.model_validate(r) for r in rows]


@rules.post("", response_model=SalaryRuleOut, status_code=201)
async def create_rule(db: Db, user: RequireAdmin, payload: SalaryRuleIn) -> SalaryRuleOut:
    """Them cong thuc luong moi.

    KHONG sua rule cu: thang da chay giu ban rule trong payroll_items.breakdown,
    nhung de truy nguoc thi nen tao rule moi co effective_from, khong ghi de.
    """
    row = SalaryRule(**payload.model_dump())
    db.add(row)
    await db.flush()
    await audit.log(
        db, actor=user, action="salary_rule.create", entity="salary_rule", entity_id=row.id,
        summary=f"Thêm công thức lương '{row.name}' hiệu lực {row.effective_from}",
    )
    return SalaryRuleOut.model_validate(row)


router.include_router(attendance)
router.include_router(explanations)
router.include_router(payroll)
router.include_router(rules)
