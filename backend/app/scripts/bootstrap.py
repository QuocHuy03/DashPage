"""Khoi tao he thong RONG de chay that. Chay: python -m app.scripts.bootstrap

KHONG sinh mot dong du lieu nghiep vu nao: khong fanpage, khong website, khong
nhan su, khong traffic, khong bang luong. Chi dung:

  - cau hinh mac dinh (config_store.DEFAULTS) — van de trong o moi o bi mat;
  - danh muc quoc gia / ngon ngu — day la SU KIEN, khong phai du lieu mau;
  - dung MOT tai khoan admin de co cho ma dang nhap lan dau.

Niche, chuyen muc, ly do tu choi KHONG duoc nap san: moi cong ty mot kieu, va
mot danh muc doan bua con te hon danh muc rong — nguoi dung se tuong do la
chuan cua he thong roi cu the ma dung. Man \"Danh muc\" de nhap nhung thu do.

Mat khau admin khong co gia tri mac dinh. Dat qua --password hoac bien moi
truong BOOTSTRAP_ADMIN_PASSWORD; khong co thi script dung lai.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

from sqlalchemy import func, select

from app.core.security import MIN_PASSWORD_LENGTH, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import CatalogItem, User
from app.services import config_store

# Ma ISO — khong phai du lieu mau, doi nguoi dung tu go lai thi vo ich.
COUNTRIES = [
    ("vn", "Việt Nam"),
    ("us", "Hoa Kỳ"),
    ("gb", "Anh"),
    ("th", "Thái Lan"),
    ("id", "Indonesia"),
    ("ph", "Philippines"),
    ("my", "Malaysia"),
    ("sg", "Singapore"),
    ("in", "Ấn Độ"),
    ("br", "Brazil"),
]

LANGUAGES = [
    ("vi", "Tiếng Việt"),
    ("en", "English"),
    ("th", "ไทย"),
    ("id", "Bahasa Indonesia"),
    ("tl", "Tagalog"),
    ("ms", "Bahasa Melayu"),
    ("hi", "हिन्दी"),
    ("pt", "Português"),
]



async def bootstrap(email: str, password: str, full_name: str) -> dict:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with SessionLocal() as db:
        users = (await db.execute(select(func.count(User.id)))).scalar_one()
        if users:
            return {"ok": False, "message": f"DB đã có {users} tài khoản — không khởi tạo lại."}

        settings_added = await config_store.ensure_defaults(db)

        catalog_added = 0
        for kind, items in (("country", COUNTRIES), ("language", LANGUAGES)):
            for i, (slug, name) in enumerate(items):
                exists = (
                    await db.execute(
                        select(CatalogItem.id).where(
                            CatalogItem.kind == kind, CatalogItem.slug == slug
                        )
                    )
                ).first()
                if exists:
                    continue
                db.add(CatalogItem(kind=kind, slug=slug, name=name, sort_order=i))
                catalog_added += 1

        admin = User(
            email=email,
            full_name=full_name,
            role="admin",
            is_active=True,
            password_hash=hash_password(password),
        )
        db.add(admin)
        await db.commit()

        return {
            "ok": True,
            "settings": settings_added,
            "catalog": catalog_added,
            "admin": email,
        }


def main() -> None:
    # Console Windows mac dinh cp1252, in tieng Viet se no UnicodeEncodeError.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Khởi tạo DashPage rỗng để chạy thật (không có dữ liệu mẫu)"
    )
    parser.add_argument("--email", default="admin@dashpage.vn", help="Email tài khoản admin")
    # Loi chao tren Dashboard lay TU CUOI cua ten (dung voi ten nguoi Viet:
    # "Nguyen Van Dung" -> "Dung"). De "Quan tri he thong" thi thanh "Chao thong".
    parser.add_argument("--name", default="Admin", help="Tên hiển thị")
    parser.add_argument(
        "--password",
        default=os.environ.get("BOOTSTRAP_ADMIN_PASSWORD", ""),
        help="Mật khẩu admin (hoặc đặt BOOTSTRAP_ADMIN_PASSWORD)",
    )
    args = parser.parse_args()

    if len(args.password) < MIN_PASSWORD_LENGTH:
        print(
            f"Cần mật khẩu từ {MIN_PASSWORD_LENGTH} ký tự.\n"
            "  python -m app.scripts.bootstrap --password '<mật khẩu của bạn>'\n"
            "Không có mật khẩu mặc định: một hệ thống chạy thật mà ai cũng đoán\n"
            "được mật khẩu admin thì mọi lớp phân quyền bên dưới đều vô nghĩa."
        )
        raise SystemExit(2)

    result = asyncio.run(bootstrap(args.email, args.password, args.name))
    if not result["ok"]:
        print(result["message"])
        raise SystemExit(1)

    print("Đã khởi tạo hệ thống rỗng:")
    print(f"  cấu hình mặc định   {result['settings']}")
    print(f"  danh mục tham chiếu {result['catalog']}  (quốc gia + ngôn ngữ)")
    print(f"  tài khoản admin     {result['admin']}")
    print(
        "\nChưa có fanpage, website, nhân sự hay traffic nào — mọi màn sẽ hiện\n"
        "trạng thái rỗng cho tới khi bro nhập dữ liệu thật hoặc nối Graph API/GA4."
    )


if __name__ == "__main__":
    main()
