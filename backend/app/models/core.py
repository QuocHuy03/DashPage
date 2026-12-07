"""Nhan su, phan quyen, cau hinh, log. Cac bang nen cua he thong."""

from __future__ import annotations

from datetime import date, datetime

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
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UtcDateTime

ROLES = ("admin", "manager", "leader", "employee", "writer")
POSITIONS = ("Leader", "Phó Lead", "Phó Leader", "Nhân viên", "Writer")


class Team(Base, TimestampMixin):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    # Leader cua team. Tao team truoc, gan leader sau -> khong rang buoc 2 chieu.
    #
    # use_alter=True la BAT BUOC: teams tro toi users va users tro lai teams.
    # SQLite khong kiem thu tu nen bo qua, nhung Postgres se tu choi CREATE TABLE
    # teams khi users chua ton tai. use_alter bao Alembic tao bang truoc roi moi
    # ALTER them khoa ngoai sau — chay dung tren ca hai DB.
    leader_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL", use_alter=True, name="fk_teams_leader_id_users"),
        nullable=True,
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    leader = relationship("User", foreign_keys=[leader_id], post_update=True, lazy="noload")
    members = relationship(
        "User", back_populates="team", foreign_keys="User.team_id", lazy="noload"
    )


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(f"role IN {ROLES}", name="role_valid"),
        Index("ix_users_team_active", "team_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=True)
    employee_code: Mapped[str | None] = mapped_column(String(40), nullable=True, unique=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="employee")
    # Chuc danh hien thi. "Leader"/"Phó Lead" nang quyen employee -> leader (services/rbac.py)
    position: Mapped[str | None] = mapped_column(String(40), nullable=True)
    team_id: Mapped[int | None] = mapped_column(
        ForeignKey("teams.id", ondelete="SET NULL"), nullable=True
    )
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # --- ho so (F-03-07): field trong thi UI hien "Chua cap nhat" ---
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    hometown: Mapped[str | None] = mapped_column(String(160), nullable=True)
    school: Mapped[str | None] = mapped_column(String(200), nullable=True)
    major: Mapped[str | None] = mapped_column(String(160), nullable=True)
    telegram: Mapped[str | None] = mapped_column(String(80), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # F-03-02: bai cua nguoi nay co phai qua duyet khong.
    requires_review: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    joined_at: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    last_login_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)

    # --- luong (payroll CHI DOC cac cot nay, khong bao gio ghi de) ---
    contract_base_salary: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    position_allowance: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    # VND tren 1 session GA4, rieng tung nguoi (F-13-23).
    traffic_coefficient: Mapped[float | None] = mapped_column(Float, nullable=True)
    monthly_traffic_target: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Han muc phep nam va han muc giai trinh (F-13-17, F-13-15), NULL = dung mac dinh cong ty.
    annual_leave_quota: Mapped[float | None] = mapped_column(Float, nullable=True)
    explanation_quota: Mapped[int | None] = mapped_column(Integer, nullable=True)

    team = relationship("Team", back_populates="members", foreign_keys=[team_id], lazy="noload")


class ApiKey(Base, TimestampMixin):
    """Key cho may goi may (cron ngoai, may cham cong). CHI luu hash, khong luu ban go."""

    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    prefix: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    key_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    scopes: Mapped[list | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)


class Setting(Base, TimestampMixin):
    """Cau hinh doi duoc luc chay. Bi mat luu da ma hoa + co co danh dau (F-04-18)."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    group: Mapped[str] = mapped_column(String(40), default="general", nullable=False)
    label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class CatalogItem(Base, TimestampMixin):
    """Danh muc dung chung: category / language / country / niche / reject_reason...

    Mot bang cho moi loai danh muc, phan biet bang cot kind. Them loai moi
    khong can migration — day la ly do khong tach thanh 5 bang rieng.
    """

    __tablename__ = "catalog_items"
    __table_args__ = (UniqueConstraint("kind", "slug", name="kind_slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("catalog_items.id", ondelete="SET NULL"), nullable=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ActivityLog(Base):
    """Ai lam gi luc nao (F-X3-01). Chi ghi them, khong sua, khong xoa.

    KHONG BAO GIO ghi bi mat vao day — services/audit.py loc theo ten khoa,
    nhung dung dua vao do, tu kiem truoc khi truyen payload.
    """

    __tablename__ = "activity_logs"
    __table_args__ = (
        Index("ix_logs_entity", "entity", "entity_id"),
        Index("ix_logs_created", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    action: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    level: Mapped[str] = mapped_column(String(16), default="info", nullable=False)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    method: Mapped[str | None] = mapped_column(String(10), nullable=True)
    path: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime, nullable=False, index=True
    )


class Notification(Base):
    """Thong bao trong app + hang doi gui Telegram (X1)."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    href: Mapped[str | None] = mapped_column(String(300), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), default="warning", nullable=False)
    channel: Mapped[str] = mapped_column(String(16), default="app", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sent_telegram: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime, nullable=False, index=True
    )
