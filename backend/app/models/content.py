"""Noi dung: bai viet, ban nhap AI, video tu dong, y tuong spy.

VONG DOI BAI VIET (F-07-03) — 5 trang thai, chi di theo cac canh nay:
    draft --gui duyet--> pending --duyet--> approved --dang--> published
      ^                     |                    |
      +---tu choi (bat buoc ly do)---------------+
Nguoi co requires_review=False duoc di truc tiep draft -> approved.
Hen gio (scheduled_at) KHONG phai trang thai — bai approved co scheduled_at
se duoc cron dang dung gio (F-X2-04).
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
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UtcDateTime

POST_STATUS = ("draft", "pending", "approved", "published", "rejected")
PUBLISH_TYPE = ("auto", "manual")


class Post(Base, TimestampMixin):
    __tablename__ = "posts"
    __table_args__ = (
        CheckConstraint(f"status IN {POST_STATUS}", name="status_valid"),
        CheckConstraint(f"publish_type IN {PUBLISH_TYPE}", name="publish_type_valid"),
        Index("ix_posts_status_created", "status", "created_at"),
        Index("ix_posts_author_created", "author_id", "created_at"),
        Index("ix_posts_fanpage_published", "fanpage_id", "published_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Tieu de tren website.
    title: Mapped[str] = mapped_column(String(400), nullable=False)
    # Tieu de rieng khi dang len fanpage (F-07-07). Trong thi dung title.
    fanpage_title: Mapped[str | None] = mapped_column(String(400), nullable=True)
    slug: Mapped[str] = mapped_column(String(420), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), default="draft", nullable=False)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)

    # BAT BUOC khi dang (F-07-09).
    fanpage_id: Mapped[int | None] = mapped_column(
        ForeignKey("fanpages.id", ondelete="SET NULL"), nullable=True
    )
    website_id: Mapped[int | None] = mapped_column(
        ForeignKey("websites.id", ondelete="SET NULL"), nullable=True
    )
    cloaked_domain_id: Mapped[int | None] = mapped_column(
        ForeignKey("cloaked_domains.id", ondelete="SET NULL"), nullable=True
    )
    author_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("catalog_items.id", ondelete="SET NULL"), nullable=True
    )

    thumbnail_url: Mapped[str | None] = mapped_column(String(600), nullable=True)
    video_url: Mapped[str | None] = mapped_column(String(600), nullable=True)
    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # auto = dang qua Graph API, manual = nguoi dang tay roi xac nhan live link (F-07-11).
    publish_type: Mapped[str] = mapped_column(String(10), default="auto", nullable=False)
    # Comment dau tien kem link (F-07-13). Link trong -> tu lay link bai WP (F-07-16).
    first_comment_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    first_comment_link: Mapped[str | None] = mapped_column(String(800), nullable=True)
    first_comment_posted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    scheduled_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    fb_post_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Link bai that tren Facebook — nhap tay khi publish_type=manual (F-07-19).
    live_link: Mapped[str | None] = mapped_column(String(800), nullable=True)
    wp_post_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    wp_link: Mapped[str | None] = mapped_column(String(800), nullable=True)

    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    # BAT BUOC khi tu choi (F-07-20).
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(600), nullable=True)
    ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Soft-delete (F-X3-02) — khong xoa that de giu audit trail.
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    fanpage = relationship("Fanpage", lazy="noload")
    author = relationship("User", foreign_keys=[author_id], lazy="noload")

    @property
    def has_video(self) -> bool:
        return bool(self.video_url)

    @property
    def has_thumbnail(self) -> bool:
        return bool(self.thumbnail_url)


class PostRevision(Base):
    """Snapshot moi lan doi trang thai. Tra loi duoc ai duyet bai nay, luc nao."""

    __tablename__ = "post_revisions"
    __table_args__ = (Index("ix_rev_post_created", "post_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    from_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    to_status: Mapped[str] = mapped_column(String(16), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    title_snapshot: Mapped[str | None] = mapped_column(String(400), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)


class AiJob(Base, TimestampMixin):
    """Mot lan nho AI viet bai (F-08-02 chay bat dong bo).

    Luu prompt + ket qua + chi phi de truy nguoc duoc bai nao do AI viet,
    va biet thang nay tieu bao nhieu tien token.
    """

    __tablename__ = "ai_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(24), default="article", nullable=False)
    # queued | running | done | failed
    status: Mapped[str] = mapped_column(String(16), default="queued", nullable=False, index=True)
    prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(600), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    target_words: Mapped[int | None] = mapped_column(Integer, nullable=True)
    result_title: Mapped[str | None] = mapped_column(String(400), nullable=True)
    result_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_usd: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Bai duoc tao san o trang thai draft ngay khi dat job, de nguoi dung thay ngay.
    post_id: Mapped[int | None] = mapped_column(
        ForeignKey("posts.id", ondelete="SET NULL"), nullable=True
    )
    requested_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    options: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)


class VideoJob(Base, TimestampMixin):
    """Hang doi render video tu bai viet (Module 9)."""

    __tablename__ = "video_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    post_id: Mapped[int | None] = mapped_column(
        ForeignKey("posts.id", ondelete="CASCADE"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(16), default="queued", nullable=False, index=True)
    title: Mapped[str | None] = mapped_column(String(220), nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(String(600), nullable=True)
    audio_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    # 9:16 | 1:1 | 16:9
    ratio: Mapped[str] = mapped_column(String(8), default="9:16", nullable=False)
    duration_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    zoom: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    font: Mapped[str | None] = mapped_column(String(60), nullable=True)
    show_title: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    output_url: Mapped[str | None] = mapped_column(String(600), nullable=True)
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)


class MediaFile(Base):
    """File da upload (F-G-02). De biet anh nao cua ai, va sau nay don file mo coi."""

    __tablename__ = "media_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Duong dan tuong doi trong MEDIA_DIR, vd 2026/12/<uuid>.jpg — ten do server sinh.
    path: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    original_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mime: Mapped[str] = mapped_column(String(40), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, nullable=False)


class SpyIdea(Base, TimestampMixin):
    """Bai dang cua page khac luu lai lam y tuong (Module 14). Chi metadata cong khai.

    HAI NHANH (F-05-03 cua module 14):
      - parent_id IS NULL  -> Ke Tien Phong: nguoi dau tien mang link nay ve.
      - parent_id IS NOT NULL -> Nguoi Dao Sau: link da co, BAT BUOC nhap
        new_angle (goc nhin moi) — khong cho luu trung khong y tuong.
    """

    __tablename__ = "spy_ideas"
    __table_args__ = (
        Index("ix_spy_score", "score"),
        Index("ix_spy_url", "source_url"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_page_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(600), nullable=True)
    title: Mapped[str | None] = mapped_column(String(400), nullable=True)
    snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(String(600), nullable=True)

    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("spy_ideas.id", ondelete="SET NULL"), nullable=True
    )
    # BAT BUOC khi la bai con (F-14-05).
    new_angle: Mapped[str | None] = mapped_column(Text, nullable=True)

    reactions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    shares: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Diem xep hang do tuong tac (services/spy.py). Velocity nam o spy_post_snapshots.
    score: Mapped[float] = mapped_column(Float, default=0, nullable=False)

    topic: Mapped[str | None] = mapped_column(String(120), nullable=True)
    country_code: Mapped[str | None] = mapped_column(String(8), nullable=True)
    language_code: Mapped[str | None] = mapped_column(String(8), nullable=True)
    # Tag phan tich (F-14-08).
    core_emotion: Mapped[str | None] = mapped_column(String(60), nullable=True)
    click_trigger: Mapped[str | None] = mapped_column(String(60), nullable=True)

    captured_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    posted_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    captured_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    used_post_id: Mapped[int | None] = mapped_column(
        ForeignKey("posts.id", ondelete="SET NULL"), nullable=True
    )
    # True khi scrape that bai va nguoi dung phai nhap tay (F-14-06).
    manual_entry: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    tags: Mapped[list | None] = mapped_column(JSON, nullable=True)
