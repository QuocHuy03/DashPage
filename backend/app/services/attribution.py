"""Quy traffic tung duong dan ve bai / fanpage / TAC GIA (F-G-01).

Da chot: traffic cua mot bai tinh cho TAC GIA bai (nhu ban goc — username nam
trong slug). Page doi nguoi cam thi bai cu van tinh cho nguoi viet.

Thu tu quy, dung o buoc dau tien khop:
  1. slug cua duong dan == posts.slug       -> match='post'   (post.author_id)
  2. doc duoi slug: {ts}-{page_code}-{user} -> match='slug_parse'
  3. khong quy duoc                          -> match='none'   (khong tinh cho ai)

Chay lai cho ca khoang moi lan recompute, nen bai/username tao SAU khi co
traffic van nhan lai duoc so cu.
"""

from __future__ import annotations

from collections import Counter
from datetime import date
from typing import cast

from sqlalchemy import Table, bindparam, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Fanpage, Post, TrafficPageDaily, User
from app.services.slug import page_code, parse_post_slug, slug_from_path

_IN_CHUNK = 500


def _chunks(items: list, size: int = _IN_CHUNK):
    for i in range(0, len(items), size):
        yield items[i : i + size]


async def _post_map(db: AsyncSession, slugs: list[str]) -> dict[str, tuple[int, int | None, int]]:
    """slug -> (post_id, fanpage_id, author_id). Trung slug thi lay bai moi nhat."""
    out: dict[str, tuple[int, int | None, int]] = {}
    for chunk in _chunks(slugs):
        rows = (
            await db.execute(
                select(Post.slug, Post.id, Post.fanpage_id, Post.author_id)
                .where(Post.slug.in_(chunk), Post.is_deleted.is_(False))
                .order_by(Post.id)
            )
        ).all()
        for slug, pid, fid, aid in rows:
            out[slug.lower()] = (pid, fid, aid)
    return out


async def _code_map(db: AsyncSession) -> dict[str, int]:
    rows = (await db.execute(select(Fanpage.id, Fanpage.page_id))).all()
    return {page_code(pid): fid for fid, pid in rows if pid}


async def _user_map(db: AsyncSession) -> dict[str, int]:
    rows = (await db.execute(select(User.id, User.username).where(User.username.is_not(None)))).all()
    return {u.lower(): uid for uid, u in rows if u}


def resolve(
    page_path: str,
    posts: dict[str, tuple[int, int | None, int]],
    codes: dict[str, int],
    users: dict[str, int],
) -> tuple[int | None, int | None, int | None, str]:
    """-> (post_id, fanpage_id, user_id, match)."""
    slug = slug_from_path(page_path)
    if not slug or slug == "(other)":
        return None, None, None, "none"

    hit = posts.get(slug)
    if hit:
        pid, fid, aid = hit
        return pid, fid, aid, "post"

    parsed = parse_post_slug(slug)
    if not parsed:
        return None, None, None, "none"
    _, tail = parsed
    fanpage_id = user_id = None
    if len(tail) >= 2:
        fanpage_id = codes.get(tail[0])
        # username co the chua '-' -> phan con lai la username
        user_id = users.get("-".join(tail[1:]))
    elif len(tail) == 1:
        # Mot phan le: thu la page code truoc, khong thi la username.
        fanpage_id = codes.get(tail[0])
        if fanpage_id is None:
            user_id = users.get(tail[0])
    if user_id is None:
        return None, fanpage_id, None, "none"
    return None, fanpage_id, user_id, "slug_parse"


async def attribute_range(db: AsyncSession, start: date, end: date) -> Counter:
    """Dien lai post/fanpage/user/match cho moi dong trong [start, end). Tra so dong theo match."""
    paths = list(
        (
            await db.execute(
                select(TrafficPageDaily.page_path)
                .where(TrafficPageDaily.date >= start, TrafficPageDaily.date < end)
                .distinct()
            )
        ).scalars()
    )
    if not paths:
        return Counter()

    slugs = sorted({s for s in (slug_from_path(p) for p in paths) if s})
    posts = await _post_map(db, slugs)
    codes = await _code_map(db)
    users = await _user_map(db)

    params = []
    tally: Counter = Counter()
    for p in paths:
        pid, fid, uid, match = resolve(p, posts, codes, users)
        tally[match] += 1
        params.append({"p_path": p, "p_post": pid, "p_page": fid, "p_user": uid, "p_match": match})

    # Core UPDATE + executemany: ORM update() khong cho WHERE theo bindparam khi chay lo.
    t = cast(Table, TrafficPageDaily.__table__)
    stmt = (
        t.update()
        .where(
            t.c.page_path == bindparam("p_path"),
            t.c.date >= start,
            t.c.date < end,
        )
        .values(
            post_id=bindparam("p_post"),
            fanpage_id=bindparam("p_page"),
            user_id=bindparam("p_user"),
            match=bindparam("p_match"),
        )
    )
    for chunk in _chunks(params):
        await db.execute(stmt, chunk)
    return tally
