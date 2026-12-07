"""Cau hinh tap trung. Doc tu bien moi truong / file .env, khong hardcode o cho nao khac."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    # --- chung ---
    app_name: str = "DashPage API"
    env: str = "dev"
    debug: bool = True
    tz: str = "Asia/Ho_Chi_Minh"

    # --- DB ---
    # Mac dinh SQLite de chay duoc ngay khong can cai gi.
    # Production doi sang: postgresql+asyncpg://user:pass@host:5432/dashpage
    database_url: str = Field(default=f"sqlite+aiosqlite:///{BASE_DIR / 'dashpage.db'}")
    sql_echo: bool = False

    # --- bao mat ---
    # DOI TRUOC KHI DEPLOY. Doi secret = moi token dang dung bi vo hieu.
    secret_key: str = "dev-only-khong-dung-cho-production-doi-ngay"
    jwt_alg: str = "HS256"
    jwt_ttl_hours: int = 8
    # Khoa Fernet ma hoa token Facebook / API key o muc cot DB.
    # Sinh: python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"
    # MAT KHOA NAY = MAT TOAN BO TOKEN DA LUU. Backup rieng, khong commit.
    fernet_key: str = ""

    cors_origins: str = "http://localhost:5173,http://localhost:4173,http://127.0.0.1:5173"

    # --- tich hop ngoai ---
    fb_graph_version: str = "v23.0"
    fb_app_id: str = ""
    fb_app_secret: str = ""
    ga4_credentials_json: str = ""
    telegram_bot_token: str = ""

    # --- nghiep vu ---
    # He so mac dinh quy traffic ra tien (VND / 1 session GA4).
    traffic_coefficient: float = 30.0
    # Chi tieu bai/thang mac dinh cho moi fanpage.
    default_page_target: int = 20
    # Khoa fanpage het han sau bao nhieu phut khong hoat dong.
    lock_ttl_minutes: int = 30
    # So lan claim BM toi da moi fanpage moi ngay.
    claim_daily_limit: int = 3
    # GA4 tre du lieu ~48h -> luon dong bo lai N ngay gan nhat.
    ga4_resync_days: int = 3

    enable_scheduler: bool = False

    # --- upload anh (F-G-02) ---
    # Thu muc luu file. Docker: mount volume vao day, khong thi mat anh khi build lai.
    media_dir: str = str(BASE_DIR / "media")
    # Duong dan phuc vu file — nam duoi /api de di qua proxy san co (Vite, Caddy).
    media_url: str = "/api/media"
    upload_max_mb: int = 10
    # URL cong khai cua dashboard, vd https://dash.congty.vn. Bat buoc neu dang bai co
    # anh len WordPress: anh trong bai phai la link tuyet doi tro ve day.
    public_base_url: str = ""

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
