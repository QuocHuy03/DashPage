"""Route class tu commit transaction TRUOC khi response di ra.

VAN DE DA GAP THAT: dependency dang `yield` cua FastAPI chay doan don dep SAU
khi response da duoc gui. Nen neu commit nam o do va commit that bai (vi du
SQLite bao "database is locked"), client da nhan 201 roi — bao thanh cong cho
du lieu khong bao gio duoc luu. Day la loai bug te nhat: khong ai thay, cho
den khi so lieu thieu.

Cach sua: commit NGAY SAU khi handler tra ve, con dang trong ngan xep cua
route, truoc khi response duoc gui. Commit loi -> client nhan 500 dung nghia.

Chi commit cho method ghi; GET khong mo transaction nen commit la vo nghia.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.routing import APIRoute

log = logging.getLogger("dashpage.route")

WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class CommitRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original = super().get_route_handler()

        async def handler(request: Request) -> Response:
            response = await original(request)
            if request.method in WRITE_METHODS:
                db = getattr(request.state, "db", None)
                if db is not None and db.in_transaction():
                    await db.commit()
            return response

        return handler


class CommitRouter(APIRouter):
    """APIRouter mac dinh dung CommitRoute.

    Phai dat route_class o TUNG router, khong phai chi o router cha:
    include_router() giu nguyen lop cua route goc (type(route)), nen dat
    route_class chi o api_router se khong co tac dung — da dinh dung bay nay.
    """

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("route_class", CommitRoute)
        super().__init__(*args, **kwargs)
