# DashPage

Hệ thống nội bộ quản lý fanpage, website vệ tinh, nội dung, traffic và lương.

| | |
|---|---|
| Frontend | React 19 · Vite 8 · TypeScript 7 · Tailwind 4 · shadcn/ui — 19 màn |
| Backend | FastAPI · SQLAlchemy 2 async · Alembic — 38 bảng · 158 endpoint |
| Dữ liệu | SQLite khi dev, PostgreSQL 16 khi chạy thật (đổi 1 dòng `DATABASE_URL`) |
| Kiểm thử | 57 test backend · smoke test 19 màn qua Chrome headless |

## Chạy trong 5 phút

```bash
# 1. Backend
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt       # Linux/macOS: .venv/bin/pip
cp .env.example .env
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m app.scripts.bootstrap --password '<mật khẩu của bro>'
.venv/Scripts/python -m uvicorn app.main:app --port 8000

# 2. Frontend (cửa sổ khác)
cd frontend
npm ci
cp .env.example .env.local
npm run dev
```

Mở <http://localhost:5173>, đăng nhập `admin@dashpage.vn` với mật khẩu vừa đặt.
API docs tự sinh ở <http://127.0.0.1:8000/docs>.

Cổng 8000 đang bận? Sửa `API_PROXY` trong `frontend/.env.local`.

**Hệ thống khởi tạo rỗng.** Chưa có fanpage, website, nhân sự hay traffic nào —
mọi màn hiện trạng thái rỗng kèm hướng dẫn bước tiếp theo.

Không còn dữ liệu mẫu ở bất cứ đâu: không lớp mock ở frontend, không script sinh
số ở backend. **Con số nào hiện trên màn cũng là con số trong DB.**

## Tài liệu

| File | Nội dung |
|---|---|
| [docs/PLAN.md](docs/PLAN.md) | Nghiệp vụ, công thức, phân tích hệ thống gốc |
| [docs/FEATURES.md](docs/FEATURES.md) | 246 chức năng đánh số — **217 đã xong**, 29 còn lại ghi rõ lý do |
| [docs/GAP_PLAN.md](docs/GAP_PLAN.md) | Plan bù 13 mục còn thiếu so với bản gốc (module G) |
| [docs/UI.md](docs/UI.md) | Quyết định stack frontend, luật màu, bẫy đã dính |
| [docs/BACKEND.md](docs/BACKEND.md) | Kiến trúc backend, schema, tình trạng hiện tại |
| [backend/README.md](backend/README.md) | Cách chạy backend + các luật đã viết cứng trong code |
| [frontend/README.md](frontend/README.md) | Cách chạy frontend + cách thêm một màn |

## Những luật quan trọng nhất

Đọc trước khi sửa code — mỗi luật đều sinh ra từ một cách sai cụ thể:

1. **Traffic chỉ có MỘT nguồn sự thật.** Dashboard, BXH, KPI, bảng lương đều gọi
   `services/traffic.get_user_monthly_traffic()`. Ba module tự cộng ra ba con số khác
   nhau là bug làm mất lòng tin nhanh nhất.
2. **GA4 trễ dữ liệu ~48h.** Job đồng bộ luôn ghi lại 3 ngày gần nhất bằng upsert. Chỉ
   lấy ngày hôm qua thì số của hệ thống sẽ mãi mãi thấp hơn GA4 thật.
3. **Cổng chặn kiểm ở BACKEND, không chỉ ở giao diện.** Bản gốc chỉ chặn ở frontend nên
   mở DevTools gọi API thẳng là đi qua được.
4. **Bảng lương chỉ ĐỌC lương hợp đồng.** Chạy lại cùng một tháng ra cùng kết quả và
   không nhân đôi dòng nào. Tháng đã trả thì không tính lại.
5. **"Bài còn thiếu" cộng theo TỪNG page**, không lấy tổng trừ tổng — đăng dồn 12 bài
   vào một page không bù được cho hai page bỏ trống.
6. **Bí mật được mã hóa khi lưu và chỉ hiện bản che.** Không endpoint nào trả token,
   API key hay mật khẩu WordPress ở dạng gốc.

## Deploy

```bash
cp backend/.env.example backend/.env    # ĐỔI SECRET_KEY và FERNET_KEY
cd frontend && npm ci && npm run build
cd .. && docker compose up -d
```

Caddy phục vụ `frontend/dist` và proxy `/api` trên **cùng một origin** → không CORS,
không hai lần deploy. Chi tiết trong [docs/BACKEND.md §8](docs/BACKEND.md).
