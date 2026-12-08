"""Khoi tao ung dung.

Middleware ghi log (F-X3-01): moi request GHI/SUA/XOA thanh cong deu vao
activity_logs. Dat o middleware thay vi rai o tung router de khong bao gio
co endpoint nao "quen" ghi log.
"""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.router import api_router
from app.core.config import settings
from app.core.security import decode_access_token
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.services import config_store, logsink

logging.basicConfig(
    level=logging.INFO if not settings.debug else logging.DEBUG,
    format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
)
log = logging.getLogger("dashpage")

# Duong dan khong ghi log (qua on, khong co gia tri audit).
LOG_SKIP = ("/api/auth/login", "/api/auth/login-json", "/health", "/api/cron/")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.fernet_key.strip() == "":
        log.warning(
            "FERNET_KEY chua dat -> dang suy ra khoa tu SECRET_KEY. "
            "Doi SECRET_KEY se lam MAT TOAN BO token da luu. Dat FERNET_KEY truoc khi deploy."
        )
    if settings.secret_key.startswith("dev-only"):
        log.warning("SECRET_KEY dang la gia tri mac dinh — PHAI doi truoc khi deploy.")

    async with engine.begin() as conn:
        # Alembic la duong chuan de tao schema. create_all() o day chi de
        # dev chay ngay duoc khi chua migrate; tren DB da migrate no khong lam gi.
        await conn.run_sync(Base.metadata.create_all)

    async with SessionLocal() as db:
        added = await config_store.ensure_defaults(db)
        await db.commit()
        if added:
            log.info("Da them %s cau hinh mac dinh.", added)

    logsink.start()

    scheduler = None
    if settings.enable_scheduler:
        scheduler = _start_scheduler()
        log.info("Scheduler dang chay %s job.", len(_job_names()))

    yield

    if scheduler is not None:
        scheduler.shutdown(wait=False)
    await logsink.stop()
    await engine.dispose()


def _job_names() -> list[str]:
    from app.services import jobs

    return [name for name, _ in jobs.SCHEDULE]


def _start_scheduler():
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.cron import CronTrigger

    from app.core.clock import TZ
    from app.services import jobs

    scheduler = AsyncIOScheduler(timezone=TZ)
    for name, spec in jobs.SCHEDULE:
        scheduler.add_job(
            jobs.run_named,
            CronTrigger(**spec, timezone=TZ),
            args=[name],
            id=name,
            replace_existing=True,
            # Job chay lau hon chu ky thi bo luot, khong don dong.
            max_instances=1,
            coalesce=True,
            misfire_grace_time=600,
        )
    scheduler.start()
    return scheduler


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "API quản trị fanpage & traffic. Xác thực bằng JWT (UI) hoặc X-API-Key (tool ngoài)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def audit_middleware(request: Request, call_next):
    """F-X3-01 — tu ghi log moi request ghi/sua/xoa thanh cong."""
    started = time.perf_counter()
    response = await call_next(request)
    took = int((time.perf_counter() - started) * 1000)
    response.headers["X-Response-Time-ms"] = str(took)

    if request.method in ("POST", "PUT", "PATCH", "DELETE") and response.status_code < 400:
        path = request.url.path
        if not any(path.startswith(p) for p in LOG_SKIP):
            await _log_request(request, path, response.status_code, took)
    return response


async def _log_request(request: Request, path: str, code: int, took: int) -> None:
    """Day mot dong log vao hang doi. Khong ghi truc tiep — xem services/logsink.py."""
    from app.core.clock import now_utc

    actor_id = None
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        payload = decode_access_token(auth.split(" ", 1)[1])
        if payload:
            try:
                actor_id = int(payload.get("sub", 0)) or None
            except (TypeError, ValueError):
                actor_id = None
    logsink.submit(
        {
            "actor_id": actor_id,
            # Khong tra ten o day: tra cuu se ton mot query cho MOI request
            # ghi. Endpoint GET /logs tra cuu mot lan cho ca trang.
            "actor_name": None,
            "action": "http.write",
            "entity": "request",
            "entity_id": None,
            "summary": f"{request.method} {path} → {code} ({took}ms)",
            "level": "info",
            "ip": request.client.host if request.client else None,
            "method": request.method,
            "path": path,
            "created_at": now_utc(),
        }
    )


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    """Tra loi 422 doc duoc bang tieng Viet thay vi cay loi cua pydantic."""
    first = (exc.errors() or [{}])[0]
    loc = ".".join(str(p) for p in first.get("loc", [])[1:]) or "dữ liệu"
    return JSONResponse(
        status_code=422,
        content={
            "detail": f"Dữ liệu không hợp lệ ở '{loc}': {first.get('msg', '')}",
            "errors": [
                {"field": ".".join(str(p) for p in e.get("loc", [])[1:]), "message": e.get("msg")}
                for e in exc.errors()
            ],
        },
    )


app.include_router(api_router)

# Anh upload (F-G-02). Nam duoi /api de di qua proxy san co (Vite dev, Caddy) ma
# khong them cau hinh. Khong can dang nhap: WordPress / Facebook phai tai duoc anh.
# Ten file la uuid do server sinh -> khong doan duoc; StaticFiles khong liet ke thu muc.
Path(settings.media_dir).mkdir(parents=True, exist_ok=True)
app.mount(settings.media_url, StaticFiles(directory=settings.media_dir), name="media")


@app.get("/health", tags=["health"])
async def health() -> dict:
    """Kiem tra song + DB noi duoc. Dung cho uptime check va docker healthcheck."""
    db_ok = True
    try:
        async with SessionLocal() as db:
            await db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_ok = False
    return {
        "ok": db_ok,
        "app": settings.app_name,
        "env": settings.env,
        "database": "postgres" if not settings.is_sqlite else "sqlite",
        "scheduler": settings.enable_scheduler,
    }
