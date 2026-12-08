"""Module 3 — Nhan su, Teams, API Key."""

from __future__ import annotations

from fastapi import HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import Db, Me, RequireAdmin, RequireManager, visible_ids
from app.api.route import CommitRouter
from app.core.security import hash_password, new_api_key
from app.models import ApiKey, PageHolding, Team, User
from app.schemas import (
    ApiKeyCreated,
    ApiKeyIn,
    ApiKeyOut,
    EmployeeCreate,
    EmployeeDetailOut,
    EmployeeOut,
    EmployeeUpdate,
    Ok,
    TeamCreate,
    TeamOut,
    TeamUpdate,
)
from app.services import audit, stats

router = CommitRouter(tags=["people"])


# ================================================================== nhan su

employees = CommitRouter(prefix="/employees")


async def _get_user(db, user_id: int) -> User:
    row = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Nhân sự không tồn tại.")
    return row


@employees.get("", response_model=list[EmployeeOut])
async def list_employees(
    db: Db,
    user: Me,
    period: str | None = None,
    search: str | None = None,
    include_inactive: bool = True,
) -> list[EmployeeOut]:
    ids = await visible_ids(db, user)
    rows = await stats.list_employees(
        db, period=period, user_ids=ids, include_inactive=include_inactive, search=search
    )
    return [EmployeeOut(**r) for r in rows]


@employees.get("/{user_id}", response_model=EmployeeDetailOut)
async def get_employee(db: Db, user: RequireManager, user_id: int) -> EmployeeDetailOut:
    """F-03-07 — ho so chi tiet. Field trong de UI hien "Chua cap nhat"."""
    row = await _get_user(db, user_id)
    base = await stats.list_employees(db, user_ids=[user_id])
    if not base:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Nhân sự không tồn tại.")
    return EmployeeDetailOut(
        **base[0],
        phone=row.phone,
        birth_date=row.birth_date,
        hometown=row.hometown,
        school=row.school,
        major=row.major,
        telegram=row.telegram,
        note=row.note,
        contract_base_salary=float(row.contract_base_salary or 0),
        position_allowance=float(row.position_allowance or 0),
        traffic_coefficient=row.traffic_coefficient,
        monthly_traffic_target=row.monthly_traffic_target,
        annual_leave_quota=row.annual_leave_quota,
        explanation_quota=row.explanation_quota,
        last_login_at=row.last_login_at,
    )


@employees.post("", response_model=EmployeeOut, status_code=201)
async def create_employee(db: Db, user: RequireAdmin, payload: EmployeeCreate) -> EmployeeOut:
    """F-03-03. Khong co self-signup nen day la duong duy nhat tao tai khoan."""
    email = payload.email.strip().lower()
    dup = (await db.execute(select(User.id).where(User.email == email))).scalar_one_or_none()
    if dup:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Email đã được dùng.")
    data = payload.model_dump(exclude={"password"})
    data["email"] = email
    row = User(**data, password_hash=hash_password(payload.password))
    if row.joined_at is None:
        from datetime import date

        row.joined_at = date.today()
    db.add(row)
    await db.flush()
    await audit.log(
        db, actor=user, action="employee.create", entity="user", entity_id=row.id,
        summary=f"Tạo nhân sự {row.full_name} ({row.role})",
    )
    out = await stats.list_employees(db, user_ids=[row.id])
    return EmployeeOut(**out[0])


@employees.patch("/{user_id}", response_model=EmployeeOut)
async def update_employee(
    db: Db, user: RequireAdmin, user_id: int, payload: EmployeeUpdate
) -> EmployeeOut:
    row = await _get_user(db, user_id)
    changes = payload.model_dump(exclude_unset=True)
    password = changes.pop("new_password", None)
    if "email" in changes and changes["email"]:
        changes["email"] = changes["email"].strip().lower()
    for k, v in changes.items():
        setattr(row, k, v)
    if password:
        row.password_hash = hash_password(password)
    await audit.log(
        db, actor=user, action="employee.update", entity="user", entity_id=row.id,
        summary=f"Sửa nhân sự {row.full_name}",
        # Mat khau khong vao log; audit._scrub cung loc theo ten khoa.
        payload={k: v for k, v in changes.items()},
    )
    await db.flush()
    out = await stats.list_employees(db, user_ids=[row.id])
    return EmployeeOut(**out[0])


@employees.delete("/{user_id}", response_model=Ok)
async def deactivate_employee(db: Db, user: RequireAdmin, user_id: int) -> Ok:
    """F-03-06 — soft-delete, giu audit trail. Khong xoa that bao gio."""
    row = await _get_user(db, user_id)
    if row.id == user.id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Không tự vô hiệu hóa chính mình."
        )
    row.is_active = False
    # Go page dang cam de khong co page nao treo o nguoi da nghi.
    pages = list(
        (
            await db.execute(
                select(PageHolding.fanpage_id).where(
                    PageHolding.user_id == row.id, PageHolding.removed_at.is_(None)
                )
            )
        ).scalars()
    )
    from app.services import holdings

    for fanpage_id in pages:
        await holdings.remove(
            db, fanpage_id=fanpage_id, user_id=row.id, reason="deactivated", actor_id=user.id
        )
    await audit.log(
        db, actor=user, action="employee.deactivate", entity="user", entity_id=row.id,
        summary=f"Vô hiệu hóa {row.full_name}, gỡ {len(pages)} page", level="warning",
    )
    return Ok(message=f"Đã vô hiệu hóa và gỡ {len(pages)} fanpage.")


@employees.post("/{user_id}/toggle-review", response_model=Ok)
async def toggle_review(db: Db, user: RequireAdmin, user_id: int) -> Ok:
    """F-03-02 — bat/tat yeu cau duyet bai cho mot nguoi."""
    row = await _get_user(db, user_id)
    row.requires_review = not row.requires_review
    await audit.log(
        db, actor=user, action="employee.toggle_review", entity="user", entity_id=row.id,
        summary=f"{'Yêu cầu duyệt' if row.requires_review else 'Bỏ qua duyệt'}: {row.full_name}",
    )
    return Ok(
        message="Bài của người này cần duyệt." if row.requires_review else "Bài được đăng không cần duyệt."
    )


# ================================================================== teams

teams = CommitRouter(prefix="/teams")


@teams.get("", response_model=list[TeamOut])
async def list_teams(db: Db, user: Me, period: str | None = None) -> list[TeamOut]:
    return [TeamOut(**t) for t in await stats.list_teams(db, period=period)]


@teams.post("", response_model=TeamOut, status_code=201)
async def create_team(db: Db, user: RequireManager, payload: TeamCreate) -> TeamOut:
    dup = (await db.execute(select(Team.id).where(Team.name == payload.name))).scalar_one_or_none()
    if dup:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Tên team đã tồn tại.")
    row = Team(**payload.model_dump())
    db.add(row)
    await db.flush()
    await audit.log(
        db, actor=user, action="team.create", entity="team", entity_id=row.id,
        summary=f"Tạo team {row.name}",
    )
    out = await stats.list_teams(db)
    return TeamOut(**next(t for t in out if t["id"] == row.id))


@teams.patch("/{team_id}", response_model=TeamOut)
async def update_team(
    db: Db, user: RequireManager, team_id: int, payload: TeamUpdate
) -> TeamOut:
    row = (await db.execute(select(Team).where(Team.id == team_id))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Team không tồn tại.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    await db.flush()
    out = await stats.list_teams(db)
    found = next((t for t in out if t["id"] == row.id), None)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Team đã bị vô hiệu hóa.")
    return TeamOut(**found)


@teams.post("/{team_id}/members/{user_id}", response_model=Ok)
async def add_member(db: Db, user: RequireManager, team_id: int, user_id: int) -> Ok:
    """F-03-17."""
    team = (await db.execute(select(Team).where(Team.id == team_id))).scalar_one_or_none()
    if team is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Team không tồn tại.")
    member = await _get_user(db, user_id)
    member.team_id = team_id
    await audit.log(
        db, actor=user, action="team.add_member", entity="team", entity_id=team_id,
        summary=f"Thêm {member.full_name} vào {team.name}",
    )
    return Ok(message=f"Đã thêm {member.full_name} vào {team.name}.")


@teams.delete("/{team_id}", response_model=Ok)
async def delete_team(db: Db, user: RequireManager, team_id: int) -> Ok:
    row = (await db.execute(select(Team).where(Team.id == team_id))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Team không tồn tại.")
    row.is_active = False
    await audit.log(
        db, actor=user, action="team.delete", entity="team", entity_id=team_id,
        summary=f"Xóa team {row.name}", level="warning",
    )
    return Ok(message="Đã xóa team. Nhân sự vẫn giữ nguyên.")


# ================================================================== API key

keys = CommitRouter(prefix="/api-keys")


@keys.get("", response_model=list[ApiKeyOut])
async def list_keys(db: Db, user: RequireAdmin) -> list[ApiKeyOut]:
    rows = list((await db.execute(select(ApiKey).order_by(ApiKey.id.desc()))).scalars())
    return [ApiKeyOut.model_validate(r) for r in rows]


@keys.post("", response_model=ApiKeyCreated, status_code=201)
async def create_key(db: Db, user: RequireAdmin, payload: ApiKeyIn) -> ApiKeyCreated:
    """F-03-12 — key hien DUNG MOT LAN. Khong luu ban go nen khong xem lai duoc."""
    raw, prefix, key_hash = new_api_key()
    row = ApiKey(
        name=payload.name,
        prefix=prefix,
        key_hash=key_hash,
        owner_id=payload.owner_id,
        scopes=payload.scopes,
        expires_at=payload.expires_at,
    )
    db.add(row)
    await db.flush()
    await audit.log(
        db, actor=user, action="api_key.create", entity="api_key", entity_id=row.id,
        summary=f"Cấp API key '{row.name}' ({prefix}…)",
    )
    return ApiKeyCreated(**ApiKeyOut.model_validate(row).model_dump(), key=raw)


@keys.post("/{key_id}/rotate", response_model=ApiKeyCreated)
async def rotate_key(db: Db, user: RequireAdmin, key_id: int) -> ApiKeyCreated:
    """F-03-13 — cap lai key. KEY CU MAT HIEU LUC NGAY."""
    row = (await db.execute(select(ApiKey).where(ApiKey.id == key_id))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="API key không tồn tại.")
    raw, prefix, key_hash = new_api_key()
    row.prefix = prefix
    row.key_hash = key_hash
    row.is_active = True
    await audit.log(
        db, actor=user, action="api_key.rotate", entity="api_key", entity_id=row.id,
        summary=f"Cấp lại API key '{row.name}' — key cũ mất hiệu lực", level="warning",
    )
    return ApiKeyCreated(**ApiKeyOut.model_validate(row).model_dump(), key=raw)


@keys.delete("/{key_id}", response_model=Ok)
async def revoke_key(db: Db, user: RequireAdmin, key_id: int) -> Ok:
    """F-03-14."""
    row = (await db.execute(select(ApiKey).where(ApiKey.id == key_id))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="API key không tồn tại.")
    row.is_active = False
    await audit.log(
        db, actor=user, action="api_key.revoke", entity="api_key", entity_id=row.id,
        summary=f"Thu hồi API key '{row.name}'", level="warning",
    )
    return Ok(message="Đã thu hồi API key.")


@keys.get("/docs")
async def integration_docs(db: Db, user: RequireManager) -> dict:
    """F-03-15 — tai lieu ket noi cho he thong ngoai, tab cURL + tab Python."""
    from app.core.config import settings

    # Dia chi that neu da cau hinh PUBLIC_BASE_URL, khong thi de cho trong de nguoi doc tu thay.
    base = (settings.public_base_url.rstrip("/") or "https://your-domain.com") + "/api"
    return {
        "base_url": base,
        "auth": "Gửi header X-API-Key: <key>. Key do admin cấp ở màn Nhân sự → tab API Key.",
        "examples": [
            {
                "name": "Lấy danh sách fanpage",
                "curl": f'curl -H "X-API-Key: $KEY" {base}/fanpages',
                "python": (
                    "import httpx\n"
                    f'r = httpx.get("{base}/fanpages", headers={{"X-API-Key": KEY}})\n'
                    "print(r.json())"
                ),
            },
            {
                "name": "Đẩy traffic vào hệ thống",
                "curl": (
                    f'curl -X POST {base}/traffic/ingest -H "X-API-Key: $KEY" '
                    '-H "Content-Type: application/json" '
                    '-d \'{"rows":[{"website_id":1,"date":"2026-12-01","ga4_sessions":1200}]}\''
                ),
                "python": (
                    "import httpx\n"
                    f'httpx.post("{base}/traffic/ingest", headers={{"X-API-Key": KEY}},\n'
                    '    json={"rows": [{"website_id": 1, "date": "2026-12-01", "ga4_sessions": 1200}]})'
                ),
            },
            {
                "name": "Đẩy log chấm công",
                "curl": (
                    f'curl -X POST {base}/attendance/publish -H "X-API-Key: $KEY" '
                    '-H "Content-Type: application/json" '
                    '-d \'{"logs":[{"employee_code":"NV001","punched_at":"2026-12-01T08:25:00+07:00"}]}\''
                ),
                "python": (
                    "import httpx\n"
                    f'httpx.post("{base}/attendance/publish", headers={{"X-API-Key": KEY}},\n'
                    '    json={"logs": [{"employee_code": "NV001", "punched_at": "2026-12-01T08:25:00+07:00"}]})'
                ),
            },
            {
                "name": "Tạo bài viết",
                "curl": (
                    f'curl -X POST {base}/posts -H "X-API-Key: $KEY" '
                    '-H "Content-Type: application/json" '
                    '-d \'{"title":"Tiêu đề","body":"Nội dung","fanpage_id":1}\''
                ),
                "python": (
                    "import httpx\n"
                    f'httpx.post("{base}/posts", headers={{"X-API-Key": KEY}},\n'
                    '    json={"title": "Tiêu đề", "body": "Nội dung", "fanpage_id": 1})'
                ),
            },
        ],
    }


router.include_router(employees)
router.include_router(teams)
router.include_router(keys)
