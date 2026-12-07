"""Cham cong, giai trinh, bang luong (Module 13).

LUAT TINH LUONG (services/payroll.py):
  1. Chay lai cung mot thang phai ra cung ket qua va khong nhan doi dong nao.
  2. KHONG BAO GIO ghi de users.contract_base_salary — payroll chi DOC cot do.
     "Dong bo luong thang" giu nguyen luong co ban da set (F-13-06).
  3. Thang da chot (status=paid) thi khong tinh lai; muon sua phai mo khoa, co ghi log.
  4. Log quet the tho (attendance_logs) la NGUON SU THAT — bang cong sinh lai duoc
     tu no bat ky luc nao (F-13-09).
"""

from __future__ import annotations

from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UtcDateTime

ATT_STATUS = ("present", "late", "absent", "leave", "half_day", "holiday")
EXPLAIN_KIND = ("late", "forgot_checkin", "forgot_checkout", "leave")
PAYROLL_STATUS = ("draft", "approved", "paid")


class AttendanceLog(Base):
    """Log quet the THO do may cham cong day len (F-13-07). Chi ghi them.

    Khong sua, khong xoa. Bang cong (attendances) la KET QUA phan tich tu day,
    nen phan tich lai luc nao cung duoc (F-13-09).
    """

    __tablename__ = "attendance_logs"
    __table_args__ = (
        Index("ix_attlog_user_time", "user_id", "punched_at"),
        UniqueConstraint("employee_code", "punched_at", name="code_time"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_code: Mapped[str] = mapped_column(String(40), nullable=False)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    punched_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)
    device: Mapped[str | None] = mapped_column(String(60), nullable=True)
    raw: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)


class Attendance(Base, TimestampMixin):
    """Mot ngay cong cua mot nguoi. Khoa (user_id, date) chong cham cong trung."""

    __tablename__ = "attendances"
    __table_args__ = (
        UniqueConstraint("user_id", "date", name="user_date"),
        CheckConstraint(f"status IN {ATT_STATUS}", name="status_valid"),
        Index("ix_att_date", "date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    check_in: Mapped[time | None] = mapped_column(Time, nullable=True)
    check_out: Mapped[time | None] = mapped_column(Time, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="present", nullable=False)
    work_hours: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    late_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    early_leave_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Ngay cong quy doi: 1.0 du ngay, 0.5 nua ngay. Dung de tinh luong co ban theo ty le.
    work_days: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # manual | device | explained — "explained" la ngay da duoc duyet giai trinh.
    source: Mapped[str] = mapped_column(String(16), default="manual", nullable=False)


class Explanation(Base, TimestampMixin):
    """Don giai trinh vi pham (F-13-10..20). Bon loai, moi loai mot he qua khac nhau.

    Han muc: moi nguoi chi duoc N don/thang (F-13-15). TU CHOI THI HOAN LAI LUOT
    (F-13-16) — khong hoan la nhan vien bi mat luot vi quyet dinh cua nguoi khac.
    """

    __tablename__ = "explanations"
    __table_args__ = (
        CheckConstraint(f"kind IN {EXPLAIN_KIND}", name="kind_valid"),
        Index("ix_expl_user_period", "user_id", "period"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    # Ngay bi vi pham / ngay xin nghi.
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    to_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    # Gio quet the de xuat bo sung, chi dung cho forgot_* (F-13-13).
    proposed_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    # Nghi theo moc: 0.5 sang / 0.5 chieu / 1.0 ca ngay (F-13-12).
    leave_portion: Mapped[float | None] = mapped_column(Float, nullable=True)
    leave_slot: Mapped[str | None] = mapped_column(String(12), nullable=True)
    # BAT BUOC (F-13-14).
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False, index=True)
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # True khi don nay da tru vao han muc thang. Tu choi -> dat False de hoan luot.
    consumed_quota: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SalaryRule(Base, TimestampMixin):
    """Cong thuc luong doi duoc theo thoi gian, khong hardcode trong code.

    Thang da chay giu lai ban rule da dung trong payroll_items.breakdown, nen
    sua rule ve sau khong lam lech lai bang luong cu.
    """

    __tablename__ = "salary_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # Ap dung cho role nao; NULL = moi nguoi.
    role: Mapped[str | None] = mapped_column(String(20), nullable=True)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    # VND tren 1 session GA4 (dung khi nhan vien khong co he so rieng).
    traffic_rate: Mapped[float] = mapped_column(Float, default=30.0, nullable=False)
    post_rate: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    target_bonus: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    # Phat di tre tinh theo LAN, khong theo phut (F-13-24: 50.000d x so lan tre).
    late_penalty_per_time: Mapped[float] = mapped_column(
        Numeric(14, 2), default=50000, nullable=False
    )
    # Tran tien traffic moi nguoi moi thang; 0 = khong gioi han.
    traffic_cap: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    # So ngay cong chuan thang, de tinh luong co ban theo ty le gio (F-13-22).
    standard_work_days: Mapped[float] = mapped_column(Float, default=26.0, nullable=False)
    standard_hours_per_day: Mapped[float] = mapped_column(Float, default=8.0, nullable=False)
    # Gio vao chuan, qua gio nay la tre.
    shift_start: Mapped[time | None] = mapped_column(Time, nullable=True)
    shift_end: Mapped[time | None] = mapped_column(Time, nullable=True)
    late_grace_minutes: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    extra: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class StandardHours(Base, TimestampMixin):
    """Gio cong chuan RIENG cua mot thang (F-G-07).

    Thang co le / Tet thi so ngay cong chuan khac thang thuong. Co dong o day thi
    payroll dung no; khong co thi roi ve salary_rules nhu cu.
    """

    __tablename__ = "standard_hours"

    period: Mapped[str] = mapped_column(String(7), primary_key=True)
    work_days: Mapped[float] = mapped_column(Float, nullable=False)
    hours_per_day: Mapped[float] = mapped_column(Float, default=8.0, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class PayrollRun(Base, TimestampMixin):
    """Mot lan chay bang luong cho mot thang. Chay lai ghi de dong cua chinh no."""

    __tablename__ = "payroll_runs"
    __table_args__ = (
        UniqueConstraint("period", name="period"),
        CheckConstraint(f"status IN {PAYROLL_STATUS}", name="status_valid"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="draft", nullable=False)
    total_amount: Mapped[float] = mapped_column(Numeric(16, 2), default=0, nullable=False)
    headcount: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rule_id: Mapped[int | None] = mapped_column(
        ForeignKey("salary_rules.id", ondelete="SET NULL"), nullable=True
    )
    run_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    locked_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    items = relationship(
        "PayrollItem", cascade="all, delete-orphan", back_populates="run", lazy="noload"
    )


class PayrollItem(Base):
    """Dong luong cua mot nguoi trong mot lan chay.

    breakdown giu nguyen cach tinh (rule da dung, tung so hang) de 3 thang sau
    con giai thich duoc cho nhan vien tai sao ra con so do.
    """

    __tablename__ = "payroll_items"
    __table_args__ = (UniqueConstraint("run_id", "user_id", name="run_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("payroll_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Luong hop dong (doc tu users, khong ghi lai).
    contract_salary: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    # Luong co ban thuc nhan sau khi theo ty le ngay cong.
    base_salary: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    position_allowance: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    traffic_sessions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    traffic_amount: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    posts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    posts_amount: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    bonus: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    penalty: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    # Tam ung va ho tro — nhap tay, khong tinh tu dong.
    advance: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    support: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    total: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    work_days: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    late_times: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    late_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    breakdown: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    computed_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)

    run = relationship("PayrollRun", back_populates="items", lazy="noload")
