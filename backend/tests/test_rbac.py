"""Phan quyen. BANG SU THAT doi chieu voi frontend/src/stores/auth.ts.

Bang nay la hop dong giua FE va BE. Doi mot ben ma khong doi ben kia se lam
test nay do, va do la y do.
"""

from __future__ import annotations

import pytest

from app.models import User
from app.services.rbac import at_least, effective_role

from .conftest import auth, login


def mk(role: str, position: str | None = None) -> User:
    return User(email="x@y.z", full_name="X", password_hash="", role=role, position=position)


# (role, position, effective_role mong doi)
TRUTH_TABLE = [
    ("admin", None, "admin"),
    ("admin", "Nhân viên", "admin"),
    ("manager", None, "manager"),
    ("leader", None, "leader"),
    # Nang quyen: employee + 3 chuc danh nay = leader
    ("employee", "Leader", "leader"),
    ("employee", "Phó Lead", "leader"),
    ("employee", "Phó Leader", "leader"),
    # Chuc danh khac thi KHONG nang
    ("employee", "Nhân viên", "employee"),
    ("employee", None, "employee"),
    ("employee", "Writer", "employee"),
    # writer khong bao gio duoc nang, ke ca co chuc danh Leader
    ("writer", "Leader", "writer"),
    ("writer", None, "writer"),
]


@pytest.mark.parametrize("role,position,expected", TRUTH_TABLE)
def test_effective_role(role, position, expected):
    assert effective_role(mk(role, position)) == expected


def test_effective_role_none():
    assert effective_role(None) is None


def test_rank_order():
    assert at_least(mk("admin"), "manager")
    assert at_least(mk("manager"), "leader")
    assert at_least(mk("employee", "Leader"), "leader")
    assert not at_least(mk("employee", "Nhân viên"), "leader")
    assert not at_least(mk("writer"), "employee")
    assert not at_least(None, "writer")


async def test_promoted_user_passes_leader_endpoint(client):
    """Nguoi employee + position Leader phai vao duoc endpoint can quyen leader."""
    token = await login(client, "promoted@test.vn")
    res = await client.get("/api/dashboard/overview", headers=auth(token))
    assert res.status_code == 200, res.text


async def test_plain_employee_blocked_from_leader_endpoint(client):
    token = await login(client, "employee@test.vn")
    res = await client.get("/api/dashboard/overview", headers=auth(token))
    assert res.status_code == 403


async def test_employee_cannot_create_account(client):
    token = await login(client, "employee@test.vn")
    res = await client.post(
        "/api/employees",
        headers=auth(token),
        json={
            "full_name": "Kẻ lạ",
            "email": "ke-la@test.vn",
            "password": "password123",
            "role": "admin",
        },
    )
    assert res.status_code == 403


async def test_no_auth_is_401(client):
    res = await client.get("/api/fanpages")
    assert res.status_code == 401
