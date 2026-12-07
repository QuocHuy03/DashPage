"""Thoi gian. Moi cho tinh "thang nay" phai goi tu day.

Bay: server chay UTC, nhan vien o GMT+7. Ngay 1 thang moi luc 00:30 gio Viet Nam
van la thang truoc theo UTC -> bang luong lech mot ngay. Nen moc THANG tinh theo
mui gio cong ty (settings.tz), con moc THOI DIEM luu UTC.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.core.config import settings

TZ = ZoneInfo(settings.tz)


def now_utc() -> datetime:
    return datetime.now(UTC)


def today_local() -> date:
    return datetime.now(TZ).date()


def period_of(d: date | None = None) -> str:
    """Tra ve YYYY-MM theo mui gio cong ty."""
    d = d or today_local()
    return f"{d.year:04d}-{d.month:02d}"


def parse_period(period: str) -> tuple[date, date]:
    """YYYY-MM -> (ngay dau thang, ngay dau thang sau). Nua mo [start, end)."""
    year, month = (int(x) for x in period.split("-", 1))
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return start, end


def prev_period(period: str) -> str:
    year, month = (int(x) for x in period.split("-", 1))
    return f"{year - 1:04d}-12" if month == 1 else f"{year:04d}-{month - 1:02d}"


def month_bounds(d: date | None = None) -> tuple[date, date]:
    return parse_period(period_of(d))


def days_ago(n: int) -> date:
    return today_local() - timedelta(days=n)


def as_utc(dt: datetime | None) -> datetime | None:
    """Datetime tu SQLite ve khong co tzinfo -> gan UTC de so sanh khong no."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def local_day_bounds(d: date | None = None) -> tuple[datetime, datetime]:
    """Mot ngay theo gio cong ty -> khoang [dau, cuoi) tinh bang UTC.

    Dung cai nay thay vi func.date(cot) == ngay: ham date() cua SQLite va
    Postgres khong giong nhau, va ca hai deu khong biet mui gio cong ty.
    """
    d = d or today_local()
    start_local = datetime(d.year, d.month, d.day, tzinfo=TZ)
    return start_local.astimezone(UTC), (start_local + timedelta(days=1)).astimezone(UTC)
