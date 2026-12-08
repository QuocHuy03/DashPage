"""Module 7 — CMS bai viet. Loi he thong.

Doi trang thai LUON qua services/workflow.transition_post — khong gan status
truc tiep o day. Dang bai ra ngoai qua services/publishing.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta

from fastapi import BackgroundTasks, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import aliased

from app.api.deps import Db, Me, RequireLeader, client_ip, visible_ids
from app.api.route import CommitRouter
from app.core.clock import local_day_bounds, now_utc, today_local
from app.models import ActivityLog, Fanpage, Post, PostRevision, User
from app.schemas import (
    ConfirmManualIn,
    Ok,
    PostCreate,
    PostDetailOut,
    PostOut,
    PostRevisionOut,
    PostTransitionIn,
    PostUpdate,
)
from app.services import audit, content_html, publishing, stats, workflow
from app.services.rbac import at_least
from app.services.slug import refresh_post_slug

router = CommitRouter(prefix="/posts", tags=["posts"])


def slugify(text: str) -> str:
    base = unicodedata.normalize("NFD", text)
    base = "".join(c for c in base if unicodedata.category(c) != "Mn")
    base = base.replace("đ", "d").replace("Đ", "D")
    base = re.sub(r"[^a-zA-Z0-9]+", "-", base).strip("-").lower()
    return base[:180] or "bai-viet"


def date_range(preset: str | None, date_from: str | None, date_to: str | None):
    """F-07-02 — filter thoi gian. Moc ngay tinh theo gio cong ty."""
    if date_from or date_to:
        # Chi co ngay (YYYY-MM-DD) thi lay tron ngay theo gio cong ty — "Den 07/12"
        # phai gom ca bai trong ngay 07/12, khong dung o 00:00.
        def bound(v: str | None, end: bool):
            if not v:
                return None
            if len(v) == 10:
                return local_day_bounds(date.fromisoformat(v))[1 if end else 0]
            return datetime.fromisoformat(v)

        return bound(date_from, False), bound(date_to, True)
    if not preset or preset == "all":
        return None, None
    today = today_local()
    if preset == "today":
        return local_day_bounds(today)
    if preset == "yesterday":
        return local_day_bounds(today - timedelta(days=1))
    if preset == "week":
        start = today - timedelta(days=today.weekday())
        return local_day_bounds(start)[0], local_day_bounds(today)[1]
    if preset == "month":
        start = today.replace(day=1)
        return local_day_bounds(start)[0], local_day_bounds(today)[1]
    return None, None


async def _get_post(db, post_id: int) -> Post:
    post = (
        await db.execute(select(Post).where(Post.id == post_id, Post.is_deleted.is_(False)))
    ).scalar_one_or_none()
    if post is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Bài viết không tồn tại.")
    return post


async def _detail(db, post: Post) -> PostDetailOut:
    fanpage_name = None
    if post.fanpage_id:
        fanpage_name = (
            await db.execute(select(Fanpage.name).where(Fanpage.id == post.fanpage_id))
        ).scalar_one_or_none()
    author_name = (
        await db.execute(select(User.full_name).where(User.id == post.author_id))
    ).scalar_one_or_none()
    base = stats.post_row_to_dict(post, fanpage_name, author_name)
    extra = {
        "body": post.body,
        "excerpt": post.excerpt,
        "thumbnail_url": post.thumbnail_url,
        "video_url": post.video_url,
        "source_url": post.source_url,
        "cloaked_domain_id": post.cloaked_domain_id,
        "category_id": post.category_id,
        "first_comment_text": post.first_comment_text,
        "first_comment_link": post.first_comment_link,
        "first_comment_posted": post.first_comment_posted,
        "live_link": post.live_link,
        "wp_link": post.wp_link,
        "fb_post_id": post.fb_post_id,
        "ai_generated": post.ai_generated,
        "last_error": post.last_error,
    }
    return PostDetailOut(**base, **extra)


# ------------------------------------------------------------------ danh sach


@router.get("", response_model=list[PostOut])
async def list_posts(
    db: Db,
    user: Me,
    status_filter: str | None = Query(default=None, alias="status"),
    fanpage_id: int | None = None,
    website_id: int | None = None,
    preset: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    search: str | None = None,
) -> list[PostOut]:
    ids = await visible_ids(db, user)
    f, t = date_range(preset, date_from, date_to)
    rows = await stats.list_posts(
        db,
        user_ids=ids,
        status=status_filter,
        fanpage_id=fanpage_id,
        website_id=website_id,
        date_from=f,
        date_to=t,
        search=search,
    )
    return [PostOut(**r) for r in rows]


@router.get("/review-queue", response_model=list[PostOut])
async def review_queue(db: Db, user: RequireLeader) -> list[PostOut]:
    """Man duyet bai (F-07-20). Leader thay bai cua team, manager+ thay tat ca."""
    ids = await visible_ids(db, user)
    rows = await stats.list_posts(db, user_ids=ids, status="pending")
    return [PostOut(**r) for r in rows]


@router.get("/logs/audit", response_model=list[dict])
async def audit_log(db: Db, user: RequireLeader, limit: int = 200) -> list[dict]:
    """F-X3-03 — log phan phoi bai."""
    rows = list(
        (
            await db.execute(
                select(ActivityLog)
                .where(ActivityLog.entity == "post")
                .order_by(ActivityLog.id.desc())
                .limit(limit)
            )
        ).scalars()
    )
    return [
        {
            "id": r.id,
            "actor_name": r.actor_name,
            "action": r.action,
            "post_id": r.entity_id,
            "summary": r.summary,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/recent-first-comments")
async def recent_first_comments(
    db: Db, user: Me, fanpage_id: int | None = None, limit: int = Query(default=20, ge=1, le=50)
) -> list[dict]:
    """F-G-05 — first comment gan day de dung lai, khong trung.

    Co fanpage_id thi chi lay comment cua cac bai dang len fanpage CUNG ngon ngu
    (comment tieng Anh khong dung cho page tieng Viet). Nhan vien chi thay comment
    cua bai minh viet; leader tro len thay cua nguoi minh duoc xem.
    """
    q = (
        select(Post.first_comment_text, Post.first_comment_link, Post.updated_at)
        .where(Post.is_deleted.is_(False), Post.first_comment_text.is_not(None))
        .order_by(Post.updated_at.desc())
        .limit(limit * 5)
    )
    if fanpage_id is not None:
        lang = (
            await db.execute(select(Fanpage.language_id).where(Fanpage.id == fanpage_id))
        ).scalar_one_or_none()
        if lang is not None:
            same_lang = select(Fanpage.id).where(Fanpage.language_id == lang)
            q = q.where(Post.fanpage_id.in_(same_lang))
    ids = await visible_ids(db, user)
    if ids is not None:
        q = q.where(Post.author_id.in_(ids))

    out: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for text, link, _ in (await db.execute(q)).all():
        key = ((text or "").strip(), (link or "").strip())
        if not key[0] or key in seen:
            continue
        seen.add(key)
        out.append({"text": key[0], "link": key[1] or None})
        if len(out) >= limit:
            break
    return out


@router.get("/{post_id}", response_model=PostDetailOut)
async def get_post(db: Db, user: Me, post_id: int) -> PostDetailOut:
    post = await _get_post(db, post_id)
    if post.author_id != user.id and not at_least(user, "leader"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Không phải bài của bạn.")
    return await _detail(db, post)


@router.get("/{post_id}/revisions", response_model=list[PostRevisionOut])
async def revisions(db: Db, user: Me, post_id: int) -> list[PostRevisionOut]:
    post = await _get_post(db, post_id)
    # Cung luat voi xem chi tiet bai: tac gia hoac leader tro len.
    if post.author_id != user.id and not at_least(user, "leader"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Không phải bài của bạn.")
    rows = (
        await db.execute(
            select(PostRevision, User.full_name)
            .outerjoin(User, User.id == PostRevision.actor_id)
            .where(PostRevision.post_id == post_id)
            .order_by(PostRevision.id.desc())
        )
    ).all()
    return [
        PostRevisionOut.model_validate(r).model_copy(update={"actor_name": name})
        for r, name in rows
    ]


# ------------------------------------------------------------------ CRUD


async def default_website(db, fanpage_id: int | None, website_id: int | None) -> int | None:
    """F-07-16/21 — khong chon website thi lay website lien ket cua fanpage.

    Truoc day khong form nao gui website_id nen bai khong bao gio day len
    WordPress va link trong khong tu lay duoc link bai.
    """
    if website_id or not fanpage_id:
        return website_id
    return (
        await db.execute(select(Fanpage.website_id).where(Fanpage.id == fanpage_id))
    ).scalar_one_or_none()


@router.post("", response_model=PostDetailOut, status_code=status.HTTP_201_CREATED)
async def create_post(db: Db, user: Me, request: Request, payload: PostCreate) -> PostDetailOut:
    author_id = payload.author_id if (payload.author_id and at_least(user, "leader")) else user.id
    # F-G-03/13: body luu HTML da loc; markdown / van ban tron duoc doi sang HTML.
    body = content_html.to_post_html(payload.body)
    post = Post(
        title=payload.title,
        fanpage_title=payload.fanpage_title,
        # Tam thoi; refresh_post_slug ben duoi sinh slug that (F-G-01). payload.slug
        # bi bo qua: slug tu dat thi traffic khong quy duoc ve tac gia.
        slug=slugify(payload.title),
        status="draft",
        body=body,
        excerpt=payload.excerpt,
        fanpage_id=payload.fanpage_id,
        website_id=await default_website(db, payload.fanpage_id, payload.website_id),
        cloaked_domain_id=payload.cloaked_domain_id,
        category_id=payload.category_id,
        author_id=author_id,
        thumbnail_url=payload.thumbnail_url,
        video_url=payload.video_url,
        source_url=payload.source_url,
        publish_type=payload.publish_type,
        first_comment_text=payload.first_comment_text,
        first_comment_link=payload.first_comment_link,
        scheduled_at=payload.scheduled_at,
        word_count=content_html.text_word_count(body),
    )
    await refresh_post_slug(db, post)
    db.add(post)
    await db.flush()
    db.add(
        PostRevision(
            post_id=post.id,
            actor_id=user.id,
            from_status=None,
            to_status="draft",
            title_snapshot=post.title,
            created_at=now_utc(),
        )
    )
    await audit.log(
        db, actor=user, action="post.create", entity="post", entity_id=post.id,
        summary=f"Tạo bài: {post.title[:80]}", ip=client_ip(request),
    )
    return await _detail(db, post)


@router.patch("/{post_id}", response_model=PostDetailOut)
async def update_post(db: Db, user: Me, post_id: int, payload: PostUpdate) -> PostDetailOut:
    post = await _get_post(db, post_id)
    if post.author_id != user.id and not at_least(user, "leader"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Không phải bài của bạn.")
    if post.status == "published":
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Bài đã đăng, không sửa nội dung nữa."
        )
    changes = payload.model_dump(exclude_unset=True)
    # Slug do he thong sinh (F-G-01), khong nhan tu client.
    changes.pop("slug", None)
    if "body" in changes:
        changes["body"] = content_html.to_post_html(changes["body"])
    for k, v in changes.items():
        setattr(post, k, v)
    if "fanpage_id" in changes and not post.website_id:
        post.website_id = await default_website(db, post.fanpage_id, None)
    if "body" in changes:
        post.word_count = content_html.text_word_count(post.body)
    if changes.keys() & {"title", "fanpage_id", "author_id"}:
        await refresh_post_slug(db, post)
    # Sua bai bi tu choi -> ve nhap de gui duyet lai (F-07-20).
    if post.status == "rejected":
        await workflow.transition_post(db, post=post, to="draft", actor=user, note="Sửa lại sau khi bị từ chối")
    await audit.log(
        db, actor=user, action="post.update", entity="post", entity_id=post.id,
        summary=f"Sửa bài: {post.title[:80]}",
    )
    return await _detail(db, post)


@router.delete("/{post_id}", response_model=Ok)
async def delete_post(db: Db, user: Me, post_id: int) -> Ok:
    """Soft-delete (F-X3-02)."""
    post = await _get_post(db, post_id)
    if post.author_id != user.id and not at_least(user, "leader"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Không phải bài của bạn.")
    post.is_deleted = True
    await audit.log(
        db, actor=user, action="post.delete", entity="post", entity_id=post.id,
        summary=f"Xóa bài: {post.title[:80]}", level="warning",
    )
    return Ok(message="Đã xóa bài.")


# ------------------------------------------------------------------ vong doi


@router.post("/{post_id}/transition", response_model=PostDetailOut)
async def transition(db: Db, user: Me, post_id: int, payload: PostTransitionIn) -> PostDetailOut:
    """Gui duyet / duyet / tu choi / ve nhap. Luat o services/workflow.py."""
    post = await _get_post(db, post_id)
    await workflow.transition_post(
        db,
        post=post,
        to=payload.to,
        actor=user,
        note=payload.note,
        scheduled_at=payload.scheduled_at,
    )
    return await _detail(db, post)


@router.post("/{post_id}/publish")
async def publish(db: Db, user: Me, post_id: int, push_wordpress: bool = True) -> dict:
    """F-07-17, F-07-21 — dang that ra ngoai.

    Thu tu: WordPress -> lay link -> Facebook -> first comment. Xem lyle do
    trong services/publishing.py.
    """
    post = await _get_post(db, post_id)
    if post.status not in ("approved", "published"):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Bài đang ở '{post.status}', phải được duyệt trước khi đăng.",
        )
    if post.author_id != user.id and not at_least(user, "leader"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Không phải bài của bạn.")

    wp = None
    if push_wordpress and post.website_id:
        wp = await publishing.push_to_wordpress(db, post)

    if post.publish_type == "manual":
        # Dang tay: he thong khong goi Facebook, cho nguoi dung xac nhan live link.
        return {
            "ok": True,
            "manual": True,
            "message": "Bài đã sẵn sàng. Đăng tay rồi dán Live Link để xác nhận.",
            "wordpress": wp,
        }

    fb = await publishing.publish_to_facebook(db, post)
    if fb.get("ok"):
        await workflow.transition_post(
            db, post=post, to="published", actor=user, note="Đăng qua Graph API"
        )
    return {"ok": fb.get("ok", False), "facebook": fb, "wordpress": wp}


@router.post("/{post_id}/confirm-manual", response_model=Ok)
async def confirm_manual(db: Db, user: Me, post_id: int, payload: ConfirmManualIn) -> Ok:
    """F-07-19 — xac nhan dang tay bang Live Link."""
    post = await _get_post(db, post_id)
    await publishing.confirm_manual(db, post, payload.live_link)
    if post.status != "published":
        await workflow.transition_post(
            db, post=post, to="published", actor=user, note="Xác nhận đăng tay"
        )
    return Ok(message="Đã xác nhận đăng tay thành công.")


@router.post("/{post_id}/first-comment", response_model=Ok)
async def repost_first_comment(db: Db, user: Me, post_id: int) -> Ok:
    """Dang lai first comment khi lan truoc that bai."""
    post = await _get_post(db, post_id)
    if not post.fb_post_id:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Bài chưa có ID bài Facebook để gắn comment."
        )
    token = await publishing.page_token(db, post.fanpage_id or 0)
    if not token:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Fanpage không còn token sống.")

    from app.services import facebook

    link = await publishing.resolve_comment_link(db, post)
    parts = [
        p
        for p in (
            (post.first_comment_text or "").strip() or None,
            publishing.wrap_facebook_link(link) if link else None,
        )
        if p
    ]
    if not parts:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Chưa có nội dung comment.")
    res = await facebook.publish_comment(post.fb_post_id, token, message="\n".join(parts))
    post.first_comment_posted = res.ok
    if not res.ok:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=res.message)
    return Ok(message="Đã đăng first comment.")
