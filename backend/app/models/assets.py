"""Tai san: website, domain boc, fanpage, token, claim BM, cac yeu cau doi trang thai.

BA TRUC TRANG THAI CUA FANPAGE (F-05-03) — doc ky truoc khi sua:
  1. token_health  — SUY RA tu token_sources, khong luu cot. "con token song khong?"
  2. status        — truc hoat dong: active / paused (luu kho) / restricted (dinh chi) / removed
  3. engagement_status — truc tuong tac: good / low / dead. "page con nguoi xem khong?"
Ba truc doc lap. Page co the active ma token chet, hoac token ok ma tuong tac dead.
Gop chung lai la sai, vi moi truc co nguoi xu ly khac nhau.
"""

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

PAGE_STATUS = ("active", "paused", "restricted", "removed")
ENGAGEMENT_STATUS = ("good", "low", "dead", "unknown")
CLAIM_STATUS = ("not_claimed", "queued", "pending", "confirmed", "failed")
WEBSITE_STATUS = ("live", "building", "down")
REQUEST_STATUS = ("pending", "approved", "rejected")


class Website(Base, TimestampMixin):
    __tablename__ = "websites"
    __table_args__ = (CheckConstraint(f"status IN {WEBSITE_STATUS}", name="status_valid"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    domain: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    # Domain boc (cloak) chinh. Chi tiet nhieu domain boc o bang cloaked_domains.
    wrap_domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Ten mien hien thi cho Ads, de trong duoc (F-06-05).
    ads_domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # BAT BUOC de sync KPI (F-06-03). Thieu -> traffic site nay khong vao bang luong.
    ga4_property_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # Nha quang cao / mang ads cua domain (F-04-16) — loc pivot traffic (F-10-08).
    advertiser: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="building", nullable=False)
    platform: Mapped[str | None] = mapped_column(String(40), nullable=True)

    # WordPress REST API de dang bai tu dong (F-06-04). MA HOA truoc khi luu.
    wp_user: Mapped[str | None] = mapped_column(String(120), nullable=True)
    wp_app_password_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)

    niche_id: Mapped[int | None] = mapped_column(
        ForeignKey("catalog_items.id", ondelete="SET NULL"), nullable=True
    )
    country_id: Mapped[int | None] = mapped_column(
        ForeignKey("catalog_items.id", ondelete="SET NULL"), nullable=True
    )
    language_id: Mapped[int | None] = mapped_column(
        ForeignKey("catalog_items.id", ondelete="SET NULL"), nullable=True
    )
    team_id: Mapped[int | None] = mapped_column(
        ForeignKey("teams.id", ondelete="SET NULL"), nullable=True
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # So trang tinh khai bao bang tay. KHAC so fanpage tro ve site (tinh live).
    static_pages_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_ping_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    last_ping_ok: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CloakedDomain(Base, TimestampMixin):
    """Domain boc (Vercel) tro ve website goc (F-06-08)."""

    __tablename__ = "cloaked_domains"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    domain: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    website_id: Mapped[int] = mapped_column(
        ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True
    )
    niche_id: Mapped[int | None] = mapped_column(
        ForeignKey("catalog_items.id", ondelete="SET NULL"), nullable=True
    )
    country_id: Mapped[int | None] = mapped_column(
        ForeignKey("catalog_items.id", ondelete="SET NULL"), nullable=True
    )
    language_id: Mapped[int | None] = mapped_column(
        ForeignKey("catalog_items.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class UptimeLog(Base):
    """Ket qua moi lan ping website (F-06-10, F-06-11)."""

    __tablename__ = "uptime_logs"
    __table_args__ = (Index("ix_uptime_site_time", "website_id", "checked_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    website_id: Mapped[int] = mapped_column(
        ForeignKey("websites.id", ondelete="CASCADE"), nullable=False
    )
    is_up: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)


class Fanpage(Base, TimestampMixin):
    __tablename__ = "fanpages"
    __table_args__ = (
        CheckConstraint(f"status IN {PAGE_STATUS}", name="status_valid"),
        CheckConstraint(f"engagement_status IN {ENGAGEMENT_STATUS}", name="engagement_valid"),
        CheckConstraint(f"claim_status IN {CLAIM_STATUS}", name="claim_valid"),
        Index("ix_fanpages_status", "status"),
        Index("ix_fanpages_website", "website_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # ID that tu Facebook. Khoa chong trung khi dong bo lai.
    page_id: Mapped[str] = mapped_column(String(40), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)

    # --- truc 2: hoat dong ---
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    # --- truc 3: tuong tac ---
    engagement_status: Mapped[str] = mapped_column(String(16), default="unknown", nullable=False)
    # (truc 1 token_health suy ra tu token_sources, khong luu o day)

    followers: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    target_this_month: Mapped[int] = mapped_column(Integer, default=20, nullable=False)

    niche_id: Mapped[int | None] = mapped_column(
        ForeignKey("catalog_items.id", ondelete="SET NULL"), nullable=True
    )
    country_id: Mapped[int | None] = mapped_column(
        ForeignKey("catalog_items.id", ondelete="SET NULL"), nullable=True
    )
    language_id: Mapped[int | None] = mapped_column(
        ForeignKey("catalog_items.id", ondelete="SET NULL"), nullable=True
    )

    claim_status: Mapped[str] = mapped_column(String(16), default="not_claimed", nullable=False)
    owner_business_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    claim_attempts_today: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_claim_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    # Facebook chi cho claim lai sau 7 ngay (F-5B-06).
    claim_eligible_at: Mapped[datetime | None] = mapped_column(
        UtcDateTime, nullable=True
    )

    website_id: Mapped[int | None] = mapped_column(
        ForeignKey("websites.id", ondelete="SET NULL"), nullable=True
    )

    # Khoa bien tap: nguoi dung TU BAM, khong tu dong khi dang bai (F-05-08).
    # Co TTL (F-05-13) — ban goc khong co nen page treo ca ngay neu quen mo.
    locked_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    locked_until: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)

    # Luu lai luot xem luc page bi go/mat, de bang luong thang do khong ve 0 (F-05-28).
    views_at_removal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    removed_reason: Mapped[str | None] = mapped_column(String(60), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    website = relationship("Website", lazy="noload")
    locked_by = relationship("User", foreign_keys=[locked_by_id], lazy="noload")


class PageHolding(Base):
    """AI DANG CAM PAGE NAO — nguon su that cho phan quyen fanpage (F-03-09, F-03-11).

    Dong con removed_at IS NULL = dang cam. Dong co removed_at = lich su cam page
    (F-05-27), kem snapshot luot xem luc go (F-05-28) de so cu khong bi tinh lai.

    daily_post_limit la chi tieu bai/ngay RIENG TUNG PAGE. Tong chi tieu cua mot
    nguoi = SUM cot nay tren cac page dang cam — khong phai mot so chung.
    """

    __tablename__ = "page_holdings"
    __table_args__ = (
        Index("ix_holding_user_active", "user_id", "removed_at"),
        Index("ix_holding_page_active", "fanpage_id", "removed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fanpage_id: Mapped[int] = mapped_column(
        ForeignKey("fanpages.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    # Mac dinh 4 bai/ngay theo ban goc (F-05-21).
    daily_post_limit: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    # owner = nguoi chiu trach nhiem chinh (hien o cot "Phu trach" tren UI)
    role_on_page: Mapped[str] = mapped_column(String(16), default="owner", nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)
    assigned_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    removed_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    removed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # archived | suspended | reassigned | manual
    removed_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # Snapshot luc go — query lai sau se ra so cua nguoi dang cam, nen phai chot (F-05-28).
    views_at_removal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    traffic_at_removal: Mapped[int | None] = mapped_column(Integer, nullable=True)


class TokenSource(Base, TimestampMixin):
    """Nguon token Graph API (F-5B-02). GIA TRI LUON MA HOA.

    Khong co endpoint nao tra token dang go — chi tra ban che (services/security.mask).
    """

    __tablename__ = "token_sources"
    __table_args__ = (Index("ix_token_fanpage_active", "fanpage_id", "is_active"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    # page | user | system_user | partner_bm | app
    kind: Mapped[str] = mapped_column(String(20), default="page", nullable=False)
    fanpage_id: Mapped[int | None] = mapped_column(
        ForeignKey("fanpages.id", ondelete="CASCADE"), nullable=True
    )
    # Token page lay tu nguon nao (harvest qua /me/accounts — F-5B-03).
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("token_sources.id", ondelete="SET NULL"), nullable=True
    )
    business_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    scopes: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # never_expires | rotate_60d (F-5B-04)
    rotate_mode: Mapped[str | None] = mapped_column(String(20), nullable=True)
    last_rotated_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Facebook tu choi token (OAuthException). KHAC voi het han.
    is_dead: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ClaimJob(Base, TimestampMixin):
    """Mot lan xin quyen quan ly page vao Business Manager (F-5B-06).

    Co hang doi + throttle vi claim o at bi KHOA BM, mat sach page (F-5B-07).
    """

    __tablename__ = "claim_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fanpage_id: Mapped[int] = mapped_column(
        ForeignKey("fanpages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    business_id: Mapped[str] = mapped_column(String(40), nullable=False)
    # queued | pending | confirmed | failed
    status: Mapped[str] = mapped_column(String(16), default="queued", nullable=False, index=True)
    requested_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    fb_request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)


class StatusRequest(Base, TimestampMixin):
    """Nhan vien xin doi trang thai page, leader duyet (F-05-18..20).

    CONG CHAN COT LOI F-05-14 nam o services/gates.py — xin 'paused' (luu kho)
    bi chan khi chua du bai trong ngay; xin 'restricted' (su co) KHONG bi chan.
    """

    __tablename__ = "status_requests"
    __table_args__ = (
        CheckConstraint(f"status IN {REQUEST_STATUS}", name="status_valid"),
        Index("ix_sreq_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fanpage_id: Mapped[int] = mapped_column(
        ForeignKey("fanpages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requested_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    from_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    requested_status: Mapped[str] = mapped_column(String(16), nullable=False)
    requested_engagement: Mapped[str | None] = mapped_column(String(16), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    # BAT BUOC khi tu choi (F-05-19).
    rejection_note: Mapped[str | None] = mapped_column(Text, nullable=True)


class LimitRequest(Base, TimestampMixin):
    """Nhan vien xin doi chi tieu bai/ngay cho cac page dang cam (F-05-21..26)."""

    __tablename__ = "limit_requests"
    __table_args__ = (CheckConstraint(f"status IN {REQUEST_STATUS}", name="status_valid"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    requested_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False, index=True)
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    rejection_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_new_limit: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    items = relationship(
        "LimitRequestItem", cascade="all, delete-orphan", lazy="selectin", back_populates="request"
    )


class LimitRequestItem(Base):
    """Mot dong trong yeu cau doi chi tieu: page nao, tu bao nhieu sang bao nhieu."""

    __tablename__ = "limit_request_items"
    __table_args__ = (UniqueConstraint("request_id", "fanpage_id", name="request_page"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(
        ForeignKey("limit_requests.id", ondelete="CASCADE"), nullable=False
    )
    fanpage_id: Mapped[int] = mapped_column(
        ForeignKey("fanpages.id", ondelete="CASCADE"), nullable=False
    )
    old_limit: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_limit: Mapped[int] = mapped_column(Integer, default=4, nullable=False)

    request = relationship("LimitRequest", back_populates="items", lazy="noload")


class PermissionHeartbeat(Base):
    """Cron thang dung vao moi permission de quyen khong rung sau 90 ngay (F-5B-08)."""

    __tablename__ = "permission_heartbeats"
    __table_args__ = (UniqueConstraint("scope", "scope_id", "permission", name="scope_perm"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scope: Mapped[str] = mapped_column(String(20), nullable=False)
    scope_id: Mapped[str] = mapped_column(String(60), nullable=False)
    permission: Mapped[str] = mapped_column(String(60), nullable=False)
    last_touched_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    last_result: Mapped[str | None] = mapped_column(String(200), nullable=True)
    ok: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SpyPageSnapshot(Base):
    """Chup fan_count/followers_count hang ngay de tu dung time-series (F-5B-13)."""

    __tablename__ = "spy_page_snapshots"

    page_ref: Mapped[str] = mapped_column(String(60), primary_key=True)
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    page_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    fan_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    followers_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    talking_about: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    captured_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)


class SpyPostSnapshot(Base):
    """Chup tuong tac mot bai nhieu lan -> velocity = delta/delta_t (F-5B-14).

    Xep hang theo TOC DO viral, khong phai tong tuong tac — bai cu luon thang
    neu xep theo tong, nen so do vo nghia voi viec tim trend.
    """

    __tablename__ = "spy_post_snapshots"
    __table_args__ = (Index("ix_sps_post_time", "post_ref", "captured_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    post_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    spy_idea_id: Mapped[int | None] = mapped_column(
        ForeignKey("spy_ideas.id", ondelete="CASCADE"), nullable=True
    )
    reactions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    shares: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    velocity: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)


class RevenueDaily(Base):
    """Doanh thu + impressions theo domain theo ngay (F-10-10..14).

    eCPM KHONG luu — tinh ra tu revenue/impressions. Luu them mot cot tinh san
    la cach nhanh nhat de hai cho hien hai so khac nhau.
    """

    __tablename__ = "revenue_daily"
    __table_args__ = (Index("ix_rev_date", "date"),)

    website_id: Mapped[int] = mapped_column(
        ForeignKey("websites.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    country_code: Mapped[str] = mapped_column(String(8), primary_key=True, default="ALL")
    revenue_usd: Mapped[float] = mapped_column(Numeric(14, 4), default=0, nullable=False)
    impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
