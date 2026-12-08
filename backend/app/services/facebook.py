"""CUA DUY NHAT di ra Graph API.

LUAT: khong file nao khac trong du an duoc goi graph.facebook.com. Ly do:
  - Doi phien ban Graph (nam nao Facebook cung bat buoc doi) chi sua MOT cho.
  - Loi OAuth phai duoc dich thong nhat thanh "token chet" vs "tam loi".
  - Rate limit doc tu header X-Business-Use-Case-Usage va backoff o day (F-5B-12),
    rai rac ra nhieu cho thi khong bao gio dung duoc.
  - Khong lo ghi token vao log.

Khong co token/app secret thi cac ham tra ve ket qua "khong lam duoc" co ly do ro,
KHONG raise 500 — he thong van chay duoc o che do chua ket noi Facebook.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.config import settings

log = logging.getLogger("dashpage.facebook")

BASE = "https://graph.facebook.com"
# Loi OAuth bao token KHONG CUU DUOC (phai lay token moi), khac voi loi tam thoi.
DEAD_TOKEN_CODES = {190, 102, 463, 467}
# Loi vuot han muc -> cho roi thu lai, dung danh dau token chet.
RATE_LIMIT_CODES = {4, 17, 32, 613, 80001, 80004}


@dataclass
class GraphResult:
    ok: bool
    data: dict | list | None = None
    error_code: int | None = None
    error_subcode: int | None = None
    message: str = ""
    token_dead: bool = False
    rate_limited: bool = False
    usage: dict = field(default_factory=dict)

    def __bool__(self) -> bool:
        return self.ok


def _version() -> str:
    return settings.fb_graph_version or "v23.0"


def _parse_usage(headers: httpx.Headers) -> dict:
    """X-Business-Use-Case-Usage cho biet con bao nhieu % han muc (F-5B-12)."""
    raw = headers.get("x-business-use-case-usage") or headers.get("x-app-usage")
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def _worst_usage_pct(usage: dict) -> int:
    worst = 0
    if not usage:
        return 0
    values: list[Any] = []
    for v in usage.values():
        values.extend(v if isinstance(v, list) else [v])
    for entry in values:
        if isinstance(entry, dict):
            for k in ("call_count", "total_cputime", "total_time", "estimated_time_to_regain_access"):
                try:
                    worst = max(worst, int(entry.get(k, 0) or 0))
                except (TypeError, ValueError):
                    continue
    return worst


async def request(
    method: str,
    path: str,
    *,
    token: str | None = None,
    params: dict | None = None,
    data: dict | None = None,
    retries: int = 2,
) -> GraphResult:
    """Goi Graph API. Tu backoff khi bi rate limit, tu phan loai token chet."""
    url = f"{BASE}/{_version()}/{path.lstrip('/')}"
    params = dict(params or {})
    if token:
        params["access_token"] = token

    delay = 1.0
    last: GraphResult | None = None
    for attempt in range(retries + 1):
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                res = await client.request(method, url, params=params, data=data)
        except httpx.HTTPError as exc:
            last = GraphResult(False, message=f"Không gọi được Graph API: {exc}")
            if attempt < retries:
                await asyncio.sleep(delay)
                delay *= 2
                continue
            return last

        usage = _parse_usage(res.headers)
        try:
            body = res.json()
        except ValueError:
            body = {}

        if res.is_success and "error" not in body:
            return GraphResult(True, data=body, usage=usage)

        err = (body or {}).get("error", {}) or {}
        code = err.get("code")
        sub = err.get("error_subcode")
        msg = err.get("message") or f"HTTP {res.status_code}"
        # KHONG log token: msg cua Facebook khong chua token, nhung params thi co.
        log.warning("graph %s %s -> code=%s %s", method, path, code, msg)

        result = GraphResult(
            False,
            error_code=code,
            error_subcode=sub,
            message=msg,
            token_dead=code in DEAD_TOKEN_CODES,
            rate_limited=code in RATE_LIMIT_CODES,
            usage=usage,
        )
        if result.rate_limited and attempt < retries:
            await asyncio.sleep(delay)
            delay *= 2
            last = result
            continue
        return result
    return last or GraphResult(False, message="Không gọi được Graph API")


# ------------------------------------------------------------------ token


async def debug_token(token: str) -> GraphResult:
    """Kiem tra token DUNG CACH (F-5B-11).

    Goi thu mot endpoint bat ky roi suy ra la sai: endpoint do co the fail vi
    thieu permission chu khong phai token chet. debug_token tra ve thang:
    con hieu luc khong, het han luc nao, co nhung scope gi.
    """
    if not (settings.fb_app_id and settings.fb_app_secret):
        return GraphResult(
            False,
            message="Chưa cấu hình FB_APP_ID / FB_APP_SECRET nên không debug được token.",
        )
    app_token = f"{settings.fb_app_id}|{settings.fb_app_secret}"
    return await request(
        "GET", "debug_token", params={"input_token": token, "access_token": app_token}
    )


async def harvest_pages(user_token: str) -> GraphResult:
    """Lay danh sach page + page token tu mot user token (F-5B-03)."""
    return await request(
        "GET",
        "me/accounts",
        token=user_token,
        params={"fields": "id,name,category,access_token,tasks,followers_count,fan_count", "limit": 200},
    )


async def page_info(page_id: str, token: str) -> GraphResult:
    return await request(
        "GET",
        page_id,
        token=token,
        params={"fields": "id,name,category,fan_count,followers_count,talking_about_count"},
    )


async def page_status(page_id: str, token: str) -> GraphResult:
    """Page Integrity API — tu biet page bi han che, khong cho nhan vien bao (F-5B-09)."""
    return await request("GET", f"{page_id}/page_status", token=token)


async def page_insights(page_id: str, token: str, since: str, until: str) -> GraphResult:
    return await request(
        "GET",
        f"{page_id}/insights",
        token=token,
        params={
            "metric": "page_views_total,page_impressions_unique,page_fans",
            "period": "day",
            "since": since,
            "until": until,
        },
    )


# ------------------------------------------------------------------ dang bai


async def publish_post(
    page_id: str, token: str, *, message: str, link: str | None = None
) -> GraphResult:
    data: dict[str, Any] = {"message": message}
    if link:
        data["link"] = link
    return await request("POST", f"{page_id}/feed", token=token, data=data)


async def publish_comment(post_id: str, token: str, *, message: str) -> GraphResult:
    """First comment (F-07-13). Dang sau khi bai len, nen that bai o day khong
    duoc lam bai chinh thanh "that bai" — bai da len that roi."""
    return await request("POST", f"{post_id}/comments", token=token, data={"message": message})


# ------------------------------------------------------------------ claim BM


async def claim_page(business_id: str, page_id: str, token: str) -> GraphResult:
    """Xin quyen quan ly page vao BM (F-5B-06).

    CAN THAN: claim o at bi Facebook khoa BM va mat sach page (F-5B-07).
    Luon di qua hang doi co throttle o services/claims.py, dung goi truc tiep.
    """
    return await request(
        "POST",
        f"{business_id}/owned_pages",
        token=token,
        data={"page_id": page_id},
    )


async def touch_permission(scope_id: str, token: str, path: str = "") -> GraphResult:
    """Dung nhe vao mot permission de no khong rung sau 90 ngay (F-5B-08)."""
    return await request("GET", path or scope_id, token=token, params={"fields": "id"})


async def sync_page_status(db, page, actor=None) -> dict:
    """Hoi Page Integrity API roi map sang `status` cua he thong (F-5B-09).

    Tach khoi router vi co HAI duong goi: nut tren tung dong va nut kiem hang
    loat. De logic trong router thi duong thu hai phai chep lai, va hai ban
    chep se lech nhau ngay lan sua dau tien.

    KHONG dung dến page da `removed` hoac `paused`: hai trang thai do la quyet
    dinh cua nguoi dung, khong phai thu Facebook biet.
    """
    from app.services import audit, publishing

    token = await publishing.page_token(db, page.id)
    if not token:
        return {"ok": False, "message": "Page không còn token sống."}

    res = await page_status(page.page_id, token)
    if not res.ok:
        return {"ok": False, "message": res.message}

    data = res.data or {}
    raw = str(
        (data.get("data") or [{}])[0].get("status", "")
        if isinstance(data.get("data"), list)
        else data.get("status", "")
    )
    mapped = "restricted" if raw and raw.upper() not in ("OK", "ACTIVE", "NORMAL") else "active"
    old = page.status
    if page.status not in ("removed", "paused"):
        page.status = mapped
    await audit.log(
        db, actor=actor, action="page_status.sync", entity="fanpage", entity_id=page.id,
        summary=f"Integrity API: {raw or 'OK'} → {page.status} (trước: {old})",
    )
    return {"ok": True, "raw": raw, "mapped": mapped, "status": page.status, "changed": old != page.status}
