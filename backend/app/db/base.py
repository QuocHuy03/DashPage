"""Base khai bao + kieu cot dung chung cho moi bang."""

from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import DateTime, MetaData, TypeDecorator, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Dat ten rang buoc theo quy uoc -> Alembic autogenerate on dinh tren moi DB.
NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def utcnow() -> datetime:
    return datetime.now(UTC)


def _company_tz() -> ZoneInfo:
    # Import muon: app.core.config khong duoc phu thuoc nguoc vao db.
    from app.core.config import settings

    return ZoneInfo(settings.tz)


class UtcDateTime(TypeDecorator):
    """Datetime luon luu bang UTC, doc ra luon co tzinfo=UTC.

    VI SAO CAN KIEU RIENG: Postgres timestamptz tu quy ve UTC khi ghi; SQLite
    thi KHONG — no luu nguyen con so kem offset bi bo di, roi doc ra thanh naive.
    Nen mot gio "08:52+07:00" gui vao SQLite doc ra la 08:52 (coi nhu UTC) va
    lech dung 7 tieng. Day la loi that da bi test cham cong bat duoc.

    Dat kieu nay cho MOI cot thoi diem thi ca hai DB hanh xu giong nhau.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | date | None, dialect):
        if value is None:
            return None
        if isinstance(value, datetime):
            if value.tzinfo is None:
                # Khong co mui gio -> coi la UTC. Moi cho trong app dung now_utc().
                return value.replace(tzinfo=UTC)
            return value.astimezone(UTC)
        # Mot cot thoi diem duoc so voi mot NGAY (vd moc dau thang). Ngay do la
        # ngay theo gio cong ty, nen nua dem phai la nua dem o Viet Nam — khong
        # phai nua dem UTC, lech 7 tieng se dem sai bai cua ngay dau/cuoi thang.
        return datetime(value.year, value.month, value.day, tzinfo=_company_tz()).astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect):
        if value is None:
            return None
        return value if value.tzinfo else value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        UtcDateTime, default=utcnow, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
        nullable=False,
    )
