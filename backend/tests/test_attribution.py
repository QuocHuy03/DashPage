"""F-G-01 / F-G-12 — slug mang ma nhan dien va quy traffic ve TAC GIA bai.

Sai o day la sai luong: traffic cua nguoi nay chay sang nguoi khac.

Gia tri mong doi cua slug duoc TINH TAY theo ham JS ban goc (khong chay code
ban goc trong test), vd base36 cua bytes "123" = 0x313233 = 3224115 -> b7d01.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import delete, func, select, update

from app.db.session import SessionLocal
from app.models import Fanpage, PageHolding, TrafficPageDaily, User, UserTrafficDaily
from app.services.slug import (
    build_post_slug,
    page_code,
    parse_post_slug,
    slug_from_path,
)

from .conftest import auth, login

NOW = 1765000000
# Khoang ngay rieng cua file nay — khong dung vao so cua test khac.
D1 = date(2020, 1, 10)
D2 = date(2020, 1, 11)


# ------------------------------------------------------------------ slug thuan


def test_page_code_is_base36_of_utf8_bytes():
    assert page_code("123") == "b7d01"
    assert page_code("") == ""
    assert page_code(None) == ""


def test_build_slug_shape():
    s = build_post_slug("Cách nấu phở bò ngon", "123", "Writer01", now=NOW)
    assert s == "cach-nau-pho-bo-ngon-1765000000-b7d01-writer01"


def test_build_slug_strips_symbols_and_d():
    s = build_post_slug("  Đường đi!! @#$  ---  ", None, None, now=NOW)
    assert s == "duong-di-1765000000"


def test_long_title_is_cut_and_tail_kept():
    title = "Tiêu đề rất dài " * 20
    s = build_post_slug(title, "123", "writer01", now=NOW)
    assert len(s) <= 100
    assert s.endswith("-1765000000-b7d01-writer01")
    assert not s.startswith("-") and "--" not in s


def test_edit_keeps_old_timestamp():
    old = "tieu-de-cu-1733550000-b7d01-writer01"
    s = build_post_slug("Tiêu đề mới", "123", "writer01", old, now=NOW)
    assert s == "tieu-de-moi-1733550000-b7d01-writer01"
    # 13 so (ms) cung duoc giu
    s13 = build_post_slug("Mới", "123", "writer01", "cu-1733550000123-b7d01-writer01", now=NOW)
    assert "-1733550000123-" in s13


def test_edit_old_plain_slug_gets_new_timestamp():
    s = build_post_slug("Bài cũ", "123", "w", "bai-cu", now=NOW)
    assert s == "bai-cu-1765000000-b7d01-w"


def test_parse_and_path():
    assert parse_post_slug("ten-bai-1765000000-b7d01-writer01") == (
        "1765000000",
        ["b7d01", "writer01"],
    )
    assert parse_post_slug("ten-bai-1765000000") == ("1765000000", [])
    assert parse_post_slug("ten-bai-khong-co-ma") is None
    assert slug_from_path("/chuyen-muc/Ten-Bai/?utm=1") == "ten-bai"
    assert slug_from_path("/") == ""


# ------------------------------------------------------------------ quy traffic


async def _setup_usernames() -> dict[str, int]:
    async with SessionLocal() as db:
        ids = {}
        for email, uname in (("writer@test.vn", "writer01"), ("writer2@test.vn", "writer02")):
            await db.execute(update(User).where(User.email == email).values(username=uname))
            ids[uname] = (await db.execute(select(User.id).where(User.email == email))).scalar_one()
        await db.execute(delete(TrafficPageDaily).where(TrafficPageDaily.date.in_([D1, D2])))
        await db.commit()
        return ids


async def _user_sessions(uid: int) -> int:
    async with SessionLocal() as db:
        return int(
            (
                await db.execute(
                    select(func.coalesce(func.sum(UserTrafficDaily.ga4_sessions), 0)).where(
                        UserTrafficDaily.user_id == uid, UserTrafficDaily.date.in_([D1, D2])
                    )
                )
            ).scalar_one()
        )


async def test_traffic_goes_to_post_author(client):
    ids = await _setup_usernames()
    async with SessionLocal() as db:
        page = (await db.execute(select(Fanpage).order_by(Fanpage.id).limit(1))).scalar_one()
        page_id, site_id, fb_page_id = page.id, page.website_id, page.page_id

    w1 = await login(client, "writer@test.vn")
    w2 = await login(client, "writer2@test.vn")
    r1 = await client.post(
        "/api/posts", headers=auth(w1), json={"title": "Bài của writer một", "fanpage_id": page_id}
    )
    r2 = await client.post(
        "/api/posts", headers=auth(w2), json={"title": "Bài của writer hai", "fanpage_id": page_id}
    )
    assert r1.status_code == 201, r1.text
    assert r2.status_code == 201, r2.text
    s1, s2 = r1.json()["slug"], r2.json()["slug"]
    code = page_code(fb_page_id)
    assert s1.endswith(f"-{code}-writer01")
    assert s2.endswith(f"-{code}-writer02")

    # Bai tao ngoai he thong nhung dung dinh dang slug -> quy qua phan duoi.
    outside = f"bai-ngoai-he-thong-1700000000-{code}-writer02"

    m = await login(client, "manager@test.vn")
    pages = [
        {"website_id": site_id, "date": str(D1), "page_path": f"/{s1}/", "ga4_sessions": 100},
        {"website_id": site_id, "date": str(D1), "page_path": f"/{s2}/", "ga4_sessions": 30},
        {"website_id": site_id, "date": str(D2), "page_path": f"/{s1}/", "ga4_sessions": 50},
        {"website_id": site_id, "date": str(D2), "page_path": f"/{outside}/", "ga4_sessions": 7},
        {"website_id": site_id, "date": str(D2), "page_path": "/gioi-thieu/", "ga4_sessions": 999},
        {"website_id": site_id, "date": str(D2), "page_path": "(other)", "ga4_sessions": 5},
    ]
    res = await client.post("/api/traffic/ingest", headers=auth(m), json={"pages": pages})
    assert res.status_code == 200, res.text

    assert await _user_sessions(ids["writer01"]) == 150
    assert await _user_sessions(ids["writer02"]) == 37

    # Idempotent: gui lai y het -> khong nhan doi.
    res = await client.post("/api/traffic/ingest", headers=auth(m), json={"pages": pages})
    assert res.status_code == 200, res.text
    assert await _user_sessions(ids["writer01"]) == 150
    assert await _user_sessions(ids["writer02"]) == 37

    async with SessionLocal() as db:
        matches = {
            k: v
            for k, v in (
                await db.execute(
                    select(TrafficPageDaily.match, func.count())
                    .where(TrafficPageDaily.date.in_([D1, D2]))
                    .group_by(TrafficPageDaily.match)
                )
            ).all()
        }
    assert matches == {"post": 3, "slug_parse": 1, "none": 2}


async def test_unattributed_report(client):
    m = await login(client, "manager@test.vn")
    res = await client.get("/api/traffic/unattributed?days=365", headers=auth(m))
    assert res.status_code == 200, res.text
    body = res.json()
    # 365 ngay gan nhat khong chua 2020 -> bao cao rong nhung dung dang.
    assert body["unattributed_sessions"] == 0
    assert body["top"] == []


async def test_removed_holding_keeps_author_traffic(client):
    """F-G-12 — go page khoi nguoi cam roi tinh lai: traffic cu khong doi chu."""
    from app.core.clock import now_utc

    async with SessionLocal() as db:
        writer_id = (
            await db.execute(select(User.id).where(User.email == "writer@test.vn"))
        ).scalar_one()
        await db.execute(
            update(PageHolding)
            .where(PageHolding.user_id == writer_id, PageHolding.removed_at.is_(None))
            .values(removed_at=now_utc(), removed_reason="test")
        )
        await db.commit()
    assert await _user_sessions(writer_id) == 150

    m = await login(client, "manager@test.vn")
    try:
        res = await client.post("/api/traffic/recompute?period=2020-01", headers=auth(m))
        assert res.status_code == 200, res.text
        assert await _user_sessions(writer_id) == 150
    finally:
        async with SessionLocal() as db:
            await db.execute(
                update(PageHolding)
                .where(PageHolding.user_id == writer_id, PageHolding.removed_reason == "test")
                .values(removed_at=None, removed_reason=None)
            )
            await db.commit()


async def test_client_slug_is_ignored(client):
    w1 = await login(client, "writer@test.vn")
    async with SessionLocal() as db:
        page_id = (await db.execute(select(Fanpage.id).order_by(Fanpage.id).limit(1))).scalar_one()
    res = await client.post(
        "/api/posts",
        headers=auth(w1),
        json={"title": "Slug tự đặt", "fanpage_id": page_id, "slug": "slug-tu-dat"},
    )
    assert res.status_code == 201, res.text
    assert res.json()["slug"] != "slug-tu-dat"
    assert res.json()["slug"].endswith("-writer01")
