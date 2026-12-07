"""Dang bai ra ngoai: Facebook + WordPress (F-07-16..21).

THU TU DANG, va vi sao thu tu do:
  1. WordPress truoc (neu co) -> de co link bai that.
  2. Link first comment trong thi lay link WordPress (F-07-16).
  3. Facebook sau.
  4. First comment sau cung.
Dao thu tu la first comment se tro den link chua ton tai.

First comment that bai KHONG lam bai thanh that bai: bai da len Facebook that roi.
Ghi last_error de nguoi dung tu dang comment lai.
"""

from __future__ import annotations

import base64
import logging

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import now_utc
from app.core.security import decrypt
from app.models import CloakedDomain, Fanpage, Post, TokenSource, Website
from app.services import facebook
from app.services.content_html import absolutize_media

log = logging.getLogger("dashpage.publishing")

# Prefix bao ve link khi dan vao comment Facebook (F-07-14).
FB_LINK_WRAP = "https://l.facebook.com/l.php?u="


def wrap_facebook_link(url: str) -> str:
    if not url:
        return url
    if url.startswith(FB_LINK_WRAP):
        return url
    from urllib.parse import quote

    return FB_LINK_WRAP + quote(url, safe="")


async def page_token(db: AsyncSession, fanpage_id: int) -> str | None:
    """Token song moi nhat cua page. Tra ban GO (chi dung trong bo nho, khong log)."""
    row = (
        await db.execute(
            select(TokenSource)
            .where(
                TokenSource.fanpage_id == fanpage_id,
                TokenSource.is_active.is_(True),
                TokenSource.is_dead.is_(False),
            )
            .order_by(TokenSource.expires_at.desc().nullsfirst(), TokenSource.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if row is None:
        return None
    return decrypt(row.token_encrypted)


async def push_to_wordpress(db: AsyncSession, post: Post) -> dict:
    """Day bai len WordPress qua REST API (F-07-21)."""
    if not post.website_id:
        return {"ok": False, "message": "Bài chưa gắn website."}
    site = (
        await db.execute(select(Website).where(Website.id == post.website_id))
    ).scalar_one_or_none()
    if site is None:
        return {"ok": False, "message": "Website không tồn tại."}
    password = decrypt(site.wp_app_password_encrypted)
    if not (site.wp_user and password):
        return {
            "ok": False,
            "message": f"{site.domain} chưa cấu hình WordPress Application Password.",
        }

    auth = base64.b64encode(f"{site.wp_user}:{password}".encode()).decode()
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            res = await client.post(
                f"https://{site.domain}/wp-json/wp/v2/posts",
                headers={"Authorization": f"Basic {auth}"},
                json={
                    "title": post.title,
                    # Anh upload nam o dashboard (/api/media/..) -> phai la link tuyet
                    # doi, WP o domain khac (F-G-02).
                    "content": absolutize_media(post.body),
                    "excerpt": post.excerpt or "",
                    "status": "publish",
                    "slug": post.slug,
                },
            )
            body = res.json()
    except (httpx.HTTPError, ValueError) as exc:
        return {"ok": False, "message": f"Không gọi được WordPress: {exc}"}

    if not res.is_success:
        return {"ok": False, "message": body.get("message", f"HTTP {res.status_code}")}

    post.wp_post_id = str(body.get("id") or "")
    post.wp_link = body.get("link")
    return {"ok": True, "wp_post_id": post.wp_post_id, "link": post.wp_link}


async def resolve_comment_link(db: AsyncSession, post: Post) -> str | None:
    """Link cho first comment. Trong -> lay link WP, chua co WP -> lay domain boc."""
    if post.first_comment_link:
        return post.first_comment_link
    if post.wp_link:
        return post.wp_link
    if post.cloaked_domain_id:
        cd = (
            await db.execute(
                select(CloakedDomain).where(CloakedDomain.id == post.cloaked_domain_id)
            )
        ).scalar_one_or_none()
        if cd is not None:
            return f"https://{cd.domain}/{post.slug}"
    if post.website_id:
        site = (
            await db.execute(select(Website).where(Website.id == post.website_id))
        ).scalar_one_or_none()
        if site is not None:
            return f"https://{site.wrap_domain or site.domain}/{post.slug}"
    return None


async def publish_to_facebook(db: AsyncSession, post: Post) -> dict:
    """Dang bai len fanpage + first comment (F-07-17)."""
    if not post.fanpage_id:
        return {"ok": False, "message": "Bài chưa chọn fanpage."}
    page = (
        await db.execute(select(Fanpage).where(Fanpage.id == post.fanpage_id))
    ).scalar_one_or_none()
    if page is None:
        return {"ok": False, "message": "Fanpage không tồn tại."}
    token = await page_token(db, page.id)
    if not token:
        return {"ok": False, "message": f"{page.name} không còn token sống."}

    message = post.fanpage_title or post.title
    link = await resolve_comment_link(db, post)

    res = await facebook.publish_post(page.page_id, token, message=message)
    if not res.ok:
        if res.token_dead:
            await mark_token_dead(db, page.id, res.message)
        post.last_error = res.message
        return {"ok": False, "message": res.message, "token_dead": res.token_dead}

    fb_post_id = (res.data or {}).get("id")
    post.fb_post_id = fb_post_id
    post.published_at = post.published_at or now_utc()
    post.last_error = None

    comment_result = None
    text = (post.first_comment_text or "").strip()
    if text or link:
        parts = [p for p in (text, wrap_facebook_link(link) if link else None) if p]
        cres = await facebook.publish_comment(fb_post_id, token, message="\n".join(parts))
        # Bai da len that -> comment that bai khong lam bai thanh that bai.
        post.first_comment_posted = cres.ok
        if not cres.ok:
            post.last_error = f"Bài đã lên, first comment lỗi: {cres.message}"
        comment_result = {"ok": cres.ok, "message": cres.message}

    return {"ok": True, "fb_post_id": fb_post_id, "first_comment": comment_result}


async def mark_token_dead(db: AsyncSession, fanpage_id: int, reason: str) -> int:
    rows = list(
        (
            await db.execute(
                select(TokenSource).where(
                    TokenSource.fanpage_id == fanpage_id, TokenSource.is_active.is_(True)
                )
            )
        ).scalars()
    )
    for r in rows:
        r.is_dead = True
        r.last_error = reason[:500]
        r.last_checked_at = now_utc()
    return len(rows)


async def confirm_manual(db: AsyncSession, post: Post, live_link: str) -> dict:
    """Xac nhan dang tay (F-07-19). Nguoi dung tu dan link bai that."""
    post.live_link = live_link
    post.published_at = post.published_at or now_utc()
    post.publish_type = "manual"
    return {"ok": True, "message": "Đã xác nhận đăng tay thành công."}
