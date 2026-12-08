"""Vong doi bai viet va khoa bien tap fanpage.

MOT CUA DUY NHAT doi trang thai bai: transition_post(). Khong router nao duoc
gan post.status = "..." truc tiep — moi duong di qua day thi moi dam bao:
  - canh chuyen hop le
  - dung nguoi
  - ly do tu choi bat buoc
  - ghi post_revisions
Nguoi sau doc code chi can doc mot ham la biet luat.
"""

from __future__ import annotations

from datetime import timedelta

from fastapi import HTTPException, status as http
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import as_utc, now_utc
from app.core.config import settings
from app.models import Fanpage, Post, PostRevision, User
from app.services import audit
from app.services.rbac import at_least, effective_role

# Canh chuyen hop le. Thieu canh = khong di duoc, khong co ngoai le an.
ALLOWED: dict[str, set[str]] = {
    "draft": {"pending", "approved"},
    "pending": {"approved", "rejected", "draft"},
    "approved": {"published", "draft", "rejected"},
    "rejected": {"draft", "pending"},
    "published": set(),
}

# Trang thai chi nguoi co quyen duyet moi dat duoc.
REVIEWER_ONLY = {"approved", "rejected"}


def can_review(user: User) -> bool:
    return at_least(user, "leader")


async def transition_post(
    db: AsyncSession,
    *,
    post: Post,
    to: str,
    actor: User,
    note: str | None = None,
    scheduled_at=None,
) -> Post:
    frm = post.status

    if to == frm:
        return post

    if to not in ALLOWED.get(frm, set()):
        raise HTTPException(
            http.HTTP_409_CONFLICT,
            detail=f"Không chuyển được bài từ '{frm}' sang '{to}'.",
        )

    is_author = post.author_id == actor.id
    if not (is_author or can_review(actor)):
        raise HTTPException(http.HTTP_403_FORBIDDEN, detail="Không phải bài của bạn.")

    if to in REVIEWER_ONLY:
        # Tac gia tu duyet bai cua minh chi duoc khi ho duoc mien duyet.
        self_approve = is_author and to == "approved" and not actor.requires_review
        if not (can_review(actor) or self_approve):
            raise HTTPException(
                http.HTTP_403_FORBIDDEN, detail="Chỉ leader trở lên được duyệt bài."
            )

    if to == "rejected" and not (note or "").strip():
        # F-07-20: tu choi BAT BUOC co ly do. Khong co ly do thi nhan vien
        # khong biet phai sua gi, va khong ai chiu trach nhiem duoc.
        raise HTTPException(
            http.HTTP_422_UNPROCESSABLE_ENTITY, detail="Từ chối bài phải ghi lý do."
        )

    if to == "published":
        if not post.fanpage_id:
            # F-07-09: fanpage la bat buoc khi dang.
            raise HTTPException(
                http.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Bài chưa chọn fanpage mục tiêu.",
            )
        page = (
            await db.execute(select(Fanpage).where(Fanpage.id == post.fanpage_id))
        ).scalar_one_or_none()
        if page is None:
            raise HTTPException(http.HTTP_404_NOT_FOUND, detail="Fanpage không tồn tại.")
        if page.status in ("restricted", "removed"):
            raise HTTPException(
                http.HTTP_409_CONFLICT,
                detail=f"Fanpage đang ở trạng thái '{page.status}', không đăng được.",
            )

    now = now_utc()
    post.status = to
    if to == "rejected":
        post.reject_reason = note
        post.reviewed_by_id = actor.id
        post.reviewed_at = now
    elif to == "approved":
        post.reviewed_by_id = actor.id
        post.reviewed_at = now
        post.reject_reason = None
        if scheduled_at is not None:
            post.scheduled_at = scheduled_at
    elif to == "published":
        post.published_at = post.published_at or now
        post.reject_reason = None
    elif to == "draft":
        post.reviewed_by_id = None
        post.reviewed_at = None

    if to in ("approved", "rejected"):
        from app.services import notify  # tranh vong import

        await notify.notify_review(
            db,
            user_id=post.author_id,
            actor=actor,
            what=f'Bài "{post.title[:60]}"',
            approved=to == "approved",
            note=note,
            href="/bai-viet",
        )

    db.add(
        PostRevision(
            post_id=post.id,
            actor_id=actor.id,
            from_status=frm,
            to_status=to,
            note=note,
            title_snapshot=post.title,
            created_at=now,
        )
    )
    await audit.log(
        db,
        actor=actor,
        action=f"post.{to}",
        entity="post",
        entity_id=post.id,
        summary=f"{frm} → {to}: {post.title[:80]}",
        payload={"note": note} if note else None,
    )
    return post


# ------------------------------------------------------------------ khoa bien tap


def lock_state(page: Fanpage, viewer_id: int) -> str:
    """free | mine | other — dung cho cot khoa tren UI (F-05-10)."""
    until = as_utc(page.locked_until)
    if page.locked_by_id is None or until is None or until <= now_utc():
        return "free"
    return "mine" if page.locked_by_id == viewer_id else "other"


async def acquire_lock(db: AsyncSession, *, page: Fanpage, user: User) -> Fanpage:
    """Khoa page. Nguoi khac dang giu -> 409 (F-05-12).

    Khoa co TTL (F-05-13): ban goc khong co nen page bi treo ca ngay khi nguoi
    khoa quen mo hoac nghi phep. Het TTL thi coi nhu khong ai khoa.
    """
    state = lock_state(page, user.id)
    if state == "other":
        holder = (
            await db.execute(select(User.full_name).where(User.id == page.locked_by_id))
        ).scalar_one_or_none()
        raise HTTPException(
            http.HTTP_409_CONFLICT,
            detail=f"Page đang bị khóa bởi {holder or 'người khác'}.",
        )
    page.locked_by_id = user.id
    page.locked_until = now_utc() + timedelta(minutes=settings.lock_ttl_minutes)
    await audit.log(
        db, actor=user, action="fanpage.lock", entity="fanpage", entity_id=page.id,
        summary=f"Khóa {page.name} tới {page.locked_until:%H:%M}",
    )
    return page


async def release_lock(db: AsyncSession, *, page: Fanpage, user: User) -> Fanpage:
    """Mo khoa. Chi chu khoa hoac admin (F-05-09)."""
    state = lock_state(page, user.id)
    if state == "other" and effective_role(user) != "admin":
        raise HTTPException(
            http.HTTP_403_FORBIDDEN, detail="Chỉ người đang giữ khóa hoặc admin mới mở được."
        )
    page.locked_by_id = None
    page.locked_until = None
    await audit.log(
        db, actor=user, action="fanpage.unlock", entity="fanpage", entity_id=page.id,
        summary=f"Mở khóa {page.name}",
    )
    return page
