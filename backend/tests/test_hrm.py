"""Giai trinh, han muc, phan tich cham cong tu log tho."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from sqlalchemy import select

from app.core.clock import TZ, period_of, today_local
from app.db.session import SessionLocal
from app.models import Attendance, Explanation, User

from .conftest import auth, login


async def _set_quota(email: str, quota: int) -> int:
    async with SessionLocal() as db:
        user = (await db.execute(select(User).where(User.email == email))).scalar_one()
        user.explanation_quota = quota
        await db.commit()
        return user.id


async def test_het_luot_giai_trinh_thi_chan(client):
    """F-13-15."""
    await _set_quota("employee@test.vn", 2)
    token = await login(client, "employee@test.vn")
    # Phai lay ngay trong CUNG thang: han muc tinh theo thang cua target_date,
    # lui qua dau thang la sang han muc thang truoc va test vo nghia.
    day = today_local().replace(day=1)

    for i in range(2):
        res = await client.post(
            "/api/explanations",
            headers=auth(token),
            json={
                "kind": "late",
                "target_date": str(day + timedelta(days=i)),
                "reason": "tắc đường",
            },
        )
        assert res.status_code == 201, res.text

    blocked = await client.post(
        "/api/explanations",
        headers=auth(token),
        json={"kind": "late", "target_date": str(day + timedelta(days=5)), "reason": "lần ba"},
    )
    assert blocked.status_code == 422
    assert blocked.json()["detail"]["code"] == "explanation_quota_exceeded"


async def test_tu_choi_thi_hoan_lai_luot(client):
    """F-13-16 — nhan vien khong duoc mat luot vi quyet dinh cua nguoi khac."""
    user_id = await _set_quota("writer2@test.vn", 1)
    token = await login(client, "writer2@test.vn")
    admin = await login(client, "admin@test.vn")
    day = today_local() - timedelta(days=2)

    created = await client.post(
        "/api/explanations",
        headers=auth(token),
        json={"kind": "late", "target_date": str(day), "reason": "xe hỏng"},
    )
    assert created.status_code == 201
    expl_id = created.json()["id"]

    quota = (await client.get("/api/explanations/quota", headers=auth(token))).json()
    assert quota["explanation_used"] == 1 and quota["explanation_left"] == 0

    rejected = await client.post(
        f"/api/explanations/{expl_id}/review",
        headers=auth(admin),
        json={"approve": False, "note": "Không có bằng chứng"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["consumed_quota"] is False

    quota2 = (await client.get("/api/explanations/quota", headers=auth(token))).json()
    assert quota2["explanation_used"] == 0, "Từ chối phải hoàn lại lượt"
    assert quota2["explanation_left"] == 1


async def test_duyet_don_tre_thi_xoa_phat_va_tinh_lai_cong(client):
    """F-13-19 — duyet don PHAI sua bang cong trong cung mot transaction."""
    token = await login(client, "employee@test.vn")
    admin = await login(client, "admin@test.vn")
    await _set_quota("employee@test.vn", 9)
    day = today_local() - timedelta(days=10)

    async with SessionLocal() as db:
        user = (
            await db.execute(select(User).where(User.email == "employee@test.vn"))
        ).scalar_one()
        existing = (
            await db.execute(
                select(Attendance).where(Attendance.user_id == user.id, Attendance.date == day)
            )
        ).scalar_one_or_none()
        if existing is None:
            existing = Attendance(user_id=user.id, date=day)
            db.add(existing)
        existing.late_minutes = 25
        existing.status = "late"
        existing.work_days = 1.0
        await db.commit()
        user_id = user.id

    created = await client.post(
        "/api/explanations",
        headers=auth(token),
        json={"kind": "late", "target_date": str(day), "reason": "đưa con đi viện"},
    )
    expl_id = created.json()["id"]
    res = await client.post(
        f"/api/explanations/{expl_id}/review", headers=auth(admin), json={"approve": True}
    )
    assert res.status_code == 200, res.text

    async with SessionLocal() as db:
        row = (
            await db.execute(
                select(Attendance).where(Attendance.user_id == user_id, Attendance.date == day)
            )
        ).scalar_one()
    assert row.late_minutes == 0, "Duyệt đơn trễ mà vẫn còn phút trễ = nhân viên vẫn bị trừ tiền"
    assert row.status == "present"
    assert row.source == "explained"


async def test_don_quen_quet_the_bat_buoc_gio_de_xuat(client):
    """F-13-13."""
    await _set_quota("employee@test.vn", 9)
    token = await login(client, "employee@test.vn")
    res = await client.post(
        "/api/explanations",
        headers=auth(token),
        json={
            "kind": "forgot_checkin",
            "target_date": str(today_local() - timedelta(days=12)),
            "reason": "quên quẹt",
        },
    )
    assert res.status_code == 422
    assert "giờ đề xuất" in res.json()["detail"].lower()


async def test_tran_phep_trong_mot_thang(client):
    """F-13-17 — phep nam con nhieu nhung thang nay da dung het tran."""
    await _set_quota("writer@test.vn", 9)
    token = await login(client, "writer@test.vn")
    admin = await login(client, "admin@test.vn")
    # Hai don nghi phai nam CUNG mot thang, neu khong thi tran thang khong ap
    # dung va test do vi ly do chang lien quan gi den F-13-17. Hom nay la mung
    # 1 hay mung 2 thi lui han ve cuoi thang truoc.
    day = today_local() - timedelta(days=1)
    if (day - timedelta(days=1)).month != day.month:
        day = day.replace(day=1) - timedelta(days=1)

    first = await client.post(
        "/api/explanations",
        headers=auth(token),
        json={
            "kind": "leave",
            "target_date": str(day),
            "leave_slot": "full",
            "reason": "việc gia đình",
        },
    )
    assert first.status_code == 201, first.text
    await client.post(
        f"/api/explanations/{first.json()['id']}/review",
        headers=auth(admin),
        json={"approve": True},
    )

    second = await client.post(
        "/api/explanations",
        headers=auth(token),
        json={
            "kind": "leave",
            "target_date": str(day - timedelta(days=1)),
            "leave_slot": "full",
            "reason": "xin thêm",
        },
    )
    assert second.status_code == 422
    assert second.json()["detail"]["code"] == "monthly_leave_cap"


async def test_phan_tich_cong_tu_log_quet_the(client):
    """F-13-07 + F-13-09 — log tho la nguon su that, bang cong sinh lai duoc."""
    admin = await login(client, "admin@test.vn")
    async with SessionLocal() as db:
        user = (
            await db.execute(select(User).where(User.email == "writer2@test.vn"))
        ).scalar_one()
        user.employee_code = "NVTEST"
        await db.commit()
        user_id = user.id

    day = today_local() - timedelta(days=20)
    first = datetime(day.year, day.month, day.day, 8, 52, tzinfo=TZ)
    last = datetime(day.year, day.month, day.day, 17, 40, tzinfo=TZ)

    res = await client.post(
        "/api/attendance/publish",
        headers=auth(admin),
        json={
            "logs": [
                {"employee_code": "NVTEST", "punched_at": first.isoformat()},
                {"employee_code": "NVTEST", "punched_at": last.isoformat()},
            ]
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["inserted"] == 2

    # Gui lai dung lo do -> khong nhan doi.
    again = await client.post(
        "/api/attendance/publish",
        headers=auth(admin),
        json={
            "logs": [
                {"employee_code": "NVTEST", "punched_at": first.isoformat()},
                {"employee_code": "NVTEST", "punched_at": last.isoformat()},
            ]
        },
    )
    assert again.json()["inserted"] == 0 and again.json()["skipped"] == 2

    analyzed = await client.post(
        f"/api/attendance/analyze?user_id={user_id}&day={day}", headers=auth(admin)
    )
    assert analyzed.status_code == 200, analyzed.text

    async with SessionLocal() as db:
        row = (
            await db.execute(
                select(Attendance).where(Attendance.user_id == user_id, Attendance.date == day)
            )
        ).scalar_one()
    assert row.check_in == time(8, 52)
    assert row.check_out == time(17, 40)
    # Vao 08:52, gio chuan 08:30, cho pha 5 phut -> tre 17 phut.
    assert row.late_minutes == 17
    assert row.status == "late"


async def _employee_id() -> int:
    async with SessionLocal() as db:
        return (
            await db.execute(select(User.id).where(User.email == "employee@test.vn"))
        ).scalar_one()


async def test_sua_gio_vao_thi_tinh_lai_tre_va_xoa_duoc(client):
    """F-G-08 — sua gio vao/ra thi tre / som / tong gio tu tinh lai; xoa duoc ban ghi."""
    admin = await login(client, "admin@test.vn")
    user_id = await _employee_id()
    day = today_local() - timedelta(days=25)

    created = await client.post(
        "/api/attendance",
        headers=auth(admin),
        json={"user_id": user_id, "date": str(day), "check_in": "08:30", "check_out": "17:30"},
    )
    assert created.status_code == 201, created.text
    row = created.json()
    assert row["late_minutes"] == 0
    assert row["work_hours"] == 9.0

    # Vao 09:00, chuan 08:30, cho pha 5 phut -> tre 25. Ra 17:00 -> ve som 30.
    patched = await client.patch(
        f"/api/attendance/{row['id']}",
        headers=auth(admin),
        json={"check_in": "09:00", "check_out": "17:00", "note": "sửa tay"},
    )
    assert patched.status_code == 200, patched.text
    after = patched.json()
    assert after["late_minutes"] == 25
    assert after["early_leave_minutes"] == 30
    assert after["work_hours"] == 8.0
    assert after["note"] == "sửa tay"
    assert after["source"] == "manual"
    # Khong gui status thi status giu nguyen.
    assert after["status"] == row["status"]

    # Nhan vien thuong khong sua / xoa duoc.
    emp = await login(client, "employee@test.vn")
    denied = await client.patch(
        f"/api/attendance/{row['id']}", headers=auth(emp), json={"check_in": "08:00"}
    )
    assert denied.status_code == 403

    removed = await client.delete(f"/api/attendance/{row['id']}", headers=auth(admin))
    assert removed.status_code == 200, removed.text
    async with SessionLocal() as db:
        assert await db.get(Attendance, row["id"]) is None
    missing = await client.delete(f"/api/attendance/{row['id']}", headers=auth(admin))
    assert missing.status_code == 404


async def test_thang_da_tra_luong_thi_khoa_cham_cong(client):
    """F-G-08 — bang luong thang da tra thi khong sua / xoa / them cham cong thang do."""
    admin = await login(client, "admin@test.vn")
    user_id = await _employee_id()
    period = "2020-01"

    created = await client.post(
        "/api/attendance",
        headers=auth(admin),
        json={"user_id": user_id, "date": "2020-01-15", "check_in": "08:30", "check_out": "17:30"},
    )
    assert created.status_code == 201, created.text
    att_id = created.json()["id"]

    assert (
        await client.post(f"/api/payroll/compute?period={period}", headers=auth(admin))
    ).status_code == 200
    paid = await client.post(
        f"/api/payroll/{period}/status", headers=auth(admin), json={"status": "paid"}
    )
    assert paid.status_code == 200, paid.text
    try:
        for res in (
            await client.patch(
                f"/api/attendance/{att_id}", headers=auth(admin), json={"check_in": "09:00"}
            ),
            await client.delete(f"/api/attendance/{att_id}", headers=auth(admin)),
            await client.post(
                "/api/attendance",
                headers=auth(admin),
                json={"user_id": user_id, "date": "2020-01-16"},
            ),
        ):
            assert res.status_code == 409, res.text
            assert "đã trả" in res.json()["detail"]
    finally:
        await client.post(
            f"/api/payroll/{period}/status", headers=auth(admin), json={"status": "draft"}
        )

    # Mo khoa thi sua duoc.
    ok = await client.patch(
        f"/api/attendance/{att_id}", headers=auth(admin), json={"check_in": "09:00"}
    )
    assert ok.status_code == 200, ok.text
