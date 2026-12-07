"""Cac cong chan nghiep vu. Day la nhung test quan trong nhat trong repo.

Ban goc chi chan o frontend nen bypass duoc bang goi API truc tiep (F-05-15).
Test o day goi API TRUC TIEP — dung cach ma ke bypass se lam — de chac rang
BE chan that.
"""

from __future__ import annotations

import pytest

from app.services.gates import check_limit_request

from .conftest import auth, login


# ------------------------------------------------------------------ F-05-14/15


async def test_writer_khong_duoc_xin_luu_kho_khi_chua_du_bai(client):
    """CONG CHAN COT LOI. Writer chua dang du bai hom nay -> chan xin 'paused'."""
    token = await login(client, "writer@test.vn")
    res = await client.post(
        "/api/fanpages/requests/status",
        headers=auth(token),
        json={"fanpage_id": 1, "requested_status": "paused", "reason": "muốn cất page"},
    )
    assert res.status_code == 422, res.text
    detail = res.json()["detail"]
    assert detail["code"] == "daily_target_not_met"
    # Thong bao phai noi ro da dang bao nhieu / can bao nhieu.
    assert detail["posted_today"] == 0
    assert detail["company_target"] > 0


async def test_xin_dinh_chi_khong_bao_gio_bi_chan(client):
    """F-05-16 — su co ngoai y muon PHAI bao duoc, du chua dang bai nao."""
    token = await login(client, "writer@test.vn")
    res = await client.post(
        "/api/fanpages/requests/status",
        headers=auth(token),
        json={
            "fanpage_id": 2,
            "requested_status": "restricted",
            "reason": "page bị Facebook hạn chế sáng nay",
        },
    )
    assert res.status_code == 201, res.text
    assert res.json()["requested_status"] == "restricted"


async def test_nguoi_khong_phai_writer_khong_bi_chan(client):
    """Cong chan chi ap cho writer. Employee xin luu kho binh thuong."""
    token = await login(client, "employee@test.vn")
    res = await client.post(
        "/api/fanpages/requests/status",
        headers=auth(token),
        json={"fanpage_id": 3, "requested_status": "paused", "reason": "page không còn hiệu quả"},
    )
    assert res.status_code == 201, res.text


async def test_tu_choi_yeu_cau_phai_co_ly_do(client):
    """F-05-19 — tu choi khong ghi ly do thi nhan vien khong biet sua gi."""
    writer = await login(client, "writer@test.vn")
    created = await client.post(
        "/api/fanpages/requests/status",
        headers=auth(writer),
        json={"fanpage_id": 1, "requested_status": "restricted", "reason": "lỗi"},
    )
    req_id = created.json()["id"]

    admin = await login(client, "admin@test.vn")
    res = await client.post(
        f"/api/fanpages/requests/status/{req_id}/review",
        headers=auth(admin),
        json={"approve": False},
    )
    assert res.status_code == 422
    assert "lý do" in res.json()["detail"].lower()


# ------------------------------------------------------------------ F-05-22..25
# Bon validation, PHAI theo dung thu tu. Test o muc ham cho nhanh va ro.


def test_vl1_khong_co_page():
    gate = check_limit_request([], 25)
    assert not gate.allowed
    assert gate.code == "no_pages"


def test_vl2_bao_dich_danh_page_sai():
    """F-05-23 — phai noi page NAO sai, khong bao chung chung."""
    gate = check_limit_request(
        [
            {"fanpage_id": 1, "old_limit": 4, "new_limit": 4},
            {"fanpage_id": 7, "old_limit": 4, "new_limit": 0},
        ],
        25,
    )
    assert not gate.allowed
    assert gate.code == "limit_too_low"
    assert gate.detail["fanpage_ids"] == [7]
    assert "#7" in gate.message


def test_vl2_chay_truoc_vl4():
    """Thu tu quan trong: co page sai VA vuot tong -> phai bao page sai truoc.

    Neu bao "vuot tong" truoc, nguoi dung sua tong roi van bi chan vi page sai,
    va khong hieu tai sao.
    """
    gate = check_limit_request(
        [
            {"fanpage_id": 1, "old_limit": 4, "new_limit": 0},
            {"fanpage_id": 2, "old_limit": 4, "new_limit": 99},
        ],
        25,
    )
    assert gate.code == "limit_too_low"


def test_vl3_khong_page_nao_doi():
    gate = check_limit_request(
        [{"fanpage_id": 1, "old_limit": 4, "new_limit": 4}], 25
    )
    assert not gate.allowed
    assert gate.code == "nothing_changed"


def test_vl4_vuot_chi_tieu_cong_ty():
    gate = check_limit_request(
        [
            {"fanpage_id": 1, "old_limit": 4, "new_limit": 20},
            {"fanpage_id": 2, "old_limit": 4, "new_limit": 20},
        ],
        25,
    )
    assert not gate.allowed
    assert gate.code == "over_company_target"
    assert gate.detail["total_new_limit"] == 40


def test_vl4_so_voi_cau_hinh_khong_so_voi_bai_da_dang():
    """F-05-25 — tong 25 = dung chi tieu cong ty 25 thi phai cho qua."""
    gate = check_limit_request(
        [
            {"fanpage_id": 1, "old_limit": 4, "new_limit": 13},
            {"fanpage_id": 2, "old_limit": 4, "new_limit": 12},
        ],
        25,
    )
    assert gate.allowed
    assert gate.detail["total_new_limit"] == 25


async def test_limit_request_qua_api(client):
    writer = await login(client, "writer@test.vn")
    res = await client.post(
        "/api/fanpages/requests/limit",
        headers=auth(writer),
        json={
            "items": [
                {"fanpage_id": 1, "new_limit": 6},
                {"fanpage_id": 2, "new_limit": 6},
            ],
            "reason": "page chạy tốt, xin tăng bài",
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["total_new_limit"] == 12
    assert len(body["items"]) == 2
    # old_limit phai lay tu DB (4), khong tin so client gui.
    assert all(i["old_limit"] == 4 for i in body["items"])


async def test_duyet_limit_request_cap_nhat_tung_page(client):
    """F-05-26 — duyet thi phai ghi chi tieu moi vao tung page."""
    writer = await login(client, "writer@test.vn")
    created = await client.post(
        "/api/fanpages/requests/limit",
        headers=auth(writer),
        json={"items": [{"fanpage_id": 3, "new_limit": 7}], "reason": "xin tăng"},
    )
    req_id = created.json()["id"]

    admin = await login(client, "admin@test.vn")
    res = await client.post(
        f"/api/fanpages/requests/limit/{req_id}/review",
        headers=auth(admin),
        json={"approve": True},
    )
    assert res.status_code == 200, res.text

    pages = await client.get("/api/auth/my-pages", headers=auth(writer))
    page3 = next(p for p in pages.json() if p["fanpage_id"] == 3)
    assert page3["daily_post_limit"] == 7
