"""Module 4 + nhom X — Danh muc, Cau hinh, Log, Thong bao, Telegram."""

from __future__ import annotations

import re
import unicodedata
from datetime import date

from fastapi import HTTPException, Query, status
from sqlalchemy import ColumnElement, func, or_, select

from app.api.deps import Db, Me, RequireAdmin, RequireLeader, RequireManager
from app.api.route import CommitRouter
from app.core.clock import local_day_bounds
from app.models import (
    ActivityLog,
    CatalogItem,
    Fanpage,
    Notification,
    User,
    Website,
)
from app.schemas import (
    ActivityLogOut,
    CatalogItemIn,
    CatalogItemOut,
    NotificationOut,
    Ok,
    SettingBulkIn,
    SettingIn,
    SettingOut,
    TelegramTestIn,
)
from app.services import ai_writer, audit, config_store, holdings, notify
from app.services.rbac import at_least

router = CommitRouter(tags=["system"])


def slugify(text: str) -> str:
    base = unicodedata.normalize("NFD", text)
    base = "".join(c for c in base if unicodedata.category(c) != "Mn")
    base = base.replace("đ", "d").replace("Đ", "D")
    return re.sub(r"[^a-zA-Z0-9]+", "-", base).strip("-").lower()[:110] or "muc"


# ================================================================== danh muc

catalog = CommitRouter(prefix="/catalog")


@catalog.get("", response_model=list[CatalogItemOut])
async def list_items(
    db: Db, user: Me, kind: str | None = None, include_inactive: bool = False
) -> list[CatalogItemOut]:
    q = select(CatalogItem).order_by(CatalogItem.kind, CatalogItem.sort_order, CatalogItem.name)
    if kind:
        q = q.where(CatalogItem.kind == kind)
    if not include_inactive:
        q = q.where(CatalogItem.is_active.is_(True))
    rows = list((await db.execute(q)).scalars())
    return [CatalogItemOut.model_validate(r) for r in rows]


@catalog.get("/kinds")
async def list_kinds(db: Db, user: Me) -> list[dict]:
    rows = (
        await db.execute(
            select(CatalogItem.kind, func.count(CatalogItem.id)).group_by(CatalogItem.kind)
        )
    ).all()
    return [{"kind": k, "count": int(c or 0)} for k, c in rows]


@catalog.post("", response_model=CatalogItemOut, status_code=201)
async def create_item(db: Db, user: RequireAdmin, payload: CatalogItemIn) -> CatalogItemOut:
    slug = payload.slug or slugify(payload.name)
    dup = (
        await db.execute(
            select(CatalogItem.id).where(
                CatalogItem.kind == payload.kind, CatalogItem.slug == slug
            )
        )
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail=f"Đã có mục '{slug}' trong danh mục {payload.kind}."
        )
    row = CatalogItem(**{**payload.model_dump(), "slug": slug})
    db.add(row)
    await db.flush()
    await audit.log(
        db, actor=user, action="catalog.create", entity="catalog_item", entity_id=row.id,
        summary=f"Thêm {payload.kind}: {payload.name}",
    )
    return CatalogItemOut.model_validate(row)


@catalog.patch("/{item_id}", response_model=CatalogItemOut)
async def update_item(
    db: Db, user: RequireAdmin, item_id: int, payload: CatalogItemIn
) -> CatalogItemOut:
    row = (
        await db.execute(select(CatalogItem).where(CatalogItem.id == item_id))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mục không tồn tại.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    return CatalogItemOut.model_validate(row)


@catalog.delete("/{item_id}", response_model=Ok)
async def delete_item(db: Db, user: RequireAdmin, item_id: int) -> Ok:
    """F-04-04 — CHAN XOA khi danh muc dang duoc tham chieu.

    Xoa cung se lam fanpage/website mat phan loai ma khong ai biet, nen tha
    bao loi kem so luong de nguoi dung tu quyet dinh.
    """
    row = (
        await db.execute(select(CatalogItem).where(CatalogItem.id == item_id))
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Mục không tồn tại.")

    used_pages = (
        await db.execute(
            select(func.count(Fanpage.id)).where(
                or_(
                    Fanpage.niche_id == item_id,
                    Fanpage.country_id == item_id,
                    Fanpage.language_id == item_id,
                )
            )
        )
    ).scalar_one()
    used_sites = (
        await db.execute(
            select(func.count(Website.id)).where(
                or_(
                    Website.niche_id == item_id,
                    Website.country_id == item_id,
                    Website.language_id == item_id,
                )
            )
        )
    ).scalar_one()
    total = int(used_pages or 0) + int(used_sites or 0)
    if total:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=(
                f"Đang có {used_pages} fanpage và {used_sites} website dùng mục này. "
                f"Đổi phân loại của chúng trước, hoặc tắt mục thay vì xóa."
            ),
        )
    await db.delete(row)
    await audit.log(
        db, actor=user, action="catalog.delete", entity="catalog_item", entity_id=item_id,
        summary=f"Xóa {row.kind}: {row.name}",
    )
    return Ok(message="Đã xóa mục danh mục.")


# ================================================================== cau hinh

settings_router = CommitRouter(prefix="/settings")


@settings_router.get("", response_model=list[SettingOut])
async def list_settings(db: Db, user: RequireAdmin, group: str | None = None) -> list[SettingOut]:
    """Bi mat tra ve dang ban che (F-04-10, F-04-18). Khong co endpoint tra ban go."""
    return [SettingOut(**s) for s in await config_store.list_public(db, group)]


@settings_router.get("/company-daily-post-target")
async def company_target(db: Db, user: Me) -> dict:
    """F-04-06 — tra CA chi tieu VA so bai nguoi dang goi da dang hom nay.

    Hai so phai ve cung mot luc: FE dung chung de ve banner chi tieu, goi hai
    request thi co luc lech nhau mot nhip va banner nhay so.
    """
    target = await config_store.company_daily_post_target(db)
    return {
        "target": target,
        "user_today_posted": await holdings.posted_today_count(db, user.id),
        "user_daily_limit": await holdings.daily_target(db, user.id),
        "user_missing_today": await holdings.missing_posts_today(db, user.id),
    }


@settings_router.put("/{key}", response_model=Ok)
async def set_setting(db: Db, user: RequireAdmin, key: str, payload: SettingIn) -> Ok:
    row = await config_store.set_value(
        db,
        key,
        payload.value,
        actor=user,
        group=payload.group,
        label=payload.label,
        is_secret=payload.is_secret,
    )
    await audit.log(
        db, actor=user, action="setting.update", entity="setting", entity_id=key,
        # Gia tri KHONG vao log khi la bi mat.
        summary=f"Đổi cấu hình '{key}'",
        payload=None if row.is_secret else {"value": payload.value},
    )
    return Ok(message=f"Đã lưu '{key}'.")


@settings_router.put("", response_model=Ok)
async def set_many(db: Db, user: RequireAdmin, payload: SettingBulkIn) -> Ok:
    for key, value in payload.values.items():
        await config_store.set_value(db, key, value, actor=user)
    await audit.log(
        db, actor=user, action="setting.update_bulk", entity="setting",
        summary=f"Đổi {len(payload.values)} cấu hình",
        payload={"keys": list(payload.values)},
    )
    return Ok(message=f"Đã lưu {len(payload.values)} cấu hình.")


@settings_router.get("/ai/config")
async def ai_config(db: Db, user: Me) -> dict:
    """F-08-06 — tra config AI KHONG lo key.

    MOI nguoi dang nhap deu doc duoc, khong chi admin. Man AI Writer mo cho moi
    role va chi can biet DA CO key hay chua: khong doc duoc thi `api_key_set`
    thanh false, man bao "Chua cau hinh AI" va giau luon nut "Viet bai moi" —
    tinh nang hong voi 4/5 role trong khi AI dang cau hinh day du.

    Phan rieng cua admin la `base_url` (admin tu go, co the la proxy rieng) va
    danh muc `providers` — nguoi viet bai khong dung toi, nen khong gui di.
    """
    provider = await config_store.get(db, "ai_provider", "openai")
    model = await config_store.get(db, "ai_model", "")
    base_url = await config_store.get(db, "ai_base_url", "")
    key = await config_store.get(db, "ai_api_key")
    words = await config_store.get_int(db, "ai_target_words", 900)
    cfg = ai_writer.public_config(provider or "", model or "", base_url or "", bool(key), words)
    if not at_least(user, "admin"):
        cfg.pop("base_url", None)
        cfg.pop("providers", None)
    return cfg


@settings_router.post("/ai/test")
async def ai_test(db: Db, user: RequireAdmin) -> dict:
    """F-04-11."""
    return await ai_writer.test_connection(db)


@settings_router.post("/telegram/test")
async def telegram_test(db: Db, user: RequireAdmin, payload: TelegramTestIn) -> dict:
    """F-04-14 — 4 nut test: tin thu / bao cao 8h / bao cao thieu bai / traffic 3 ngay."""
    if payload.kind == "morning":
        text = await notify.morning_report(db)
    elif payload.kind == "missing_posts":
        text = await notify.missing_posts_report(db)
    elif payload.kind == "traffic":
        text = await notify.traffic_report(db, 3)
    else:
        text = payload.text or "✅ DashPage kết nối Telegram thành công."
    result = await notify.send(db, payload.kind, text)
    return {**result, "preview": text}


# ================================================================== log & thong bao

logs = CommitRouter(prefix="/logs")


@logs.get("", response_model=list[ActivityLogOut])
async def list_logs(
    db: Db,
    user: RequireLeader,
    entity: str | None = None,
    action: str | None = None,
    actor_id: int | None = None,
    level: str | None = None,
    limit: int = Query(default=200, le=1000),
) -> list[ActivityLogOut]:
    q = select(ActivityLog).order_by(ActivityLog.id.desc()).limit(limit)
    if entity:
        q = q.where(ActivityLog.entity == entity)
    if action:
        q = q.where(ActivityLog.action.ilike(f"{action}%"))
    if actor_id:
        q = q.where(ActivityLog.actor_id == actor_id)
    if level:
        q = q.where(ActivityLog.level == level)
    rows = list((await db.execute(q)).scalars())

    # Middleware ghi log khong tra ten nguoi dung (tra cuu ten o moi request ghi
    # se ton them mot query cho MOI request). Tra cuu o day: mot query cho ca
    # trang log, thay vi de UI hien "#12" ben canh nhung dong co ten day du.
    missing = {r.actor_id for r in rows if r.actor_id and not r.actor_name}
    if missing:
        names = dict(
            (
                await db.execute(select(User.id, User.full_name).where(User.id.in_(missing)))
            ).all()
        )
        for r in rows:
            if r.actor_id and not r.actor_name:
                r.actor_name = names.get(r.actor_id)

    return [ActivityLogOut.model_validate(r) for r in rows]


@logs.get("/logins")
async def login_history(
    db: Db,
    user: RequireAdmin,
    q: str | None = None,
    result: str = Query(default="all", pattern="^(all|ok|failed)$"),
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = Query(default=500, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
) -> dict:
    """F-G-04 — lich su dang nhap (ca thanh cong lan that bai).

    q tim trong ten nguoi / noi dung (co email da go) / IP. Tra {items, total}
    de UI biet con bao nhieu dong ngoai trang dang xem.
    """
    actions = {
        "all": ("auth.login", "auth.login_failed"),
        "ok": ("auth.login",),
        "failed": ("auth.login_failed",),
    }[result]
    cond: list[ColumnElement[bool]] = [ActivityLog.action.in_(actions)]
    if q and q.strip():
        like = f"%{q.strip()}%"
        cond.append(
            or_(
                ActivityLog.actor_name.ilike(like),
                ActivityLog.summary.ilike(like),
                ActivityLog.ip.ilike(like),
            )
        )
    if date_from:
        cond.append(ActivityLog.created_at >= local_day_bounds(date_from)[0])
    if date_to:
        cond.append(ActivityLog.created_at < local_day_bounds(date_to)[1])

    total = (await db.execute(select(func.count(ActivityLog.id)).where(*cond))).scalar_one()
    rows = list(
        (
            await db.execute(
                select(ActivityLog)
                .where(*cond)
                .order_by(ActivityLog.id.desc())
                .limit(limit)
                .offset(offset)
            )
        ).scalars()
    )

    def uid_of(r: ActivityLog) -> int | None:
        if r.action == "auth.login":
            return r.actor_id
        # That bai: khong co actor, id tai khoan (neu co) nam o entity_id.
        return int(r.entity_id) if r.entity_id and r.entity_id.isdigit() else None

    ids = {uid for r in rows if (uid := uid_of(r)) is not None}
    names = (
        dict((await db.execute(select(User.id, User.full_name).where(User.id.in_(ids)))).all())
        if ids
        else {}
    )
    return {
        "total": int(total),
        "items": [
            {
                "id": r.id,
                "created_at": r.created_at,
                "ok": r.action == "auth.login",
                "user_id": uid_of(r),
                "user_name": r.actor_name or names.get(uid_of(r)),
                "login": (r.payload or {}).get("login"),
                "reason": (r.payload or {}).get("reason"),
                "summary": r.summary,
                "ip": r.ip,
            }
            for r in rows
        ],
    }


notifications = CommitRouter(prefix="/notifications")


@notifications.get("", response_model=list[NotificationOut])
async def my_notifications(db: Db, user: Me, unread_only: bool = False) -> list[NotificationOut]:
    q = (
        select(Notification)
        .where(or_(Notification.user_id == user.id, Notification.user_id.is_(None)))
        .order_by(Notification.id.desc())
        .limit(100)
    )
    if unread_only:
        q = q.where(Notification.is_read.is_(False))
    rows = list((await db.execute(q)).scalars())
    return [NotificationOut.model_validate(r) for r in rows]


@notifications.post("/read-all", response_model=Ok)
async def read_all(db: Db, user: Me) -> Ok:
    rows = list(
        (
            await db.execute(
                select(Notification).where(
                    or_(Notification.user_id == user.id, Notification.user_id.is_(None)),
                    Notification.is_read.is_(False),
                )
            )
        ).scalars()
    )
    for r in rows:
        r.is_read = True
    return Ok(message=f"Đã đánh dấu đọc {len(rows)} thông báo.")


router.include_router(catalog)
router.include_router(settings_router)
router.include_router(logs)
router.include_router(notifications)
