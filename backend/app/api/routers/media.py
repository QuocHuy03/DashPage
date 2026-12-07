"""Upload anh (F-G-02).

POST /api/upload?filename=<ten>  — body la file THO (khong multipart), giong ban
goc, de editor goi thang bang fetch(body=blob). Tra {"url", "location"} —
`location` la khoa TinyMCE doc khi tu upload anh dan vao.

An toan:
  - chi nhan anh, xac dinh kieu bang MAGIC BYTES, khong tin Content-Type hay duoi file;
  - ten file do server sinh (uuid), `filename` chi de ghi lai, khong bao gio thanh path;
  - doc tung khuc va dung ngay khi vuot UPLOAD_MAX_MB, khong doc het vao RAM roi moi do;
  - can dang nhap.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import HTTPException, Request, status

from app.api.deps import Db, Me
from app.api.route import CommitRouter
from app.core.clock import now_utc
from app.core.config import settings
from app.models import MediaFile

router = CommitRouter(tags=["media"])

# (prefix bytes, mime, duoi file)
_SIGNATURES: list[tuple[bytes, str, str]] = [
    (b"\xff\xd8\xff", "image/jpeg", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
    (b"GIF87a", "image/gif", ".gif"),
    (b"GIF89a", "image/gif", ".gif"),
]


def sniff_image(head: bytes) -> tuple[str, str] | None:
    """-> (mime, ext) neu la anh duoc phep. WEBP: 'RIFF' ....'WEBP'."""
    for sig, mime, ext in _SIGNATURES:
        if head.startswith(sig):
            return mime, ext
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp", ".webp"
    return None


def media_root() -> Path:
    return Path(settings.media_dir)


def public_url(rel_path: str) -> str:
    url = f"{settings.media_url.rstrip('/')}/{rel_path}"
    if settings.public_base_url:
        return settings.public_base_url.rstrip("/") + url
    return url


@router.post("/upload")
async def upload(db: Db, user: Me, request: Request, filename: str | None = None) -> dict:
    limit = settings.upload_max_mb * 1024 * 1024
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise HTTPException(
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File quá lớn (tối đa {settings.upload_max_mb} MB).",
            )
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="File rỗng.")

    kind = sniff_image(data[:16])
    if kind is None:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Chỉ nhận ảnh JPG, PNG, GIF hoặc WEBP.",
        )
    mime, ext = kind

    now = now_utc()
    rel = f"{now:%Y}/{now:%m}/{uuid.uuid4().hex}{ext}"
    dest = media_root() / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)

    db.add(
        MediaFile(
            path=rel,
            original_name=(filename or "")[:255] or None,
            mime=mime,
            size=size,
            uploaded_by_id=user.id,
            created_at=now,
        )
    )
    url = public_url(rel)
    return {"url": url, "location": url, "mime": mime, "size": size}
