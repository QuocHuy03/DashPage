# DashPage — Backend

FastAPI · SQLAlchemy 2 (async) · Alembic · SQLite khi dev / PostgreSQL 16 khi chạy thật

Quyết định kiến trúc, schema, lộ trình → [`../docs/BACKEND.md`](../docs/BACKEND.md)
Danh mục chức năng → [`../docs/FEATURES.md`](../docs/FEATURES.md)

## Chạy lần đầu

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt     # Linux/macOS: .venv/bin/pip
cp .env.example .env
.venv/Scripts/python -m alembic upgrade head      # tạo schema
```

```bash
.venv/Scripts/python -m app.scripts.bootstrap --password '<mật khẩu của bro>'
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

Mở <http://127.0.0.1:8000/docs> để xem và gọi thử toàn bộ API.

`bootstrap` tạo ra một hệ thống **rỗng**: cấu hình mặc định, danh mục quốc gia /
ngôn ngữ, và đúng một tài khoản admin. Không có fanpage, website, nhân sự hay
traffic nào.

**Dự án không còn script sinh dữ liệu mẫu.** Nó từng có, và đã bỏ: dữ liệu bịa
nằm chung bảng với dữ liệu thật thì về sau không còn cách nào tách ra — mà bảng
lương, KPI và báo cáo đều ăn chung một nguồn. Cần dựng lại môi trường demo thì
nhập qua giao diện hoặc viết script riêng, để ngoài đường chạy production.

## Lệnh

| | |
|---|---|
| `python -m alembic upgrade head` | Áp migration |
| `python -m alembic revision --autogenerate -m "..."` | Sinh migration sau khi sửa model |
| `python -m app.scripts.bootstrap --password '...'` | Khởi tạo hệ thống rỗng (từ chối chạy nếu DB đã có tài khoản) |
| `python -m pytest -q` | Chạy test |
| `python -m uvicorn app.main:app --reload` | Dev server |

## Đổi sang PostgreSQL

Chỉ cần đổi một dòng trong `.env`:

```
DATABASE_URL=postgresql+asyncpg://dashpage:matkhau@localhost:5432/dashpage
```

Code không dùng thứ gì riêng của một DB: kiểu `UtcDateTime` làm hai DB xử lý
thời gian giống nhau, và `services/traffic._upsert()` chọn đúng phương ngữ
`ON CONFLICT` cho SQLite hoặc Postgres.

## Những luật đã viết sẵn trong code

Đọc docstring ở đầu các file này trước khi sửa — mỗi luật đều có lý do, và
phần lớn sinh ra từ một lỗi thật:

| File | Luật |
|---|---|
| `services/traffic.py` | Traffic chỉ có MỘT nguồn sự thật. GA4 trễ 48h nên luôn ghi lại 3 ngày gần nhất bằng upsert. |
| `services/gates.py` | Cổng chặn F-05-14: writer chưa đủ bài trong ngày thì không xin "lưu kho" được; báo sự cố thì luôn được. |
| `services/workflow.py` | Một cửa duy nhất đổi trạng thái bài. Không router nào gán `post.status` trực tiếp. |
| `services/payroll.py` | Chạy lại không nhân đôi · không ghi đè lương hợp đồng · tháng đã trả không tính lại. |
| `services/holdings.py` | `bài_còn_thiếu` cộng theo TỪNG page, không lấy tổng trừ tổng. |
| `services/facebook.py` | Mọi lệnh gọi Graph API đi qua một cửa: pin version, đọc rate limit, phân loại token chết. |
| `services/claims.py` | Claim BM đi qua hàng đợi có throttle — claim ồ ạt bị khóa cả Business Manager. |
| `api/route.py` | Commit TRƯỚC khi response ra khỏi route, không commit ở teardown của dependency. |
| `db/base.py` | `UtcDateTime`: SQLite không tự quy datetime về UTC như Postgres. |

## Bí mật

API key AI, token Facebook, JSON Service Account GA4 và Application Password
của WordPress đều được mã hóa (Fernet) trước khi lưu, và **không có endpoint nào
trả về bản gốc** — chỉ trả bản che kiểu `EAAG••••••••a4f2`.

`FERNET_KEY` để trống thì hệ thống suy khóa từ `SECRET_KEY`. Tiện lúc dev nhưng
đổi `SECRET_KEY` sau đó sẽ làm **không giải mã được token cũ**. Đặt `FERNET_KEY`
riêng trước khi deploy, và backup nó tách khỏi database.

## Cho hệ thống ngoài gọi vào

Hai đường xác thực song song: `Authorization: Bearer <JWT>` cho UI, và
`X-API-Key: <key>` cho máy chấm công / tool / cron ngoài. Cấp key ở
**Nhân viên & Teams → API Key**; key chỉ hiện một lần vì hệ thống chỉ lưu hash.
