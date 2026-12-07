"""Tien va cac con so dan den tien. Sai o day la sai tien that cua nhan vien.

Bon luat duoc kiem o day (xem docstring services/payroll.py):
  1. chay lai khong nhan doi
  2. khong ghi de contract_base_salary
  3. thang da tra khong tinh lai
  4. traffic lay tu dung mot ham
"""

from __future__ import annotations

from datetime import date, time, timedelta

import pytest
from sqlalchemy import delete, func, select

from app.core.clock import period_of, today_local
from app.db.session import SessionLocal
from app.models import Attendance, PayrollItem, PayrollRun, User
from app.services import payroll as payroll_svc
from app.services.traffic import get_user_monthly_traffic

from .conftest import auth, login


@pytest.fixture
async def with_attendance():
    """Cham cong DU ngay cong chuan + 2 lan di tre cho writer.

    Chi seed trong thang hien tai (thang nao cung co so ngay lam viec khac nhau),
    roi dat standard_work_days = dung so ngay da seed. Nho vay test khong phu
    thuoc vao hom nay la ngay may.
    """
    from app.core.clock import parse_period
    from app.models import SalaryRule

    async with SessionLocal() as db:
        user = (
            await db.execute(select(User).where(User.email == "writer@test.vn"))
        ).scalar_one()
        user.contract_base_salary = 10_000_000
        user.position_allowance = 1_000_000
        user.traffic_coefficient = 30
        user.monthly_traffic_target = 10_000

        start, end = parse_period(period_of())

        # Xoa SACH cham cong cua nguoi nay trong ky truoc khi gieo lai.
        #
        # test_hrm chay truoc (thu tu alphabet) va duyet mot don nghi phep cho
        # chinh writer@test.vn, sinh them mot dong cham cong. Neu don do roi vao
        # NGAY CUOI TUAN thi vong gieo ben duoi khong dam len duoc — no chi di
        # qua thu 2 den thu 6 — va payroll dem thanh 24 ngay cong trong khi
        # fixture khai 23. Test do vao dung nhung hom "hom qua" la thu 7 hoac
        # chu nhat, con cac hom khac thi xanh.
        #
        # Ghi de tung dong khong du: fixture phai LAM CHU ca thang cua nguoi nay.
        await db.execute(
            delete(Attendance).where(
                Attendance.user_id == user.id,
                Attendance.date >= start,
                Attendance.date < end,
            )
        )

        d = start
        days = 0
        late_left = 2
        while d < end:
            if d.weekday() < 5:
                late = 10 if late_left > 0 else 0
                late_left -= 1
                row = Attendance(user_id=user.id, date=d)
                row.check_in = time(8, 40) if late else time(8, 20)
                row.check_out = time(17, 35)
                row.status = "late" if late else "present"
                row.work_hours = 8.0
                row.late_minutes = late
                row.work_days = 1.0
                row.source = "device"
                db.add(row)
                days += 1
            d += timedelta(days=1)

        rule = (
            await db.execute(select(SalaryRule).where(SalaryRule.name == "Rule test"))
        ).scalar_one_or_none()
        if rule is None:
            rule = SalaryRule(name="Rule test", effective_from=start)
            db.add(rule)
        rule.standard_work_days = float(days)
        rule.traffic_rate = 30.0
        rule.post_rate = 0
        rule.target_bonus = 0
        rule.late_penalty_per_time = 50_000
        rule.traffic_cap = 0
        await db.commit()
        return {"user_id": user.id, "days": float(days)}


async def test_luong_co_ban_theo_ty_le_ngay_cong(client, with_attendance):
    """F-13-22 — du 26/26 ngay thi 100% hop dong, khong hon."""
    admin = await login(client, "admin@test.vn")
    res = await client.post("/api/payroll/compute", headers=auth(admin))
    assert res.status_code == 200, res.text
    run = res.json()
    item = next(i for i in run["items"] if i["user_id"] == with_attendance["user_id"])
    assert item["work_days"] == with_attendance["days"]
    assert item["base_salary"] == 10_000_000
    assert item["breakdown"]["work_ratio"] == 1.0


async def test_phat_tinh_theo_so_lan_tre_khong_theo_phut(client, with_attendance):
    """F-13-24 — 50.000d x SO LAN tre. 2 lan tre 10 phut = 100.000d, khong phai 20 phut x gi."""
    admin = await login(client, "admin@test.vn")
    res = await client.post("/api/payroll/compute", headers=auth(admin))
    item = next(i for i in res.json()["items"] if i["user_id"] == with_attendance["user_id"])
    assert item["late_times"] == 2
    assert item["late_minutes"] == 20
    assert item["penalty"] == 100_000


async def test_chay_lai_khong_nhan_doi_dong(client, with_attendance):
    """LUAT 1 — idempotent."""
    admin = await login(client, "admin@test.vn")
    first = (await client.post("/api/payroll/compute", headers=auth(admin))).json()
    second = (await client.post("/api/payroll/compute", headers=auth(admin))).json()

    assert first["headcount"] == second["headcount"]
    assert first["total_amount"] == second["total_amount"]
    assert len(first["items"]) == len(second["items"])

    async with SessionLocal() as db:
        runs = (
            await db.execute(
                select(func.count(PayrollRun.id)).where(PayrollRun.period == period_of())
            )
        ).scalar_one()
        rows = (
            await db.execute(
                select(func.count(PayrollItem.id)).where(PayrollItem.run_id == second["id"])
            )
        ).scalar_one()
    assert runs == 1
    assert rows == second["headcount"]


async def test_khong_ghi_de_luong_hop_dong(client, with_attendance):
    """LUAT 2 — payroll chi DOC contract_base_salary."""
    admin = await login(client, "admin@test.vn")
    await client.post("/api/payroll/compute", headers=auth(admin))
    async with SessionLocal() as db:
        user = (await db.execute(select(User).where(User.id == with_attendance["user_id"]))).scalar_one()
    assert float(user.contract_base_salary) == 10_000_000


async def test_thang_da_tra_khong_tinh_lai(client, with_attendance):
    """LUAT 3."""
    admin = await login(client, "admin@test.vn")
    period = period_of()
    await client.post("/api/payroll/compute", headers=auth(admin))
    await client.post(
        f"/api/payroll/{period}/status", headers=auth(admin), json={"status": "paid"}
    )
    blocked = await client.post("/api/payroll/compute", headers=auth(admin))
    assert blocked.status_code == 409
    assert "đã trả" in blocked.json()["detail"].lower()

    # Mo lai thi tinh duoc.
    await client.post(
        f"/api/payroll/{period}/status", headers=auth(admin), json={"status": "draft"}
    )
    assert (await client.post("/api/payroll/compute", headers=auth(admin))).status_code == 200


async def test_sua_tam_ung_thi_tong_tu_tinh_lai(client, with_attendance):
    admin = await login(client, "admin@test.vn")
    run = (await client.post("/api/payroll/compute", headers=auth(admin))).json()
    item = next(i for i in run["items"] if i["user_id"] == with_attendance["user_id"])
    before = item["total"]

    res = await client.patch(
        f"/api/payroll/items/{item['id']}",
        headers=auth(admin),
        json={"advance": 2_000_000, "support": 500_000},
    )
    assert res.status_code == 200, res.text
    after = res.json()
    assert after["total"] == round(before - 2_000_000 + 500_000, 2)


async def test_breakdown_giu_cach_tinh(client, with_attendance):
    """3 thang sau phai giai thich duoc con so nay tu dau ra."""
    admin = await login(client, "admin@test.vn")
    run = (await client.post("/api/payroll/compute", headers=auth(admin))).json()
    item = next(i for i in run["items"] if i["user_id"] == with_attendance["user_id"])
    bd = item["breakdown"]
    for key in (
        "coefficient",
        "standard_work_days",
        "work_ratio",
        "late_penalty_per_time",
        "formula",
    ):
        assert key in bd, f"breakdown thiếu '{key}'"


async def test_traffic_lay_tu_mot_nguon(client):
    """LUAT 4 — bang KPI va ham traffic phai ra CUNG mot con so.

    Ba module tu SUM lai ra ba so khac nhau la bug mat long tin nhat, nen
    doi chieu thang o day.
    """
    admin = await login(client, "admin@test.vn")
    rows = (await client.get("/api/kpi", headers=auth(admin))).json()
    async with SessionLocal() as db:
        direct = await get_user_monthly_traffic(db, period_of())
    for r in rows:
        assert r["traffic"] == direct.get(r["employee_id"], 0), (
            f"KPI bảng và get_user_monthly_traffic lệch nhau ở user {r['employee_id']}"
        )


async def test_he_so_uu_tien_dung_thu_tu(client):
    """He so cua nhan vien phai thang he so chung cua cong ty."""
    from app.services import kpi as kpi_svc

    async with SessionLocal() as db:
        user = (
            await db.execute(select(User).where(User.email == "employee@test.vn"))
        ).scalar_one()
        user.traffic_coefficient = 45
        await db.commit()
        coef = await kpi_svc.resolve_coefficient(db, user, None, company_rate=30)
    assert coef == 45
