"""Alembic chay dong bo tren URL dong bo suy ra tu DATABASE_URL cua app.

Khong khai URL trong alembic.ini: mot cho khai bao thi khong bao gio lech
giua app va migration.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import settings
from app.db.base import Base
from app.models import *  # noqa: F401,F403 — nap moi model de autogenerate thay het

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def sync_url() -> str:
    url = settings.database_url
    return url.replace("+aiosqlite", "").replace("+asyncpg", "+psycopg2")


config.set_main_option("sqlalchemy.url", sync_url())
target_metadata = Base.metadata


def render_item(type_, obj, autogen_context):
    """Ghi UtcDateTime thanh sa.DateTime(timezone=True) trong file migration.

    VI SAO: UtcDateTime chi la DateTime(timezone=True) cong mot lop quy doi
    gia tri trong Python — DDL sinh ra y het. Neu de Alembic ghi
    `app.db.base.UtcDateTime` thi file migration phu thuoc vao code app:
    thieu import se no, va doi cho dat class do se lam HONG migration cu.
    File migration phai tu dung duoc mot minh.
    """
    from app.db.base import UtcDateTime

    if type_ == "type" and isinstance(obj, UtcDateTime):
        return "sa.DateTime(timezone=True)"
    return False


def run_migrations_offline() -> None:
    context.configure(
        url=sync_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        # SQLite khong ALTER duoc cot -> batch mode tao bang moi roi copy.
        render_as_batch=settings.is_sqlite,
        compare_type=True,
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=settings.is_sqlite,
            compare_type=True,
            render_item=render_item,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
