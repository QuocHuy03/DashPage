"""Dependency dung chung: xac thuc, phan quyen, pham vi du lieu.

XAC THUC SONG SONG (F-01-05):
  - JWT Bearer   -> cho UI
  - X-API-Key    -> cho tool ngoai / may cham cong / cron ngoai
Hai duong vao, MOT ham tra ve User, nen router khong can biet nguoi goi la ai.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import now_utc
from app.core.security import decode_access_token, hash_api_key
from app.db.session import get_db
from app.models import ApiKey, User
from app.services.rbac import at_least, can_see_all, can_see_team, effective_role

bearer = HTTPBearer(auto_error=False)

Db = Annotated[AsyncSession, Depends(get_db)]

UNAUTHORIZED = HTTPException(
    status.HTTP_401_UNAUTHORIZED,
    detail="Chưa đăng nhập hoặc token đã hết hạn.",
    headers={"WWW-Authenticate": "Bearer"},
)


async def current_user(
    db: Db,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)] = None,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> User:
    if creds is not None and creds.credentials:
        payload = decode_access_token(creds.credentials)
        if not payload:
            raise UNAUTHORIZED
        try:
            user_id = int(payload.get("sub", 0))
        except (TypeError, ValueError):
            raise UNAUTHORIZED from None
        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if user is None or not user.is_active:
            raise UNAUTHORIZED
        return user

    if x_api_key:
        row = (
            await db.execute(
                select(ApiKey).where(
                    ApiKey.key_hash == hash_api_key(x_api_key), ApiKey.is_active.is_(True)
                )
            )
        ).scalar_one_or_none()
        if row is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="API key không hợp lệ.")
        if row.expires_at is not None and row.expires_at < now_utc():
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="API key đã hết hạn.")
        row.last_used_at = now_utc()
        if row.owner_id:
            user = (
                await db.execute(select(User).where(User.id == row.owner_id))
            ).scalar_one_or_none()
            if user is not None and user.is_active:
                return user
        # Key khong gan nguoi -> dung tai khoan he thong dau tien (admin).
        user = (
            await db.execute(
                select(User).where(User.role == "admin", User.is_active.is_(True)).limit(1)
            )
        ).scalar_one_or_none()
        if user is None:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED, detail="API key chưa gắn tài khoản nào."
            )
        return user

    raise UNAUTHORIZED


Me = Annotated[User, Depends(current_user)]


def require(role: str):
    """require("manager") -> chan moi nguoi duoi manager.

    Dung effective_role nen nguoi employee co position "Leader" di qua duoc
    require("leader") — giong dung voi frontend.
    """

    async def _guard(user: Me) -> User:
        if not at_least(user, role):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail=f"Cần quyền {role} trở lên (bạn đang là {effective_role(user)}).",
            )
        return user

    return _guard


RequireLeader = Annotated[User, Depends(require("leader"))]
RequireManager = Annotated[User, Depends(require("manager"))]
RequireAdmin = Annotated[User, Depends(require("admin"))]


async def team_member_ids(db: AsyncSession, user: User) -> list[int]:
    if user.team_id is None:
        return [user.id]
    rows = (await db.execute(select(User.id).where(User.team_id == user.team_id))).scalars()
    return sorted(set(rows) | {user.id})


async def visible_ids(db: AsyncSession, user: User) -> list[int] | None:
    """None = khong gioi han (admin/manager). Nguoc lai la danh sach user duoc xem.

    Dung cho moi endpoint tra danh sach. Khong goi = nhan vien thay du lieu ca
    cong ty, do la loi ro ri du lieu nhan su.
    """
    if can_see_all(user):
        return None
    if can_see_team(user):
        return await team_member_ids(db, user)
    return [user.id]


async def ensure_visible(db: AsyncSession, user: User, user_id: int) -> None:
    """403 neu user_id nam ngoai pham vi duoc xem cua user.

    Dung cho moi endpoint nhan user_id tu client: loc theo user_id ma bo qua
    visible_ids la nhan vien doc duoc du lieu cua bat ky ai chi bang cach doi so.
    """
    ids = await visible_ids(db, user)
    if ids is not None and user_id not in ids:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Không được xem dữ liệu của người này.")


def client_ip(request: Request) -> str | None:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else None
