"""Module 1 — Auth.

KHONG CO self-signup, KHONG CO forgot-password (F-01-09). Admin tao tai khoan.
Day la quyet dinh co y: he thong noi bo, moi tai khoan phai co nguoi chiu trach nhiem.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app.api.deps import Db, Me, client_ip
from app.api.route import CommitRouter
from app.core.clock import now_utc
from app.core.security import create_access_token, hash_password, verify_password
from app.models import Team, User
from app.schemas import LoginIn, Ok, PasswordChangeIn, TokenOut, UserOut
from app.services import audit

router = CommitRouter(prefix="/auth", tags=["auth"])

BAD_CREDENTIALS = HTTPException(
    status.HTTP_401_UNAUTHORIZED, detail="Email hoặc mật khẩu không đúng."
)


async def _authenticate(db, email: str, password: str) -> User:
    user = (
        await db.execute(select(User).where(User.email == email.strip().lower()))
    ).scalar_one_or_none()
    if user is None:
        # Tim them theo username cho nguoi quen dang nhap bang username.
        user = (
            await db.execute(select(User).where(User.username == email.strip()))
        ).scalar_one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        raise BAD_CREDENTIALS
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Tài khoản đã bị vô hiệu hóa.")
    user.last_login_at = now_utc()
    return user


async def _user_out(db, user: User) -> UserOut:
    team_name = None
    if user.team_id:
        team_name = (
            await db.execute(select(Team.name).where(Team.id == user.team_id))
        ).scalar_one_or_none()
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        position=user.position,
        team_id=user.team_id,
        team_name=team_name,
        avatar_url=user.avatar_url,
        requires_review=user.requires_review,
        employee_code=user.employee_code,
    )


@router.post("/login", response_model=TokenOut)
async def login_form(
    db: Db,
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> TokenOut:
    """F-01-02 — form-data chuan OAuth2, cho tool ngoai va Swagger."""
    user = await _authenticate(db, form.username, form.password)
    await audit.log(
        db, actor=user, action="auth.login", entity="user", entity_id=user.id,
        summary="Đăng nhập (form)", ip=client_ip(request),
    )
    return TokenOut(
        access_token=create_access_token(user.id, {"role": user.role}),
        user=await _user_out(db, user),
    )


@router.post("/login-json", response_model=TokenOut)
async def login_json(db: Db, request: Request, payload: LoginIn) -> TokenOut:
    """F-01-03 — JSON, cho frontend."""
    user = await _authenticate(db, payload.email, payload.password)
    await audit.log(
        db, actor=user, action="auth.login", entity="user", entity_id=user.id,
        summary="Đăng nhập", ip=client_ip(request),
    )
    return TokenOut(
        access_token=create_access_token(user.id, {"role": user.role}),
        user=await _user_out(db, user),
    )


@router.get("/me", response_model=UserOut)
async def me(db: Db, user: Me) -> UserOut:
    """F-01-04."""
    return await _user_out(db, user)


@router.get("/my-pages")
async def my_pages(db: Db, user: Me) -> list[dict]:
    """Danh sach fanpage minh dang cam, kem chi tieu va so bai hom nay."""
    from app.services import holdings

    return await holdings.list_holdings(db, user.id)


@router.post("/change-password", response_model=Ok)
async def change_password(db: Db, user: Me, payload: PasswordChangeIn) -> Ok:
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Mật khẩu hiện tại không đúng.")
    user.password_hash = hash_password(payload.new_password)
    await audit.log(
        db, actor=user, action="auth.change_password", entity="user", entity_id=user.id,
        summary="Đổi mật khẩu",
    )
    return Ok(message="Đã đổi mật khẩu.")


@router.post("/logout", response_model=Ok)
async def logout(db: Db, user: Me) -> Ok:
    """JWT khong thu hoi duoc tu server (khong co blacklist o phase nay).

    Client bo token la xong. Endpoint nay chi de ghi log — noi that nhu vay
    tot hon la lam ve nhu da vo hieu hoa token.
    """
    await audit.log(
        db, actor=user, action="auth.logout", entity="user", entity_id=user.id, summary="Đăng xuất"
    )
    return Ok(message="Đã đăng xuất. Client cần xóa token.")
