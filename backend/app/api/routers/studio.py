"""Module 8 / 9 / 14 — AI Writer, Auto Video, Spy Ideas."""

from __future__ import annotations

from fastapi import BackgroundTasks, HTTPException, Query, status
from sqlalchemy import delete, func, select

from app.api.deps import Db, Me, RequireLeader, RequireManager, visible_ids
from app.api.route import CommitRouter
from app.core.clock import now_utc
from app.models import AiJob, Post, SpyIdea, SpyPostSnapshot, User, VideoJob
from app.schemas import (
    AiJobIn,
    AiJobOut,
    CheckLinkIn,
    Ok,
    SpyIdeaIn,
    SpyIdeaOut,
    SpySnapshotIn,
    SpyTagIn,
    VideoJobIn,
    VideoJobOut,
)
from app.services import ai_writer, audit, config_store, spy
from app.services.rbac import at_least

router = CommitRouter(tags=["studio"])


# ================================================================== AI Writer

ai = CommitRouter(prefix="/ai")


@ai.get("/jobs", response_model=list[AiJobOut])
async def list_jobs(db: Db, user: Me, limit: int = 100) -> list[AiJobOut]:
    """FE poll 5s endpoint nay de biet bai viet xong chua (F-08-04)."""
    q = select(AiJob).order_by(AiJob.id.desc()).limit(limit)
    if not at_least(user, "leader"):
        q = q.where(AiJob.requested_by_id == user.id)
    rows = list((await db.execute(q)).scalars())
    return [AiJobOut.model_validate(r) for r in rows]


@ai.get("/jobs/{job_id}", response_model=AiJobOut)
async def get_job(db: Db, user: Me, job_id: int) -> AiJobOut:
    row = (await db.execute(select(AiJob).where(AiJob.id == job_id))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Job không tồn tại.")
    return AiJobOut.model_validate(row)


@ai.post("/jobs", response_model=AiJobOut, status_code=202)
async def create_job(
    db: Db, user: Me, tasks: BackgroundTasks, payload: AiJobIn
) -> AiJobOut:
    """F-08-01, F-08-02 — tra ve NGAY, AI viet duoi nen.

    Tao san mot bai draft gan voi job de nguoi dung thay dong "AI dang viet..."
    trong danh sach bai thay vi khong thay gi.
    """
    from app.api.routers.posts import default_website, slugify
    from app.services.slug import refresh_post_slug

    provider = await config_store.get(db, "ai_provider", "openai")
    model = await config_store.get(db, "ai_model")
    words = payload.target_words or await config_store.get_int(db, "ai_target_words", 900)

    placeholder = Post(
        title=payload.prompt[:120],
        slug=slugify(payload.prompt[:80]),
        status="draft",
        body="",
        fanpage_id=payload.fanpage_id,
        website_id=await default_website(db, payload.fanpage_id, payload.website_id),
        cloaked_domain_id=payload.cloaked_domain_id,
        author_id=user.id,
        thumbnail_url=payload.thumbnail_url,
        publish_type=payload.publish_type,
        first_comment_text=payload.first_comment_text,
        first_comment_link=payload.first_comment_link,
        scheduled_at=payload.scheduled_at,
        ai_generated=True,
    )
    await refresh_post_slug(db, placeholder)
    db.add(placeholder)
    await db.flush()

    job = AiJob(
        kind=payload.kind,
        status="queued",
        prompt=payload.prompt,
        source_url=payload.source_url,
        provider=provider,
        model=model,
        target_words=words,
        post_id=placeholder.id,
        requested_by_id=user.id,
    )
    db.add(job)
    await db.flush()
    await audit.log(
        db, actor=user, action="ai.job", entity="ai_job", entity_id=job.id,
        summary=f"Đặt AI viết bài: {payload.prompt[:60]}",
    )
    job_id = job.id
    await db.commit()

    # Chay duoi nen voi session rieng — session cua request da dong.
    async def _run(jid: int) -> None:
        from app.db.session import SessionLocal

        async with SessionLocal() as session:
            await ai_writer.run_job(session, jid)

    tasks.add_task(_run, job_id)
    return AiJobOut.model_validate(job)


# ================================================================== Auto Video

videos = CommitRouter(prefix="/videos")

# Nhac nen co san. Danh sach cung o day thay vi bang DB vi file nhac la tai
# nguyen trong repo/CDN, khong phai du lieu nguoi dung tao.
AUDIOS = [
    {"id": "upbeat-01", "name": "Upbeat 1", "duration_sec": 60},
    {"id": "calm-01", "name": "Calm 1", "duration_sec": 90},
    {"id": "drama-01", "name": "Drama 1", "duration_sec": 75},
    {"id": "news-01", "name": "News 1", "duration_sec": 45},
]


@videos.get("/audios")
async def list_audios(user: Me) -> list[dict]:
    """F-09-04."""
    return AUDIOS


@videos.get("/jobs", response_model=list[VideoJobOut])
async def list_video_jobs(db: Db, user: Me, limit: int = 100) -> list[VideoJobOut]:
    q = (
        select(VideoJob, Post.title)
        .outerjoin(Post, Post.id == VideoJob.post_id)
        .order_by(VideoJob.id.desc())
        .limit(limit)
    )
    if not at_least(user, "leader"):
        q = q.where(VideoJob.requested_by_id == user.id)
    rows = (await db.execute(q)).all()
    return [
        VideoJobOut(
            **{c.name: getattr(j, c.name) for c in VideoJob.__table__.columns},
            post_title=title,
        )
        for j, title in rows
    ]


@videos.get("/status/{job_id}", response_model=VideoJobOut)
async def video_status(db: Db, user: Me, job_id: int) -> VideoJobOut:
    """F-09-07 — FE poll endpoint nay de ve progress."""
    row = (await db.execute(select(VideoJob).where(VideoJob.id == job_id))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Job không tồn tại.")
    return VideoJobOut(**{c.name: getattr(row, c.name) for c in VideoJob.__table__.columns})


@videos.post("/jobs", response_model=VideoJobOut, status_code=202)
async def create_video_job(db: Db, user: Me, payload: VideoJobIn) -> VideoJobOut:
    """F-09-01..07 — dat job render.

    LUU Y: engine render video chua noi vao day. Job duoc tao va cho o trang
    thai "queued"; khi noi engine thi chi can mot worker doc bang nay. Khong
    gia lap tien do de UI khoi bao "xong" trong khi khong co file nao.
    """
    post = (
        await db.execute(select(Post).where(Post.id == payload.post_id, Post.is_deleted.is_(False)))
    ).scalar_one_or_none()
    if post is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Bài viết không tồn tại.")
    row = VideoJob(
        **payload.model_dump(exclude={"post_id"}),
        post_id=payload.post_id,
        status="queued",
        requested_by_id=user.id,
    )
    db.add(row)
    await db.flush()
    await audit.log(
        db, actor=user, action="video.job", entity="video_job", entity_id=row.id,
        summary=f"Đặt render video cho bài #{payload.post_id}",
    )
    return VideoJobOut(
        **{c.name: getattr(row, c.name) for c in VideoJob.__table__.columns},
        post_title=post.title,
    )


@videos.post("/jobs/{job_id}/attach", response_model=Ok)
async def attach_video(db: Db, user: Me, job_id: int) -> Ok:
    """F-09-08 — "Luu vao bai viet"."""
    row = (await db.execute(select(VideoJob).where(VideoJob.id == job_id))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Job không tồn tại.")
    if not row.output_url:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Video chưa render xong.")
    post = (
        await db.execute(select(Post).where(Post.id == row.post_id))
    ).scalar_one_or_none()
    if post is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Bài viết không tồn tại.")
    post.video_url = row.output_url
    return Ok(message="Đã lưu video vào bài viết.")


# ================================================================== Spy Ideas

spy_router = CommitRouter(prefix="/spy-ideas")


@spy_router.get("", response_model=list[SpyIdeaOut])
async def list_ideas(
    db: Db,
    user: Me,
    topic: str | None = None,
    parent_only: bool = False,
    parent_id: int | None = None,
    limit: int = 200,
) -> list[SpyIdeaOut]:
    q = (
        select(SpyIdea, User.full_name)
        .outerjoin(User, User.id == SpyIdea.captured_by_id)
        .order_by(SpyIdea.score.desc(), SpyIdea.id.desc())
        .limit(limit)
    )
    if topic:
        q = q.where(SpyIdea.topic == topic)
    if parent_only:
        q = q.where(SpyIdea.parent_id.is_(None))
    if parent_id:
        q = q.where(SpyIdea.parent_id == parent_id)
    rows = (await db.execute(q)).all()
    counts = {
        pid: int(c or 0)
        for pid, c in (
            await db.execute(
                select(SpyIdea.parent_id, func.count(SpyIdea.id))
                .where(SpyIdea.parent_id.is_not(None))
                .group_by(SpyIdea.parent_id)
            )
        ).all()
    }
    return [
        SpyIdeaOut(
            **{c.name: getattr(i, c.name) for c in SpyIdea.__table__.columns},
            captured_by_name=name,
            children_count=counts.get(i.id, 0),
        )
        for i, name in rows
    ]


@spy_router.get("/stats")
async def idea_stats(db: Db, user: Me) -> dict:
    """F-14-01."""
    return await spy.stats(db)


@spy_router.get("/trending")
async def trending(db: Db, user: Me, hours: int = 48, limit: int = 20) -> list[dict]:
    """F-5B-14 — xep hang theo TOC DO viral, khong phai tong tuong tac."""
    return await spy.trending(db, hours=hours, limit=limit)


@spy_router.post("/check-link")
async def check_link(db: Db, user: Me, payload: CheckLinkIn) -> dict:
    """F-14-03 — phan nhanh Pioneer / Deep Diver."""
    return await spy.check_link(db, payload.url)


@spy_router.post("", response_model=SpyIdeaOut, status_code=201)
async def create_idea(db: Db, user: Me, payload: SpyIdeaIn) -> SpyIdeaOut:
    """F-14-04, F-14-05, F-14-06."""
    if payload.parent_id and not (payload.new_angle or "").strip():
        # F-14-05: link da co nguoi lay, phai noi ro khai thac khac cho nao.
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Link này đã có người lấy. Phải nhập góc nhìn / hướng khai thác MỚI.",
        )
    row = await spy.create(db, payload=payload.model_dump(), actor=user)
    await audit.log(
        db, actor=user, action="spy.create", entity="spy_idea", entity_id=row.id,
        summary=f"Lưu ý tưởng: {(row.title or row.source_page_name)[:60]}",
    )
    return SpyIdeaOut(
        **{c.name: getattr(row, c.name) for c in SpyIdea.__table__.columns},
        captured_by_name=user.full_name,
    )


@spy_router.patch("/{idea_id}", response_model=SpyIdeaOut)
async def tag_idea(db: Db, user: RequireLeader, idea_id: int, payload: SpyTagIn) -> SpyIdeaOut:
    """F-14-08 — tag core_emotion / click_trigger."""
    row = (await db.execute(select(SpyIdea).where(SpyIdea.id == idea_id))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Ý tưởng không tồn tại.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    return SpyIdeaOut(**{c.name: getattr(row, c.name) for c in SpyIdea.__table__.columns})


@spy_router.delete("/{idea_id}", response_model=Ok)
async def delete_idea(db: Db, user: Me, idea_id: int) -> Ok:
    """F-G-11 — xoa y tuong. Nguoi mang ve hoac admin / manager.

    Y tuong goc da co nguoi "dao sau" (bai con) thi chan: xoa goc thi bai con mat
    nguon, va diem cua nguoi khac bi anh huong.
    """
    row = await db.get(SpyIdea, idea_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Ý tưởng không tồn tại.")
    if row.captured_by_id != user.id and not at_least(user, "manager"):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="Chỉ người mang ý tưởng về hoặc quản lý mới xóa được."
        )
    children = (
        await db.execute(select(func.count(SpyIdea.id)).where(SpyIdea.parent_id == row.id))
    ).scalar_one()
    if children:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Ý tưởng này đã có {children} bài đào sâu, không xóa được.",
        )
    # FK CASCADE khong chay tren SQLite neu tat foreign_keys — xoa tay cho chac.
    await db.execute(delete(SpyPostSnapshot).where(SpyPostSnapshot.spy_idea_id == row.id))
    await audit.log(
        db, actor=user, action="spy_idea.delete", entity="spy_idea", entity_id=row.id,
        summary=f"Xóa ý tưởng '{(row.title or row.source_page_name)[:80]}'",
        level="warning",
    )
    await db.delete(row)
    return Ok(message="Đã xóa ý tưởng.")


@spy_router.post("/{idea_id}/snapshot", response_model=Ok)
async def snapshot(db: Db, user: Me, idea_id: int, payload: SpySnapshotIn) -> Ok:
    """F-5B-14 — chup lai tuong tac, he thong tu tinh velocity."""
    row = (await db.execute(select(SpyIdea).where(SpyIdea.id == idea_id))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Ý tưởng không tồn tại.")
    snap = await spy.add_snapshot(
        db,
        idea=row,
        reactions=payload.reactions,
        comments=payload.comments,
        shares=payload.shares,
    )
    return Ok(message=f"Đã chụp. Velocity: {snap.velocity}/giờ.")


router.include_router(ai)
router.include_router(videos)
router.include_router(spy_router)
