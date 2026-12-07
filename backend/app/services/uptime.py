"""Uptime check website (F-06-07, F-06-10..12).

Ping that bai MOT lan chua chac la site down — co the mang luc do. Nen:
  - thu lai mot lan truoc khi ket luan
  - chi doi status sang "down" khi that su khong vao duoc
  - chi ban Telegram khi trang thai VUA DOI tu live sang down, khong ban moi lan
    cron chay, neu khong moi 5 phut mot tin nhan va khong ai doc nua.
"""

from __future__ import annotations

import logging
import time

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import now_utc
from app.models import UptimeLog, Website
from app.services import notify

log = logging.getLogger("dashpage.uptime")


async def ping(domain: str) -> dict:
    url = domain if domain.startswith("http") else f"https://{domain}"
    for attempt in (1, 2):
        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
                res = await client.get(url, headers={"User-Agent": "DashPage-Uptime/1.0"})
            ms = int((time.perf_counter() - started) * 1000)
            if res.status_code < 500:
                return {"ok": True, "status_code": res.status_code, "response_ms": ms}
            if attempt == 2:
                return {
                    "ok": False,
                    "status_code": res.status_code,
                    "response_ms": ms,
                    "error": f"HTTP {res.status_code}",
                }
        except httpx.HTTPError as exc:
            if attempt == 2:
                return {
                    "ok": False,
                    "status_code": None,
                    "response_ms": int((time.perf_counter() - started) * 1000),
                    "error": str(exc)[:200],
                }
    return {"ok": False, "error": "không xác định"}


async def check_website(db: AsyncSession, site: Website, *, alert: bool = True) -> dict:
    result = await ping(site.domain)
    now = now_utc()
    db.add(
        UptimeLog(
            website_id=site.id,
            is_up=result["ok"],
            status_code=result.get("status_code"),
            response_ms=result.get("response_ms"),
            error=result.get("error"),
            checked_at=now,
        )
    )
    was_down = site.status == "down"
    site.last_ping_at = now
    site.last_ping_ok = result["ok"]

    if result["ok"]:
        if was_down:
            site.status = "live"
    else:
        site.status = "down"
        # Chi ban canh bao khi VUA doi sang down.
        if alert and not was_down:
            await notify.send(db, "uptime", await notify.uptime_alert(db, site, result.get("error")))
    return {"website_id": site.id, "domain": site.domain, **result}


async def check_all(db: AsyncSession) -> dict:
    sites = list(
        (
            await db.execute(
                select(Website).where(
                    Website.is_deleted.is_(False), Website.status != "building"
                )
            )
        ).scalars()
    )
    results = [await check_website(db, s) for s in sites]
    down = [r for r in results if not r["ok"]]
    return {"checked": len(results), "down": len(down), "results": results}
