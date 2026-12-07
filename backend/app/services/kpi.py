"""KPI traffic (Module 12).

He so quy traffic ra tien lay theo DUNG THU TU UU TIEN NAY — doi thu tu la doi
tien that cua nhan vien:
  1. he so da duyet trong dang ky KPI thang do (kpi_registrations.coefficient)
  2. he so rieng cua nhan vien (users.traffic_coefficient)
  3. he so chung cua cong ty (settings.traffic_rate)
Ly do: muc da duyet cho mot thang la cam ket hai ben, khong duoc de cau hinh
chung sua sau do lam lech lai thang da duyet.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import now_utc, period_of
from app.models import KpiRegistration, Team, User
from app.services import config_store
from app.services.traffic import get_user_monthly_traffic


async def resolve_coefficient(
    db: AsyncSession, user: User, reg: KpiRegistration | None, company_rate: float | None = None
) -> float:
    if reg is not None and reg.coefficient:
        return float(reg.coefficient)
    if user.traffic_coefficient:
        return float(user.traffic_coefficient)
    if company_rate is None:
        company_rate = await config_store.get_float(db, "traffic_rate", 30.0)
    return float(company_rate)


async def rows(
    db: AsyncSession,
    *,
    period: str | None = None,
    user_ids: list[int] | None = None,
    team_id: int | None = None,
) -> list[dict]:
    """Bang KPI cho UI. Dung dung bo field cua KpiRow o frontend."""
    period = period or period_of()
    company_rate = await config_store.get_float(db, "traffic_rate", 30.0)

    q = (
        select(User, Team.name.label("team_name"))
        .outerjoin(Team, Team.id == User.team_id)
        .where(User.is_active.is_(True))
    )
    if user_ids is not None:
        q = q.where(User.id.in_(user_ids))
    if team_id:
        q = q.where(User.team_id == team_id)
    people = (await db.execute(q)).all()
    ids = [u.id for u, _ in people]
    if not ids:
        return []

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
    traffic = await get_user_monthly_traffic(db, period, ids)

    out = []
    for user, team_name in people:
        reg = regs.get(user.id)
        coef = await resolve_coefficient(db, user, reg, company_rate)
        got = traffic.get(user.id, 0)
        if reg is not None and reg.status == "approved" and reg.approved_target_traffic:
            target = int(reg.approved_target_traffic)
        elif reg is not None and reg.target_traffic:
            target = int(reg.target_traffic)
        else:
            target = int(user.monthly_traffic_target or 0)
        out.append(
            {
                "employee_id": user.id,
                "employee_name": user.full_name,
                "team_name": team_name,
                "traffic": got,
                "target": target,
                "coefficient": coef,
                "salary": round(got * coef, 2),
                "achieved_pct": round(got / target * 100, 1) if target else 0.0,
                "kpi_status": kpi_state(reg, got, target),
                "rank": 0,
            }
        )

    out.sort(key=lambda r: r["traffic"], reverse=True)
    for i, r in enumerate(out, start=1):
        r["rank"] = i
    return out


def kpi_state(reg: KpiRegistration | None, traffic: int, target: int) -> str:
    """Bon trang thai hien tren UI (F-12-04)."""
    if reg is None:
        return "not_registered"
    if reg.status == "pending":
        return "waiting_approval"
    if reg.status == "rejected":
        return "rejected"
    if target and traffic >= target:
        return "completed"
    return "in_progress"


async def register(
    db: AsyncSession,
    *,
    user_id: int,
    period: str,
    target_traffic: int,
    desired_base_salary: float = 0,
    commitment: str | None = None,
    note: str | None = None,
) -> KpiRegistration:
    """Dang ky KPI thang. Dang ky lai cung thang thi SUA dong cu, khong tao dong moi.

    Dang ky da duyet thi khong cho tu sua — phai admin mo lai.
    """
    row = (
        await db.execute(
            select(KpiRegistration).where(
                KpiRegistration.user_id == user_id, KpiRegistration.period == period
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = KpiRegistration(user_id=user_id, period=period)
        db.add(row)
    row.target_traffic = target_traffic
    row.desired_base_salary = desired_base_salary
    row.commitment = commitment
    row.note = note
    if row.status != "approved":
        row.status = "pending"
    return row


async def approve(
    db: AsyncSession,
    *,
    reg: KpiRegistration,
    approver: User,
    approved_target_traffic: int | None = None,
    approved_base_salary: float | None = None,
    coefficient: float | None = None,
    apply_to_user_profile: bool = False,
    feedback: str | None = None,
) -> KpiRegistration:
    """Duyet CO SUA (F-12-08). Muc duyet co the khac muc de xuat; luu ca hai.

    apply_to_user_profile=True thi day luong duyet vao ho so (F-12-09) — day la
    LAN DUY NHAT contract_base_salary bi ghi, va phai do admin bam, khong tu dong.
    """
    reg.status = "approved"
    reg.approved_by_id = approver.id
    reg.approved_at = now_utc()
    reg.approved_target_traffic = approved_target_traffic or reg.target_traffic
    reg.approved_base_salary = (
        approved_base_salary if approved_base_salary is not None else reg.desired_base_salary
    )
    if coefficient is not None:
        reg.coefficient = coefficient
    reg.apply_to_user_profile = apply_to_user_profile
    reg.admin_feedback = feedback

    if apply_to_user_profile and reg.approved_base_salary:
        user = (await db.execute(select(User).where(User.id == reg.user_id))).scalar_one()
        user.contract_base_salary = reg.approved_base_salary
        user.monthly_traffic_target = reg.approved_target_traffic or 0
    return reg


async def reject(
    db: AsyncSession, *, reg: KpiRegistration, approver: User, feedback: str
) -> KpiRegistration:
    reg.status = "rejected"
    reg.approved_by_id = approver.id
    reg.approved_at = now_utc()
    reg.admin_feedback = feedback
    return reg
