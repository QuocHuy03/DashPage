"""Hang doi ghi activity log cua middleware.

VI SAO CAN HANG DOI: middleware ghi log SAU khi response da xong, nhung neu no
mo mot connection rieng va ghi ngay thi tren SQLite se dam vao khoa ghi cua
request vua roi ("database is locked"), va moi request ghi phai cho khoa. Do
chinh la thu da lam bo test cham cong chay 5 phut.

Nen: middleware chi day mot dict vao hang doi (khong cho), mot worker ghi theo
lo. Log la du lieu phu tro — mat mot dong khi tat may dot ngot khong anh huong
nghiep vu, con lam cham moi request thi anh huong that.
"""

from __future__ import annotations

import asyncio
import logging

log = logging.getLogger("dashpage.logsink")

# Tran hang doi: day qua thi bo dong moi nhat thay vi an het bo nho.
MAX_QUEUE = 2000
FLUSH_EVERY = 1.0
BATCH = 50

_queue: asyncio.Queue[dict] | None = None
_worker: asyncio.Task | None = None


def submit(row: dict) -> None:
    """Khong bao gio cho, khong bao gio raise."""
    if _queue is None:
        return
    try:
        _queue.put_nowait(row)
    except asyncio.QueueFull:
        log.debug("Hang doi log day, bo mot dong.")


async def _run() -> None:
    from app.db.session import SessionLocal
    from app.models import ActivityLog

    assert _queue is not None
    while True:
        batch: list[dict] = []
        try:
            batch.append(await _queue.get())
        except asyncio.CancelledError:
            break
        await asyncio.sleep(FLUSH_EVERY)
        while len(batch) < BATCH and not _queue.empty():
            batch.append(_queue.get_nowait())
        try:
            async with SessionLocal() as db:
                db.add_all(ActivityLog(**row) for row in batch)
                await db.commit()
        except Exception as exc:  # noqa: BLE001
            log.warning("Khong ghi duoc %s dong activity log: %s", len(batch), exc)


def start() -> None:
    global _queue, _worker
    _queue = asyncio.Queue(maxsize=MAX_QUEUE)
    _worker = asyncio.create_task(_run(), name="activity-log-sink")


async def stop() -> None:
    global _queue, _worker
    if _worker is not None:
        _worker.cancel()
        try:
            await _worker
        except asyncio.CancelledError:
            pass
    _worker = None
    _queue = None
