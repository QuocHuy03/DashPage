"""Do luong: traffic theo ngay, traffic theo nguoi, ghi nhan thu cong, KPI.

LUAT: moi bang o day la bang CHOT THEO NGAY, ghi bang upsert.
GA4 tre du lieu ~48h nen job dong bo luon ghi lai N ngay gan nhat -> phai idempotent
(F-10-15: chay lai khong nhan doi so).
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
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
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UtcDateTime


class TrafficDaily(Base):
    """Traffic mot website mot ngay. Khoa chinh (website_id, date) -> upsert an toan."""

    __tablename__ = "traffic_daily"
    __table_args__ = (Index("ix_traffic_date", "date"),)

    website_id: Mapped[int] = mapped_column(
        ForeignKey("websites.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)

    # Con so DUY NHAT dung de tinh luong.
    ga4_sessions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ga4_users: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    page_views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Facebook bao. Luon cao hon GA4; chenh lech la tin hieu chan doan, khong phai tien.
    fb_clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_duration_sec: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    bounce_rate: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    source: Mapped[str] = mapped_column(String(16), default="ga4", nullable=False)
    synced_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)


class TrafficPageDaily(Base):
    """Traffic GA4 theo tung duong dan mot ngay (F-G-01) — co so de quy traffic ve tac gia.

    Khac traffic_daily: GA4 gop cac duong dan it truy cap vao '(other)' khi vuot
    nguong, nen cong bang nay luon <= tong website. Tong website van doc o
    traffic_daily; bang nay chi tra loi "phan nao cua ai".

    post_id / fanpage_id / user_id / match do services/attribution.py dien, va duoc
    dien LAI moi lan recompute — bai tao sau khi co traffic van nhan duoc so cu.
    """

    __tablename__ = "traffic_page_daily"
    __table_args__ = (
        Index("ix_tpd_date", "date"),
        Index("ix_tpd_user_date", "user_id", "date"),
    )

    website_id: Mapped[int] = mapped_column(
        ForeignKey("websites.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    host: Mapped[str] = mapped_column(String(255), primary_key=True)
    page_path: Mapped[str] = mapped_column(String(500), primary_key=True)

    ga4_sessions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ga4_users: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    page_views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    post_id: Mapped[int | None] = mapped_column(
        ForeignKey("posts.id", ondelete="SET NULL"), nullable=True
    )
    fanpage_id: Mapped[int | None] = mapped_column(
        ForeignKey("fanpages.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # post = khop slug bai trong he thong · slug_parse = doc tu duoi slug · none = khong quy duoc
    match: Mapped[str] = mapped_column(String(12), default="none", nullable=False)
    synced_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)


class TrafficRecord(Base, TimestampMixin):
    """Ghi nhan traffic ads THU CONG theo tung link/bai (F-10-03, F-10-04).

    Khac traffic_daily: day la so nguoi nhap tay cho mot URL cu the, dung khi
    chua gan GA4 hoac khi do traffic cua link rieng le. Khong tron vao
    traffic_daily de khong cong doi so khi GA4 cung dem link do.
    """

    __tablename__ = "traffic_records"
    __table_args__ = (Index("ix_trec_date", "recorded_on"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    website_id: Mapped[int | None] = mapped_column(
        ForeignKey("websites.id", ondelete="SET NULL"), nullable=True
    )
    fanpage_id: Mapped[int | None] = mapped_column(
        ForeignKey("fanpages.id", ondelete="SET NULL"), nullable=True
    )
    post_id: Mapped[int | None] = mapped_column(
        ForeignKey("posts.id", ondelete="SET NULL"), nullable=True
    )
    slug: Mapped[str | None] = mapped_column(String(420), nullable=True)
    url: Mapped[str | None] = mapped_column(String(800), nullable=True)
    views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    topic: Mapped[str | None] = mapped_column(String(120), nullable=True)
    country_code: Mapped[str | None] = mapped_column(String(8), nullable=True)
    language_code: Mapped[str | None] = mapped_column(String(8), nullable=True)
    recorded_on: Mapped[date] = mapped_column(Date, nullable=False)
    recorded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class UserTrafficDaily(Base):
    """Traffic quy ve tung nguoi tung ngay — nguon su that cho luong va BXH.

    Tach rieng khoi traffic_daily vi mot website co nhieu nguoi dong gop,
    va page doi chu giua thang (xem page_holdings).
    """

    __tablename__ = "user_traffic_daily"
    __table_args__ = (Index("ix_utd_date", "date"),)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    ga4_sessions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    page_views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fb_clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    posts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    computed_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)


class FanpageDaily(Base):
    """Chi so fanpage theo ngay: views, followers, so bai dang."""

    __tablename__ = "fanpage_daily"
    __table_args__ = (Index("ix_fpd_date", "date"),)

    fanpage_id: Mapped[int] = mapped_column(
        ForeignKey("fanpages.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reach: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    followers: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    posts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    synced_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)


class KpiRegistration(Base, TimestampMixin):
    """Nhan vien dang ky chi tieu traffic + luong mong muon cho mot thang (Module 12).

    Admin duyet CO SUA (F-12-08): muc duoc duyet co the khac muc de xuat, nen
    phai luu ca hai — bo mot cai la mat bang chung khi nhan vien thac mac.
    """

    __tablename__ = "kpi_registrations"
    __table_args__ = (UniqueConstraint("user_id", "period", name="user_period"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Dang YYYY-MM. Dung chuoi de khong bao gio lech mui gio khi so sanh thang.
    period: Mapped[str] = mapped_column(String(7), nullable=False, index=True)

    # Muc nhan vien de xuat.
    target_traffic: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    desired_base_salary: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    commitment: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Muc admin duyet (co the khac muc de xuat).
    approved_target_traffic: Mapped[int | None] = mapped_column(Integer, nullable=True)
    approved_base_salary: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    coefficient: Mapped[float | None] = mapped_column(Float, nullable=True)
    # F-12-09: day luong duyet vao ho so nhan vien.
    apply_to_user_profile: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # pending | approved | rejected
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    approved_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    admin_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class MonthlyStat(Base):
    """Bang chot thang, dung cho bao cao 12 thang va de so thang da chot khong doi.

    Phase hien tai tinh truc tiep bang subquery; bang nay la cho de materialize
    khi du lieu lon (240 page x 365 ngay thi subquery bat dau cham).
    """

    __tablename__ = "monthly_stats"

    scope: Mapped[str] = mapped_column(String(16), primary_key=True)  # user | team | fanpage
    scope_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    period: Mapped[str] = mapped_column(String(7), primary_key=True)
    ga4_sessions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fb_clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    page_views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    posts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pages_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    salary: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    extra: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    computed_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
