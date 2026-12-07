"""Dot 2 — upload anh, body HTML da loc, first comment gan day (F-G-02, 03, 05, 13).

HTML tu editor la du lieu nguoi dung, se hien cong khai tren WordPress: lot
script / on* / javascript: la XSS that. Upload nhan nham file khong phai anh
la de nguoi ta dung server lam cho chua file.
"""

from __future__ import annotations

from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Fanpage
from app.services import content_html

from .conftest import auth, login

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 64


# ------------------------------------------------------------------ HTML


def test_clean_html_strips_xss():
    dirty = (
        '<p onclick="steal()">Xin chào<script>alert(1)</script></p>'
        '<a href="javascript:alert(1)">x</a><img src="x" onerror="alert(1)">'
        "<iframe src='https://evil'></iframe>"
    )
    out = content_html.clean_html(dirty)
    for bad in ("<script", "onclick", "onerror", "javascript:", "iframe"):
        assert bad not in out
    assert "Xin chào" in out
    assert '<img src="x">' in out


def test_markdown_becomes_html():
    md = "## Mục 1\n\nĐoạn **đậm** và danh sách:\n\n- một\n- hai\n"
    out = content_html.to_post_html(md)
    assert "<h2>Mục 1</h2>" in out
    assert "<strong>đậm</strong>" in out
    assert "<li>một</li>" in out
    assert "#" not in out and "**" not in out


def test_plain_text_becomes_paragraphs_and_html_is_kept():
    out = content_html.to_post_html("Dòng một\n\nDòng hai")
    assert "<p>Dòng một</p>" in out and "<p>Dòng hai</p>" in out
    html = "<p>Đã là <em>HTML</em></p>"
    assert content_html.to_post_html(html) == html


def test_word_count_ignores_tags():
    assert content_html.text_word_count("<p>một <strong>hai</strong> ba</p><img src='x'>") == 3


def test_absolutize_media(monkeypatch):
    html = '<p><img src="/api/media/2026/12/a.jpg"><img src="https://cdn/x.jpg"></p>'
    monkeypatch.setattr(settings, "public_base_url", "")
    assert content_html.absolutize_media(html) == html
    monkeypatch.setattr(settings, "public_base_url", "https://dash.vn/")
    out = content_html.absolutize_media(html)
    assert 'src="https://dash.vn/api/media/2026/12/a.jpg"' in out
    assert 'src="https://cdn/x.jpg"' in out


# ------------------------------------------------------------------ upload


async def test_upload_image_then_serve(client):
    w = await login(client, "writer@test.vn")
    for data, ext in ((PNG, ".png"), (JPG, ".jpg"), (WEBP, ".webp")):
        res = await client.post(
            "/api/upload?filename=../../etc/passwd" + ext,
            headers={**auth(w), "Content-Type": "application/octet-stream"},
            content=data,
        )
        assert res.status_code == 200, res.text
        url = res.json()["url"]
        # Ten do server sinh: khong mang theo '..' hay ten goc.
        assert url.startswith("/api/media/") and url.endswith(ext)
        assert ".." not in url and "passwd" not in url
        assert res.json()["location"] == url

        got = await client.get(url)
        assert got.status_code == 200
        assert got.content == data


async def test_upload_rejects_non_image(client):
    w = await login(client, "writer@test.vn")
    for data in (b"<?php system($_GET['c']); ?>", b"<svg onload=alert(1)>", b"%PDF-1.7"):
        res = await client.post("/api/upload?filename=a.png", headers=auth(w), content=data)
        assert res.status_code == 415, res.text
    res = await client.post("/api/upload", headers=auth(w), content=b"")
    assert res.status_code == 400


async def test_upload_too_big(client, monkeypatch):
    monkeypatch.setattr(settings, "upload_max_mb", 1)
    w = await login(client, "writer@test.vn")
    res = await client.post(
        "/api/upload?filename=big.png", headers=auth(w), content=PNG + b"\x00" * (1024 * 1024)
    )
    assert res.status_code == 413


async def test_upload_requires_login(client):
    res = await client.post("/api/upload?filename=a.png", content=PNG)
    assert res.status_code == 401


# ------------------------------------------------------------------ bai viet


async def _page_id() -> int:
    async with SessionLocal() as db:
        return (await db.execute(select(Fanpage.id).order_by(Fanpage.id).limit(1))).scalar_one()


async def test_post_body_is_cleaned_html(client):
    w = await login(client, "writer@test.vn")
    res = await client.post(
        "/api/posts",
        headers=auth(w),
        json={
            "title": "Bài có markdown",
            "fanpage_id": await _page_id(),
            "body": "## Tiêu đề\n\nNội dung <script>x()</script> **đậm**",
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()["body"]
    assert "<h2>Tiêu đề</h2>" in body
    assert "<strong>đậm</strong>" in body
    assert "<script>" not in body

    pid = res.json()["id"]
    res = await client.patch(
        f"/api/posts/{pid}",
        headers=auth(w),
        json={"body": '<p onclick="x()">Sửa <img src="/api/media/a.png"></p>'},
    )
    assert res.status_code == 200, res.text
    assert res.json()["body"] == '<p>Sửa <img src="/api/media/a.png"></p>'
    assert res.json()["word_count"] == 1


async def test_recent_first_comments_dedup(client):
    w = await login(client, "writer@test.vn")
    page = await _page_id()
    for i in range(3):
        res = await client.post(
            "/api/posts",
            headers=auth(w),
            json={
                "title": f"Bài fc {i}",
                "fanpage_id": page,
                # Hai bai dau trung nhau -> chi hien mot lan.
                "first_comment_text": "Đọc tiếp tại đây 👇" if i < 2 else "Link full",
                "first_comment_link": "https://x.vn/a" if i < 2 else None,
            },
        )
        assert res.status_code == 201, res.text

    res = await client.get(f"/api/posts/recent-first-comments?fanpage_id={page}", headers=auth(w))
    assert res.status_code == 200, res.text
    pairs = [(c["text"], c["link"]) for c in res.json()]
    assert pairs.count(("Đọc tiếp tại đây 👇", "https://x.vn/a")) == 1
    assert ("Link full", None) in pairs
