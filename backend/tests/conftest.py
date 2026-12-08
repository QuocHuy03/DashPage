"""Thiet lap test.

DB rieng cho test (file tam), tao lai moi lan chay. Khong dung DB dev de test
khong bao gio xoa du lieu that cua ai.
"""

from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path

import pytest

TEST_DB = Path(tempfile.gettempdir()) / "dashpage_test.db"

# Phai dat TRUOC khi import app — settings doc env luc khoi tao.
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{TEST_DB}"
os.environ["SECRET_KEY"] = "test-secret-key-chi-dung-trong-test"
os.environ["ENABLE_SCHEDULER"] = "0"
# Tat log DEBUG: aiosqlite in tung cau lenh, output test thanh 100KB.
os.environ["DEBUG"] = "0"
os.environ["SQL_ECHO"] = "0"
# Anh upload trong test ghi vao thu muc tam, khong dung vao backend/media.
os.environ["MEDIA_DIR"] = str(Path(tempfile.gettempdir()) / "dashpage_test_media")
os.environ["PUBLIC_BASE_URL"] = ""

import httpx  # noqa: E402
from httpx import ASGITransport  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Fanpage, PageHolding, Team, User, Website  # noqa: E402
from app.services import config_store  # noqa: E402


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session", autouse=True)
async def prepare_db():
    if TEST_DB.exists():
        TEST_DB.unlink()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with SessionLocal() as db:
        await config_store.ensure_defaults(db)

        team = Team(name="Team Test")
        db.add(team)
        await db.flush()

        people = {
            "admin": User(
                email="admin@test.vn",
                full_name="Admin Test",
                password_hash=hash_password("password123"),
                role="admin",
                requires_review=False,
            ),
            "manager": User(
                email="manager@test.vn",
                full_name="Manager Test",
                password_hash=hash_password("password123"),
                role="manager",
            ),
            # Nguoi nay role=employee nhung position="Leader" -> phai duoc quyen leader.
            "promoted": User(
                email="promoted@test.vn",
                full_name="Leader Nâng Quyền",
                password_hash=hash_password("password123"),
                role="employee",
                position="Leader",
                team_id=team.id,
            ),
            "employee": User(
                email="employee@test.vn",
                full_name="Nhân Viên Test",
                password_hash=hash_password("password123"),
                role="employee",
                position="Nhân viên",
                team_id=team.id,
            ),
            "writer": User(
                email="writer@test.vn",
                full_name="Writer Test",
                password_hash=hash_password("password123"),
                role="writer",
                position="Writer",
                team_id=team.id,
            ),
            "writer2": User(
                email="writer2@test.vn",
                full_name="Writer Hai",
                password_hash=hash_password("password123"),
                role="writer",
                position="Writer",
                team_id=team.id,
            ),
        }
        for u in people.values():
            db.add(u)
        await db.flush()

        site = Website(domain="test-site.com", status="live", ga4_property_id="111")
        db.add(site)
        await db.flush()

        for i in range(3):
            page = Fanpage(
                page_id=f"90000000{i}",
                name=f"Page Test {i+1}",
                status="active",
                website_id=site.id,
                target_this_month=20,
            )
            db.add(page)
            await db.flush()
            db.add(
                PageHolding(
                    fanpage_id=page.id,
                    user_id=people["writer"].id,
                    daily_post_limit=4,
                    assigned_at=__import__("app.core.clock", fromlist=["now_utc"]).now_utc(),
                )
            )
        await db.commit()
    yield
    await engine.dispose()


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def login(client: httpx.AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/auth/login-json", json={"email": email, "password": "password123"}
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
