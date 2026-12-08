"""Dot 5 (GAP_PLAN): sua sau dot ra soat 08/12/2026."""

from __future__ import annotations

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import User

from .conftest import auth, login


async def _uid(email: str) -> int:
    async with SessionLocal() as db:
        return (await db.execute(select(User.id).where(User.email == email))).scalar_one()


# ------------------------------------------------------------------ 5a-1 bao mat


async def test_nhan_vien_khong_doc_duoc_cham_cong_nguoi_khac(client):
    emp = await login(client, "employee@test.vn")
    me = await _uid("employee@test.vn")
    other = await _uid("writer@test.vn")

    own = await client.get(f"/api/attendance?user_id={me}", headers=auth(emp))
    assert own.status_code == 200, own.text
    leak = await client.get(f"/api/attendance?user_id={other}", headers=auth(emp))
    assert leak.status_code == 403

    # Quan ly van xem duoc bat ky ai.
    mgr = await login(client, "manager@test.vn")
    assert (
        await client.get(f"/api/attendance?user_id={other}", headers=auth(mgr))
    ).status_code == 200


async def test_leader_chi_xem_page_cua_nguoi_trong_team(client):
    admin = await login(client, "admin@test.vn")
    leader = await login(client, "promoted@test.vn")
    me = await _uid("promoted@test.vn")

    teams = (await client.get("/api/teams", headers=auth(admin))).json()
    my_team = next((t["id"] for t in teams if t["leader_id"] == me), None)
    outsider = await _uid("manager@test.vn")
    async with SessionLocal() as db:
        team_of_outsider = (
            await db.execute(select(User.team_id).where(User.id == outsider))
        ).scalar_one()
    if my_team is not None and team_of_outsider == my_team:
        return  # seed dat ca hai cung team: khong co gi de kiem

    for url in (
        f"/api/fanpages/holdings/of/{outsider}",
        f"/api/reports/user/{outsider}/pages",
    ):
        res = await client.get(url, headers=auth(leader))
        assert res.status_code == 403, (url, res.status_code)
        assert (await client.get(url, headers=auth(admin))).status_code == 200


# ------------------------------------------------------------------ 5a-2 yeu cau doi trang thai


async def _xin_dinh_chi(client, token: str, fanpage_id: int) -> int:
    # 'restricted' khong bao gio bi cong chan F-05-14 chan, nen dung de tao yeu cau.
    res = await client.post(
        "/api/fanpages/requests/status",
        headers=auth(token),
        json={"fanpage_id": fanpage_id, "requested_status": "restricted", "reason": "test"},
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


async def test_leader_khong_duyet_yeu_cau_ngoai_team_va_cua_chinh_minh(client):
    leader = await login(client, "promoted@test.vn")
    mgr = await login(client, "manager@test.vn")
    emp = await login(client, "employee@test.vn")

    outsider_req = await _xin_dinh_chi(client, mgr, 1)
    own_req = await _xin_dinh_chi(client, leader, 2)
    team_req = await _xin_dinh_chi(client, emp, 3)

    reject = {"approve": False, "note": "không hợp lệ"}
    url = "/api/fanpages/requests/status/{}/review"
    res = await client.post(url.format(outsider_req), headers=auth(leader), json=reject)
    assert res.status_code == 403, res.text
    res = await client.post(url.format(own_req), headers=auth(leader), json=reject)
    assert res.status_code == 403, res.text
    res = await client.post(url.format(team_req), headers=auth(leader), json=reject)
    assert res.status_code == 200, res.text

    # Nhan vien chi thay yeu cau cua minh; leader khong thay yeu cau cua manager.
    mine = (await client.get("/api/fanpages/requests/status", headers=auth(emp))).json()
    me = await _uid("employee@test.vn")
    assert mine and all(r["requested_by_id"] == me for r in mine)
    seen = {
        r["id"]
        for r in (await client.get("/api/fanpages/requests/status", headers=auth(leader))).json()
    }
    assert outsider_req not in seen and team_req in seen


async def test_hang_doi_dem_yeu_cau_doi_chi_tieu(client):
    admin = await login(client, "admin@test.vn")
    emp = await login(client, "writer@test.vn")  # seed chi giao page cho writer
    pages = (await client.get("/api/auth/my-pages", headers=auth(emp))).json()
    assert pages, "seed phai giao page cho writer"
    page = pages[0]
    res = await client.post(
        "/api/fanpages/requests/limit",
        headers=auth(emp),
        json={
            "reason": "tăng chỉ tiêu",
            "items": [
                {
                    "fanpage_id": page["fanpage_id"],
                    "old_limit": page["daily_post_limit"],
                    "new_limit": page["daily_post_limit"] + 1,
                }
            ],
        },
    )
    assert res.status_code == 201, res.text

    queues = (await client.get("/api/dashboard/queues", headers=auth(admin))).json()
    item = next((q for q in queues if q["kind"] == "limit_request"), None)
    assert item is not None and item["count"] >= 1


# ------------------------------------------------------------------ 5a-7 website cua bai


async def test_bai_khong_chon_website_lay_website_cua_fanpage(client):
    admin = await login(client, "admin@test.vn")
    page = (await client.get("/api/fanpages/1", headers=auth(admin))).json()
    assert page["website_id"], "seed phai gan website cho fanpage"

    res = await client.post(
        "/api/posts", headers=auth(admin), json={"title": "Bài thử website", "fanpage_id": 1}
    )
    assert res.status_code == 201, res.text
    assert res.json()["website_id"] == page["website_id"]

    # Chon website ro rang thi giu nguyen lua chon.
    res = await client.post(
        "/api/posts",
        headers=auth(admin),
        json={"title": "Bài không website", "fanpage_id": 1, "website_id": page["website_id"]},
    )
    assert res.json()["website_id"] == page["website_id"]


async def test_hr_csv_tai_duoc_kem_token(client):
    mgr = await login(client, "manager@test.vn")
    res = await client.get("/api/reports/hr.csv", headers=auth(mgr))
    assert res.status_code == 200
    assert res.text.startswith("\ufeff")
    emp = await login(client, "employee@test.vn")
    assert (await client.get("/api/reports/hr.csv", headers=auth(emp))).status_code == 403


# ------------------------------------------------------------------ 5a-8 xoa bai + lich su


async def test_lich_su_bai_chi_tac_gia_hoac_leader_va_xoa_bai(client):
    writer = await login(client, "writer@test.vn")
    created = await client.post(
        "/api/posts", headers=auth(writer), json={"title": "Bài của writer", "fanpage_id": 1}
    )
    pid = created.json()["id"]
    await client.post(f"/api/posts/{pid}/transition", headers=auth(writer), json={"to": "pending"})

    hist = await client.get(f"/api/posts/{pid}/revisions", headers=auth(writer))
    assert hist.status_code == 200
    assert hist.json() and hist.json()[0]["actor_name"]

    other = await login(client, "writer2@test.vn")
    assert (await client.get(f"/api/posts/{pid}/revisions", headers=auth(other))).status_code == 403
    assert (await client.delete(f"/api/posts/{pid}", headers=auth(other))).status_code == 403

    assert (await client.delete(f"/api/posts/{pid}", headers=auth(writer))).status_code == 200
    ids = {p["id"] for p in (await client.get("/api/posts", headers=auth(writer))).json()}
    assert pid not in ids


# ------------------------------------------------------------------ 5a-9 thong bao trong app


async def test_bi_tu_choi_bai_thi_tac_gia_nhan_thong_bao(client):
    writer = await login(client, "writer@test.vn")
    pid = (
        await client.post(
            "/api/posts", headers=auth(writer), json={"title": "Bài chờ thông báo", "fanpage_id": 1}
        )
    ).json()["id"]
    await client.post(f"/api/posts/{pid}/transition", headers=auth(writer), json={"to": "pending"})

    admin = await login(client, "admin@test.vn")
    res = await client.post(
        f"/api/posts/{pid}/transition",
        headers=auth(admin),
        json={"to": "rejected", "note": "thiếu ảnh"},
    )
    assert res.status_code == 200, res.text

    items = (await client.get("/api/notifications?unread_only=true", headers=auth(writer))).json()
    mine = [i for i in items if "Bài chờ thông báo" in i["title"]]
    assert mine and "bị từ chối" in mine[0]["title"] and "thiếu ảnh" in mine[0]["body"]

    # Nguoi khac khong thay thong bao rieng cua writer.
    other = await login(client, "writer2@test.vn")
    seen = (await client.get("/api/notifications", headers=auth(other))).json()
    assert not any("Bài chờ thông báo" in i["title"] for i in seen)

    await client.post("/api/notifications/read-all", headers=auth(writer))
    left = (await client.get("/api/notifications?unread_only=true", headers=auth(writer))).json()
    assert not left


# ------------------------------------------------------------------ 5a-10 spy_page_snapshots


def test_lay_ten_page_tu_link_fb():
    from app.services.spy import page_ref_from_url as ref

    assert ref("https://www.facebook.com/tinnhanh24h/posts/123") == "tinnhanh24h"
    assert ref("https://m.facebook.com/permalink.php?story_fbid=1&id=998877") == "998877"
    assert ref("https://facebook.com/pg/abc/posts") == "abc"
    assert ref("https://facebook.com/groups/xyz/posts/1") is None
    assert ref("https://example.com/abc") is None
    assert ref(None) is None


async def test_job_chup_page_spy_idempotent(client, monkeypatch):
    from app.models import SpyIdea, SpyPageSnapshot
    from app.services import config_store, facebook, jobs
    from app.services.facebook import GraphResult

    async with SessionLocal() as db:
        db.add(
            SpyIdea(
                source_page_name="Đối thủ A",
                source_url="https://www.facebook.com/doithuA/posts/1",
                title="ý tưởng",
            )
        )
        await db.commit()

    calls: list[str] = []

    async def fake_info(page_id: str, token: str) -> GraphResult:
        calls.append(page_id)
        return GraphResult(
            ok=True,
            data={"name": "Đối thủ A", "fan_count": 1000, "followers_count": 1200,
                  "talking_about_count": 50},
        )

    real_get = config_store.get

    async def fake_get(db, key, default=None):
        if key in ("fb_app_id", "fb_app_secret"):
            return "x"
        return await real_get(db, key, default)

    monkeypatch.setattr(facebook, "page_info", fake_info)
    monkeypatch.setattr(config_store, "get", fake_get)

    for _ in range(2):  # chay hai lan khong nhan doi
        async with SessionLocal() as db:
            out = await jobs.snapshot_spy_pages(db)
            await db.commit()
        assert out["rows"] >= 1

    assert "doithuA" in calls
    async with SessionLocal() as db:
        rows = list(
            (
                await db.execute(select(SpyPageSnapshot).where(SpyPageSnapshot.page_ref == "doithuA"))
            ).scalars()
        )
    assert len(rows) == 1 and rows[0].followers_count == 1200


# ------------------------------------------------------------------ 5b quyen


async def test_pivot_traffic_chi_leader_tro_len(client):
    emp = await login(client, "employee@test.vn")
    assert (await client.get("/api/traffic/by-website", headers=auth(emp))).status_code == 403
    leader = await login(client, "promoted@test.vn")
    assert (await client.get("/api/traffic/by-website", headers=auth(leader))).status_code == 200


async def test_leader_sua_duoc_ban_ghi_traffic(client):
    leader = await login(client, "promoted@test.vn")
    rec = await client.post(
        "/api/traffic/records",
        headers=auth(leader),
        json={"fanpage_id": 1, "date": "2026-12-01", "views": 10},
    )
    assert rec.status_code == 201, rec.text
    rid = rec.json()["id"]
    res = await client.patch(
        f"/api/traffic/records/{rid}", headers=auth(leader), json={"views": 12}
    )
    assert res.status_code == 200, res.text
    assert res.json()["views"] == 12


async def test_manager_gan_nhan_su_vao_team(client):
    mgr = await login(client, "manager@test.vn")
    team = (
        await client.post("/api/teams", headers=auth(mgr), json={"name": "Team Mới 5b"})
    ).json()
    uid = await _uid("writer2@test.vn")
    res = await client.post(f"/api/teams/{team['id']}/members/{uid}", headers=auth(mgr))
    assert res.status_code == 200, res.text
    res = await client.patch(
        f"/api/teams/{team['id']}", headers=auth(mgr), json={"name": "Team Mới 5b (đổi)"}
    )
    assert res.status_code == 200 and res.json()["members_count"] == 1

    docs = await client.get("/api/api-keys/docs", headers=auth(mgr))
    assert docs.status_code == 200 and len(docs.json()["examples"]) == 4
