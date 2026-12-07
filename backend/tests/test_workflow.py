"""Vong doi bai viet + khoa bien tap."""

from __future__ import annotations

from .conftest import auth, login


async def _new_post(client, token, title="Bài test", fanpage_id=1) -> int:
    res = await client.post(
        "/api/posts",
        headers=auth(token),
        json={"title": title, "body": "nội dung " * 50, "fanpage_id": fanpage_id},
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


async def test_bai_moi_luon_la_draft(client):
    token = await login(client, "writer@test.vn")
    post_id = await _new_post(client, token, "Bài mới nhất")
    res = await client.get(f"/api/posts/{post_id}", headers=auth(token))
    assert res.json()["status"] == "draft"


async def test_writer_khong_tu_duyet_bai_minh(client):
    """Writer co requires_review=True khong duoc tu dat 'approved'."""
    token = await login(client, "writer@test.vn")
    post_id = await _new_post(client, token, "Bài tự duyệt")
    res = await client.post(
        f"/api/posts/{post_id}/transition", headers=auth(token), json={"to": "approved"}
    )
    assert res.status_code == 403, res.text


async def test_luong_di_day_du_draft_pending_approved(client):
    writer = await login(client, "writer@test.vn")
    admin = await login(client, "admin@test.vn")
    post_id = await _new_post(client, writer, "Bài đi đủ luồng")

    r1 = await client.post(
        f"/api/posts/{post_id}/transition", headers=auth(writer), json={"to": "pending"}
    )
    assert r1.status_code == 200 and r1.json()["status"] == "pending"

    r2 = await client.post(
        f"/api/posts/{post_id}/transition", headers=auth(admin), json={"to": "approved"}
    )
    assert r2.status_code == 200 and r2.json()["status"] == "approved"

    # Moi buoc phai co mot dong trong post_revisions.
    rev = await client.get(f"/api/posts/{post_id}/revisions", headers=auth(writer))
    assert [r["to_status"] for r in rev.json()] == ["approved", "pending", "draft"]


async def test_canh_khong_hop_le_bi_chan(client):
    """draft -> published truc tiep la khong duoc. Phai qua duyet."""
    writer = await login(client, "writer@test.vn")
    post_id = await _new_post(client, writer, "Bài nhảy cóc")
    res = await client.post(
        f"/api/posts/{post_id}/transition", headers=auth(writer), json={"to": "published"}
    )
    assert res.status_code == 409, res.text


async def test_tu_choi_bai_phai_co_ly_do(client):
    writer = await login(client, "writer@test.vn")
    admin = await login(client, "admin@test.vn")
    post_id = await _new_post(client, writer, "Bài bị từ chối")
    await client.post(
        f"/api/posts/{post_id}/transition", headers=auth(writer), json={"to": "pending"}
    )
    res = await client.post(
        f"/api/posts/{post_id}/transition", headers=auth(admin), json={"to": "rejected"}
    )
    assert res.status_code == 422
    assert "lý do" in res.json()["detail"].lower()

    ok = await client.post(
        f"/api/posts/{post_id}/transition",
        headers=auth(admin),
        json={"to": "rejected", "note": "Tiêu đề sai chính tả"},
    )
    assert ok.status_code == 200
    assert ok.json()["reject_reason"] == "Tiêu đề sai chính tả"


async def test_khong_dang_duoc_bai_cua_nguoi_khac(client):
    writer = await login(client, "writer@test.vn")
    other = await login(client, "writer2@test.vn")
    post_id = await _new_post(client, writer, "Bài của người khác")
    res = await client.post(
        f"/api/posts/{post_id}/transition", headers=auth(other), json={"to": "pending"}
    )
    assert res.status_code == 403


async def test_bai_khong_co_fanpage_khong_duyet_sang_published(client):
    """F-07-09 — fanpage la bat buoc khi dang."""
    admin = await login(client, "admin@test.vn")
    res = await client.post(
        "/api/posts",
        headers=auth(admin),
        json={"title": "Bài không fanpage", "body": "x"},
    )
    post_id = res.json()["id"]
    await client.post(
        f"/api/posts/{post_id}/transition", headers=auth(admin), json={"to": "approved"}
    )
    pub = await client.post(
        f"/api/posts/{post_id}/transition", headers=auth(admin), json={"to": "published"}
    )
    assert pub.status_code == 422
    assert "fanpage" in pub.json()["detail"].lower()


# ------------------------------------------------------------------ khoa


async def test_khoa_page_tra_409_khi_nguoi_khac_dang_giu(client):
    """F-05-12."""
    a = await login(client, "writer@test.vn")
    b = await login(client, "writer2@test.vn")

    r1 = await client.post("/api/fanpages/1/lock", headers=auth(a))
    assert r1.status_code == 200 and r1.json()["state"] == "mine"

    r2 = await client.post("/api/fanpages/1/lock", headers=auth(b))
    assert r2.status_code == 409
    assert "khóa bởi" in r2.json()["detail"].lower()


async def test_chu_khoa_mo_duoc_nguoi_khac_khong(client):
    a = await login(client, "writer@test.vn")
    b = await login(client, "writer2@test.vn")
    await client.post("/api/fanpages/2/lock", headers=auth(a))

    denied = await client.post("/api/fanpages/2/unlock", headers=auth(b))
    assert denied.status_code == 403

    ok = await client.post("/api/fanpages/2/unlock", headers=auth(a))
    assert ok.status_code == 200 and ok.json()["state"] == "free"


async def test_admin_mo_duoc_khoa_cua_nguoi_khac(client):
    a = await login(client, "writer@test.vn")
    admin = await login(client, "admin@test.vn")
    await client.post("/api/fanpages/3/lock", headers=auth(a))
    res = await client.post("/api/fanpages/3/unlock", headers=auth(admin))
    assert res.status_code == 200


async def test_lock_status_co_du_ba_trang_thai(client):
    """F-05-10 — cot khoa phai phan biet trong / minh giu / nguoi khac giu."""
    a = await login(client, "writer@test.vn")
    b = await login(client, "writer2@test.vn")
    await client.post("/api/fanpages/1/lock", headers=auth(a))

    seen_a = {
        r["state"] for r in (await client.get("/api/fanpages/lock-statuses", headers=auth(a))).json()
    }
    seen_b = {
        r["state"] for r in (await client.get("/api/fanpages/lock-statuses", headers=auth(b))).json()
    }
    assert "mine" in seen_a
    assert "other" in seen_b
    assert "free" in seen_a


async def test_khoa_het_han_coi_nhu_trong(client):
    """F-05-13 — TTL. Khoa qua han khong con chan ai."""
    from datetime import timedelta

    from sqlalchemy import select

    from app.core.clock import now_utc
    from app.db.session import SessionLocal
    from app.models import Fanpage

    a = await login(client, "writer@test.vn")
    b = await login(client, "writer2@test.vn")
    await client.post("/api/fanpages/2/lock", headers=auth(a))

    async with SessionLocal() as db:
        page = (await db.execute(select(Fanpage).where(Fanpage.id == 2))).scalar_one()
        page.locked_until = now_utc() - timedelta(minutes=1)
        await db.commit()

    res = await client.post("/api/fanpages/2/lock", headers=auth(b))
    assert res.status_code == 200, res.text
    assert res.json()["state"] == "mine"
