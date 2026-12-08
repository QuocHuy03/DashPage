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
