"""Doc/ghi bang settings. Cau hinh doi duoc luc chay, khong can deploy lai.

BI MAT (F-04-18): gia tri cua key co is_secret=True luon duoc ma hoa truoc khi
luu va MASK khi tra ve API. Khong endpoint nao tra ban go. Khong ghi vao log.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decrypt, encrypt, mask
from app.models import Setting, User

# Khai bao mac dinh. Them key moi o day thi UI Cau hinh tu co dong tuong ung.
# (key, gia tri mac dinh, nhom, nhan, co phai bi mat)
DEFAULTS: list[tuple[str, str, str, str, bool]] = [
    # --- chi tieu ---
    ("company_daily_post_target", "25", "target", "Chỉ tiêu bài/ngày toàn công ty", False),
    ("default_page_daily_limit", "4", "target", "Chỉ tiêu bài/ngày mặc định mỗi page", False),
    ("default_page_monthly_target", "20", "target", "Chỉ tiêu bài/tháng mặc định mỗi page", False),
    # --- AI (F-04-07..11) ---
    ("ai_provider", "openai", "ai", "Nhà cung cấp AI", False),
    ("ai_model", "gpt-4o-mini", "ai", "Model", False),
    ("ai_base_url", "https://api.openai.com/v1", "ai", "Base URL", False),
    ("ai_api_key", "", "ai", "API key AI", True),
    ("ai_target_words", "900", "ai", "Số từ mục tiêu mỗi bài", False),
    # --- Telegram (F-04-12..13) ---
    ("telegram_bot_token", "", "telegram", "Bot token", True),
    ("telegram_chat_general", "", "telegram", "Chat ID chung", False),
    ("telegram_chat_admin", "", "telegram", "Chat ID admin", False),
    ("telegram_chat_leader", "", "telegram", "Chat ID leader", False),
    ("telegram_chat_traffic", "", "telegram", "Chat ID traffic", False),
    ("telegram_enable_morning", "1", "telegram", "Bật báo cáo 8h sáng", False),
    ("telegram_enable_missing_posts", "1", "telegram", "Bật báo cáo thiếu bài", False),
    ("telegram_enable_traffic", "1", "telegram", "Bật báo cáo traffic 3 ngày", False),
    ("telegram_enable_uptime", "1", "telegram", "Bật cảnh báo website DOWN", False),
    # --- GA4 (F-04-15) ---
    ("ga4_service_account_json", "", "ga4", "JSON Service Account GA4", True),
    # --- Facebook ---
    ("fb_app_id", "", "facebook", "App ID", False),
    ("fb_app_secret", "", "facebook", "App secret", True),
    ("fb_graph_version", "v23.0", "facebook", "Phiên bản Graph API", False),
    ("fb_default_business_id", "", "facebook", "Business Manager mặc định", False),
    ("claim_daily_limit", "3", "facebook", "Số page claim tối đa mỗi ngày", False),
    # --- cham cong / luong ---
    ("shift_start", "08:30", "hrm", "Giờ vào chuẩn", False),
    ("shift_end", "17:30", "hrm", "Giờ ra chuẩn", False),
    ("late_grace_minutes", "5", "hrm", "Số phút cho phép trễ", False),
    ("late_penalty_per_time", "50000", "hrm", "Phạt mỗi lần đi trễ (VNĐ)", False),
    ("standard_work_days", "26", "hrm", "Ngày công chuẩn / tháng", False),
    ("explanation_quota", "3", "hrm", "Số lượt giải trình mỗi tháng", False),
    ("annual_leave_quota", "12", "hrm", "Phép năm (ngày)", False),
    ("monthly_leave_cap", "1", "hrm", "Trần phép dùng trong 1 tháng (ngày)", False),
    ("traffic_rate", "30", "hrm", "VNĐ trên 1 session GA4", False),
    # --- khoa bien tap ---
    ("lock_ttl_minutes", "30", "system", "Khóa fanpage tự hết sau (phút)", False),
]

_DEFAULT_MAP = {k: v for k, v, *_ in DEFAULTS}
_SECRET_KEYS = {k for k, _, _, _, s in DEFAULTS if s}


async def ensure_defaults(db: AsyncSession) -> int:
    """Chen cac key con thieu. Goi luc seed va luc startup — khong ghi de key da co."""
    existing = set((await db.execute(select(Setting.key))).scalars())
    added = 0
    for key, value, group, label, is_secret in DEFAULTS:
        if key in existing:
            continue
        db.add(
            Setting(
                key=key,
                value=encrypt(value) if (is_secret and value) else value,
                group=group,
                label=label,
                is_secret=is_secret,
            )
        )
        added += 1
    return added


async def get(db: AsyncSession, key: str, default: Any = None) -> str | None:
    row = (await db.execute(select(Setting).where(Setting.key == key))).scalar_one_or_none()
    if row is None:
        return _DEFAULT_MAP.get(key, default)
    if row.is_secret:
        return decrypt(row.value)
    return row.value if row.value is not None else _DEFAULT_MAP.get(key, default)


async def get_int(db: AsyncSession, key: str, default: int = 0) -> int:
    raw = await get(db, key, str(default))
    try:
        return int(float(str(raw).strip()))
    except (TypeError, ValueError):
        return default


async def get_float(db: AsyncSession, key: str, default: float = 0.0) -> float:
    raw = await get(db, key, str(default))
    try:
        return float(str(raw).strip())
    except (TypeError, ValueError):
        return default


async def get_bool(db: AsyncSession, key: str, default: bool = False) -> bool:
    raw = await get(db, key, "1" if default else "0")
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


async def set_value(
    db: AsyncSession,
    key: str,
    value: str | None,
    *,
    actor: User | None = None,
    group: str | None = None,
    label: str | None = None,
    is_secret: bool | None = None,
) -> Setting:
    row = (await db.execute(select(Setting).where(Setting.key == key))).scalar_one_or_none()
    secret = is_secret if is_secret is not None else (key in _SECRET_KEYS)
    if row is None:
        row = Setting(key=key, group=group or "general", label=label, is_secret=secret)
        db.add(row)
    if group:
        row.group = group
    if label:
        row.label = label
    if is_secret is not None:
        row.is_secret = is_secret
    row.value = encrypt(value) if (row.is_secret and value) else value
    row.updated_by_id = actor.id if actor else None
    return row


async def list_public(db: AsyncSession, group: str | None = None) -> list[dict]:
    """Danh sach cho UI. Bi mat tra ve dang ban che, khong bao gio ban go."""
    q = select(Setting).order_by(Setting.group, Setting.key)
    if group:
        q = q.where(Setting.group == group)
    rows = list((await db.execute(q)).scalars())
    out = []
    for r in rows:
        if r.is_secret:
            value = mask(decrypt(r.value)) if r.value else None
        else:
            value = r.value
        out.append(
            {
                "key": r.key,
                "value": value,
                "group": r.group,
                "label": r.label,
                "is_secret": r.is_secret,
                "updated_at": r.updated_at,
            }
        )
    return out


async def company_daily_post_target(db: AsyncSession) -> int:
    """Chi tieu bai/ngay toan cong ty (F-04-05, default 25)."""
    return await get_int(db, "company_daily_post_target", 25)
