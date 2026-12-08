"""Spy Ideas (Module 14).

HAI NHANH, quyet dinh bang check link trung (F-14-03):
  - Link chua ai luu  -> KE TIEN PHONG. Tu scrape metadata cong khai (F-14-04).
  - Link da co        -> NGUOI DAO SAU. BAT BUOC nhap goc nhin moi (F-14-05),
                         khong thi chi la luu trung mot y tuong.

Scrape that bai KHONG chan nguoi dung (F-14-06): tra manual_entry=True de UI
mo field cho nhap tay. Chan o day = nhan vien bo qua ca tinh nang.

Chi doc metadata cong khai cua bai dang. Khong tu dong hoa dang nhap, khong lay
du lieu rieng tu, khong vuot kiem soat nen tang.
"""

from __future__ import annotations

import logging
import re
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from urllib.parse import parse_qs, urlparse

from app.core.clock import as_utc, now_utc
from app.models import SpyIdea, SpyPostSnapshot, User

# Duong dan FB khong phai ten page: /permalink.php?id=..., /groups/..., /watch...
_NOT_PAGE = {
    "permalink.php", "story.php", "photo.php", "profile.php", "watch", "groups",
    "photo", "share", "reel", "reels", "events", "people", "login", "hashtag",
}
_FB_PATH = re.compile(r"(?:^|\.)facebook\.com$|^fb\.com$", re.I)


def page_ref_from_url(url: str | None) -> str | None:
    """Lay ten/ID page tu link bai FB de chup time-series cua page do (F-5B-13).

    facebook.com/<page>/posts/...      -> <page>
    facebook.com/permalink.php?id=123  -> 123
    """
    if not url:
        return None
    u = urlparse(url if "://" in url else f"https://{url}")
    if not _FB_PATH.search(u.hostname or ""):
        return None
    parts = [p for p in u.path.split("/") if p]
    if parts and parts[0].lower() == "pg":
        parts = parts[1:]
    if not parts:
        return None
    first = parts[0]
    if first.lower() in _NOT_PAGE:
        ids = parse_qs(u.query).get("id")
        return ids[0] if ids else None
    return first


log = logging.getLogger("dashpage.spy")


def normalize_url(url: str) -> str:
    """Bo tham so theo doi de hai link cung bai duoc coi la mot."""
    url = (url or "").strip()
    url = re.sub(r"[?&](fbclid|utm_[a-z_]+|__tn__|__cft__\[\d+\])=[^&]*", "", url)
    return url.rstrip("?&/").lower()


def compute_score(reactions: int, comments: int, shares: int) -> float:
    """Diem tuong tac. Share nang nhat vi do la hanh vi lan truyen that.

    Day la diem TONG. Xep hang trend phai dung velocity (F-5B-14), khong dung
    diem nay — bai cu luon thang neu xep theo tong.
    """
    return round(reactions * 1.0 + comments * 3.0 + shares * 6.0, 2)


async def check_link(db: AsyncSession, url: str) -> dict:
    """F-14-03 — tra ve nhanh nao, va bai goc neu da co."""
    norm = normalize_url(url)
    if not norm:
        return {"branch": "pioneer", "parent": None}
    rows = list(
        (
            await db.execute(
                select(SpyIdea).where(SpyIdea.source_url.is_not(None)).order_by(SpyIdea.id)
            )
        ).scalars()
    )
    for r in rows:
        if normalize_url(r.source_url or "") == norm:
            root = r
            # Lan ve bai goc neu dang doi dien voi mot bai con.
            while root.parent_id:
                parent = (
                    await db.execute(select(SpyIdea).where(SpyIdea.id == root.parent_id))
                ).scalar_one_or_none()
                if parent is None:
                    break
                root = parent
            children = (
                await db.execute(
                    select(func.count(SpyIdea.id)).where(SpyIdea.parent_id == root.id)
                )
            ).scalar_one()
            return {
                "branch": "deep_diver",
                "parent": {
                    "id": root.id,
                    "title": root.title,
                    "source_page_name": root.source_page_name,
                    "captured_at": root.captured_at,
                    "children_count": int(children or 0),
                },
            }
    return {"branch": "pioneer", "parent": None}


async def create(
    db: AsyncSession,
    *,
    payload: dict,
    actor: User,
) -> SpyIdea:
    """Luu mot y tuong. Nhanh dao sau bat buoc co new_angle."""
    row = SpyIdea(
        source_page_name=payload.get("source_page_name") or "—",
        source_url=payload.get("source_url"),
        title=payload.get("title"),
        snippet=payload.get("snippet"),
        thumbnail_url=payload.get("thumbnail_url"),
        parent_id=payload.get("parent_id"),
        new_angle=payload.get("new_angle"),
        reactions=int(payload.get("reactions") or 0),
        comments=int(payload.get("comments") or 0),
        shares=int(payload.get("shares") or 0),
        topic=payload.get("topic"),
        country_code=payload.get("country_code"),
        language_code=payload.get("language_code"),
        core_emotion=payload.get("core_emotion"),
        click_trigger=payload.get("click_trigger"),
        captured_by_id=actor.id,
        posted_at=payload.get("posted_at"),
        captured_at=now_utc(),
        manual_entry=bool(payload.get("manual_entry")),
    )
    row.score = compute_score(row.reactions, row.comments, row.shares)
    db.add(row)
    await db.flush()
    db.add(
        SpyPostSnapshot(
            post_ref=normalize_url(row.source_url or f"idea-{row.id}"),
            spy_idea_id=row.id,
            reactions=row.reactions,
            comments=row.comments,
            shares=row.shares,
            velocity=0,
            captured_at=now_utc(),
        )
    )
    return row


async def add_snapshot(
    db: AsyncSession, *, idea: SpyIdea, reactions: int, comments: int, shares: int
) -> SpyPostSnapshot:
    """Chup lai tuong tac -> tinh velocity so voi lan chup truoc (F-5B-14)."""
    prev = (
        await db.execute(
            select(SpyPostSnapshot)
            .where(SpyPostSnapshot.spy_idea_id == idea.id)
            .order_by(SpyPostSnapshot.captured_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    now = now_utc()
    velocity = 0.0
    if prev is not None:
        hours = max(
            0.25, ((now - (as_utc(prev.captured_at) or now)).total_seconds() / 3600)
        )
        velocity = round((reactions - prev.reactions) / hours, 3)

    row = SpyPostSnapshot(
        post_ref=normalize_url(idea.source_url or f"idea-{idea.id}"),
        spy_idea_id=idea.id,
        reactions=reactions,
        comments=comments,
        shares=shares,
        velocity=velocity,
        captured_at=now,
    )
    db.add(row)
    idea.reactions = reactions
    idea.comments = comments
    idea.shares = shares
    idea.score = compute_score(reactions, comments, shares)
    return row


async def trending(db: AsyncSession, hours: int = 48, limit: int = 20) -> list[dict]:
    """Xep hang theo TOC DO tang tuong tac, khong phai tong."""
    since = now_utc() - timedelta(hours=hours)
    rows = (
        await db.execute(
            select(
                SpyPostSnapshot.spy_idea_id,
                func.max(SpyPostSnapshot.velocity),
                SpyIdea.title,
                SpyIdea.source_page_name,
                SpyIdea.source_url,
            )
            .join(SpyIdea, SpyIdea.id == SpyPostSnapshot.spy_idea_id)
            .where(SpyPostSnapshot.captured_at >= since)
            .group_by(
                SpyPostSnapshot.spy_idea_id,
                SpyIdea.title,
                SpyIdea.source_page_name,
                SpyIdea.source_url,
            )
            .order_by(func.max(SpyPostSnapshot.velocity).desc())
            .limit(limit)
        )
    ).all()
    return [
        {
            "idea_id": iid,
            "velocity": float(v or 0),
            "title": title,
            "source_page_name": page,
            "source_url": url,
        }
        for iid, v, title, page, url in rows
    ]


async def stats(db: AsyncSession) -> dict:
    """3 stat card (F-14-01)."""
    total = (await db.execute(select(func.count(SpyIdea.id)))).scalar_one()
    pioneers = (
        await db.execute(select(func.count(SpyIdea.id)).where(SpyIdea.parent_id.is_(None)))
    ).scalar_one()
    diggers = (
        await db.execute(select(func.count(SpyIdea.id)).where(SpyIdea.parent_id.is_not(None)))
    ).scalar_one()
    return {
        "total": int(total or 0),
        "pioneers": int(pioneers or 0),
        "deep_divers": int(diggers or 0),
    }
