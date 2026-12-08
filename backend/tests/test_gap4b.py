"""Dot 4b (GAP_PLAN): cac muc ⏳ lam duoc khong can credential."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from app.core.clock import today_local
from app.db.session import SessionLocal
from app.models import Fanpage
from app.services import notify

from .conftest import auth, login


async def _country(client, token: str, name: str) -> int:
    res = await client.post(
        "/api/catalog", headers=auth(token), json={"kind": "country", "name": name}
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


# ------------------------------------------------------------------ F-06-09


async def test_domain_boc_loc_theo_quoc_gia(client):
    admin = await login(client, "admin@test.vn")
    vn = await _country(client, admin, "Gap4b Việt Nam")
    site = await client.post(
        "/api/websites", headers=auth(admin), json={"domain": "gap4b-cloak.vn"}
    )
    assert site.status_code == 201, site.text
    sid = site.json()["id"]

    a = await client.post(
        "/api/websites/cloaked",
        headers=auth(admin),
        json={"domain": "boc-a.gap4b.dev", "website_id": sid, "country_id": vn},
    )
    assert a.status_code == 201, a.text
    assert a.json()["country_name"] == "Gap4b Việt Nam"
    b = await client.post(
        "/api/websites/cloaked",
        headers=auth(admin),
        json={"domain": "boc-b.gap4b.dev", "website_id": sid},
    )
    assert b.status_code == 201, b.text

    res = await client.get(f"/api/websites/cloaked?country_id={vn}", headers=auth(admin))
    assert [r["domain"] for r in res.json()] == ["boc-a.gap4b.dev"]
    allrows = await client.get(f"/api/websites/cloaked?website_id={sid}", headers=auth(admin))
    assert {r["domain"] for r in allrows.json()} == {"boc-a.gap4b.dev", "boc-b.gap4b.dev"}


# ------------------------------------------------------------------ F-10-08 / F-04-16


async def test_pivot_loc_nha_quang_cao_quoc_gia_va_khoang_ngay(client):
    admin = await login(client, "admin@test.vn")
    us = await _country(client, admin, "Gap4b Hoa Kỳ")
    s1 = await client.post(
        "/api/websites",
        headers=auth(admin),
        json={"domain": "gap4b-ads1.com", "advertiser": "AdSense", "country_id": us},
    )
    s2 = await client.post(
        "/api/websites",
        headers=auth(admin),
        json={"domain": "gap4b-ads2.com", "advertiser": "Ezoic"},
    )
    assert s1.status_code == 201 and s2.status_code == 201
    id1, id2 = s1.json()["id"], s2.json()["id"]

    listed = {w["id"]: w for w in (await client.get("/api/websites", headers=auth(admin))).json()}
    assert listed[id1]["advertiser"] == "AdSense"
    assert listed[id1]["country_name"] == "Gap4b Hoa Kỳ"

    today = today_local()
    old = today - timedelta(days=20)
    res = await client.post(
        "/api/traffic/ingest",
        headers=auth(admin),
        json={
            "rows": [
                {"website_id": id1, "date": today.isoformat(), "ga4_sessions": 100},
                {"website_id": id1, "date": old.isoformat(), "ga4_sessions": 7},
                {"website_id": id2, "date": today.isoformat(), "ga4_sessions": 50},
            ]
        },
    )
    assert res.status_code == 200, res.text

    def ids(rows):
        return {r["website_id"] for r in rows}

    by_adv = (
        await client.get("/api/traffic/by-website?advertiser=AdSense", headers=auth(admin))
    ).json()
    assert ids(by_adv) == {id1}
    by_country = (
        await client.get(f"/api/traffic/by-website?country_id={us}", headers=auth(admin))
    ).json()
    assert ids(by_country) == {id1}

    # 7 ngay: chi tinh ngay hom nay. Tu/Den bao tron ca ngay cu.
    last7 = (
        await client.get("/api/traffic/by-website?days=7&advertiser=AdSense", headers=auth(admin))
    ).json()
    assert last7[0]["total"] == 100
    ranged = (
        await client.get(
            f"/api/traffic/by-website?date_from={old}&date_to={old}&advertiser=AdSense",
            headers=auth(admin),
        )
    ).json()
    assert ranged[0]["total"] == 7


# ------------------------------------------------------------------ F-10-13


async def test_doanh_thu_theo_quoc_gia(client):
    admin = await login(client, "admin@test.vn")
    site = await client.post("/api/websites", headers=auth(admin), json={"domain": "gap4b-rev.com"})
    sid = site.json()["id"]
    day = today_local().isoformat()
    res = await client.put(
        "/api/traffic/revenue",
        headers=auth(admin),
        json=[
            {"website_id": sid, "date": day, "country_code": "US", "revenue_usd": 3, "impressions": 1000},
            {"website_id": sid, "date": day, "country_code": "VN", "revenue_usd": 1, "impressions": 2000},
        ],
    )
    assert res.status_code == 200, res.text
    rows = (
        await client.get(f"/api/traffic/revenue/by-country?website_id={sid}", headers=auth(admin))
    ).json()
    assert [r["country_code"] for r in rows] == ["US", "VN"]
    assert rows[0]["ecpm"] == 3.0
    assert rows[1]["ecpm"] == 0.5

    emp = await login(client, "employee@test.vn")
    assert (
        await client.get("/api/traffic/revenue/by-country", headers=auth(emp))
    ).status_code == 403


# ------------------------------------------------------------------ F-07-02


async def test_loc_bai_den_ngay_lay_tron_ngay(client):
    w = await login(client, "writer@test.vn")
    async with SessionLocal() as db:
        page_id = (await db.execute(select(Fanpage.id).order_by(Fanpage.id).limit(1))).scalar_one()
    res = await client.post(
        "/api/posts", headers=auth(w), json={"title": "Bài lọc ngày gap4b", "fanpage_id": page_id}
    )
    assert res.status_code == 201, res.text
    pid = res.json()["id"]

    today = today_local()
    same_day = await client.get(
        f"/api/posts?date_from={today}&date_to={today}", headers=auth(w)
    )
    assert pid in {p["id"] for p in same_day.json()}
    yesterday = today - timedelta(days=1)
    before = await client.get(f"/api/posts?date_to={yesterday}", headers=auth(w))
    assert pid not in {p["id"] for p in before.json()}


# ------------------------------------------------------------------ F-02-06


async def test_dashboard_co_so_bai_tuan_thang_tung_page(client):
    w = await login(client, "writer@test.vn")
    res = await client.get("/api/dashboard/me", headers=auth(w))
    assert res.status_code == 200, res.text
    for p in res.json()["pages"]:
        assert p["posted_month"] >= p["posted_today"]
        assert "posted_week" in p


# ------------------------------------------------------------------ F-X1-05


async def test_don_moi_bao_telegram(client, monkeypatch):
    sent: list[tuple[str, str]] = []

    async def fake_send(db, kind, text):
        sent.append((kind, text))
        return {"sent": True}

    monkeypatch.setattr(notify, "send", fake_send)
    emp = await login(client, "employee@test.vn")
    period = f"{today_local().year + 1}-01"
    res = await client.post(
        "/api/kpi/registrations",
        headers=auth(emp),
        json={"period": period, "target_traffic": 1234, "desired_base_salary": 1},
    )
    assert res.status_code == 201, res.text
    assert sent, "phai gui thong bao request"
    kind, text = sent[-1]
    assert kind == "request"
    assert period in text
