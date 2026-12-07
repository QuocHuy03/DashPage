"""Bang luong (Module 13 tab 13.4).

BON LUAT, vi pham mot cai la sai tien that:

1. IDEMPOTENT — chay lai cung mot thang ghi de dung dong cua lan chay do,
   khong nhan doi. Khoa (run_id, user_id) + khoa period tren payroll_runs lo viec do.

2. KHONG GHI DE users.contract_base_salary — payroll chi DOC. "Dong bo luong thang"
   giu nguyen luong co ban da set (F-13-06). Cho duy nhat cot do bi ghi la khi admin
   bam duyet KPI voi apply_to_user_profile (services/kpi.py).

3. THANG DA TRA (status=paid) KHONG TINH LAI. Muon sua phai mo khoa, co ghi log.

4. TRAFFIC LAY TU services.traffic.get_user_monthly_traffic — khong tu SUM lai o day.

CONG THUC (giu nguyen cach tinh cua ban goc, F-13-22..25):
    luong_co_ban = contract_base_salary * (ngay_cong / ngay_cong_chuan)   <= 100% HD
    luong_traffic = ga4_sessions * he_so    (co tran neu rule dat traffic_cap)
    luong_bai     = so_bai_duyet * post_rate
    thuong        = target_bonus khi dat >= 100% chi tieu traffic
    phat          = so_lan_di_tre * late_penalty_per_time
    THUC NHAN     = co_ban + phu_cap_vi_tri + thuong + traffic + bai - phat - ung + ho_tro
"""

from __future__ import annotations

from fastapi import HTTPException, status as http
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import now_utc, parse_period, period_of
from app.models import (
    Attendance,
    KpiRegistration,
    PayrollItem,
    PayrollRun,
    Post,
    SalaryRule,
    StandardHours,
    User,
)
from app.services import config_store, kpi
from app.services.traffic import get_user_monthly_traffic


async def ensure_period_open(db: AsyncSession, period: str, what: str = "sửa") -> None:
    """Luat 3 cho moi thu dan den tien cua thang: thang da tra thi khoa."""
    run = (
        await db.execute(select(PayrollRun).where(PayrollRun.period == period))
    ).scalar_one_or_none()
    if run is not None and run.status == "paid":
        raise HTTPException(
            http.HTTP_409_CONFLICT,
            detail=f"Bảng lương {period} đã trả, phải mở khóa trước khi {what}.",
        )


async def standard_for(
    db: AsyncSession, period: str, rule: SalaryRule | None = None
) -> dict:
    """Gio cong chuan cua thang (F-G-07): dong rieng cua thang > rule > cau hinh."""
    row = await db.get(StandardHours, period)
    if row is not None:
        return {
            "period": period,
            "work_days": float(row.work_days),
            "hours_per_day": float(row.hours_per_day),
            "note": row.note,
            "source": "month",
        }
    if rule is None:
        rule = await pick_rule(db, period)
    if rule is not None:
        return {
            "period": period,
            "work_days": float(rule.standard_work_days),
            "hours_per_day": float(rule.standard_hours_per_day),
            "note": None,
            "source": "rule",
        }
    return {
        "period": period,
        "work_days": await config_store.get_float(db, "standard_work_days", 26),
        "hours_per_day": await config_store.get_float(db, "standard_hours_per_day", 8.0),
        "note": None,
        "source": "config",
    }


def _item_total(item: PayrollItem) -> float:
    return round(
        float(item.base_salary)
        + float(item.position_allowance)
        + float(item.bonus)
        + float(item.traffic_amount)
        + float(item.posts_amount)
        - float(item.penalty)
        - float(item.advance)
        + float(item.support),
        2,
    )


async def refresh_run_totals(db: AsyncSession, run: PayrollRun) -> PayrollRun:
    """Tong va so nguoi cua run lay tu chinh cac dong trong DB."""
    await db.flush()
    total, count = (
        await db.execute(
            select(
                func.coalesce(func.sum(PayrollItem.total), 0), func.count(PayrollItem.id)
            ).where(PayrollItem.run_id == run.id)
        )
    ).one()
    run.total_amount = round(float(total or 0), 2)
    run.headcount = int(count or 0)
    return run


async def pick_rule(db: AsyncSession, period: str, role: str | None = None) -> SalaryRule | None:
    """Rule co hieu luc tai thang do. Uu tien rule rieng cho role."""
    start, _ = parse_period(period)
    q = (
        select(SalaryRule)
        .where(SalaryRule.is_active.is_(True), SalaryRule.effective_from <= start)
        .order_by(SalaryRule.effective_from.desc(), SalaryRule.id.desc())
    )
    rules = list((await db.execute(q)).scalars())
    for r in rules:
        if role and r.role == role:
            return r
    for r in rules:
        if r.role is None:
            return r
    return rules[0] if rules else None


async def compute(
    db: AsyncSession,
    *,
    period: str | None = None,
    actor: User | None = None,
    user_ids: list[int] | None = None,
) -> PayrollRun:
    """Tinh (hoac tinh lai) bang luong mot thang.

    user_ids=None: ca cong ty. Co user_ids: chi tinh lai dong cua nhung nguoi do,
    dong cua nguoi khac giu nguyen (F-G-06).

    Tam ung / ho tro la so nhap tay — tinh lai KHONG xoa chung.
    """
    period = period or period_of()
    start, end = parse_period(period)

    # Luat 3.
    await ensure_period_open(db, period, "tính lại")
    run = (
        await db.execute(select(PayrollRun).where(PayrollRun.period == period))
    ).scalar_one_or_none()
    if run is None:
        run = PayrollRun(period=period, status="draft")
        db.add(run)
        await db.flush()

    rule = await pick_rule(db, period)
    company_rate = await config_store.get_float(db, "traffic_rate", 30.0)
    standard = await standard_for(db, period, rule)
    standard_days = float(standard["work_days"])
    late_penalty = float(
        rule.late_penalty_per_time
        if rule
        else await config_store.get_float(db, "late_penalty_per_time", 50000)
    )
    post_rate = float(rule.post_rate) if rule else 0.0
    target_bonus = float(rule.target_bonus) if rule else 0.0
    traffic_cap = float(rule.traffic_cap) if rule else 0.0

    q = select(User).where(User.is_active.is_(True))
    if user_ids is not None:
        q = q.where(User.id.in_(user_ids))
    people = list((await db.execute(q)).scalars())
    ids = [u.id for u in people]

    # Dong cu trong pham vi tinh lai: giu so nhap tay, roi xoa de ghi lai (luat 1).
    old_q = select(PayrollItem).where(PayrollItem.run_id == run.id)
    if user_ids is not None:
        old_q = old_q.where(PayrollItem.user_id.in_(user_ids))
    old_items = list((await db.execute(old_q)).scalars())
    manual = {
        it.user_id: (float(it.advance or 0), float(it.support or 0)) for it in old_items
    }
    for it in old_items:
        await db.delete(it)
    await db.flush()

    if not ids:
        run.rule_id = rule.id if rule else None
        run.run_by_id = actor.id if actor else None
        return await refresh_run_totals(db, run)

    traffic = await get_user_monthly_traffic(db, period, ids)

    # Ngay cong + so lan di tre, mot cau SQL cho tat ca.
    att_rows = (
        await db.execute(
            select(
                Attendance.user_id,
                func.coalesce(func.sum(Attendance.work_days), 0),
                func.coalesce(func.sum(Attendance.late_minutes), 0),
                # Phat tinh theo SO LAN tre, khong theo so phut (F-13-24).
                func.coalesce(
                    func.sum(case((Attendance.late_minutes > 0, 1), else_=0)), 0
                ),
            )
            .where(
                Attendance.user_id.in_(ids),
                Attendance.date >= start,
                Attendance.date < end,
            )
            .group_by(Attendance.user_id)
        )
    ).all()
    att = {
        uid: {"work_days": float(wd or 0), "late_minutes": int(lm or 0), "late_times": int(lt or 0)}
        for uid, wd, lm, lt in att_rows
    }

    # So bai da duyet/dang trong thang.
    post_rows = (
        await db.execute(
            select(Post.author_id, func.count(Post.id))
            .where(
                Post.author_id.in_(ids),
                Post.status.in_(("approved", "published")),
                Post.created_at >= start,
                Post.created_at < end,
                Post.is_deleted.is_(False),
            )
            .group_by(Post.author_id)
        )
    ).all()
    posts = {uid: int(c or 0) for uid, c in post_rows}

    regs = {
        r.user_id: r
        for r in (
            await db.execute(
                select(KpiRegistration).where(
                    KpiRegistration.period == period, KpiRegistration.user_id.in_(ids)
                )
            )
        ).scalars()
    }

    now = now_utc()
    for user in people:
        a = att.get(user.id, {"work_days": 0.0, "late_minutes": 0, "late_times": 0})
        reg = regs.get(user.id)
        coef = await kpi.resolve_coefficient(db, user, reg, company_rate)

        contract = float(user.contract_base_salary or 0)
        work_days = a["work_days"]
        # Du gio chuan thi 100% hop dong, thieu thi theo ty le (F-13-22).
        ratio = min(1.0, work_days / standard_days) if standard_days else 0.0
        base = round(contract * ratio, 2)

        sessions = traffic.get(user.id, 0)
        traffic_amount = sessions * coef
        if traffic_cap > 0:
            traffic_amount = min(traffic_amount, traffic_cap)
        traffic_amount = round(traffic_amount, 2)

        post_count = posts.get(user.id, 0)
        posts_amount = round(post_count * post_rate, 2)

        target = 0
        if reg is not None:
            target = int(reg.approved_target_traffic or reg.target_traffic or 0)
        if not target:
            target = int(user.monthly_traffic_target or 0)
        bonus = target_bonus if (target and sessions >= target) else 0.0

        penalty = round(a["late_times"] * late_penalty, 2)
        allowance = float(user.position_allowance or 0)
        advance, support = manual.get(user.id, (0.0, 0.0))

        item_total = round(
            base + allowance + bonus + traffic_amount + posts_amount - penalty - advance + support,
            2,
        )

        db.add(
            PayrollItem(
                run_id=run.id,
                user_id=user.id,
                contract_salary=contract,
                base_salary=base,
                position_allowance=allowance,
                traffic_sessions=sessions,
                traffic_amount=traffic_amount,
                posts_count=post_count,
                posts_amount=posts_amount,
                bonus=bonus,
                penalty=penalty,
                advance=advance,
                support=support,
                total=item_total,
                work_days=work_days,
                late_times=a["late_times"],
                late_minutes=a["late_minutes"],
                # Giu nguyen cach tinh de 3 thang sau con giai thich duoc.
                breakdown={
                    "rule_id": rule.id if rule else None,
                    "rule_name": rule.name if rule else "mac dinh",
                    "coefficient": coef,
                    "standard_work_days": standard_days,
                    # month = gio cong chuan rieng cua thang, rule / config = mac dinh.
                    "standard_source": standard["source"],
                    "work_ratio": round(ratio, 4),
                    "traffic_cap": traffic_cap,
                    "post_rate": post_rate,
                    "target_traffic": target,
                    "target_bonus_applied": bool(bonus),
                    "late_penalty_per_time": late_penalty,
                    "formula": (
                        "base*ratio + allowance + bonus + sessions*coef "
                        "+ posts*post_rate - late_times*penalty - advance + support"
                    ),
                },
                computed_at=now,
            )
        )

    run.rule_id = rule.id if rule else None
    run.run_by_id = actor.id if actor else None
    return await refresh_run_totals(db, run)


async def adjust_item(
    db: AsyncSession,
    *,
    item: PayrollItem,
    advance: float | None = None,
    support: float | None = None,
    bonus: float | None = None,
) -> PayrollItem:
    """Sua tay tam ung / ho tro / thuong. Tong tu tinh lai, khong nhap tay tong."""
    if advance is not None:
        item.advance = advance
    if support is not None:
        item.support = support
    if bonus is not None:
        item.bonus = bonus
    item.total = _item_total(item)
    run = (
        await db.execute(select(PayrollRun).where(PayrollRun.id == item.run_id))
    ).scalar_one()
    await refresh_run_totals(db, run)
    return item


async def delete_item(db: AsyncSession, *, item: PayrollItem) -> PayrollRun:
    """Xoa dong luong (F-G-06). Chi khi bang luong con nhap — da chot thi phai mo lai."""
    run = (
        await db.execute(select(PayrollRun).where(PayrollRun.id == item.run_id))
    ).scalar_one()
    if run.status != "draft":
        raise HTTPException(
            http.HTTP_409_CONFLICT,
            detail=f"Bảng lương {run.period} đã chốt, phải mở lại về Nháp trước khi xóa dòng.",
        )
    await db.delete(item)
    return await refresh_run_totals(db, run)


async def set_status(db: AsyncSession, *, run: PayrollRun, to: str, actor: User) -> PayrollRun:
    order = ["draft", "approved", "paid"]
    if to not in order:
        raise HTTPException(http.HTTP_422_UNPROCESSABLE_ENTITY, detail="Trạng thái không hợp lệ.")
    run.status = to
    run.locked_at = now_utc() if to == "paid" else None
    run.run_by_id = actor.id
    return run
