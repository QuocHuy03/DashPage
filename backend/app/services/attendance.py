"""Cham cong (Module 13 tab 13.1-13.3).

NGUON SU THAT la attendance_logs (log quet the tho). Bang attendances chi la
KET QUA phan tich — sinh lai duoc bat ky luc nao tu log (F-13-09). Nen khong
bao gio sua tay attendances roi coi do la du lieu goc; sua thi sua qua don
giai trinh de con dau vet.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import TZ, as_utc, local_day_bounds, now_utc, parse_period
from app.models import Attendance, AttendanceLog, Explanation, StandardHours, User
from app.services import config_store


def _parse_hhmm(raw: str | None, default: time) -> time:
    if not raw:
        return default
    try:
        hh, mm = raw.strip().split(":")[:2]
        return time(int(hh), int(mm))
    except (ValueError, AttributeError):
        return default


async def shift_config(db: AsyncSession) -> dict:
    return {
        "start": _parse_hhmm(await config_store.get(db, "shift_start"), time(8, 30)),
        "end": _parse_hhmm(await config_store.get(db, "shift_end"), time(17, 30)),
        "grace": await config_store.get_int(db, "late_grace_minutes", 5),
        "hours": await config_store.get_float(db, "standard_hours_per_day", 8.0),
    }


async def hours_per_day(db: AsyncSession, day: date, cfg: dict) -> float:
    """So gio cong chuan cua ngay: thang co dat rieng (F-G-07) thi dung, khong thi cau hinh."""
    row = await db.get(StandardHours, f"{day.year:04d}-{day.month:02d}")
    return float(row.hours_per_day) if row is not None else float(cfg["hours"])


def apply_times(row: Attendance, cfg: dict) -> Attendance:
    """Tinh lai gio lam / phut tre / ve som tu gio vao-ra dang co tren row.

    Dung cho cham cong tay va sua ban ghi (F-G-08), cung quy tac voi analyze_day.
    Khong dong vao status / work_days — admin nhap tay hai cot do.
    """
    start = cfg["start"].hour * 60 + cfg["start"].minute
    end = cfg["end"].hour * 60 + cfg["end"].minute
    cin = row.check_in.hour * 60 + row.check_in.minute if row.check_in else None
    cout = row.check_out.hour * 60 + row.check_out.minute if row.check_out else None

    row.late_minutes = max(0, cin - start - int(cfg["grace"])) if cin is not None else 0
    row.early_leave_minutes = max(0, end - cout) if cout is not None else 0
    row.work_hours = (
        round(max(0, cout - cin) / 60, 2) if cin is not None and cout is not None else 0.0
    )
    return row


async def analyze_day(
    db: AsyncSession, *, user_id: int, day: date, keep_explained: bool = True
) -> Attendance:
    """Sinh lai mot ngay cong tu log quet the (F-13-05, F-13-09).

    Quy tac: lan quet SOM NHAT la gio vao, MUON NHAT la gio ra. Chi quet mot lan
    thi coi nhu thieu gio ra — khong doan, de nhan vien giai trinh.
    """
    cfg = await shift_config(db)
    day_start, day_end = local_day_bounds(day)

    punches = list(
        (
            await db.execute(
                select(AttendanceLog.punched_at)
                .where(
                    AttendanceLog.user_id == user_id,
                    AttendanceLog.punched_at >= day_start,
                    AttendanceLog.punched_at < day_end,
                )
                .order_by(AttendanceLog.punched_at)
            )
        ).scalars()
    )

    row = (
        await db.execute(
            select(Attendance).where(Attendance.user_id == user_id, Attendance.date == day)
        )
    ).scalar_one_or_none()
    if row is None:
        row = Attendance(user_id=user_id, date=day)
        db.add(row)

    # Ngay da duoc duyet giai trinh thi khong de job ghi de ket qua da duyet.
    if keep_explained and row.source == "explained":
        return row

    if not punches:
        row.check_in = None
        row.check_out = None
        row.status = "absent"
        row.work_hours = 0
        row.work_days = 0
        row.late_minutes = 0
        row.early_leave_minutes = 0
        row.source = "device"
        return row

    first = as_utc(punches[0]).astimezone(TZ)
    last = as_utc(punches[-1]).astimezone(TZ)
    row.check_in = first.time()
    row.check_out = last.time() if len(punches) > 1 else None

    shift_start = datetime.combine(day, cfg["start"], tzinfo=TZ)
    shift_end = datetime.combine(day, cfg["end"], tzinfo=TZ)

    late = max(0, int((first - shift_start).total_seconds() // 60) - int(cfg["grace"]))
    row.late_minutes = late
    row.early_leave_minutes = (
        max(0, int((shift_end - last).total_seconds() // 60)) if len(punches) > 1 else 0
    )

    if len(punches) > 1:
        hours = max(0.0, (last - first).total_seconds() / 3600)
    else:
        hours = 0.0
    row.work_hours = round(hours, 2)
    standard = await hours_per_day(db, day, cfg)
    row.work_days = round(min(1.0, hours / standard), 2) if standard else 0.0
    row.status = "late" if late > 0 else "present"
    row.source = "device"
    return row


async def analyze_period(db: AsyncSession, *, period: str, user_ids: list[int] | None = None) -> int:
    """Phan tich lai ca thang (F-X2-07). Chay lai an toan."""
    start, end = parse_period(period)
    win_start, _ = local_day_bounds(start)
    _, win_end = local_day_bounds(end - timedelta(days=1))
    q = select(AttendanceLog.user_id).where(
        AttendanceLog.punched_at >= win_start,
        AttendanceLog.punched_at < win_end,
        AttendanceLog.user_id.is_not(None),
    )
    if user_ids is not None:
        q = q.where(AttendanceLog.user_id.in_(user_ids))
    ids = sorted(set((await db.execute(q)).scalars()))
    count = 0
    for uid in ids:
        d = start
        while d < end:
            await analyze_day(db, user_id=uid, day=d)
            d += timedelta(days=1)
            count += 1
    return count


async def ingest_logs(db: AsyncSession, rows: list[dict]) -> dict:
    """May cham cong day log tho len (F-13-07). Bo qua dong trung.

    Khong raise khi trung: may cham cong hay gui lai ca lo, chan bang khoa
    (employee_code, punched_at) va dem so dong moi.
    """
    codes = {str(r["employee_code"]) for r in rows if r.get("employee_code")}
    users = {
        code: uid
        for code, uid in (
            await db.execute(
                select(User.employee_code, User.id).where(User.employee_code.in_(codes))
            )
        ).all()
    }
    inserted = 0
    skipped = 0
    now = now_utc()
    for r in rows:
        code = str(r.get("employee_code") or "").strip()
        punched = r.get("punched_at")
        if not code or punched is None:
            skipped += 1
            continue
        exists = (
            await db.execute(
                select(AttendanceLog.id).where(
                    AttendanceLog.employee_code == code, AttendanceLog.punched_at == punched
                )
            )
        ).scalar_one_or_none()
        if exists:
            skipped += 1
            continue
        db.add(
            AttendanceLog(
                employee_code=code,
                user_id=users.get(code),
                punched_at=punched,
                device=r.get("device"),
                raw=r.get("raw"),
                created_at=now,
            )
        )
        inserted += 1
    return {"inserted": inserted, "skipped": skipped, "unknown_codes": sorted(codes - set(users))}


# ------------------------------------------------------------------ giai trinh


async def quota_used(db: AsyncSession, user_id: int, period: str) -> int:
    """So don da tru luot trong thang. Don bi tu choi duoc hoan luot (F-13-16)."""
    total = (
        await db.execute(
            select(func.count(Explanation.id)).where(
                Explanation.user_id == user_id,
                Explanation.period == period,
                Explanation.consumed_quota.is_(True),
            )
        )
    ).scalar_one()
    return int(total or 0)


async def leave_used(db: AsyncSession, user_id: int, year: int) -> float:
    rows = (
        await db.execute(
            select(func.coalesce(func.sum(Explanation.leave_portion), 0)).where(
                Explanation.user_id == user_id,
                Explanation.kind == "leave",
                Explanation.status == "approved",
                Explanation.target_date >= date(year, 1, 1),
                Explanation.target_date < date(year + 1, 1, 1),
            )
        )
    ).scalar_one()
    return float(rows or 0)


async def leave_used_month(db: AsyncSession, user_id: int, period: str) -> float:
    start, end = parse_period(period)
    rows = (
        await db.execute(
            select(func.coalesce(func.sum(Explanation.leave_portion), 0)).where(
                Explanation.user_id == user_id,
                Explanation.kind == "leave",
                Explanation.status == "approved",
                Explanation.target_date >= start,
                Explanation.target_date < end,
            )
        )
    ).scalar_one()
    return float(rows or 0)


async def approve_explanation(
    db: AsyncSession, *, expl: Explanation, approver: User, note: str | None = None
) -> Explanation:
    """Duyet don -> TU CAP NHAT CONG, XOA PHAT, TINH LAI GIO trong mot transaction (F-13-19).

    Duyet don ma khong sua bang cong thi nhan vien van bi tru tien — do la bug
    nguoi dung cam nhan duoc ngay, nen hai viec nay phai di cung nhau.
    """
    expl.status = "approved"
    expl.reviewed_by_id = approver.id
    expl.reviewed_at = now_utc()
    expl.review_note = note

    row = (
        await db.execute(
            select(Attendance).where(
                Attendance.user_id == expl.user_id, Attendance.date == expl.target_date
            )
        )
    ).scalar_one_or_none()
    if row is None:
        row = Attendance(user_id=expl.user_id, date=expl.target_date)
        db.add(row)

    cfg = await shift_config(db)
    if expl.kind == "late":
        row.late_minutes = 0
        row.status = "present"
    elif expl.kind == "forgot_checkin":
        row.check_in = expl.proposed_time or cfg["start"]
        row.late_minutes = 0
        row.status = "present"
    elif expl.kind == "forgot_checkout":
        row.check_out = expl.proposed_time or cfg["end"]
        row.early_leave_minutes = 0
        row.status = "present"
    elif expl.kind == "leave":
        portion = float(expl.leave_portion or 1.0)
        row.status = "leave" if portion >= 1.0 else "half_day"
        row.work_days = max(row.work_days or 0.0, portion)
        row.late_minutes = 0

    # Tinh lai gio chuan theo ngay cong da duyet.
    if expl.kind in ("forgot_checkin", "forgot_checkout", "late"):
        row.work_days = 1.0
        row.work_hours = float(cfg["hours"])
    row.source = "explained"
    row.note = f"Giải trình #{expl.id} đã duyệt"
    return expl


async def reject_explanation(
    db: AsyncSession, *, expl: Explanation, approver: User, note: str
) -> Explanation:
    """Tu choi -> HOAN LAI LUOT cho nhan vien (F-13-16)."""
    expl.status = "rejected"
    expl.reviewed_by_id = approver.id
    expl.reviewed_at = now_utc()
    expl.review_note = note
    expl.consumed_quota = False
    return expl


async def summary(db: AsyncSession, *, period: str, user_ids: list[int] | None = None) -> list[dict]:
    """View "Tong hop nhan su" cua bang cham cong (F-13-02)."""
    start, end = parse_period(period)
    q = (
        select(
            Attendance.user_id,
            User.full_name,
            User.employee_code,
            func.coalesce(func.sum(Attendance.work_days), 0),
            func.coalesce(func.sum(Attendance.work_hours), 0),
            func.coalesce(func.sum(Attendance.late_minutes), 0),
            func.count(Attendance.id),
        )
        .join(User, User.id == Attendance.user_id)
        .where(Attendance.date >= start, Attendance.date < end)
        .group_by(Attendance.user_id, User.full_name, User.employee_code)
        .order_by(User.full_name)
    )
    if user_ids is not None:
        q = q.where(Attendance.user_id.in_(user_ids))
    rows = (await db.execute(q)).all()
    return [
        {
            "user_id": uid,
            "user_name": name,
            "employee_code": code,
            "work_days": float(wd or 0),
            "work_hours": float(wh or 0),
            "late_minutes": int(lm or 0),
            "days_recorded": int(cnt or 0),
            "period": period,
        }
        for uid, name, code, wd, wh, lm, cnt in rows
    ]
