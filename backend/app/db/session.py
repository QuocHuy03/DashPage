"""Engine + session factory. SQLite can bat foreign_keys bang tay, Postgres thi khong."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from fastapi import Request
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

# timeout: SQLite chi cho MOT nguoi ghi mot luc. Middleware ghi log mo
# connection rieng song song voi request, khong cho thi se "database is locked".
_connect_args = (
    {"check_same_thread": False, "timeout": 30} if settings.is_sqlite else {}
)

engine = create_async_engine(
    settings.database_url,
    echo=settings.sql_echo,
    pool_pre_ping=True,
    future=True,
    connect_args=_connect_args,
)

if settings.is_sqlite:

    @event.listens_for(engine.sync_engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - thiet lap driver
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()


SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """Session cho mot request.

    KHONG commit o day: doan sau `yield` chay SAU khi response da gui, nen
    commit loi se khong the bao cho client (xem app/api/route.py). Session
    duoc gan vao request.state de CommitRoute commit dung luc.
    """
    async with SessionLocal() as session:
        request.state.db = session
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
