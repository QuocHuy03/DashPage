"""Dong bo GA4 (Module 10, F-10-15).

HAI DIEU PHAI NHO:

1. GA4 TRE DU LIEU ~48h. Con so hom qua con doi tiep 1-2 ngay nua. Nen job
   KHONG chi lay ngay hom qua — luon lay lai GA4_RESYNC_DAYS ngay gan nhat va
   GHI DE bang upsert. Chi lay mot ngay thi so cua he thong se mai mai thap hon
   GA4 that, va khong ai hieu tai sao.

2. GA4 sessions la con so DUY NHAT dung de tinh luong. FB clicks luon cao hon
   (Facebook dem click, GA4 dem nguoi that vao duoc site). Chenh lech la tin hieu
   chan doan domain boc, khong phai tien.

Khong co Service Account JSON thi cac ham tra ve loi co ly do ro rang, khong raise.
"""

from __future__ import annotations

import json
import logging
import time as _time
from dataclasses import dataclass
from datetime import date, timedelta

import httpx
import jwt

from app.core.clock import today_local
from app.core.config import settings

log = logging.getLogger("dashpage.ga4")

TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/analytics.readonly"
DATA_API = "https://analyticsdata.googleapis.com/v1beta"

_token_cache: dict[str, tuple[str, float]] = {}


@dataclass
class Ga4Result:
    ok: bool
    rows: list[dict] | None = None
    message: str = ""

    def __bool__(self) -> bool:
        return self.ok


def _credentials(raw_json: str | None) -> dict | None:
    raw = (raw_json or settings.ga4_credentials_json or "").strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        log.error("GA4 service account JSON khong parse duoc")
        return None


async def access_token(raw_json: str | None = None) -> str | None:
    """Doi Service Account JSON -> access token (JWT bearer flow).

    Cache theo client_email cho den truoc khi het han 60s, vi moi lan sync goi
    nhieu property; xin token moi cho tung property la tu lam cham va de bi
    Google chan.
    """
    creds = _credentials(raw_json)
    if not creds:
        return None
    email = creds.get("client_email")
    key = creds.get("private_key")
    if not (email and key):
        return None

    cached = _token_cache.get(email)
    now = _time.time()
    if cached and cached[1] - 60 > now:
        return cached[0]

    assertion = jwt.encode(
        {
            "iss": email,
            "scope": SCOPE,
            "aud": TOKEN_URL,
            "iat": int(now),
            "exp": int(now) + 3600,
        },
        key,
        algorithm="RS256",
    )
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                TOKEN_URL,
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                    "assertion": assertion,
                },
            )
        body = res.json()
    except (httpx.HTTPError, ValueError) as exc:
        log.error("GA4 lay access token that bai: %s", exc)
        return None
    token = body.get("access_token")
    if not token:
        log.error("GA4 tu choi: %s", body.get("error_description") or body)
        return None
    _token_cache[email] = (token, now + int(body.get("expires_in", 3600)))
    return token


async def run_report(
    property_id: str,
    *,
    start: date,
    end: date,
    raw_json: str | None = None,
) -> Ga4Result:
    """Lay sessions / users / pageviews theo ngay cho mot property."""
    token = await access_token(raw_json)
    if not token:
        return Ga4Result(False, message="Chưa cấu hình Service Account GA4 (Cấu hình → GA4).")

    payload = {
        "dateRanges": [{"startDate": start.isoformat(), "endDate": end.isoformat()}],
        "dimensions": [{"name": "date"}],
        "metrics": [
            {"name": "sessions"},
            {"name": "totalUsers"},
            {"name": "screenPageViews"},
            {"name": "averageSessionDuration"},
            {"name": "bounceRate"},
        ],
        "limit": 100000,
    }
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            res = await client.post(
                f"{DATA_API}/properties/{property_id}:runReport",
                json=payload,
                headers={"Authorization": f"Bearer {token}"},
            )
        body = res.json()
    except (httpx.HTTPError, ValueError) as exc:
        return Ga4Result(False, message=f"Không gọi được GA4: {exc}")

    if not res.is_success:
        msg = (body.get("error") or {}).get("message", f"HTTP {res.status_code}")
        return Ga4Result(False, message=f"GA4 báo lỗi: {msg}")

    rows = []
    for r in body.get("rows", []) or []:
        dims = [d.get("value") for d in r.get("dimensionValues", [])]
        mets = [m.get("value") for m in r.get("metricValues", [])]
        if not dims:
            continue
        raw_date = dims[0]
        try:
            d = date(int(raw_date[0:4]), int(raw_date[4:6]), int(raw_date[6:8]))
        except (ValueError, IndexError):
            continue

        def num(i: int, cast=int) -> float | int:
            try:
                return cast(float(mets[i]))
            except (IndexError, TypeError, ValueError):
                return cast(0)

        rows.append(
            {
                "date": d,
                "ga4_sessions": num(0),
                "ga4_users": num(1),
                "page_views": num(2),
                "avg_duration_sec": num(3, float),
                "bounce_rate": num(4, float),
            }
        )
    return Ga4Result(True, rows=rows)


PAGE_LIMIT = 100_000
PAGE_MAX_REQUESTS = 20


def _parse_date(raw: str) -> date | None:
    try:
        return date(int(raw[0:4]), int(raw[4:6]), int(raw[6:8]))
    except (ValueError, IndexError, TypeError):
        return None


async def run_page_report(
    property_id: str,
    *,
    start: date,
    end: date,
    raw_json: str | None = None,
) -> Ga4Result:
    """F-G-01 — traffic theo (ngay, host, pagePath) de quy ve tung bai.

    Phan trang bang offset: site nhieu bai x 3 ngay resync de vuot 100k dong.
    Dong '(other)' cua GA4 (vuot nguong cardinality) van ghi lai, attribution
    de no o match='none' — cho admin thay co bao nhieu traffic bi gop.
    """
    token = await access_token(raw_json)
    if not token:
        return Ga4Result(False, message="Chưa cấu hình Service Account GA4 (Cấu hình → GA4).")

    rows: list[dict] = []
    offset = 0
    async with httpx.AsyncClient(timeout=60) as client:
        for _ in range(PAGE_MAX_REQUESTS):
            payload = {
                "dateRanges": [{"startDate": start.isoformat(), "endDate": end.isoformat()}],
                "dimensions": [{"name": "date"}, {"name": "hostName"}, {"name": "pagePath"}],
                "metrics": [
                    {"name": "sessions"},
                    {"name": "totalUsers"},
                    {"name": "screenPageViews"},
                ],
                "limit": PAGE_LIMIT,
                "offset": offset,
            }
            try:
                res = await client.post(
                    f"{DATA_API}/properties/{property_id}:runReport",
                    json=payload,
                    headers={"Authorization": f"Bearer {token}"},
                )
                body = res.json()
            except (httpx.HTTPError, ValueError) as exc:
                return Ga4Result(False, message=f"Không gọi được GA4: {exc}")
            if not res.is_success:
                msg = (body.get("error") or {}).get("message", f"HTTP {res.status_code}")
                return Ga4Result(False, message=f"GA4 báo lỗi: {msg}")

            batch = body.get("rows", []) or []
            for r in batch:
                dims = [d.get("value") for d in r.get("dimensionValues", [])]
                mets = [m.get("value") for m in r.get("metricValues", [])]
                if len(dims) < 3:
                    continue
                d = _parse_date(dims[0])
                if d is None:
                    continue

                def num(i: int) -> int:
                    try:
                        return int(float(mets[i]))
                    except (IndexError, TypeError, ValueError):
                        return 0

                rows.append(
                    {
                        "date": d,
                        "host": (dims[1] or "").lower()[:255],
                        "page_path": (dims[2] or "/")[:500],
                        "ga4_sessions": num(0),
                        "ga4_users": num(1),
                        "page_views": num(2),
                    }
                )
            offset += len(batch)
            if not batch or offset >= int(body.get("rowCount") or 0):
                break
        else:
            log.warning(
                "GA4 %s: cat o %s dong sau %s lan goi", property_id, offset, PAGE_MAX_REQUESTS
            )
    return Ga4Result(True, rows=rows)


def resync_window(days: int | None = None) -> tuple[date, date]:
    """Khoang ngay phai dong bo lai moi lan chay. Xem luat 1 o dau file."""
    n = max(1, days or settings.ga4_resync_days)
    end = today_local()
    return end - timedelta(days=n - 1), end
