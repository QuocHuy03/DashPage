"""Dot 4 (GAP_PLAN): lich su dang nhap, sua traffic tay, sua dang ky KPI, xoa spy idea."""

from __future__ import annotations

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import ActivityLog, Website

from .conftest import auth, login


# ------------------------------------------------------------------ F-G-04


async def test_dang_nhap_that_bai_duoc_ghi_va_tra_cuu_duoc(client):
    """Dang nhap sai van ghi log (session rieng, khong bi rollback), co IP, khong co mat khau."""
    res = await client.post(
        "/api/auth/login-json", json={"email": "writer@test.vn", "password": "sai-mat-khau-123"}
    )
    assert res.status_code == 401
    res = await client.post(
        "/api/auth/login-json", json={"email": "khongco@test.vn", "password": "abcdefgh1"}
    )
    assert res.status_code == 401

    async with SessionLocal() as db:
        rows = list(
            (
                await db.execute(
                    select(ActivityLog).where(ActivityLog.action == "auth.login_failed")
                )
            ).scalars()
        )
    reasons = {(r.payload or {}).get("reason") for r in rows}
    assert {"bad_password", "unknown_user"} <= reasons
    for r in rows:
        assert "sai-mat-khau-123" not in (r.summary or "")
        assert "sai-mat-khau-123" not in str(r.payload)
        assert r.level == "warning"

    admin = await login(client, "admin@test.vn")
    failed = await client.get("/api/logs/logins?result=failed", headers=auth(admin))
    assert failed.status_code == 200, failed.text
    body = failed.json()
    assert body["total"] >= 2
    assert all(not i["ok"] for i in body["items"])
    assert any(i["login"] == "writer@test.vn" and i["user_id"] for i in body["items"])

    found = await client.get("/api/logs/logins?q=khongco", headers=auth(admin))
    assert [i["reason"] for i in found.json()["items"]] == ["unknown_user"]

    ok = await client.get("/api/logs/logins?result=ok", headers=auth(admin))
    assert ok.json()["total"] >= 1
    assert all(i["ok"] for i in ok.json()["items"])

    # Chi admin xem duoc.
    mgr = await login(client, "manager@test.vn")
    assert (await client.get("/api/logs/logins", headers=auth(mgr))).status_code == 403


# ------------------------------------------------------------------ F-G-09


async def test_sua_ban_ghi_traffic_tay(client):
    admin = await login(client, "admin@test.vn")
    async with SessionLocal() as db:
        site_id = (await db.execute(select(Website.id))).scalars().first()

    created = await client.post(
        "/api/traffic/records",
        headers=auth(admin),
        json={"website_id": site_id, "slug": "bai-a", "views": 100},
    )
    assert created.status_code == 201, created.text
    rec = created.json()

    patched = await client.patch(
        f"/api/traffic/records/{rec['id']}",
        headers=auth(admin),
        json={"views": 250, "note": "gõ nhầm"},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["views"] == 250
    assert patched.json()["slug"] == "bai-a"

    # Bo het lien ket -> 422, khong luu.
    orphan = await client.patch(
        f"/api/traffic/records/{rec['id']}", headers=auth(admin), json={"website_id": None}
    )
    assert orphan.status_code == 422

    writer = await login(client, "writer@test.vn")
    denied = await client.patch(
        f"/api/traffic/records/{rec['id']}", headers=auth(writer), json={"views": 1}
    )
    assert denied.status_code == 403

    missing = await client.patch(
        "/api/traffic/records/999999", headers=auth(admin), json={"views": 1}
    )
    assert missing.status_code == 404


# ------------------------------------------------------------------ F-G-10


async def test_tu_sua_dang_ky_kpi_khi_con_cho_duyet(client):
    period = "2031-05"
    emp = await login(client, "employee@test.vn")
    reg = await client.post(
        "/api/kpi/registrations",
        headers=auth(emp),
        json={"period": period, "target_traffic": 10_000},
    )
    assert reg.status_code == 201, reg.text
    reg_id = reg.json()["id"]

    edited = await client.patch(
        f"/api/kpi/registrations/{reg_id}",
        headers=auth(emp),
        json={"target_traffic": 15_000, "commitment": "cố gắng"},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["target_traffic"] == 15_000
    assert edited.json()["status"] == "pending"

    # Nguoi khac khong sua duoc, ke ca admin (admin dung duong duyet co sua).
    other = await login(client, "writer2@test.vn")
    assert (
        await client.patch(
            f"/api/kpi/registrations/{reg_id}", headers=auth(other), json={"target_traffic": 1}
        )
    ).status_code == 403

    admin = await login(client, "admin@test.vn")
    approved = await client.post(
        f"/api/kpi/registrations/{reg_id}/review", headers=auth(admin), json={"approve": True}
    )
    assert approved.status_code == 200, approved.text

    locked = await client.patch(
        f"/api/kpi/registrations/{reg_id}", headers=auth(emp), json={"target_traffic": 1}
    )
    assert locked.status_code == 409
    # Dang ky lai cung thang cung khong duoc ghi de so da duyet.
    again = await client.post(
        "/api/kpi/registrations",
        headers=auth(emp),
        json={"period": period, "target_traffic": 1},
    )
    assert again.status_code == 409

    # Admin mo lai thi sua duoc.
    await client.delete(f"/api/kpi/registrations/{reg_id}", headers=auth(admin))
    reopened = await client.patch(
        f"/api/kpi/registrations/{reg_id}", headers=auth(emp), json={"target_traffic": 12_000}
    )
    assert reopened.status_code == 200, reopened.text


# ------------------------------------------------------------------ F-G-11


async def test_xoa_spy_idea(client):
    writer = await login(client, "writer@test.vn")
    writer2 = await login(client, "writer2@test.vn")
    emp = await login(client, "employee@test.vn")
    manager = await login(client, "manager@test.vn")

    root = await client.post(
        "/api/spy-ideas",
        headers=auth(writer),
        json={"source_url": "https://fb.com/p/gap4-root", "title": "Ý tưởng gốc"},
    )
    assert root.status_code == 201, root.text
    root_id = root.json()["id"]
    child = await client.post(
        "/api/spy-ideas",
        headers=auth(writer2),
        json={
            "source_url": "https://fb.com/p/gap4-root",
            "title": "Đào sâu",
            "parent_id": root_id,
            "new_angle": "góc khác",
        },
    )
    assert child.status_code == 201, child.text
    child_id = child.json()["id"]
    snap = await client.post(
        f"/api/spy-ideas/{child_id}/snapshot",
        headers=auth(writer2),
        json={"reactions": 10, "comments": 1, "shares": 1},
    )
    assert snap.status_code == 200, snap.text

    # Goc co bai con -> chan.
    blocked = await client.delete(f"/api/spy-ideas/{root_id}", headers=auth(writer))
    assert blocked.status_code == 409
    # Nguoi khong lien quan -> 403.
    denied = await client.delete(f"/api/spy-ideas/{child_id}", headers=auth(emp))
    assert denied.status_code == 403

    # Chu y tuong xoa duoc bai con (ke ca co snapshot), roi goc het con thi xoa duoc.
    assert (
        await client.delete(f"/api/spy-ideas/{child_id}", headers=auth(writer2))
    ).status_code == 200
    # Quan ly xoa duoc y tuong cua nguoi khac.
    assert (
        await client.delete(f"/api/spy-ideas/{root_id}", headers=auth(manager))
    ).status_code == 200
    assert (
        await client.delete(f"/api/spy-ideas/{root_id}", headers=auth(manager))
    ).status_code == 404
