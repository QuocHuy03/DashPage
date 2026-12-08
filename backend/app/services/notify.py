"""Telegram + cac bao cao dinh ky (nhom X1).

MOI thong bao Telegram phai di qua send() de:
  - ton trong 4 cong tat bat/tat tung loai (F-04-13, F-X1-06)
  - khong bao gio lo bot token ra log
  - khong lam fail nghiep vu khi Telegram chet (gui that bai thi ghi log, khong raise)

Gui thong bao khong duoc lam do mot transaction nghiep vu. Day la ly do send()
khong bao gio raise.
"""

from __future__ import annotations

import html
import logging

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import now_utc, period_of
from app.models import Notification, Post, User, Website
from app.services import config_store, holdings

log = logging.getLogger("dashpage.notify")

# loai thong bao -> key cong tat trong settings
TOGGLES = {
    "morning": "telegram_enable_morning",
    "missing_posts": "telegram_enable_missing_posts",
    "traffic": "telegram_enable_traffic",
    "uptime": "telegram_enable_uptime",
    "request": "telegram_enable_morning",
    "test": None,
}
# loai thong bao -> chat nao
CHANNELS = {
    "morning": "telegram_chat_leader",
    "missing_posts": "telegram_chat_leader",
    "traffic": "telegram_chat_traffic",
    "uptime": "telegram_chat_admin",
    "request": "telegram_chat_admin",
    "test": "telegram_chat_general",
}


async def send(db: AsyncSession, kind: str, text: str) -> dict:
    """Gui mot tin Telegram. Tra ve ket qua de UI hien, khong raise."""
    toggle = TOGGLES.get(kind)
    if toggle and not await config_store.get_bool(db, toggle, True):
        return {"sent": False, "reason": f"Đã tắt loại thông báo '{kind}'."}

    token = await config_store.get(db, "telegram_bot_token")
    chat_key = CHANNELS.get(kind, "telegram_chat_general")
    chat_id = await config_store.get(db, chat_key) or await config_store.get(
        db, "telegram_chat_general"
    )
    if not token or not chat_id:
        return {"sent": False, "reason": "Chưa cấu hình Bot Token hoặc Chat ID."}

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            res = await client.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
            )
        body = res.json()
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("Telegram gui that bai: %s", exc)
        return {"sent": False, "reason": f"Không gọi được Telegram: {exc}"}

    if not body.get("ok"):
        # body cua Telegram khong chua token; token chi nam trong URL.
        return {"sent": False, "reason": body.get("description", "Telegram từ chối.")}
    return {"sent": True, "chat_id": chat_id}


async def announce_request(title: str, who: str, detail: str = "") -> None:
    """F-X1-05 — bao Telegram co yeu cau moi can duyet.

    Chay qua BackgroundTasks, SAU khi response da tra ve: session cua request da
    dong nen mo session rieng. Khong bao gio raise — Telegram chet khong duoc
    lam hong viec gui don.
    """
    from app.db.session import SessionLocal

    lines = [f"🔔 <b>{html.escape(title)}</b>", f"Người gửi: {html.escape(who)}"]
    if detail:
        lines.append(html.escape(detail))
    lines.append("Vào DashPage để duyệt.")
    text = "\n".join(lines)
    try:
        async with SessionLocal() as db:
            result = await send(db, "request", text)
        if not result.get("sent"):
            log.info("Khong gui thong bao request: %s", result.get("reason"))
    except Exception:  # noqa: BLE001 — thong bao khong duoc lam hong nghiep vu
        log.exception("Gui thong bao request that bai")


async def notify_user(
    db: AsyncSession,
    *,
    user_id: int | None,
    title: str,
    body: str | None = None,
    href: str | None = None,
    severity: str = "warning",
) -> Notification:
    row = Notification(
        user_id=user_id,
        title=title,
        body=body,
        href=href,
        severity=severity,
        created_at=now_utc(),
    )
    db.add(row)
    return row


async def notify_review(
    db: AsyncSession,
    *,
    user_id: int | None,
    actor: User,
    what: str,
    approved: bool,
    note: str | None = None,
    href: str | None = None,
) -> Notification | None:
    """Bao cho nguoi gui biet yeu cau / bai / don cua ho da duoc duyet hay bi tu choi.

    Khong bao khi nguoi duyet chinh la nguoi gui (tu duyet) — ho da biet roi.
    """
    if not user_id or user_id == actor.id:
        return None
    verb = "đã được duyệt" if approved else "bị từ chối"
    body = f"Người xử lý: {actor.full_name}"
    if note and note.strip():
        body += f" — {note.strip()}"
    return await notify_user(
        db,
        user_id=user_id,
        title=f"{what} {verb}",
        body=body,
        href=href,
        severity="good" if approved else "serious",
    )


# ------------------------------------------------------------------ bao cao


async def morning_report(db: AsyncSession) -> str:
    """Bao cao 8h sang cho leader (F-X1-01)."""
    from app.services import stats

    ov = await stats.overview(db)
    lines = [
        f"<b>Báo cáo sáng {now_utc():%d/%m}</b>",
        f"• Fanpage: {ov['pages_total']} (đang chạy {ov['pages_active']}, bị hạn chế {ov['pages_restricted']})",
        f"• Bài tháng này: {ov['posts_this_month']} · chờ duyệt {ov['posts_pending']}",
        f"• GA4 sessions tháng này: {ov['ga4_sessions_this_month']:,}",
        f"• Token có vấn đề: {ov['tokens_bad']}",
        f"• Website DOWN: {ov['websites_down']}",
    ]
    return "\n".join(lines)


async def missing_posts_report(db: AsyncSession) -> str:
    """Bao cao thieu bai (F-X1-02). Dung dung cong thuc per-page cua F-02-03."""
    users = list(
        (
            await db.execute(
                select(User).where(User.is_active.is_(True), User.role.in_(("employee", "writer")))
            )
        ).scalars()
    )
    rows = []
    for u in users:
        missing = await holdings.missing_posts_today(db, u.id)
        if missing > 0:
            rows.append((u.full_name, missing))
    if not rows:
        return "<b>Chỉ tiêu bài hôm nay</b>\n✅ Mọi người đã đủ bài."
    rows.sort(key=lambda r: -r[1])
    body = "\n".join(f"• {name}: còn thiếu {n} bài" for name, n in rows[:30])
    return f"<b>Thiếu bài hôm nay ({len(rows)} người)</b>\n{body}"


async def traffic_report(db: AsyncSession, days: int = 3) -> str:
    """Bao cao traffic N ngay (F-X1-03)."""
    from app.services.traffic import get_company_series

    series = await get_company_series(db, days)
    lines = [f"<b>Traffic {days} ngày gần nhất</b>"]
    for row in series:
        lines.append(
            f"• {row['date']:%d/%m}: GA4 {row['ga4_sessions']:,} · FB {row['fb_clicks']:,}"
        )
    total = sum(r["ga4_sessions"] for r in series)
    lines.append(f"Tổng GA4: {total:,} sessions")
    return "\n".join(lines)


async def uptime_alert(db: AsyncSession, website: Website, error: str | None) -> str:
    return (
        f"🚨 <b>Website DOWN</b>\n"
        f"• {website.domain}\n"
        f"• Lỗi: {error or 'không phản hồi'}\n"
        f"• Lúc: {now_utc():%H:%M %d/%m}"
    )
