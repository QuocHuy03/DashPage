"""Phan quyen. BAN SAO CHINH XAC cua frontend/src/stores/auth.ts.

FE an nut theo quyen cho de nhin; BE chan that o day. Doi luat o mot ben ma
khong doi ben kia = lo hong (nut an nhung endpoint van cho goi).
Co test doi chieu bang su that trong tests/test_rbac.py.
"""

from __future__ import annotations

from typing import Iterable

from app.models import User

ROLE_RANK: dict[str, int] = {
    "writer": 0,
    "employee": 1,
    "leader": 2,
    "manager": 3,
    "admin": 4,
}

# Chuc danh nang quyen employee len leader. Danh sach nay la hop dong voi FE.
PROMOTED_POSITIONS = ("Leader", "Phó Lead", "Phó Leader")


def effective_role(user: User | None) -> str | None:
    """Vai tro THUC khi kiem tra quyen.

    Trong du lieu that co nguoi role=employee nhung position="Leader" — ho
    quan ly team nen phai co quyen leader. Khong doi cot role vi bang luong
    va bao cao dang dua vao role goc.
    """
    if user is None:
        return None
    if user.role == "employee" and user.position in PROMOTED_POSITIONS:
        return "leader"
    return user.role


def at_least(user: User | None, role: str) -> bool:
    eff = effective_role(user)
    if eff is None:
        return False
    return ROLE_RANK.get(eff, -1) >= ROLE_RANK.get(role, 99)


def is_any(user: User | None, roles: Iterable[str]) -> bool:
    return effective_role(user) in set(roles)


def can_see_all(user: User | None) -> bool:
    """admin/manager thay toan cong ty."""
    return at_least(user, "manager")


def can_see_team(user: User | None) -> bool:
    """leader thay ca team minh."""
    return at_least(user, "leader")


def visible_user_ids(user: User, team_member_ids: list[int]) -> list[int] | None:
    """None = khong gioi han. Nguoc lai la danh sach user duoc phep xem."""
    if can_see_all(user):
        return None
    if can_see_team(user):
        ids = set(team_member_ids) | {user.id}
        return sorted(ids)
    return [user.id]
