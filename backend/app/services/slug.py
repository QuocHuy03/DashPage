"""Slug bai viet mang ma nhan dien (F-G-01).

Dang: {tieu-de-khong-dau}-{unix_ts}-{base36(fb_page_id)}-{username}

Phan duoi cho biet bai thuoc fanpage nao, ai viet. GA4 tra traffic theo
pagePath, nen tu URL la quy duoc traffic ve dung tac gia — khong phai chia
deu traffic website cho moi page nhu truoc.

Thuat toan chep DUNG tung buoc ham sinh slug o editor ban goc, de URL cu tren
WordPress (neu chuyen du lieu sang) van parse duoc. Dung sua "cho dep" ma
khong doi chieu lai test_attribution.py.
"""

from __future__ import annotations

import re
import time
import unicodedata
from urllib.parse import unquote

MAX_LEN = 100
_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"
_TS = re.compile(r"^(\d{10}|\d{13})$")


def page_code(fb_page_id: str | int | None) -> str:
    """base36 cua BYTES UTF-8 chuoi fb_page_id (khong phai cua so nguyen).

    Ban goc doc tung byte cua chuoi thanh mot so lon roi doi co so 36 voi bang
    chu cai a-z truoc 0-9. Giu nguyen ca hai dieu do.
    """
    if fb_page_id is None or str(fb_page_id) == "":
        return ""
    n = int.from_bytes(str(fb_page_id).encode("utf-8"), "big")
    if n == 0:
        return _ALPHABET[0]
    out = []
    while n > 0:
        n, r = divmod(n, 36)
        out.append(_ALPHABET[r])
    return "".join(reversed(out))


def _title_part(title: str) -> str:
    s = unicodedata.normalize("NFD", title or "")
    s = re.sub(r"[̀-ͯ]", "", s)
    s = s.replace("đ", "d").replace("Đ", "D")
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9\s-]", "", s)
    s = re.sub(r"\s+", "-", s)
    s = re.sub(r"-+", "-", s)
    return s.strip("-")


def _kept_timestamp(existing: str, code: str, user: str) -> str:
    """Khi sua bai: giu timestamp cu de URL khong doi."""
    parts = existing.split("-")
    t = len(parts) - 1
    if user and parts[t] == user:
        t -= 1
    if code and t >= 0 and parts[t] == code:
        t -= 1
    if t >= 0 and _TS.match(parts[t]):
        return parts[t]
    return ""


def build_post_slug(
    title: str,
    fb_page_id: str | int | None,
    username: str | None,
    existing_slug: str | None = None,
    *,
    now: float | None = None,
) -> str:
    code = page_code(fb_page_id)
    user = (username or "").lower()
    ts = _kept_timestamp(existing_slug, code, user) if existing_slug else ""
    if not ts:
        ts = str(int(now if now is not None else time.time()))
    tail = "-".join(p for p in (ts, code, user) if p)

    head = _title_part(title)
    # JS substring() coi so am la 0 -> chan duoi o 0, khong de Python cat tu cuoi.
    room = max(0, MAX_LEN - len(tail) - 1)
    if len(head) > room:
        head = head[:room].rstrip("-")
    return "-".join(p for p in (head, tail) if p)[:MAX_LEN]


def parse_post_slug(slug: str) -> tuple[str, list[str]] | None:
    """Tach (timestamp, [cac phan sau timestamp]).

    Phan sau co the la [code, user], [code], [user] hoac [] — chi nhin chuoi thi
    khong phan biet duoc mot phan le la code hay user, nen tra ca danh sach de
    attribution tra DB ma quyet. Timestamp chi duoc tim trong 3 phan cuoi.
    """
    parts = (slug or "").lower().split("-")
    for back in range(1, min(3, len(parts)) + 1):
        i = len(parts) - back
        if _TS.match(parts[i]):
            return parts[i], parts[i + 1 :]
    return None


def slug_locked(post) -> bool:
    """Da len WordPress / da dang thi KHONG doi slug: doi slug = doi URL = mat traffic."""
    return bool(post.wp_post_id) or post.status == "published"


async def refresh_post_slug(db, post) -> None:
    """Sinh lai slug theo tieu de / fanpage / tac gia hien tai cua bai.

    Goi sau moi lan tao bai hoac doi title / fanpage / tac gia. Giu timestamp cu
    nen sua tieu de khi chua dang chi doi phan dau. Bai da khoa thi bo qua.
    """
    from sqlalchemy import select

    from app.models import Fanpage, User

    if slug_locked(post):
        return
    fb_page_id = None
    if post.fanpage_id:
        fb_page_id = (
            await db.execute(select(Fanpage.page_id).where(Fanpage.id == post.fanpage_id))
        ).scalar_one_or_none()
    username = (
        await db.execute(select(User.username).where(User.id == post.author_id))
    ).scalar_one_or_none()
    post.slug = build_post_slug(post.title, fb_page_id, username, post.slug or None)


def slug_from_path(page_path: str) -> str:
    """'/chuyen-muc/ten-bai/?x=1' -> 'ten-bai'."""
    path = (page_path or "").split("?", 1)[0].split("#", 1)[0]
    segs = [s for s in path.split("/") if s]
    return unquote(segs[-1]).lower() if segs else ""
