# DashPage — Plan xây dựng hệ thống quản trị MMO (tham khảo cms.lowimedia.us)

> **Nguồn tham khảo đã soi:**
> - `https://cms.lowimedia.us` — frontend Next.js 15 (App Router, turbopack), bundle 720KB
> - `https://apicms.lowimedia.us` — backend FastAPI, **OpenAPI spec public: 124 endpoints / 107 schemas**
> - `https://apivideo.lowimedia.us` — video render service riêng
>
> Tài liệu này là plan thi công chia theo **từng chức năng**. Mỗi chức năng có: Mục đích → Màn hình → Luồng nghiệp vụ → API → DB → Business rule → DoD (tiêu chí hoàn thành) → Effort.

---

> 📋 **Danh mục chức năng dạng checklist đánh số → [FEATURES.md](FEATURES.md)** (246 chức năng, có mã ID dùng làm mã task/commit/test case). File này là plan nghiệp vụ + kiến trúc; FEATURES.md là bảng tick khi build.
>
> 🎨 **Frontend đã dựng + nghiên cứu UI, quyết định stack, luật màu → [UI.md](UI.md)**
>
> ⚙️ **Plan triển khai backend theo giai đoạn, schema, hợp đồng API → [BACKEND.md](BACKEND.md)**

## 0. Hệ thống tham khảo là gì

LOWI Media CMS là một **ERP thu nhỏ cho team MMO content farm**. Mô hình kinh doanh của nó:

```
Nhân sự viết bài (AI hỗ trợ soạn SEO)
   → đăng lên Fanpage Facebook (nhiều page, mỗi page nhiều access token)
   → link trỏ về Website vệ tinh / Domain bọc (cloak deploy trên Vercel)
   → website chạy Ads → sinh Views + Revenue + Impressions
   → GA4 đo traffic, đồng bộ về hệ thống
   → traffic quy ra LƯƠNG (lương traffic = views × hệ số VNĐ/view)
   → KPI tháng (cam kết traffic ↔ lương) + chấm công máy quẹt thẻ
   → bảng lương tự động
```

**Điểm cốt lõi phải nắm:** traffic chính là tiền, nên traffic được gắn trực tiếp vào KPI và bảng lương. Mọi module khác (CMS, fanpage, website, chấm công) đều phục vụ chuỗi này. Đây là thứ khiến hệ thống này khác một CMS thường.

### 14 module

| # | Module | Vai trò trong chuỗi | Ưu tiên |
|---|--------|---------------------|---------|
| 1 | Auth & RBAC | Cổng vào, phân quyền 4 cấp | P0 |
| 2 | Dashboard | Tổng quan theo role | P0 |
| 3 | Nhân sự & Teams | Hồ sơ, phân quyền page, API key | P0 |
| 4 | Danh mục + Settings | Niche/Lang/Country, cấu hình | P0 |
| 5 | Fanpages | Tài sản chính, token, chỉ tiêu | P0 |
| 6 | Websites + Domain bọc + Uptime | Nơi hứng traffic | P1 |
| 7 | CMS Bài viết | Soạn → duyệt → đăng FB/WP | P0 |
| 8 | AI Writer | Tự viết bài SEO | P1 |
| 9 | Auto Video | Bài viết → video MP4 | P2 |
| 10 | Traffic Analytics + GA4 + Revenue | Đo tiền | P1 |
| 11 | Báo cáo & BXH | Minh bạch hiệu suất | P1 |
| 12 | KPI Traffic | Cam kết traffic ↔ lương | P2 |
| 13 | Chấm công & Bảng lương | HRM | P2 |
| 14 | Spy Ideas | Săn bài viral | P3 |

---

## 1. Kiến trúc & tech stack

```
┌──────────────────────────────────────────────────────────────┐
│  FRONTEND — Next.js 15 (App Router) + TypeScript             │
│  • Tailwind + CSS variables (light/dark theme switch)        │
│  • TanStack Query (cache + invalidate), Zustand (UI state)   │
│  • Recharts (chart), lucide-react (icon)                     │
│  • Layout: sidebar collapse được + tab-based navigation      │
└───────────────┬──────────────────────────────────────────────┘
                │ Authorization: Bearer <JWT>   (UI)
                │ X-API-Key: <key>              (script/tool ngoài)
┌───────────────▼──────────────────────────────────────────────┐
│  BACKEND — FastAPI (Python 3.11+) + SQLAlchemy 2 + Alembic   │
│  • PostgreSQL 16                                             │
│  • Redis: cache report, lock fanpage, rate limit             │
│  • APScheduler/Celery: cron GA4 sync, Telegram report, uptime│
└───────────────┬──────────────────────────────────────────────┘
                │
   ┌────────────┼────────────┬─────────────┬──────────────┐
   ▼            ▼            ▼             ▼              ▼
Facebook    GA4 Data     WordPress     Telegram      AI providers
Graph API      API       REST API      Bot API    (OpenAI/Gemini/
                                                  DeepSeek/OpenRouter)
                │
                ▼
      VIDEO SERVICE (tách riêng, FFmpeg worker)
      POST /videos/create → GET /videos/status/{job_id} → GET /videos/file/{job_id}
```

**Tại sao tách video service riêng:** render FFmpeg ăn CPU nặng, không được block API chính. Bản gốc đặt hẳn domain riêng và dùng cơ chế job + polling.

### Quy ước API
- Base path: `/api`
- Dual auth: JWT cho UI, `X-API-Key` cho tool bên ngoài (Python script tự đẩy bài).
- List có phân trang trả: `{ items, total, page, limit }`
- Mọi endpoint ghi/sửa/xóa → tự động ghi `user_activity_logs` (middleware).
- Soft-delete cho `posts`, `users`, `fanpages` (không xóa thật, tránh mất audit trail).

### Cấu trúc thư mục đề xuất

```
DashPage/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/          # config, security, deps (require_role, require_page_access)
│   │   ├── models/        # SQLAlchemy models
│   │   ├── schemas/       # Pydantic
│   │   ├── routers/       # 1 file / module
│   │   ├── services/      # facebook.py, ga4.py, wordpress.py, ai_writer.py,
│   │   │                  # telegram.py, payroll_calc.py, attendance_analyzer.py
│   │   └── tasks/         # cron jobs
│   ├── alembic/
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── app/
│       ├── components/    # chia theo module
│       ├── hooks/         # useAuth, useFanpages, ...
│       └── lib/           # api client, formatters
├── video-service/
└── docs/PLAN.md
```

---

## 2. Data model — 33 bảng

### 2.1 Nhóm Nhân sự

```sql
teams(id, name, created_at)

users(id, name, username UNIQUE, email UNIQUE, password_hash,
      role ENUM('admin','manager','employee','writer'),
      status ENUM('active','inactive'),
      requires_review BOOL,          -- true = bài buộc qua duyệt, false = auto-publish
      api_key VARCHAR UNIQUE NULL,
      team_id FK, created_at)

user_profiles(id, user_id FK UNIQUE,
      employee_code,                 -- map với máy quẹt thẻ
      date_of_birth, hire_date, hometown, school, major,
      telegram_username, telegram_id,
      position,                      -- 'Leader' | 'Phó Lead' | 'Phó Leader' | 'Nhân Viên'
      phone_number,
      monthly_violation_quota INT DEFAULT 3,
      annual_leave_days DECIMAL DEFAULT 12.0,
      max_leave_per_month DECIMAL DEFAULT 1.0,
      traffic_rate DECIMAL,          -- VNĐ / view
      base_salary DECIMAL,
      standard_working_hours DECIMAL,
      note)
```

### 2.2 Nhóm Tài sản (Fanpage / Website / Domain)

```sql
categories(id, name, slug UNIQUE, created_at)      -- niche / chủ đề
languages(code PK, name)
countries(code PK, name)

fanpages(id, fb_page_id UNIQUE, page_name,
      category_id FK, lang_code FK, country_code FK,
      access_token TEXT NULL,                       -- token mặc định
      status ENUM('active','token_expired','die'),  -- tình trạng TOKEN
      activity_status ENUM('active','archived','suspended'),
      --   active   = Đang hoạt động  (badge-success)
      --   archived = Lưu kho         (badge-info)   ← cơ chế TRẢ PAGE về kho
      --   suspended= Bị đình chỉ     (badge-danger)
      engagement_status ENUM('recommended','lost_recommendation','low_interaction'),
      created_at)

fanpage_tokens(id, fanpage_id FK, token_name, access_token,
      status ENUM('active','expired','die'), created_at, updated_at)
      -- 1 page nhiều token (nhiều BM) để fallback khi token chết

fanpage_websites(fanpage_id FK, website_id FK)      -- N-N

websites(id, domain UNIQUE, category_id, lang_code, country_code,
      ga_property_id,                 -- GA4 property ID (bắt buộc để sync KPI)
      wp_api_key,                     -- WordPress Application Password
      uptime_status ENUM('up','down','idle'),
      ads_website,                    -- domain hiển thị ads, vd yeuthucung-ads.com
      created_at)

cloaked_domains(id, domain UNIQUE, website_id FK,
      category_id, lang_code, country_code, created_at)
      -- domain bọc deploy trên Vercel, trỏ về website gốc

user_fanpages(id, user_id FK, fanpage_id FK,
      role_on_page DEFAULT 'editor',          -- bản gốc hardcode 'editor'
      daily_post_limit INT DEFAULT 4,         -- DEFAULT = 4, sàn tối thiểu = 1
      assigned_at)
      -- ai cầm page nào, chỉ tiêu bài/ngày bao nhiêu

page_holding_history(id, user_id, fanpage_id, assigned_at, removed_at,
      reason)   -- CHÍNH LÀ activity_status lúc gỡ: 'archived' | 'suspended'
      -- API trả kèm: page_name, fb_page_id, created_at (ngày nhận page),
      --   traffic_this_month (views kiếm được trong thời gian cầm page)

fanpage_locks(fanpage_id PK, user_id, locked_at)
      -- "Khóa Biên Tập": lock THỦ CÔNG do user tự bấm, không auto khi đăng bài
```

### 2.3 Nhóm Content

```sql
posts(id, title, slug, content TEXT,
      fanpage_title,                  -- tiêu đề riêng khi đăng lên FB (khác title web)
      image_url, video_url,
      author_id FK, manager_id FK NULL,
      status ENUM('draft','pending','approved','published','rejected'),
      reject_note, scheduled_at,
      cloaked_domain_id FK NULL,
      first_comment_text, first_comment_link,
      publish_type ENUM('auto','manual'),
      original_title, ai_suggested_title, ai_suggested_caption,
      created_at, updated_at)

post_distributions(id, post_id FK,
      platform ENUM('facebook','website'),
      target_id,                      -- fanpage_id hoặc website_id
      external_link,                  -- live link sau khi đăng
      status ENUM('pending','success','failed'),
      api_response TEXT, published_at, scheduled_at)

spy_ideas(id, post_link, language, topic, country_code,
      likes, comments, shares, title, thumb_url, posted_at,
      analysis TEXT, core_emotion, click_trigger,
      status, author_id FK,
      parent_id FK NULL,              -- NULL = Pioneer, có giá trị = Deep Diver
      created_at)
```

### 2.4 Nhóm Traffic & Tiền

```sql
traffic_daily(id, user_id, date, source_type, source_id, views, clicks, reach, updated_at)
      UNIQUE(user_id, date, source_type, source_id)

traffic_analytics(id, domain, slug, page_id FK, category_id,
      lang_code, country_code, views INT,
      status, note, username, user_id FK, created_at, updated_at)
      -- bản ghi traffic theo từng link/bài (nhập tay hoặc GA4 đổ về)

ga4_domains(id, domain, ga4_id, status, advertisers, country_code, created_at)

ga4_daily_traffic(id, domain_id FK, date, views, sessions, users, synced_at)
      UNIQUE(domain_id, date)

ga4_daily_revenue(id, domain_id FK, date, revenue DECIMAL, impressions BIGINT,
      ecpm DECIMAL, updated_at)
      UNIQUE(domain_id, date)

kpi_registrations(id, user_id FK, month CHAR(7),
      target_traffic BIGINT, expected_base_salary DECIMAL,
      approved_target_traffic BIGINT NULL, approved_base_salary DECIMAL NULL,
      note, admin_note,
      status ENUM('pending','approved','rejected'),
      approver_id FK NULL, created_at, updated_at)
      UNIQUE(user_id, month)
```

### 2.5 Nhóm HRM

```sql
timekeeper_logs(id, employee_code, user_id FK NULL, timestamp, created_at)
      -- log thô từ máy quẹt thẻ, chưa phân tích

attendance(id, user_id FK, work_date DATE,
      check_in TIME, check_out TIME,
      total_hours DECIMAL, late_minutes INT, early_leave_minutes INT,
      status ENUM('present','absent','day_off','late','early_leave','late_and_early'),
      note, created_at, updated_at)
      UNIQUE(user_id, work_date)

attendance_violation_requests(id, user_id FK, work_date,
      request_type ENUM('late','forgot_checkin','forgot_checkout','leave'),
      session ENUM('morning','afternoon','all_day') NULL,
      leave_days DECIMAL NULL,        -- 0.5 | 1.0
      reason TEXT, suggested_time TIME NULL,
      status ENUM('pending','approved','rejected'),
      approver_id FK NULL, admin_note, created_at, updated_at)

payroll(id, user_id FK, month CHAR(7),
      contract_base_salary, total_working_hours, standard_working_hours,
      monthly_traffic, traffic_rate,
      base_salary, traffic_salary, position_salary, quarterly_bonus,
      late_count, fines, advances, allowance,
      net_salary,
      note, status ENUM('draft','approved','paid'), created_at, updated_at)
      UNIQUE(user_id, month)

monthly_standard_hours(month CHAR(7) PK, standard_working_hours DECIMAL)
```

### 2.6 Nhóm Hệ thống

```sql
system_settings(key PK, value TEXT, description)
user_login_history(id, user_id, ip_address, user_agent, login_at)
user_activity_logs(id, user_id, action, description, ip_address, user_agent, created_at)
uptime_alerts(id, website_id FK, status, response_time_ms, error_message, created_at)
```

### 2.7 Các key bắt buộc trong `system_settings`

```
company_daily_post_target        # chỉ tiêu bài/ngày toàn công ty
ai_provider | ai_model | ai_api_key | ai_base_url | ai_target_words
ga4_service_account_json         # JSON service account GA4 (dán cả file vào)
telegram_bot_token
telegram_chat_id                 # nhóm chung
telegram_admin_chat_id
telegram_leader_chat_id
telegram_traffic_chat_id
telegram_notification_enabled
telegram_leader_report_enabled
telegram_traffic_report_enabled
telegram_ga4_notification_enabled
uptime_monitoring_enabled
```

---

## 3. RBAC — ma trận phân quyền

4 role: `admin` > `manager` > `employee` > `writer`.

Ngoài role còn có **`profile.position`**: ai có position thuộc `['Leader', 'Phó Lead', 'Phó Leader']` được nâng quyền xem báo cáo team và duyệt yêu cầu của team — bản gốc check đúng mảng này.

| Chức năng | admin | manager | employee | writer |
|---|:---:|:---:|:---:|:---:|
| Dashboard toàn hệ thống | ✅ | ✅ | ❌ (chỉ của mình) | ❌ |
| CRUD nhân sự, phân quyền page | ✅ | ❌ | ❌ | ❌ |
| Cấp / thu hồi API Key | ✅ | ❌ | ❌ | ❌ |
| CRUD Fanpage / Website / Domain bọc | ✅ | ✅ | ❌ | ❌ |
| Viết bài | ✅ | ✅ | ✅ | ✅ |
| Duyệt bài (approve / reject) | ✅ | ✅ | ❌ | ❌ |
| Đăng bài lên page mình cầm | ✅ | ✅ | ✅ | ✅ |
| Duyệt yêu cầu đổi trạng thái page | ✅ | ✅ Leader | ❌ | ❌ |
| Duyệt yêu cầu đổi chỉ tiêu bài | ✅ | ✅ Leader | ❌ | ❌ |
| Nhập / sửa Traffic Analytics | ✅ | ✅ | ✅ của mình | ❌ |
| Báo cáo doanh thu GA4 | ✅ | ✅ | ❌ | ❌ |
| Đăng ký KPI | ✅ | ✅ | ✅ | ✅ |
| Duyệt KPI | ✅ | ❌ | ❌ | ❌ |
| Xem bảng chấm công mọi người | ✅ | ✅ | ❌ | ❌ |
| Duyệt giải trình vi phạm | ✅ **chỉ admin** | ❌ | ❌ | ❌ |
| CRUD bảng lương, cấu hình lương | ✅ **chỉ admin** | ❌ | ❌ | ❌ |
| Spy Ideas | ✅ | ✅ | ✅ | ✅ |
| System Settings / Logs | ✅ | ❌ | ❌ | ❌ |

**Rule triển khai:** không bao giờ dựa vào frontend để chặn. Mỗi endpoint phải có dependency `require_role("admin")` hoặc `require_page_access(page_id)`. Frontend chỉ ẩn UI cho gọn mắt.

---
---

# PHẦN II — PLAN CHI TIẾT TỪNG CHỨC NĂNG

---

## MODULE 1 — Auth & Phân quyền

### Mục đích
Một cổng vào duy nhất, hai cơ chế xác thực: JWT cho người dùng trên web, API Key cho script/tool bên ngoài tự đẩy bài vào hệ thống.

### Màn hình
- **Login** — card giữa màn hình, logo "LM", tagline, 2 field (email + password), 1 nút. Không có "forgot password", không có "sign up" (admin tạo tài khoản).
- **User profile bar** (góc sidebar) — tên, badge role (`badge-admin` / `badge-manager` / `badge-writer`), nút đăng xuất, toggle dark/light theme.

### Luồng nghiệp vụ
```
1. User nhập email + password → POST /api/auth/login-json
2. Backend verify bcrypt → phát JWT (exp 8h) + ghi user_login_history (IP, user-agent)
3. Frontend lưu token (httpOnly cookie > localStorage) → GET /api/auth/me
4. /me trả về: user + profile + role + team + danh sách fanpage được phân quyền
5. Frontend build sidebar theo role từ /me
6. Token hết hạn → 401 → auto logout, về login
```

### API
| Method | Endpoint | Ghi chú |
|---|---|---|
| POST | `/api/auth/login` | form-data (OAuth2 standard) |
| POST | `/api/auth/login-json` | JSON — frontend dùng cái này |
| GET | `/api/auth/me` | trả user + profile + role + fanpages |

### Business rule
- `status = 'inactive'` → chặn login, trả lỗi rõ ràng.
- Rate limit: 5 lần sai / 15 phút / IP → lock tạm.
- Password hash bcrypt cost 12.
- **API Key** là cơ chế riêng: header `X-API-Key`, scope hẹp hơn JWT (chỉ đọc user/fanpage của mình + tạo/đăng bài). Key hash trong DB, chỉ hiện full 1 lần khi tạo.

### DoD
- [ ] Login sai → thông báo tiếng Việt "Đăng nhập thất bại. Vui lòng kiểm tra lại email/mật khẩu."
- [ ] Mất mạng → "Không thể kết nối đến máy chủ API."
- [ ] Refresh trang không bị logout
- [ ] Mọi lần login được ghi vào `user_login_history` kèm IP

**Effort: 2 ngày**

---

## MODULE 2 — Dashboard (Tổng quan)

### Mục đích
Mở app ra thấy ngay "hôm nay tôi thiếu bao nhiêu bài, traffic tôi bao nhiêu, KPI tôi bao nhiêu %". Dashboard **khác nhau theo role** — đây là điểm phải làm đúng.

### Màn hình A — Dashboard Nhân viên / Writer

```
┌─────────────────────────────────────────────────────────────┐
│ ⚠️  CẢNH BÁO CHỈ TIÊU NGÀY CỦA BẠN                          │
│     Đã đăng: 3/7 bài  •  Còn thiếu 4 bài hôm nay           │
└─────────────────────────────────────────────────────────────┘
┌──────────────┬──────────────┬──────────────┬──────────────┐
│ Fanpage Đang │ Chỉ Tiêu     │ Đã Đăng      │ Bài Còn      │
│ Quản Lý      │ Đăng Bài/Ngày│ Hôm Nay      │ Thiếu Hôm Nay│
│      5       │      7       │  3 (2 wait)  │      4       │
└──────────────┴──────────────┴──────────────┴──────────────┘
┌─────────────────────────────────────────────────────────────┐
│ HIỆU SUẤT LƯỢT XEM (VIEWS) CỦA BẠN                          │
│  Views 3 Ngày: 12.4K  │ Views 10 Ngày: 48K │ Tháng: 156K   │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│ MỤC TIÊU & TIẾN ĐỘ KPI THÁNG 12/2026                        │
│  Lương cơ bản nếu đạt: 12.000.000 đ    ✅ Đã phê duyệt      │
│  ████████████░░░░░░░  62% Hoàn thành   Xem chi tiết →       │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│ CHI TIẾT HOẠT ĐỘNG THEO TỪNG FANPAGE CỦA BẠN                │
│ Tên Fanpage │ Chỉ Tiêu/Ngày │ Hôm Nay │ Tuần Này │ Tháng    │
└─────────────────────────────────────────────────────────────┘
```

**Các state đặc biệt phải handle:**
- Chưa được phân page → "Bạn chưa được phân quyền quản lý Fanpage nào."
- Đạt chỉ tiêu → đổi banner xanh "✅ Đã Đạt Chỉ Tiêu!"
- Chưa đăng ký KPI → CTA "Bạn chưa đăng ký KPI Traffic cho tháng này! → Đăng Ký KPI Ngay →"
- KPI chờ duyệt → "⏳ Đang chờ duyệt — Thanh tiến trình sẽ hiển thị ngay khi được chấp thuận."

### Màn hình B — Dashboard Admin / Manager / Leader

Thêm vào các khối trên:
- 4 stat card: tổng nhân sự / tổng fanpage / tổng website / số website đang DOWN
- **🚨 Cảnh báo khẩn cấp (Uptime Incident Detected)** — banner đỏ nếu có website down
- **BXH Lượt Xem Nhân Sự** — top nhân sự theo views (có badge 🥇🥈🥉 Hạng 1/2/3, filter "Tháng này / Tháng vừa rồi")
- Log hoạt động gần nhất (distribution logs)

### API
| Method | Endpoint | Dùng cho |
|---|---|---|
| GET | `/api/users/me/fanpages-stats` | chi tiết từng page của tôi |
| GET | `/api/users/me/views-stats` | views 3 ngày / 10 ngày / tháng |
| GET | `/api/users/all/fanpages-stats` | admin: stats mọi người |
| GET | `/api/kpi/active-kpi` | KPI tháng hiện tại của tôi |
| GET | `/api/fanpages/stats/overview` | tổng quan fanpage |
| GET | `/api/websites/alerts/logs` | cảnh báo uptime |
| GET | `/api/posts/logs/audit` | log phân phối bài |
| GET | `/api/settings/company-daily-post-target` | chỉ tiêu công ty |

### Business rule
```python
# ⚠️ ĐIỂM QUAN TRỌNG NHẤT: chỉ tiêu tính THEO TỪNG PAGE, không tính theo tổng.
# Backend trả về mảng stats, MỖI PAGE một dòng:
#   { page_id, page_name, fb_page_id, daily_post_limit,
#     today_count, week_count, month_count, missing_count }

# missing_count tính RIÊNG cho từng page:
missing_count_per_page = max(0, daily_post_limit - today_count)

# Frontend chỉ cộng lại để hiển thị 4 ô stat:
fanpage_dang_quan_ly = len(stats)
chi_tieu_ngay        = sum(s.daily_post_limit for s in stats)
da_dang_hom_nay      = sum(s.today_count      for s in stats)
bai_con_thieu        = sum(s.missing_count    for s in stats)   # KHÔNG phải
                                      # max(0, chi_tieu_ngay - da_dang_hom_nay)
```

**Tại sao khác biệt này quan trọng:** dư bài ở page này **không** bù được thiếu bài ở page khác.

| Page | Chỉ tiêu | Đã đăng | missing |
|---|---|---|---|
| A | 4 | 6 | 0 |
| B | 4 | 0 | 4 |
| **Tổng** | **8** | **6** | **4** ← không phải 2 |

Nếu tính theo tổng (8 − 6 = 2) thì nhân sự có thể spam 1 page và bỏ bê page còn lại mà hệ thống vẫn báo "gần đủ". Đây chính là lỗ hổng mà cách tính per-page bịt lại.

- `chi_tieu_ngay` hiển thị trên dashboard = **đúng** `sum(daily_post_limit)`, **không** `max()` với `company_daily_post_target`. Chỉ tiêu công ty chỉ dùng làm **cổng chặn ở 2 luồng request** (xem Module 5), không dùng để hiển thị.
- `daily_post_limit` default **4**, sàn tối thiểu **1 bài/page/ngày**.
- `today_count >= daily_post_limit` → tô màu `--success`, ngược lại `--info`.
- Admin/Manager: `allUsersFanpagesStats` = `[{ user_id, user_name, user_email, stats: [...] }]`
  → card "Nhân Viên Thiếu Chỉ Tiêu Hôm Nay", rỗng thì hiện "Tất cả nhân sự đã hoàn thành chỉ tiêu hôm nay."
- Cache stats trong Redis 60s (dashboard bị F5 liên tục).

### DoD
- [ ] Nhân viên không thấy data người khác (test bằng token của employee)
- [ ] Số "còn thiếu" khớp với trang CMS khi đếm tay
- [ ] Mọi empty state đều có text, không để bảng trống trơ

**Effort: 4 ngày**

---

## MODULE 3 — Quản lý Nhân sự & Teams

### Mục đích
Tạo tài khoản, lưu hồ sơ, gán vào team, phân page kèm chỉ tiêu, và cấp API Key để nhân sự chạy script riêng.

### Màn hình
1. **Danh Sách Nhân Sự & Phân Quyền** — bảng + search theo tên/username/email + phân trang.
   Cột: Họ Tên | Username | Email | Role (badge) | Team | Kiểm duyệt (Yêu cầu duyệt / Bỏ qua duyệt) | Trạng Thái | Thao Tác
   Thao tác mỗi dòng: `Hồ sơ` | `Phân Quyền` | `Quản lý API Key` | `Sửa` | `Vô hiệu hóa`
2. **Modal Thêm nhân sự** — name, username, email, password, role, team, toggle `requires_review`, ghi chú → nút **"Tạo tài khoản & Gửi Email kích hoạt"**
3. **Modal Hồ Sơ Chi Tiết Nhân Viên** — Mã nhân viên, Chức vụ, Username, Email, SĐT, Ngày sinh, Ngày vào làm, Quê quán, Trường học, Ngành học, Telegram, Ghi chú. Các field trống hiện "Chưa cập nhật" / "Chưa thiết lập".
4. **Modal Phân Quyền Fanpage** — list page có checkbox + input `bài/ngày` cho từng page, nút `Gỡ bỏ`, nút `Lưu phân quyền`
5. **Modal Quản lý API Key** — hiện key (ẩn/`Hiện API Key`), `Sao chép`, `Cấp lại`, `Thu hồi`.
   Cảnh báo: "⚠️ Nếu cấp lại key mới, key hiện tại sẽ mất hiệu lực."
6. **Modal Tài Liệu Kết Nối Cho Hệ Thống Bên Ngoài** — tab cURL + tab Python, có sẵn code mẫu:
   - 👤 Lấy thông tin user — `GET /api/auth/me`
   - 🚩 Lấy fanpage được phân quyền — `GET /api/users/me/fanpages`
   - 📝 Tạo bài viết CMS — `POST /api/posts`
   - 🚀 Gửi/Đăng bài — `POST /api/posts/{id}/publish`
7. **Quản lý Teams** — CRUD đơn giản, nút "Thêm Team mới"

### API
| Method | Endpoint |
|---|---|
| GET/POST | `/api/users` |
| GET/PUT/DELETE | `/api/users/{user_id}` |
| GET | `/api/users/{user_id}/api-key` |
| POST | `/api/users/{user_id}/regenerate-api-key` |
| DELETE | `/api/users/{user_id}/revoke-api-key` |
| GET | `/api/users/{user_id}/fanpages` |
| POST | `/api/users/assign-fanpages` |
| GET/POST | `/api/teams` |
| PUT/DELETE | `/api/teams/{team_id}` |

Payload phân page: `{ user_id, fanpages: [{ fanpage_id, daily_post_limit }], role_on_page }`

### Business rule
- Không cho xóa user còn đang cầm page → bắt gỡ page trước (hoặc tự động gỡ + ghi `page_holding_history`).
- `requires_review = false` → bài của người này tự `approved` khi submit, bỏ qua bước duyệt.
- Gỡ page → **luôn** ghi `page_holding_history` với `reason` ('Lưu kho' | 'Đình chỉ' | 'Điều chuyển').
- Không cho tự hạ role của chính mình (tránh admin tự khóa mình ra ngoài).
- API key: sinh `secrets.token_urlsafe(32)`, lưu hash, trả plaintext đúng 1 lần.

### DoD
- [ ] Tạo user → gửi được email kích hoạt (hoặc log ra nếu chưa có SMTP)
- [ ] Phân page xong, user đó login thấy đúng page + đúng chỉ tiêu
- [ ] API key hoạt động: `curl -H "X-API-Key: ..." /api/users/me/fanpages` trả đúng
- [ ] Gỡ page → có dòng mới trong `page_holding_history`

**Effort: 5 ngày**

---

## MODULE 4 — Danh mục hệ thống & Settings

### Mục đích
Nền tảng dữ liệu cho mọi module khác. Làm sớm nhất vì Fanpage/Website/Post đều FK vào đây.

### Màn hình — Tab "Cấu hình hệ thống" (admin only)

**Tab 4.1 — Danh mục**
- **Chủ Đề (Categories)**: bảng `Tên Chủ Đề | Slug | Sửa/Xóa` + nút `Thêm`
- **Ngôn Ngữ (Languages)**: `Mã | Tên Ngôn Ngữ`
- **Quốc Gia (Countries)**: `Mã | Tên Quốc Gia`

**Tab 4.2 — Chỉ Tiêu Bài Viết Của Công Ty**
- Input số bài/ngày → `Lưu Cấu Hình`

**Tab 4.3 — Cấu Hình AI Model (AI Writer Soạn Bài)**
- Provider: `openai` | `gemini` | `deepseek` | `openrouter`
- Model: dropdown theo provider, có gợi ý `gpt-4o-mini (Khuyên dùng)`, `gemini-1.5-flash (Khuyên dùng)`, `gpt-4o`, `deepseek-chat`, `deepseek-reasoner`
- Base URL (auto-fill theo provider): `https://api.openai.com/v1`, `https://generativelanguage.googleapis.com/v1beta/openai`, `https://api.deepseek.com`, `https://openrouter.ai/api/v1`
- API Key (masked)
- Số từ bài viết mục tiêu (Target Words)
- Nút `Kiểm Tra Kết Nối AI` → `Lưu Cấu Hình AI`

**Tab 4.4 — Telegram**
- Bot Token, các Chat ID (chung / admin / leader / traffic)
- 4 toggle bật tắt từng loại thông báo
- Nút test: `Gửi Tin Nhắn Thử Nghiệm` | `Gửi Báo Cáo 8h Sáng Cho Leader Ngay` | `Gửi Báo Cáo Thiếu Bài Ngay` | `Gửi Báo Cáo Traffic 3 Ngày Ngay`

**Tab 4.5 — Cấu Hình API Google Analytics 4**
- Textarea dán JSON Service Account
- `Lưu Cấu Hình GA4 API`

**Tab 4.6 — Cấu Hình Domain GA4**
- Bảng: `Tên Domain | GA4 ID | Nhà Quảng Cáo | Quốc Gia | Trạng thái (click để đổi) | Sửa/Xóa`
- Nút `Thêm GA4 Domain Mới`

### API
| Method | Endpoint |
|---|---|
| GET/POST | `/api/categories`, `/api/languages`, `/api/countries` |
| PUT/DELETE | `/api/categories/{id}`, `/api/languages/{code}`, `/api/countries/{code}` |
| GET | `/api/settings` |
| PUT | `/api/settings/{key}` |
| POST | `/api/settings/test-telegram` |
| POST | `/api/settings/trigger-report` |
| POST | `/api/settings/trigger-traffic-report` |
| POST | `/api/settings/trigger-morning-leader-report` |
| GET/POST | `/api/ga4-domains` |
| PUT/DELETE | `/api/ga4-domains/{domain_id}` |
| POST | `/api/ai/test-connection` |
| GET | `/api/ai/config` (public config, không lộ key) |

### Business rule
- Secret (`ai_api_key`, `telegram_bot_token`, `ga4_service_account_json`) **mã hóa at-rest** (Fernet), API trả về dạng mask `sk-...a1b2`.
- Không cho xóa category/language/country còn được fanpage/website/post tham chiếu → trả lỗi kèm số lượng đang dùng.
- `GET /api/ai/config` chỉ trả `provider`, `model`, `target_words` — tuyệt đối không trả key.

### DoD
- [ ] Nút test AI gọi thật tới provider, trả "Kết nối AI thành công!" hoặc lỗi cụ thể
- [ ] Nút test Telegram gửi được tin vào group thật
- [ ] Secret trong DB đã mã hóa, không đọc được bằng `SELECT`

**Effort: 4 ngày**

---

## MODULE 5 — Quản lý Fanpages

Module nặng nhất và quan trọng nhất. Fanpage là tài sản chính của công ty.

### Màn hình — 5 tab

#### Tab 5.1 — Danh sách Fanpages
Bảng + filter đa chiều: search tên page, Chủ đề, Quốc gia, Ngôn ngữ, Trạng thái token, Tình trạng hoạt động, Tình trạng tương tác.

Cột: `Tên Fanpage | FB Page ID | Chủ Đề | Geo/Lang | Token | Hoạt động | Tương tác | Nhân sự cầm | Chỉ tiêu | Thao tác`

**3 trục trạng thái độc lập — đây là thứ dễ làm sai nhất:**

| Trục | Giá trị | Ý nghĩa |
|---|---|---|
| `status` (token) | `active` Hoạt động / `token_expired` Hết hạn / `die` Die-Lỗi | tình trạng kỹ thuật của token |
| `activity_status` | `active` Đang hoạt động / **`archived` Lưu kho** / `suspended` Bị đình chỉ | page đang được cầm, đã trả về kho, hay bị FB khóa |
| `engagement_status` | `recommended` Đề xuất / `lost_recommendation` Mất đề xuất / `low_interaction` Kém tương tác | chất lượng reach |

> **`archived` (Lưu kho) là giá trị quan trọng nhất của trục `activity_status`** — nó chính là cơ chế **trả page về kho**. Nhân sự không tự ý bỏ page được; phải gửi yêu cầu đổi `activity_status = archived` và chờ duyệt. Khi duyệt, page bị gỡ khỏi tay nhân sự và ghi vào `page_holding_history` với `reason = 'archived'`. Đây là chỗ sinh ra rule chặn ở Tab 5.3 bên dưới.
>
> Badge màu: `active` → `badge-success`, `archived` → `badge-info`, `suspended` → `badge-danger`.

**Menu thao tác trên mỗi dòng page (7 item):**
`Thống Kê Chi Tiết` | `Cập nhật Trạng thái` | `Cập nhật Số bài viết` | `Check Token` | `Sửa` | `Xóa` | `Khóa Biên Tập` / `Mở khóa`

**6 filter trên danh sách:** search (`page_name` HOẶC `fb_page_id`), `category_id`, `country_code`, `lang_code`, `activity_status`, `engagement_status`.

**Cột "Khóa Biên Tập"** hiển thị từ `GET /api/fanpages/lock-statuses` → `{ [page_id]: { locked, locked_by: {id, name} } }`:
- chưa ai khóa → badge xanh 🔓 **"Trống"**
- mình đang khóa → badge đỏ 🔒 **"Bạn đang giữ Khóa"**
- người khác khóa → badge đỏ 🔒 **tên người đó**, tooltip `Khóa bởi: {name}`

Modal **Tích Hợp Fanpage Mới**: FB Page ID, Tên page, Chủ đề (Niche), Quốc gia mục tiêu (Geo), Ngôn ngữ chính, Access Token dài hạn (optional), 3 trạng thái, Website vệ tinh liên kết (multi-select).

Modal **Thống Kê Fanpage** — 3 sub-tab:
- `Nhân Sự & Domain Bọc`: bảng nhân sự đang cầm (Họ Tên | Vai Trò | Trạng Thái | `Gỡ quyền`) + nút `Gán`; bảng Domain Bọc (`Domain Bọc | Website Gốc | Chủ đề | Quốc gia`)
- `Quản Lý Access Tokens (n)`: bảng `Tên Token/Tài Khoản | Mã Access Token | Trạng Thái | Ngày Tạo | Check/Sửa/Xóa`
- Biểu đồ phân bố

#### Tab 5.2 — Báo cáo Traffic (fanpages-traffic)
Views theo page, filter tháng/năm, so sánh kỳ.

#### Tab 5.3 — Yêu cầu Cập nhật — **2 loại request, 2 luồng duyệt**

Trước khi mở tab này, frontend luôn gọi:
```
GET /api/settings/company-daily-post-target
  → { target: 25, user_today_posted: 11 }
```
Endpoint này trả **cả hai**: chỉ tiêu công ty (default **25** bài/ngày) và số bài user hiện tại đã đăng hôm nay. Hai số này là nguyên liệu cho mọi rule chặn bên dưới.

---

#### (a) 📌 Trạng Thái Fanpage — và rule chống "bỏ page để né chỉ tiêu"

```
Nhân viên mở modal từ menu "Cập nhật Trạng thái"
  (modal prefill sẵn activity_status + engagement_status hiện tại của page)
  → chọn requested_activity_status (active | archived | suspended)
         + requested_engagement_status + note
  → ⛔ CỔNG CHẶN DUY NHẤT, đúng 3 điều kiện CÙNG LÚC:

       role === 'writer'
       AND requested_activity_status === 'archived'
       AND user_today_posted < company_target

     → chặn, KHÔNG gửi request, hiện modal cảnh báo:
       "Chưa đủ số lượng bài viết của ngày hôm nay! Bạn hiện mới hoàn thành
        {posted}/{target} bài viết (còn thiếu {target-posted} bài). Cần hoàn
        thành đủ chỉ tiêu bài viết tối thiểu của công ty ({target} bài/ngày)
        mới được phép gửi yêu cầu lưu kho Fanpage."

  → POST /api/fanpages/status-requests
       { fanpage_id, requested_activity_status, requested_engagement_status, note }
  → "Gửi yêu cầu cập nhật trạng thái thành công, đang chờ leader duyệt!"
  → Leader/Admin: POST /api/fanpages/status-requests/{id}/review
       { action: 'approve' | 'reject', rejection_note }
  → Duyệt → cập nhật fanpages.activity_status + engagement_status
```

> ### 🎯 Đây là logic cốt lõi của toàn bộ module quản lý page
>
> Cổng chặn **không** nằm ở luồng đổi chỉ tiêu bài như nhìn bề ngoài. Nó nằm ở luồng **xin lưu kho page**, và chỉ áp cho `writer`.
>
> **Vì sao:** chỉ tiêu bài/ngày của nhân sự = tổng chỉ tiêu các page đang cầm. Nếu writer được tự do trả page về kho bất cứ lúc nào, họ chỉ cần lưu kho bớt page vào cuối ngày là chỉ tiêu tự tụt xuống → hệ thống báo "đã đủ bài" dù thực tế chưa làm gì. Cổng này bịt đúng lỗ hổng đó: **muốn trả page thì phải làm đủ việc của hôm nay trước.**
>
> Ba điều kiện phải kiểm **đồng thời**, nới lỏng bất kỳ cái nào là hỏng rule:
> - chỉ `writer` bị chặn — admin/manager/leader điều phối page nên không chặn
> - chỉ chặn khi xin `archived` — xin `suspended` (page bị FB khóa thật) **không** chặn, vì đó là sự cố ngoài ý muốn, chặn thì nhân sự không báo được sự cố
> - mốc so sánh là `company_target`, **không** phải `sum(daily_post_limit)` của chính họ
>
> **Bắt buộc check lại ở backend.** Rule này ở bản gốc nằm hoàn toàn trong frontend (chặn trước khi fetch) — tức là bypass được bằng cách gọi API trực tiếp. Khi làm lại, đặt check ở cả 2 lớp.

---

#### (b) 📊 Chỉ Tiêu Số Bài Viết — 4 validation theo đúng thứ tự

```
Menu "Cập nhật Số bài viết" → modal load TẤT CẢ page mình đang cầm:
  rows = pages.map(p => ({ fanpage_id, page_name,
                           old_limit: p.daily_post_limit || 4,
                           new_limit: p.daily_post_limit || 4 }))

Submit → chạy tuần tự, fail cái nào dừng luôn tại đó:

 1. rows.length === 0
    → "Bạn chưa được phân công quản lý Fanpage nào."                [warning]

 2. tồn tại row.new_limit < 1
    → "Không được phép cập nhật số lượng bài viết nhỏ hơn 1 bài
       viết/fanpage/ngày (Fanpage: {page_name})."                   [error]
       ↳ báo đích danh page nào sai, không báo chung chung

 3. không row nào có new_limit !== old_limit
    → "Bạn chưa thay đổi số lượng bài viết của Fanpage nào."        [warning]
       ↳ chặn request rỗng, tránh rác trong bảng request

 4. total = Σ new_limit;  total < company_target
    → "Chưa đủ số lượng bài viết của ngày hôm nay! Tổng số lượng bài viết
       của bạn là {total} bài/ngày, chưa đạt chỉ tiêu bài viết của công ty
       (tối thiểu {target} bài viết/ngày)."                         [warning]

 → POST /api/fanpages/post-limit-requests
      { limits: [{ fanpage_id, page_name, new_limit }], note }
 → "Gửi yêu cầu cập nhật số lượng bài viết thành công, đang chờ quản lý duyệt!"

 → Review: POST /api/fanpages/post-limit-requests/{id}/review
      { action: 'approve' | 'reject', rejection_note }
      reject mà rejection_note rỗng → "Vui lòng nhập lý do từ chối"
 → Duyệt → cập nhật user_fanpages.daily_post_limit cho từng page trong limits[]
 → "Đã duyệt yêu cầu số lượng bài viết thành công! Chỉ tiêu đã được cập nhật."
```

**Phân biệt rõ 2 phép so sánh — rất dễ lẫn:**

| | Validation #4 (luồng b) | Cổng chặn (luồng a) |
|---|---|---|
| So cái gì | `Σ new_limit` (chỉ tiêu dự kiến) | `user_today_posted` (bài đã đăng thật) |
| Chặn điều gì | hạ chỉ tiêu xuống dưới mức công ty | lưu kho page khi chưa làm đủ việc |
| Áp cho ai | mọi role | chỉ `writer` |
| Bản chất | check **cấu hình** | check **sản lượng thực tế** |

Message của validation #4 có chữ "của ngày hôm nay" nên rất dễ hiểu nhầm là đang đếm bài đã đăng — **không phải**. Nó chỉ cộng các `new_limit` trong form. Giữ nguyên text để khớp bản gốc, nhưng đừng code theo chữ.

#### Tab 5.4 — Lịch sử cầm pages
"Quản lý quá trình cầm pages của nhân sự (lưu khi gỡ quyền do Lưu kho hoặc Đình chỉ)."

Bảng (sort được theo `removed_at`): `Tên Fanpage (link ra facebook.com/{fb_page_id}) | Ngày Nhận Page | Tổng Views Tháng | Ngày Lưu Kho | Trạng Thái / Lý Do`
+ dòng `tfoot` **Tổng cộng** cộng views.

`reason` map badge:
| reason | Hiển thị | Màu |
|---|---|---|
| `archived` | Lưu kho | vàng |
| `suspended` | Đình chỉ | đỏ |
| khác | `Thu hồi ({reason})` | xám |

> **Đây không chỉ là audit log — nó là bảng thành tích.** Cột `traffic_this_month` cho biết nhân sự đó kiếm được bao nhiêu views trong thời gian cầm page. Nên khi gỡ page, phải **snapshot** số views tại thời điểm gỡ, không query lại sau (query lại sẽ ra số của người đang cầm hiện tại).

**Cascade khi duyệt request về `archived` / `suspended`** (suy luận từ cấu trúc dữ liệu + text UI, cần xác nhận lại với backend):
```
approve status-request (archived|suspended)
  → UPDATE fanpages.activity_status
  → DELETE FROM user_fanpages WHERE fanpage_id = X      (gỡ hết nhân sự)
  → INSERT page_holding_history(user_id, fanpage_id, assigned_at,
             removed_at = now(), reason = activity_status mới,
             traffic_this_month = snapshot views)
```
Phải làm trong **1 transaction**. Gỡ page mà không ghi history là mất vĩnh viễn dữ liệu thành tích.

#### Tab 5.5 — Tổng quan (fanpages-overview)
Dashboard phân tích page **bị đình chỉ** theo 3 chiều: Phân Bố Theo Quốc Gia / Theo Ngôn Ngữ / Theo Chủ Đề. Mục đích: nhận ra "niche này đang bị FB đánh".

### API
| Method | Endpoint |
|---|---|
| GET/POST | `/api/fanpages` |
| GET/PUT/DELETE | `/api/fanpages/{page_id}` |
| GET | `/api/fanpages/stats/overview` |
| GET | `/api/fanpages/lock-statuses` |
| GET/POST | `/api/fanpages/status-requests` |
| POST | `/api/fanpages/status-requests/{request_id}/review` |
| GET/POST | `/api/fanpages/post-limit-requests` |
| POST | `/api/fanpages/post-limit-requests/{request_id}/review` |
| GET | `/api/fanpages/holding-history` |
| GET | `/api/fanpages/user-traffic-report` |
| GET/POST | `/api/fanpages/{page_id}/users` |
| DELETE | `/api/fanpages/{page_id}/users/{user_id}` |
| POST | `/api/fanpages/{page_id}/check-token` |
| GET/POST | `/api/fanpages/{page_id}/tokens` |
| PUT/DELETE | `/api/fanpages/{page_id}/tokens/{token_id}` |
| POST | `/api/fanpages/{page_id}/tokens/{token_id}/check` |
| GET | `/api/fanpages/{page_id}/lock-status` |
| POST | `/api/fanpages/{page_id}/lock` / `/unlock` |
| GET | `/api/fanpages/{page_id}/cloaked-domains` |

### Business rule
- **Khóa Biên Tập — lock THỦ CÔNG, không auto**: user tự bấm `Khóa Biên Tập` trong menu để giành quyền biên tập page, bấm `Mở khóa` để nhả. Hệ thống **không** tự acquire lock khi đăng bài.
  - `POST /api/fanpages/{page_id}/lock` → `200` OK, hoặc **`409 Conflict`** kèm `{ detail }` → toast `warning`: `Cảnh báo xung đột: {detail}`
  - `POST /api/fanpages/{page_id}/unlock` → nhả khóa
  - `GET /api/fanpages/{page_id}/lock-status` → trạng thái 1 page (gọi lại sau mỗi lock/unlock)
  - `GET /api/fanpages/lock-statuses` → map toàn bộ `{ [page_id]: { locked, locked_by } }` cho cả bảng — dùng cái này khi load list, đừng gọi lock-status N lần
  - Vì là lock thủ công nên **phải có TTL** (đề xuất 30–60 phút) + cron auto-release, nếu không người ta bấm khóa rồi đi ăn cơm là page treo cả ngày. Bản gốc không thấy TTL — đây là chỗ nên cải tiến.
- **Check token**: gọi Graph API `GET /{page_id}?fields=id,name&access_token=...` → 200 thì `active`, lỗi 190 thì `token_expired`, 404/khóa thì `die`. Tự cập nhật `status`.
- **Multi-token fallback**: khi đăng bài, thử lần lượt các token `status='active'` của page; token nào lỗi thì tự đánh dấu `expired` và thử token tiếp theo.
- Review request: `action` chỉ nhận `'approve'` | `'reject'`; reject **bắt buộc** `rejection_note`.
- Chỉ Leader/Phó Lead/Phó Leader/Admin/Manager thấy tab "Yêu cầu Cập nhật".

### DoD
- [ ] Check token thật với page thật, status tự đổi đúng
- [ ] 2 user cùng bấm đăng 1 page → người thứ 2 bị chặn bởi lock
- [ ] Gửi request chỉ tiêu khi chưa đủ bài hôm nay → nút bị disable + hiện đúng text cảnh báo
- [ ] Duyệt request chỉ tiêu → `user_fanpages.daily_post_limit` đổi đúng

**Effort: 8 ngày**

---

## MODULE 5B — Nâng cấp quản lý page bằng Graph API (research 12/2026)

> Research câu hỏi: *Facebook có API nào quản lý page sâu hơn cách bản gốc đang làm không?*
> **Trả lời: có, và nhiều thứ quan trọng.** Bản gốc đang làm tay những việc mà Graph API đã tự động hoá — đặc biệt là **Page Integrity API**, ra mắt **30/01/2026**, sau khi hệ thống kia được viết.
>
> 👉 **Đọc §5B.0 trước tiên** — nó trả lời câu hỏi nền tảng: làm sao có quyền API trên hàng trăm page **không thuộc acc của mình**. Mọi thứ ở §5B.1–5B.9 chỉ chạy được sau khi giải quyết xong §5B.0.

---

### 5B.0 ⭐ Quản nhiều page KHÔNG thuộc acc mình — 4 đường hợp pháp

**Luật cứng của Graph API, không có cách lách:**
```
quyền  ──đi theo──>  token  ──đi theo──>  ROLE trên page
```
**Không tồn tại API kiểu "quản lý page bất kỳ".** Muốn gọi API trên 1 page thì phải có token mà token đó có role trên page đó. Vậy bài toán thật không phải "API nào" mà là **"lấy token của hàng trăm page từ nhiều nguồn khác nhau bằng cách nào"**.

Có đúng 4 đường:

---

#### Đường 1 — Page nằm trên acc mình/acc mua: harvest token qua `/me/accounts`

Đây là đường thực tế nhất cho mô hình MMO (page mua, page nuôi, mỗi cụm page một acc).

```bash
GET /v27.0/me/accounts?access_token={USER_TOKEN_CỦA_ACC_CẦM_PAGE}
# → trả về TOÀN BỘ page mà acc đó quản, KÈM access_token riêng cho TỪNG page
```

**1 user token → N page token.** Không cần nhập tay từng page.
- Mỗi "acc nuôi" chỉ cần đăng nhập/authorize **1 lần**, hệ thống tự harvest hết token page của acc đó
- Page token sinh từ long-lived user token thì **không có expiry** (báo cáo từ community, **phải verify bằng `debug_token`**, đừng tin suông)
- `/me/accounts` có **pagination** — nhiều page thì phải chạy hết `paging.next`, đừng lấy trang đầu rồi thôi

> **Đây là chỗ bản gốc làm sai về kiến trúc.** Bảng `fanpage_tokens` của họ coi token là **thuộc tính nhập tay của page**. Đúng ra token là **sản phẩm sinh ra từ một nguồn truy cập**. Khác biệt này quyết định hệ thống có scale được không — xem data model đề xuất ở cuối mục.

---

#### Đường 2 — Gom page vào 1 Business Manager + System User (chuẩn nhất, bền nhất)

```bash
# 1. Claim / add page vào BM (làm trên UI Business Suite)
# 2. Tạo System User trong BM
# 3. Assign page cho System User — PHẢI làm BƯỚC NÀY TRƯỚC khi generate token
POST /v27.0/{PAGE_ID}/assigned_users
     ?user={SYSTEM_USER_ID}&tasks=MANAGE&access_token={ADMIN_TOKEN}
# 4. Generate token cho System User, chọn lifetime "Never expire"
# 5. Lấy hết page + token:
GET  /v27.0/me/accounts?access_token={SYSTEM_USER_TOKEN}
```

- Token **"Never expire"** → giải quyết gần hết bài toán token chết
- Có loại **"page-only system user token"**: gọi được Pages API mà **không cần** quyền Ads Management → ít rủi ro hơn, đúng nguyên tắc least-privilege
- ⚠️ **Token gắn với bộ asset tại thời điểm generate** → thêm page mới vào BM thì phải assign asset rồi kiểm tra lại, có thể phải re-generate
- ⚠️ **Meta giới hạn số System User mỗi BM**, và nói thẳng *"a 1 to 1 mapping is not supported"* → **không** scale bằng cách tạo 1 SU cho mỗi page. Số cụ thể Meta không công bố.
- ⚠️ Giới hạn số page mỗi BM: nguồn third-party chỏi nhau (500 / unlimited / không giới hạn cứng), **không verify được từ doc Meta**. Phải tự check trong Business Info.
- Mỗi personal profile chỉ tạo được **2 business portfolio**

---

#### Đường 3 — Page nằm trong BM của người khác (page thuê, page chưa chuyển): Partner access / On Behalf Of

Dùng khi page thuộc BM của chủ khác mà họ không muốn chuyển quyền sở hữu.

```bash
# 1. Tạo quan hệ OBO (cần token admin của BM client)
POST /v27.0/{PARTNER_BM_ID}/managed_businesses
     ?existing_client_business_id={CLIENT_BM_ID}&access_token={CLIENT_ADMIN_TOKEN}

# 2. Lấy System User token BÊN TRONG BM của client
POST /v27.0/{CLIENT_BM_ID}/access_token
     ?scope=pages_read_engagement,pages_manage_posts,pages_manage_metadata
     &app_id={APP_ID}
     &access_token={PARTNER_BM_ADMIN_SU_TOKEN}
     &appsecret_proof={APPSECRET_PROOF}      # ← BẮT BUỘC, thiếu là bị từ chối

# 3. Assign page cho SU đó
POST /v27.0/{PAGE_ID}/assigned_users?user={SU_ID}&tasks=MANAGE

# 4. Harvest token
GET  /v27.0/me/accounts?access_token={CLIENT_BM_SU_TOKEN}

# Thu hồi khi hết hợp đồng:
DELETE /v27.0/{PARTNER_BM_ID}/managed_businesses?existing_client_business_id={CLIENT_BM_ID}
```

- Cần permission **`business_management`**
- `appsecret_proof` = HMAC-SHA256 của access token, key là app secret
- **Doc OBO của Meta dùng `v27.0`** → xác nhận **v27.0 có thật** (giải quyết điểm chỏi nhau về version ở §5B.8)

---

#### Đường 4 — Page KHÔNG có role gì (page đối thủ, page để spy): chỉ đọc public, phải xin PPCA

**Page Public Content Access (PPCA)** — feature duy nhất cho phép đọc page mình không quản.

| | |
|---|---|
| Điều kiện | **App Review** + **Business Verification**, có thể phải ký thêm contract |
| Use case được phép | *"analyze and/or display posts and engagement on Pages"* |
| Dev mode | chỉ thấy page mà admin page đó **cũng có role trên app** |
| **Live mode không có PPCA** | **không thấy public content của page nào cả** |
| Làm được gì | **read-only**: đọc post + engagement công khai |
| **KHÔNG** làm được | đăng bài, insights, Integrity API, token, roles |
| Thời gian | review manual bằng screencast, tính theo tuần, có thể bị reject nhiều lần |

→ Với **Module 14 Spy Ideas**: page đối thủ chỉ lấy được public post + engagement, và **phải có PPCA**. Không có PPCA thì buộc nhập tay như bản gốc đang làm (họ đã có fallback "Không thể tự động lấy dữ liệu... Vui lòng nhập tay!" — hợp lý).

---

### 🚨 Điểm phải nhớ: Integrity API / Insights / Posting LUÔN cần role trên page

Không có đường nào lách. Nghĩa là:

| Loại page | Harvest token | Đăng bài | Insights | Integrity API |
|---|---|---|---|---|
| acc mình cầm (Đường 1) | ✅ | ✅ | ✅ | ✅ |
| trong BM mình (Đường 2) | ✅ | ✅ | ✅ | ✅ |
| BM người khác, có OBO (Đường 3) | ✅ | ✅ | ✅ | ✅ |
| không có role, có PPCA (Đường 4) | ❌ | ❌ | ❌ | ❌ |

### Rủi ro riêng của mô hình content farm

| Rủi ro | Chi tiết |
|---|---|
| **1 app cho hàng trăm page farm** | Meta dễ flag app → error `368` *"action deemed abusive or otherwise disallowed"*. Cân nhắc tách nhiều app theo cụm, nhưng mỗi app lại cần review riêng |
| **Rate limit 2 tầng** | BUC tính **theo từng page** (`4800 × engaged_users`/24h) → nhiều page = nhiều bucket riêng, tốt. Nhưng **app-level limit (error `4`/`17`) là dùng chung** → vẫn có trần tổng |
| **Acc nuôi bị checkpoint** | page token chết khi acc bị gỡ role / đổi pass / checkpoint — với acc nuôi đây là chuyện thường ngày → **phải có cơ chế re-harvest tự động**, không phải nhập tay lại |
| **System User có giới hạn số lượng** | không scale bằng cách tạo thêm SU |
| **PPCA review** | tốn tuần, có thể reject → đừng để Module 14 phụ thuộc cứng vào nó |

### 💡 Data model đề xuất — token thuộc NGUỒN, không thuộc page

Đây là thay đổi kiến trúc quan trọng nhất của cả §5B:

```sql
-- MỚI: mỗi nguồn truy cập = 1 acc nuôi / 1 system user / 1 quan hệ OBO
token_sources(id,
      kind ENUM('user','system_user','partner_bm'),
      label,                          -- "Acc Trang nuôi #3", "BM Chính", "BM khách A"
      bm_id, su_id, app_id,
      user_access_token ENCRYPTED,    -- user token hoặc SU token
      expires_at, data_access_expires_at,
      scopes JSONB,
      status ENUM('active','expired','checkpoint','revoked'),
      last_harvested_at, last_error_code, created_at)

-- SỬA: token page gắn với nguồn sinh ra nó
fanpage_tokens(id, fanpage_id FK,
      source_id FK → token_sources,   -- ← THÊM: token này đến từ nguồn nào
      access_token ENCRYPTED, token_name,
      status ENUM('active','expired','die'),
      expires_at, scopes JSONB,
      last_checked_at, last_error_code,
      created_at, updated_at)
```

**Cron `harvest_page_tokens`** (chạy 3h sáng + trigger tay được):
```
với mỗi token_sources WHERE status='active':
    GET /me/accounts  (chạy hết paging.next)
    → upsert fanpages   (page MỚI tự xuất hiện, không cần khai báo tay)
    → upsert fanpage_tokens(source_id=nguồn này)
    → debug_token từng token, cập nhật expires_at / status
  nếu nguồn trả lỗi auth → set status='checkpoint'|'expired'
    → alert Telegram: "Nguồn X chết, N page mất quyền: [danh sách]"
```

**Lợi ích so với nhập tay từng token:**
- Page mới mua → add vào BM/acc là tự xuất hiện trong hệ thống
- Token chết → tự thay bằng token mới harvest được
- **Acc nuôi chết → biết ngay cả cụm page nào mất quyền** (bản gốc không biết được, vì không có khái niệm "nguồn")
- Biết mỗi page đang dùng token từ nguồn nào → debug được khi lỗi

---

### 5B.1 🔥 Page Integrity API — thay thế được cả luồng "Yêu cầu Cập nhật Trạng thái"

Đây là phát hiện quan trọng nhất của research.

```bash
GET https://graph.facebook.com/v24.0/{PAGE_ID}/page_status?access_token={PAGE_TOKEN}
```
> ⚠️ Doc của Meta không nhất quán: phần văn bản ghi `/pages_status`, còn curl example và response mẫu dùng `/page_status`. Test cả 2 path khi tích hợp.

**Yêu cầu:** permission `pages_manage_metadata`, Page access token, admin cấp quyền phải có task `MODERATE`.

**Response schema:**
```json
{
  "id": "...", "timestamp": "...",
  "status": "ok | warning | restricted | suspended",
  "violations": [{ "type": "SPAM|CYBERSECURITY|NUDITY|...", "description": "", "url": "" }],
  "restrictions": [{
      "feature": "page_publish | page_read_only | page_messaging | page_messaging_api",
      "status": "RESTRICTED | UNRESTRICTED",
      "description": "", "applied_time": "", "expiration_time": "",
      "violation_type": [] }],
  "recommended_actions": [{
      "action_type": "LEARN_MORE | FILE_APPEAL | SUPPORT_TICKET | ID_VERIFICATION",
      "url": "", "violation_type": [] }],
  "actions_events": [{
      "type": "FILE_APPEAL | ...", "status": "OPEN | PENDING | CLOSED",
      "created_time": "", "updated_time": "", "violation_type": [] }]
}
```

**Ý nghĩa 4 giá trị `status`:**
| status | Nghĩa | Map sang `activity_status` của ta |
|---|---|---|
| `ok` | không có vi phạm / hạn chế nào | `active` |
| `warning` | chưa bị hạn chế nhưng **sắp bị** | `active` + cảnh báo sớm ⚠️ |
| `restricted` | đang có ≥1 hạn chế | `suspended` |
| `suspended` | đình chỉ do vi phạm nặng | `suspended` |

**`restrictions[].feature` — biết chính xác page bị chặn cái gì:**
- `page_publish` — page bị unpublish khỏi platform
- `page_read_only` — không đăng bài / không sửa được trong một khoảng thời gian
- `page_messaging` / `page_messaging_api` — không gửi tin nhắn được

**Webhook realtime** (không cần poll): object `page`, subscribe field **`business_integrity`**.
Payload: `entry[] → { time, id, messaging[] → { timestamp, status, violations[], restrictions[], action_events[] } }`

6 scenario doc có ví dụ: vi phạm mới → vi phạm kèm hạn chế → thêm hạn chế trên page đã suspend → hạn chế được dỡ (`UNRESTRICTED`) → admin gửi kháng nghị (`FILE_APPEAL`/`OPEN`) → kháng nghị xử lý xong (`CLOSED`).

> ⚠️ Doc có mâu thuẫn tên field: API dùng `actions_events`, webhook example dùng `action_events`; violation trong webhook có chỗ dùng `link` thay vì `url`. Code phải nhận cả 2 dạng.

### 🎯 Thay đổi gì so với bản gốc

| | Bản gốc (làm tay) | Dùng Page Integrity API |
|---|---|---|
| Phát hiện page bị đình chỉ | nhân viên tự thấy → gửi request → chờ leader duyệt | **webhook bắn tức thì**, không cần người |
| Độ trễ | vài giờ đến vài ngày | giây |
| Độ tin cậy | phụ thuộc nhân viên có báo hay không | dữ liệu từ Meta, không gian được |
| Biết lý do vi phạm | không | `violations[].type` + `description` + `url` |
| Biết khi nào hết hạn chế | **không** | `restrictions[].expiration_time` |
| Kháng nghị | làm tay ngoài hệ thống | `FILE_APPEAL` + theo dõi `actions_events.status` |

**`expiration_time` là thứ đáng giá nhất** — biết chính xác ngày page chạy lại được, để lên kế hoạch điều phối nhân sự thay vì đoán.

**Đề xuất kiến trúc:** giữ nguyên bảng `fanpage_status_requests` cho trường hợp nhân sự báo thủ công (fallback), nhưng thêm:
```sql
fanpage_integrity(fanpage_id PK, status, checked_at, raw_payload JSONB)
fanpage_violations(id, fanpage_id FK, type, description, url, detected_at, resolved_at)
fanpage_restrictions(id, fanpage_id FK, feature, status, description,
                     applied_time, expiration_time, violation_types JSONB)
fanpage_appeals(id, fanpage_id FK, action_type, status, created_time, updated_time)
```
Webhook `business_integrity` → upsert các bảng trên → tự set `fanpages.activity_status` → bắn Telegram. Luồng duyệt của người chỉ còn dùng cho `archived` (lưu kho), vì đó là quyết định nội bộ, Meta không biết.

### 5B.2 ❌ `engagement_status` thì KHÔNG có API

Trục `Đề xuất / Mất đề xuất / Kém tương tác` — research không tìm thấy endpoint nào expose. Đây là khái niệm reach quality trong UI, Graph API không trả về. **Giữ nguyên cách làm tay của bản gốc là đúng.**

Gần nhất có thể dùng làm proxy:
- `promotion_eligible` + `promotion_ineligible_reason` (chỉ áp cho boosted post, admin-only field)
- `merchant_review_status` (review theo commerce policy)
- Insights reach metrics → tự tính xu hướng reach tụt để suy ra "mất đề xuất"

### 5B.3 Cách check token của bản gốc là sai cách

Bản gốc: `GET /{page_id}?fields=id,name&access_token=X` → suy ra active/expired/die.

**Vấn đề nghiêm trọng:** cách này không phân biệt được 4 nguyên nhân khác nhau:
token hết hạn / **bị rate limit** / page bị khóa / mất role trên page.
Khi bị rate limit (error `32` hoặc `80001`), token tốt sẽ bị gắn nhãn `die` oan → cơ chế **multi-token fallback sẽ thử lần lượt và đốt sạch token của page trong vòng một phút**, rồi đánh dấu tất cả là chết.

**Đúng cách:**
```bash
GET /debug_token?input_token={PAGE_TOKEN}&access_token={APP_TOKEN}
```
Trả về: `is_valid`, `expires_at` (**`0` = không bao giờ hết hạn**), `data_access_expires_at`, `scopes`, `granular_scopes`, `error.code`.
→ Biết token sắp chết **trước khi** nó chết, thay vì phát hiện sau khi đăng bài fail.

**Tốt hơn nữa — bỏ hẳn bài toán token chết:** dùng **System User token** của Business Manager, set lifetime **"Never expire"**. Hoặc chọn loại 60 ngày rồi refresh (token cũ vẫn dùng được tới khi hết hạn).

⚠️ Token "never expire" **vẫn chết** khi: user bị gỡ role khỏi page, đổi mật khẩu, hoặc app bị remove. Nên vẫn phải có cron `debug_token`.

**Đề xuất:** thêm cột `fanpage_tokens.expires_at`, `data_access_expires_at`, `scopes`, `last_checked_at`, `last_error_code`. Cron check 3h sáng dùng `debug_token`, alert Telegram khi `expires_at - now < 7 ngày`.

### 5B.4 Rate limit — chỗ hệ thống sẽ sập khi scale

Ba hệ thống limit khác nhau, mã lỗi khác nhau:

| Mã lỗi | Loại | Khi nào |
|---|---|---|
| `80001` | Business Use Case (BUC) | gọi Pages API bằng **Page token hoặc System User token** |
| `32` | Pages API limit | gọi Pages API bằng **user/app token** — message `(#32) Page request limit reached` |
| `4`, `17` | App-level | app vượt quota tổng |

Công thức BUC cho Pages (nguồn third-party, **cần tự verify**): `4800 × engaged_users` calls / 24h.
→ **Page mới, ít engaged user thì quota rất thấp.** Đây đúng là tình huống của content farm: nhiều page mới.

**Bắt buộc đọc header `X-Business-Use-Case-Usage`** trong mọi response — cho biết đã dùng bao nhiêu % và `estimated_time_to_regain_access`. Không đọc là ăn block mà không biết tại sao.

**Việc phải làm:**
- Exponential backoff + jitter. Retry dồn dập sẽ **kéo dài thời gian block**.
- **Batch request**: gộp tới 50 call trong 1 HTTP request → check token hàng loạt bằng 1 call thay vì N call. Bản gốc đang gọi `check-token` từng page một.
- Lưu `X-Business-Use-Case-Usage` vào DB để có dashboard quota, biết trước khi chạm trần.

### 5B.5 Insights — nhiều metric đã bị xóa

Meta đã xóa metric qua **3 đợt**: 14/03/2024, 16/09/2024, **15/11/2025**. Gọi metric cũ trả lỗi `invalid metric`.

| Metric đã chết | Thay bằng |
|---|---|
| `page_fans` | `page_follows` |
| `page_impressions` | `page_media_view` |
| `post_impressions` | `post_media_view` |
| `page_impressions_unique` | `page_total_media_view_unique` |
| `page_views`, `page_engaged_users`, `post_engaged_users`, `page_fan_adds`, `post_engaged_fan`, `page_positive_feedback`, `page_content_activity`, `post_activity` | — (xóa hẳn) |

> Doc còn cảnh báo **thêm một đợt deprecate nữa "by June 15, 2026"** nhưng không liệt kê gồm metric nào. → **Wrap toàn bộ insights trong 1 adapter layer**, đừng hardcode tên metric rải rác trong code. Handle `invalid metric` error như trường hợp bình thường.

Điều kiện dùng: page **≥ 100 likes**; permission `pages_read_engagement` + `read_insights`; user phải có task **ANALYZE**. Data public giữ **2 năm**, page unpublished giữ **5 ngày**.
Endpoint: `GET /{page-id}/insights?metric=a,b,c&period=day|week|days_28|lifetime&since=&until=`

### 5B.6 Các edge Page bản gốc chưa dùng mà nên dùng

| Edge / Field | Dùng để làm gì |
|---|---|
| **`/{page-id}/published_posts`** | **Đối chiếu bài thật trên page vs bài trong DB → phát hiện bài bị FB xóa âm thầm.** Với content farm đây là thứ phải có: bài bị xóa mà không biết thì traffic tụt không rõ nguyên nhân |
| **`/{page-id}/roles`** | Ai là admin **thật** trên FB. Hệ thống đang quản phân quyền trong DB nội bộ, không đối chiếu role thật → lệch mà không ai biết. Nên sync định kỳ |
| `/{page-id}/assigned_users` | user được gán qua Business Manager |
| **`/{page-id}/scheduled_posts`** | Bản gốc hẹn giờ qua `scheduled_publish_time` nhưng **không có chỗ xem/sửa/hủy lịch**. Edge này list được toàn bộ bài đang chờ |
| `is_published` (field) | **Cách rẻ nhất biết page bị unpublish** — không cần Integrity API |
| `followers_count`, `fan_count` | thay cho metric `page_fans` đã chết |
| `can_post` | biết trước có đăng được không, khỏi fail |
| `is_webhooks_subscribed` | kiểm tra page đã subscribe webhook chưa |
| `verification_status` | `blue_verified` / `gray_verified` / `not_verified` |
| `/{page-id}/visitor_posts`, `/{page-id}/blocked`, `/{page-id}/settings` | moderation |
| `/{page-id}/subscribed_apps` | quản lý app nào đang gắn vào page |

### 5B.7 Webhook thay cho polling

| Webhook field | Bắn khi | Dùng thay cho |
|---|---|---|
| `business_integrity` | vi phạm / hạn chế / kháng nghị | luồng request trạng thái làm tay |
| `feed` | gần như mọi thay đổi feed: post, share, like, comment | polling insights để đếm engagement; phát hiện bài bị xóa |
| `mention` | page bị mention trong post/comment | — |
| `ratings` | rating mới / sửa / comment vào rating | — |
| `videos` | đổi trạng thái encoding video | biết video upload xong chưa (Module 9) |
| `live_videos` | đổi trạng thái live | — |

Lưu ý `feed`: **không** bắn cho ad post (nhưng có bắn comment của ad post); thông báo page-like chỉ áp cho page **< 10K likes**.
Tất cả webhook page cần `pages_manage_metadata`, cấp bởi admin có task `MODERATE`.

### 5B.8 Giới hạn thật phải biết trước khi thiết kế

- **`/{page-id}/feed` chỉ trả ~600 ranked published posts/năm** → không cào hết history được. Muốn đủ dữ liệu thì phải lưu ngay từ lúc đăng, đừng tính chuyện backfill sau.
- **New Pages Experience**: các field `published`, `scheduled_publish_time`, `feed_targeting` trên `POST /{page-id}/feed` từng **không khả dụng** cho page đã migrate. Phải check compatibility table trước khi dựa vào hẹn giờ. Changelog còn ghi "Legacy New Pages Experience fields removed" khoảng cuối 10/2026 (chưa confirm được ngày).
- **Version Graph API**: các nguồn chỏi nhau — v26.0 (29/07/2026) vs v27.0 (04/11/2026). **Phải tự mở `developers.facebook.com/docs/graph-api/changelog` xác nhận** rồi pin version trong config, đừng để trống.
- Error `368` = "action deemed abusive or otherwise disallowed" → tín hiệu page/app đang bị coi là spam, cần xử lý riêng, không phải lỗi token.

### 5B.9 Việc cần làm — xếp theo giá trị/công sức

| Ưu tiên | Việc | Giá trị |
|---|---|---|
| **P0** | **`token_sources` + cron harvest `/me/accounts`** (§5B.0) | **nền tảng của cả module. Không có cái này thì không quản được page của nhiều acc** |
| **P0** | `debug_token` thay cách check token hiện tại | chặn bug đốt sạch token do nhầm rate limit thành token die |
| **P0** | Đọc + lưu `X-Business-Use-Case-Usage`, backoff + jitter | không bị Meta block khi scale |
| **P0** | Pin Graph API version trong config | tránh vỡ khi Meta lên version |
| **P1** | Page Integrity API + webhook `business_integrity` | tự động hoá phát hiện page bị khoá, biết `expiration_time` |
| **P1** | System User token "Never expire" | giảm hẳn tần suất token chết |
| **P1** | Adapter layer cho insights + migrate tên metric mới | metric sẽ còn bị xoá tiếp 15/06/2026 |
| **P2** | Sync `/{page-id}/published_posts` đối chiếu DB | phát hiện bài bị FB xoá |
| **P2** | Batch request khi check token nhiều page | giảm số call, đỡ rate limit |
| **P2** | Sync `/{page-id}/roles` đối chiếu phân quyền nội bộ | phát hiện lệch quyền |
| **P3** | `/{page-id}/scheduled_posts` — UI xem/huỷ lịch | tiện, không gấp |

**Nguồn:** [Pages API Changelog](https://developers.facebook.com/documentation/pages-api/changelog) · [Page Integrity API & Webhook](https://developers.facebook.com/documentation/pages-api/integrity-webhook.md) · [Page node reference](https://developers.facebook.com/docs/graph-api/reference/page/) · [Page Webhooks reference](https://developers.facebook.com/docs/graph-api/webhooks/reference/page) · [Get Page Insights](https://developers.facebook.com/documentation/pages-api/platforminsights/page.md) · [Deprecated metrics](https://developers.facebook.com/documentation/pages-api/platforminsights/page/deprecated-metrics) · [Rate Limits](https://developers.facebook.com/docs/graph-api/overview/rate-limiting/) · [debug_token](https://developers.facebook.com/docs/graph-api/reference/debug_token/) · [System User tokens](https://developers.facebook.com/docs/business-management-apis/system-users/install-apps-and-generate-tokens)

---

### 5B.10 📊 Đọc số liệu page (views/reach/click) — hướng dẫn chi tiết

> Mục tiêu: **chỉ đọc data, không đăng bài**. Đây là phần quan trọng nhất nếu nhu cầu chính là theo dõi hiệu suất page.

#### ⚠️ TRƯỚC HẾT: doc của Meta đang tự mâu thuẫn

Hai trang official nói khác nhau về cùng một metric:

| Trang | Nói gì về `page_impressions`, `page_fans`, `post_impressions` |
|---|---|
| [Deprecated metrics](https://developers.facebook.com/documentation/pages-api/platforminsights/page/deprecated-metrics) (cập nhật 02/03/2026) | **đã chết từ 15/11/2025**, gọi là trả `invalid metric` |
| [Insights reference](https://developers.facebook.com/docs/graph-api/reference/insights/) (v27.0) | **vẫn liệt kê là còn dùng được** |

→ **Trang reference bị stale. Tin trang deprecated-metrics.**

**Việc đầu tiên phải làm: viết script probe.** Vì doc không tin được, cách duy nhất biết metric nào còn sống là gọi thử:
```python
# probe_metrics.py — chạy 1 lần, lưu kết quả vào DB
for metric in ALL_KNOWN_METRICS:
    r = GET(f"/{PAGE_ID}/insights?metric={metric}&period=day")
    alive = not (r.error and 'invalid metric' in r.error.message.lower())
    save(metric, alive, r.error)
```
Chạy lại sau mỗi đợt deprecate. **Đợt tiếp theo: "by June 15, 2026", Meta không công bố gồm metric nào.**

#### Bảng chuyển metric cũ → mới (từ trang deprecated-metrics)

| Metric chết | Chết ngày | Thay bằng |
|---|---|---|
| `page_impressions` | 15/11/2025 | **`page_media_view`** |
| `page_impressions_paid` | 15/11/2025 | `page_media_view` + breakdown `is_from_ads` |
| `page_impressions_unique` | 15/06/2025 | **`page_total_media_view_unique`** |
| `post_impressions` | 15/11/2025 | **`post_media_view`** |
| `post_impressions_paid` | 15/11/2025 | `post_media_view` + breakdown `is_from_ads` |
| `post_impressions_fan` | 15/11/2025 | `post_media_view` + breakdown `is_from_followers` |
| `post_impressions_unique` | 15/06/2025 | `post_total_media_view_unique` |
| `page_fans` | 15/11/2025 | **`page_follows`** |
| `page_fans_city` / `page_fans_country` | 15/11/2025 | `page_follows_city` / `page_follows_country` |
| `page_fan_adds`, `page_fan_removes`, `page_fans_locale` | 15/11/2025 | — (xoá hẳn) |
| `page_impressions_viral` / `nonviral` | 15/11/2025 | — (xoá hẳn) |
| `page_views_*` (toàn bộ nhóm breakdown) | 14/03/2024 | — (xoá hẳn) |
| `page_engaged_users`, `page_positive_feedback*`, `post_activity`, `page_consumptions`, `page_content_activity*` | 14/03/2024 | — (xoá hẳn) |

> **Breakdown thay cho metric riêng** là pattern mới của Meta: trước đây có `_paid` / `_organic` / `_fan` thành metric riêng, giờ gộp vào 1 metric + `breakdown=is_from_ads` hoặc `is_from_followers`.

#### Bộ metric nên dùng cho mô hình content farm

**Cấp page** (`GET /{page-id}/insights`):
| Metric | Nghĩa | Period |
|---|---|---|
| `page_media_view` | số lần content của page được hiển thị/phát | day, week, days_28 |
| `page_total_media_view_unique` | số người thực (reach) | day, week, days_28 |
| `page_views_total` | lượt xem trang page | day, week, days_28 |
| `page_follows` | tổng follower | day |
| `page_daily_follows_unique` / `page_daily_unfollows_unique` | follow / unfollow trong ngày | day, week, days_28 |
| `page_fan_adds_by_paid_non_paid_unique` | like mới tách paid/non-paid | day |
| `page_post_engagements` | tổng tương tác (reaction + comment + share + khác) | day, week, days_28 |
| `page_actions_post_reactions_total` | reaction theo loại | day |
| `page_total_actions` | click vào nút CTA / contact | day, week, days_28 |

**Cấp post** (`GET /{post-id}/insights`, phần lớn `period=lifetime`):
| Metric | Nghĩa |
|---|---|
| **`post_clicks`** | **click vào content mà không tạo story** |
| **`post_clicks_by_type`** | **click tách theo loại — đây là chỗ lấy LINK CLICK** |
| `post_media_view` | hiển thị (có breakdown `is_from_ads`, `is_from_followers`) |
| `post_total_media_view_unique` | reach thực |
| `post_reactions_by_type_total` | toàn bộ reaction theo loại |
| `post_reactions_like/love/wow/haha/sorry_total` | từng loại riêng |
| `post_activity_by_action_type` | share/comment tạo story, theo loại |

### 🎯 `post_clicks_by_type` là metric quan trọng nhất cho mô hình này

Mô hình đẩy link về website vệ tinh thì **reach không ra tiền, CLICK mới ra tiền**. Có metric này mới dựng được phễu đầy đủ:

```
post_media_view            →  bài hiện ra bao nhiêu lần        (FB)
post_total_media_view_unique → bao nhiêu người thấy            (FB)
post_clicks_by_type[link]  →  bao nhiêu người bấm link         (FB)
GA4 sessions của link đó   →  bao nhiêu người thực sự vào web  (GA4)
```
Từ đó ra 2 chỉ số bản gốc **không có**:
- **CTR** = `link_clicks / post_media_view` → bài viết/thumbnail có hấp dẫn không
- **Tỷ lệ rơi** = `GA4_sessions / link_clicks` → mất bao nhiêu % ở khâu redirect/domain bọc. **Nếu tỷ lệ này tụt bất thường là domain bọc đang có vấn đề** (bị chặn, redirect lỗi, load chậm) — hiện tại không ai phát hiện được.

Đề xuất: thêm bảng `post_fb_metrics(post_id, distribution_id, media_view, unique_reach, link_clicks, engagements, synced_at)` rồi join với `traffic_analytics` để tính 2 tỷ lệ trên trong Module 10.

#### Video & doanh thu FB (nếu có bật monetization)

Nếu có kiếm tiền trực tiếp trên FB (in-stream ads) thì có sẵn metric, khỏi nhập tay:
- `content_monetization_earnings` — page (day/week/days_28, breakdown `earning_source`), post (lifetime/day)
- `monetization_approximate_earnings` — có cả `period=month`, breakdown `monetization_tool`
- `page_daily_video_ad_break_earnings_by_crosspost_status`, `post_video_ad_break_earnings`, `post_video_ad_break_ad_cpm`
- `creator_monetization_qualified_views`

Video analytics sâu: `page_video_views`, `page_video_view_time` (milliseconds), `post_video_avg_time_watched`, **`post_video_retention_graph`** (đồ thị giữ chân chia **40 đoạn** — biết người xem rơi ở giây nào), `post_video_view_time_by_country_id`, `post_video_view_time_by_age_bucket_and_gender`.

#### 🚧 Giới hạn kỹ thuật PHẢI thiết kế theo

| Giới hạn | Hệ quả |
|---|---|
| **Page phải có ≥ 100 likes** | page mới hoàn toàn không có insights → UI phải có state riêng, đừng hiện 0 |
| **`since`/`until` tối đa 90 ngày/query** | muốn báo cáo cả năm thì **phải chia 4+ request rồi ghép** |
| **Data giữ 2 năm** | quá 2 năm là mất vĩnh viễn → phải sync và lưu vào DB của mình, đừng coi FB là nơi lưu trữ |
| Page unpublished giữ **5 ngày** | page bị unpublish thì data bay sau 5 ngày — **sync ngay khi phát hiện qua Integrity API** |
| **Phần lớn metric update 1 lần / 24h** | poll nhiều lần trong ngày là vô nghĩa + đốt rate limit. Metric có dấu `*` thì refresh vài lần/ngày |
| Metric nhân khẩu học cần **≥ 100 người** trong tập dữ liệu | page nhỏ trả rỗng, không phải lỗi |
| `_unique` là số **xấp xỉ** | đừng đối chiếu chính xác với GA4, sẽ không khớp |
| Gọi không truyền `metric` | error **3001** subcode **1504028** |

**Permission cần:** `pages_read_engagement` + `read_insights`, và user phải có task **ANALYZE** trên page.

**Param đầy đủ:** `metric`, `period` (`day`/`week`/`days_28`/`month`/`lifetime`/**`total_over_range`**), `date_preset`, `since`, `until`, `breakdown`, `show_description_from_api_doc`.
→ `period=total_over_range` rất tiện khi chỉ cần 1 con số tổng cho khoảng ngày, không cần chuỗi theo ngày.

#### Gọi hiệu quả cho NHIỀU page — 3 kỹ thuật

**1. Multi-object read: nhiều page trong 1 request**
```bash
GET /v27.0/?ids={PAGE1},{PAGE2},{PAGE3}&fields=name,followers_count,fan_count,is_published
```
*(Cần tự verify số id tối đa cho mỗi call.)*

**2. Field expansion: page + post + engagement + insights trong 1 call**
```bash
GET /v27.0/{PAGE_ID}?fields=name,followers_count,fan_count,
    posts.limit(10){
       message,created_time,permalink_url,
       reactions.summary(total_count).limit(0),
       comments.summary(total_count).limit(0),
       shares,
       insights.metric(post_media_view,post_clicks,post_total_media_view_unique)
    }
```
→ thay vì 1 + 10 + 10 = 21 request, còn **1 request**.

**3. Batch API: tối đa 50 request / 1 HTTP call**
Dùng cho việc chạy toàn bộ page trong cron sync đêm.

> Kết hợp cả 3 là cách duy nhất sync được hàng trăm page mà không ăn rate limit. Bản gốc gọi tuần tự từng page một.

#### Đếm engagement KHÔNG cần quyền insights

Reaction/comment/share công khai lấy được qua field expansion trên post node, không cần `read_insights`:
```
reactions.summary(total_count).limit(0)              → tổng reaction
reactions.type(LOVE).limit(0).summary(total_count)   → riêng 1 loại reaction
comments.summary(true)                                → tổng comment
likes.summary(total_count).limit(0)                   → tổng like
```
⚠️ `comments.summary.total_count` **đổi theo filter**: `filter=stream` đếm cả reply, `filter=toplevel` chỉ đếm comment gốc. Chọn sai là lệch số.
⚠️ Field `shares` trên post node: research **không xác nhận được** từ doc official → test thực tế trước khi dựa vào.

**Quan trọng:** cách này vẫn cần role trên page (hoặc PPCA cho page công khai). Nhưng nó cho phép lấy engagement **mà không cần task ANALYZE** và **không bị giới hạn 100 likes** — hữu ích cho page mới.

#### ❌ Thứ KHÔNG lấy được bằng API

| Muốn | Thực tế |
|---|---|
| Views/reach của page **không có role** | **Không.** Insights luôn cần role + task ANALYZE. PPCA chỉ cho public post + engagement, **không có insights** |
| Trạng thái "Mất đề xuất / Kém tương tác" | Không có API (xem §5B.2) |
| Pageview của **website** | Không phải việc của FB — cái đó là GA4 (Module 10) |
| Lịch sử post quá ~600 bài/năm | `/{page-id}/feed` giới hạn ~600 ranked posts/năm |

→ Muốn so sánh với page đối thủ: chỉ được public engagement (like/comment/share) qua PPCA, **không bao giờ có reach/views/clicks của họ**. Đây là giới hạn cứng, không có cách lách hợp pháp.

---

### 5B.11 🔍 Đọc data page KHÔNG cần account — có những đường nào

> Câu hỏi: lấy số liệu page kiểu "search", không cần acc nào cả, được không?

#### ✅ Có 1 đường official: App Access Token

```
App Access Token = {APP_ID}|{APP_SECRET}
```
Không cần user nào đăng nhập, không cần acc nuôi. Doc Page node nói rõ:

> *"Published, unrestricted Pages need an **App** or User access token plus **PPCA or PPMA**..."*

**Nhưng** ở **live mode** vẫn phải có 1 trong 2 feature dưới, và cả hai đều cần **App Review + Business Verification**:

| | **PPMA** (Page Public Metadata Access) | **PPCA** (Page Public Content Access) |
|---|---|---|
| Mở được gì | **Pages Search API** + public data của page mà app không có `pages_read_engagement` | public **posts** + engagement của page |
| Use case Meta cho phép | *"analyze engagement with public Pages by viewing **Like and follower counts**, or aggregate public-facing **About Page** information **across multiple pages**"* | *"analyze and/or display **posts and engagement** on Pages"* |
| Đọc được Post? | ❌ **KHÔNG** — chỉ metadata | ✅ có |
| Review | App Review + Business Verification | App Review + Business Verification (+ có thể phải ký contract) |
| Dev mode | chỉ page mà admin page đó có role trên app | chỉ page mà admin page đó có role trên app |

> ⚠️ **PPMA bị PPCA "superseded"** — doc Meta ghi rõ: nếu submission có PPCA thì **không được xin PPMA**. Phải chọn 1.
>
> **Khuyến nghị: xin PPCA luôn, đừng xin PPMA.** Doc PPCA ghi nó cũng mở *"Access to the Pages Search API"* + *"reading public data for Pages where your app lacks `pages_read_engagement`"* — tức PPCA là **superset** của PPMA, chỉ thêm `/page/feed`, `/page-post`, `/page-post/comments`. Xin PPMA cho "nhẹ" rồi sau cần post → phải review lại từ đầu, mà lúc đó PPMA đang có cũng không giúp gì.

⚠️ App token **tuyệt đối không để ở client-side** — nó tương đương app secret.

#### ❌ Meta Content Library — tốt nhưng không dùng được cho thương mại

Đây là thứ thay CrowdTangle (CrowdTangle đã đóng 08/2024).

| | |
|---|---|
| Cho gì | public posts, pages, groups, events, creator profiles + **granular engagement metrics** |
| **Điều kiện** | **chỉ academic institution hoặc tổ chức not-for-profit làm nghiên cứu khoa học/public-interest.** Commercial bị **loại thẳng** |
| Xét duyệt | qua **CASD** (Pháp) / **ICPSR** (Mỹ); Meta xử lý qua Research Tools Manager từ 08/12/2025 |
| Giới hạn | **500.000 content items / 7 ngày rolling** (tính cả query trên UI lẫn API) |
| Chí tử | **data phải nằm trong môi trường research được approve, CẤM tải về local** |

→ **Loại.** Mô hình thương mại không đủ điều kiện, và dù có thì cũng không mang data ra ngoài được.

*(Có nguồn third-party nói CASD trên thực tế gần như chỉ EU — không verify được.)*

#### ❌ Meta Ad Library API

Chỉ cover ads thuộc một số category nhất định (political / social issues). **Không phải** đường lấy public post nói chung.

#### ⚠️ Third-party scraper / data API

Có vendor bán sẵn: Apify actor loại "no login / cookieless", ScrapeCreators, Bright Data, data365, socialcrawl...

| Mặt | Thực tế |
|---|---|
| Trả về | follower count, category, contact info; một số bán cả post + engagement |
| "Không cần account"? | **Nửa đúng** — không cần acc FB, nhưng cần **API key của vendor** → chỉ là chuyển rủi ro sang họ |
| Pháp lý | **vi phạm ToS của Meta** |
| Độ tin cậy | thông tin chủ yếu là **marketing của chính vendor**, research không kiểm chứng được coverage thật |
| Độ bền | dễ vỡ khi FB đổi layout / siết login wall |

→ Nếu dùng thì coi là **nguồn phụ, có thể chết bất cứ lúc nào**. Đừng để chức năng cốt lõi của hệ thống phụ thuộc vào nó. Và đừng build lại từ đầu — tự scrape thì tốn công bảo trì liên tục mà rủi ro y như vậy.

#### Thứ public thật, không cần gì cả

- **Trang Page Transparency** công khai: ngày tạo page, lịch sử đổi tên, quốc gia của admin
- **OG meta tags** của URL page

→ Thông tin rất mỏng, **không có số liệu hiệu suất**. Dùng để verify page thật/giả thì được.

### 🔴 Kết luận — bảng quyết định

| Muốn lấy | Không cần account? | Đường đi |
|---|---|---|
| Follower/like count nhiều page + **search page** | ✅ | App token + **PPMA** |
| Public **posts + engagement** (like/comment/share) | ✅ | App token + **PPCA** |
| Ngày tạo page, đổi tên, quốc gia admin | ✅ | Page Transparency (public) |
| **Views / Reach / Impressions / Clicks** | ❌ **KHÔNG BAO GIỜ** | bắt buộc **Page token + role + task ANALYZE** |
| Page bị restrict / violation | ❌ | bắt buộc role (Integrity API) |
| Doanh thu, monetization | ❌ | bắt buộc role |

> ### Điểm cốt tử
> **Views/reach/clicks là insights, và insights LUÔN cần role trên page.** Không có account = không bao giờ có số liệu hiệu suất. PPCA cũng không cho. Content Library cũng không cho (nó cho engagement công khai, không phải reach).
>
> Nghĩa là: **page của mình thì đo được đầy đủ; page người khác thì mãi mãi chỉ thấy like/comment/share công khai.** Đây là giới hạn cứng của platform, không có cách lách hợp pháp.

### Áp vào DashPage

| Loại page | Cách làm |
|---|---|
| **Page mình cầm / trong BM** | §5B.0 Đường 1–2 → harvest token → **full insights** (§5B.10). Đây là 95% nhu cầu |
| **Page đối thủ (Module 14 Spy Ideas)** | PPCA nếu chịu review, không thì **nhập tay** — đúng như bản gốc đang làm. Fallback *"Không thể tự động lấy dữ liệu... Vui lòng nhập tay!"* của họ là hợp lý, không phải làm lười |
| **Chỉ cần đếm follower nhiều page** | PPMA, review nhẹ hơn PPCA — nhưng **không đọc được post** |

**Khuyến nghị:** đừng đầu tư vào hướng "không cần account". Nó cho rất ít data (không có reach/click/views) mà vẫn phải qua App Review + Business Verification. Dồn sức vào §5B.0 (harvest token nhiều acc) thì được **full insights** cho toàn bộ page mình quản — đó mới là nơi có số liệu thật để ra quyết định.

---

---

### 5B.12 Research vòng 2 — 4 phát hiện bổ sung

#### A. Pages Search API — đây chính là "check kiểu search không cần account"

```bash
GET https://graph.facebook.com/pages/search
    ?q={KEYWORD}
    &fields=id,name,link,location,verification_status,is_unclaimed
    &access_token={APP_TOKEN}
```

**Token theo tình huống** (doc ghi rõ 3 trường hợp):
| Tình huống | Token cần |
|---|---|
| user đã đăng nhập | user token **+ app secret** |
| **logged-out, lấy public info** | **App token + PPMA** |
| **logged-out, competitive analysis** | **App token + PPCA** |

**Field trả về — rất mỏng, phải biết trước:**
`id` · `name` · `link` · `location{city,country,latitude,longitude,state,street,zip}` · `is_eligible_for_branded_content` · `is_unclaimed` · `verification_status` (chỉ `blue_verified` | `not_verified`)

> ⚠️ **`fan_count` / `followers_count` KHÔNG có trong field list của search.** Search chỉ dùng để **tìm ra `page_id`**. Có id rồi mới gọi Page node riêng để lấy số:
> ```bash
> GET /{PAGE_ID}?fields=name,fan_count,followers_count,is_published,verification_status
> ```
> PPMA cho phép đọc 2 counter này — doc PPMA nói rõ *"viewing Like and follower counts"*.

**Hạn chế:**
- không trả profile picture (phải dùng Page picture reference riêng)
- **alias-based search không được support tốt → page ít follower có thể tìm không ra**
- `/search?type=place` **deprecated** từ v8.0, áp dụng mọi version từ 02/11/2020

→ **Kiến trúc đúng:** `pages/search` để **discover** → Page node để **lấy số** → (nếu có PPCA) posts để lấy engagement.

---

#### B. 🔥 Instagram Business Discovery — đọc metric của account NGƯỜI KHÁC, official

Đây là thứ **Facebook không có mà Instagram có**. Nếu mô hình có nhánh IG thì đây là lợi thế lớn.

```bash
# Follower + số bài của account đối thủ
GET /{IG_USER_ID}?fields=business_discovery.username({TARGET}){followers_count,media_count}

# Metric từng bài của họ
GET /{IG_USER_ID}?fields=business_discovery.username({TARGET}){media{comments_count,like_count,view_count}}
```

Doc cập nhật **12/08/2026** → còn sống.

**Đọc được:** `followers_count`, `media_count`, `id`, và **per-media**: `like_count`, `comments_count`, **`view_count`**

> ### `view_count` là thứ quý nhất của cả research này
> **View của Reels của account người khác** — Facebook không bao giờ cho thứ tương đương. Ở FB, reach/views của page khác là bất khả thi (§5B.11). Ở IG thì **Meta cho công khai**.

**Yêu cầu:**
- Target phải là **Business hoặc Creator account** (personal account không đọc được)
- Permissions: `instagram_basic` + `instagram_manage_insights` + `pages_read_engagement`
- Nếu user nhận Page role **qua Business Manager** → thêm `ads_management` **hoặc** `ads_read`
- Chạy với account không phải của mình cần **Advanced Access** → App Review + Business Verification

**Không đọc được:** account **age-gated**; danh sách follower/following; `follows_count`; `media_url` bị ẩn với video có nhạc bản quyền, media bị flag copyright, hoặc reel mà chủ tắt download. Không hỗ trợ create/update/delete.

> ⚠️ **Pagination của `/media` chỉ trả `before`/`after`, KHÔNG có `next`/`previous`** → phải tự build query string phân trang, không copy-paste URL như các edge khác.

→ **Hệ quả cho Module 14 Spy Ideas:** nếu có nhánh IG, spy đối thủ trên IG **mạnh hơn FB rất nhiều** (có cả view count). Nên ưu tiên hướng IG.

---

#### C. Meta Ad Library API — gần như vô dụng cho mô hình này

```bash
GET /ads_archive?ad_reached_countries={COUNTRY}&search_terms=... | search_page_ids=...
# tối thiểu phải có ad_reached_countries + (search_terms HOẶC search_page_ids)
```

**Lý do loại:**
- **Coverage gần như chỉ political / social-issue ads** (+ Housing/Employment/Credit ở US). **Commercial ads ngoài EU phần lớn KHÔNG có trong đó** → content farm thương mại gần như không tìm thấy gì
- Cần identity confirmation: government ID, 2FA, một số nước còn gửi mã qua thư
- Trả text + metadata; creative (ảnh/video) phải lấy qua **snapshot URL**
- Retention 7 năm
- Rate limit: 1 nguồn nói ~200 call/giờ/app, nguồn khác nói Meta không công bố số

> ⚠️ **Toàn bộ thông tin mục C lấy từ third-party blog, các nguồn chỏi nhau về việc có cần App Review hay không.** Không verify được từ doc official của Meta. Nếu định dùng thì phải tự kiểm tra lại.

---

#### D. 💡 Kỹ thuật quan trọng nhất cả vòng research: tự dựng time-series từ counter công khai

Meta **không cho** reach/views của page khác. **Nhưng** `fan_count` và `followers_count` là **field của Page node, không phải insights** → PPMA đọc được. Nghĩa là:

```
Poll GET /{page_id}?fields=fan_count,followers_count  →  hằng ngày
   → lưu snapshot vào DB của mình
   → sau 30 ngày: có đồ thị tăng trưởng follower của BẤT KỲ page công khai
```

Tương tự ở **cấp post** (cần PPCA):
```
Poll reactions.summary(total_count) + comments.summary(true)  →  mỗi 1-3 giờ
   → có TỐC ĐỘ tăng tương tác = tín hiệu viral sớm
   → bài nào tăng 5k reaction trong 2 giờ thì biết ngay, không cần đợi ai báo
```

> ### Đây chính là cách mọi tool social listening hoạt động
> Meta không cho data **lịch sử**, nhưng không cấm bạn **tự ghi lại theo thời gian**.
>
> **Và dữ liệu không poll được hồi tố.** Bắt đầu poll sớm ngày nào thì có lịch sử dài ngày đó. Sau 1–2 tháng là có lợi thế dữ liệu mà không mua được bằng tiền — vì không ai bán lịch sử của đúng tập page mình quan tâm.

**Áp vào Module 14 Spy Ideas — thêm 2 bảng:**
```sql
spy_page_snapshots(id, page_id, snapshot_date,
      followers_count, fan_count, is_published, verification_status,
      UNIQUE(page_id, snapshot_date))

spy_post_snapshots(id, spy_idea_id FK, checked_at,
      reactions_total, comments_total, shares_total)
      -- poll mỗi 1-3h trong 48h đầu sau khi bài được phát hiện,
      -- sau đó giãn ra 1 lần/ngày
```
Từ `spy_post_snapshots` tính được `velocity = Δreactions / Δt` → **xếp hạng bài theo tốc độ viral thay vì theo tổng tương tác**. Bài 10k reaction trong 1 ngày đáng clone hơn bài 50k reaction trong 3 tháng — hiện tại bản gốc không phân biệt được hai loại này.

---

#### Việc cần làm — bổ sung vào §5B.9

| Ưu tiên | Việc |
|---|---|
| **P0** | **Script probe metric** → biết chính xác metric nào còn sống, chạy lại sau mỗi đợt deprecate |
| **P1** | **Snapshot time-series** (§5B.12 D) — bắt đầu poll càng sớm càng tốt, data không hồi tố được |
| **P2** | `pages/search` + Page node với App token + PPMA — discover page, đọc follower count |
| **P2** | **IG Business Discovery** nếu có nhánh Instagram — đọc được cả `view_count` của đối thủ |
| **—** | ~~Meta Ad Library~~ — loại, coverage không phù hợp |
| **P0** | Chunk `since`/`until` theo **90 ngày**, sync vào DB mình (data chỉ giữ 2 năm) |
| **P1** | Sync `post_clicks_by_type` → dựng phễu **view → click → GA4 session**, tính CTR + tỷ lệ rơi |
| **P1** | Field expansion + batch cho cron sync nhiều page |
| **P1** | Adapter layer tên metric (map cũ→mới ở 1 chỗ duy nhất) |
| **P2** | Engagement qua `reactions.summary` cho page < 100 likes (chưa có insights) |
| **P2** | Metric monetization nếu có bật in-stream ads |
| **P3** | `post_video_retention_graph` cho Module 9 Auto Video — biết người xem rơi ở giây nào |

---

### 5B.13 ✅ Điều kiện cần — checklist thật trước khi code

Chia theo 4 tầng. Mỗi tầng mở thêm data nhưng tốn thêm giấy tờ + thời gian chờ. **Tầng càng cao càng phải làm sớm vì phải chờ Meta.**

#### Tầng 0 — Page của mình, team ≤ 50 acc → **không cần giấy tờ gì**

Cơ chế không phải "Development mode" mà là **Standard Access**. Doc Access Levels ghi rõ:

> *"Business, Consumer, and Gaming apps **are automatically approved for Standard Access** for all permissions and features available to their app type."*
> *"Permissions with Standard Access can only be requested from app users **who have a role on the requesting app**."*
> *"Features with Standard Access are only active for app users who have a role on the app."*

→ Nghĩa là: **mọi acc có role trên app đều grant được full permission, không cần review gì.** Giới hạn duy nhất là "phải có role trên app".

| Cần | Chi tiết |
|---|---|
| Facebook Developer account | 1 acc cá nhân bật dev, free |
| 1 Meta App | type **Business** → auto có Standard Access |
| Add từng acc nuôi làm **Tester** | Dashboard → App Roles → Testers. Acc đó bấm accept |

- ❌ **Không** cần Business Verification
- ❌ **Không** cần App Review
- ❌ **Không** cần giấy phép kinh doanh
- ⏱ **1 ngày** là chạy được

**Trần số acc** (doc App Roles):

| Tình trạng app | Trần |
|---|---|
| **Chưa link** Business Portfolio | *"Most apps, not linked, can have up to **50 testers**"* |
| **Đã link BM + BM đã Business Verification** | *"up to a combined total of **500** analytics users and testers"* |
| Administrators | *"up to **500** administrators"* |

> ⚠️ Lên 500 acc **bắt buộc BM đã verify** → quay về tầng 1. Không có đường 500 acc mà không giấy tờ.

- ⚠️ Standard Access **không quản được page không thuộc role-holder** → Module 14 (spy page người khác) **không chạy ở tầng này**, vì PPCA là feature, mà feature ở Standard Access chỉ active cho page mà admin page đó có role trên app
- ⚠️ Data tạo trong Development mode sẽ **hiện ra cho mọi app user** khi chuyển sang Live — đừng test bằng page thật đang chạy tiền
- ⚠️ **Cần probe xác nhận**: doc Access Levels không nói rõ Standard Access có hoạt động ở **Live mode** hay không (nó chỉ nói về role, không nói về mode). Trước khi chuyển Live phải test lại 1 page thật.

> **→ Phase 1–3 của roadmap nằm hết trong tầng này.** Code được ngay hôm nay, không chờ ai duyệt.

#### 🔑 Không có giấy phép kinh doanh thì xin quyền bằng cách nào — 4 cách

Điểm then chốt: **Business Verification gắn vào Business Portfolio, KHÔNG gắn vào app.** Doc Meta:

> *"Apps that request advanced access for permissions must be **connected to a Business** that has completed Business Verification."*
> Nối app vào một Business **đã verify** → *"completes the connection process and there's nothing else you have to do."*
> Nối vào Business **chưa verify** → *"you must complete the verification process in the Business Manager."*

| # | Đường | Cần gì từ mình | Đánh giá |
|---|---|---|---|
| **1** | **Link app vào BM đã verify của công ty** — App Dashboard → Settings → Basic → Verification → chọn BM đó | **role Admin trên BM đó** (không cần giấy tờ nào từ mình) | ⭐ **Tốt nhất.** Công ty đang chạy Ads thì BM gần như chắc chắn đã verify rồi. Xin admin 5 phút là xong |
| **2** | Tự đăng ký kinh doanh rồi verify BM của mình | Giấy ĐKDN / hộ kinh doanh | Khả thi, rẻ. ⚠️ **Chưa xác nhận** Meta có nhận *Giấy chứng nhận đăng ký hộ kinh doanh* VN hay không — Meta chỉ nói cần *government-issued document showing legal business name and address, có signature/seal/government authentication*. Phải check Business Help Center chọn Vietnam, hoặc hỏi Security Center trước khi tốn tiền |
| **3** | **Không xin gì — thiết kế hệ thống chạy ở Standard Access** | không gì | Đủ cho ≤50 acc. Mất Module 14 spy + trần 50 acc. **Phase 1–3 không bị ảnh hưởng gì** |
| **4** | **System User + BM chưa verify** (chi tiết ngay dưới) | không gì | ⭐ **Phá được trần 50 acc.** Vẫn không spy được page người khác |

**Giấy tờ Meta KHÔNG nhận** (để khỏi tốn công nộp): hóa đơn, Purchase Order, đơn tự khai của công ty, tờ khai thuế tự nộp, ảnh in website, giấy hết hạn, giấy không có dấu/chữ ký cơ quan.

> ❌ **Đừng** tách thành nhiều app × 50 tester để lách trần. Về mặt kỹ thuật chạy được, nhưng đó là lách giới hạn nền tảng → rủi ro app bị restrict, mà mất app là mất toàn bộ token của tất cả page đang gắn vào app đó. Không đáng.

#### ⭐ Cách 4 — **System User**: phá trần 50 acc mà KHÔNG cần verify

Đây là đường tốt nhất khi không có giấy tờ, và nó **bỏ hẳn cơ chế tester**.

Doc System Users:

> *"Ứng dụng phải thuộc cùng một doanh nghiệp"* — app phải cùng BM với system user
> App cần *"có quyền truy cập tiêu chuẩn trên API Marketing"* — **Standard Access là đủ**
> *"Employee system users must be granted access to individual assets that are **owned by, or shared with**, your business portfolio."*
> *"If your app will only need access to a few assets that you own, an **employee system user should be sufficient**."*

**Vì sao nó phá được trần 50:**

Trần 50 là trần **tester** — tức trần số **acc người** có role trên app. System user không phải người, nó là entity của BM. Chuyển sang mô hình này thì:

```
Mô hình cũ (tester):   mỗi acc nuôi PHẢI là tester trên app  → trần 50 ACC
Mô hình mới (SU):      page được share vào BM → SU đọc page  → KHÔNG đụng trần tester
                       acc nuôi không cần role gì trên app
```

| Việc | Chi tiết |
|---|---|
| Tạo Business Portfolio | business.facebook.com — **không cần verify để tạo** |
| Link app vào BM đó | App Dashboard → Settings → Basic |
| Tạo **Employee System User** | BM → Business Settings → Users → System Users |
| Acc nuôi add page vào BM | acc nuôi đang là admin page → claim / share page vào BM |
| Assign page cho System User | Business Settings → chọn SU → Add Assets → Pages → chọn quyền |
| Generate SU token | chọn app + scope → `pages_show_list`, `pages_read_engagement`, `read_insights`, `pages_manage_posts` |

**Trần System User theo access level** (doc System Users):

| Access level | System user | Admin system user |
|---|---|---|
| **Standard** | **1** | 1 |
| Advanced | 10 | 1 |

> 1 system user là **đủ** — một SU giữ được rất nhiều page, trần nằm ở **số page trong BM**, không nằm ở số SU.

**Được gì so với cách tester:**

| | Tester | System User |
|---|---|---|
| Trần acc nuôi | **50** | không áp dụng |
| Acc nuôi phải accept invite app | ✅ phải | ❌ không cần |
| Acc nuôi rời team / mất acc | **mất token page đó** | page vẫn trong BM, **token vẫn chạy** |
| Token hết hạn | page token phải refresh theo user token | SU token **không hết hạn** |
| Cần giấy tờ | không | không |

> ⭐ Cái gạch thứ 3 là giá trị lớn nhất: **page nằm trong BM thì acc nuôi biến mất cũng không mất page.** Mô hình tester gắn page vào acc cá nhân — acc checkpoint là mất sạch.

> ✅ **Đã xác nhận ở §5B.14 A** — doc Access Tokens nói rõ Standard Access đủ và SU token không hết hạn. Vẫn **probe 1 ngày theo script §5B.14 F** trước khi bet kiến trúc.
>
> ⚠️ Lưu ý cũ (đã giải quyết): Doc System Users có một câu dịch mơ hồ: app *"phải qua app review"* và business verification *"nếu có"* (`if applicable`) — không rõ nó áp cho mọi trường hợp hay chỉ cho Advanced. Test thật: tạo BM mới chưa verify → tạo SU → assign 1 page → generate token → gọi `GET /{page_id}/insights`. Chạy được là xác nhận, không chạy thì quay về cách 1–3.

> ⚠️ Vẫn **không** spy được page người khác — PPCA/Advanced vẫn cần Business Verification. Cách 4 giải quyết **quy mô**, không giải quyết **phạm vi**.

#### 📐 Khoan đã — trần 50 có khi không phải vấn đề

Trần 50 là **50 ACC**, không phải 50 PAGE. Một acc nuôi giữ được hàng chục page:

```
50 acc × 20 page/acc  = 1.000 page   ← vẫn ở tầng 0, không giấy tờ
50 acc × 50 page/acc  = 2.500 page
```

→ Trước khi đi lo giấy tờ, tính thật: **bro có bao nhiêu ACC nuôi**, không phải bao nhiêu page. Dưới 50 acc thì tầng 0 đã đủ, không cần làm gì cả.

#### ❌ Cách chợ đen — nói rõ để biết mà tránh

Thị trường MMO VN có bán/thuê **BM đã verify**. Về kỹ thuật thì chạy, nhưng:

- Vi phạm điều khoản Meta (giao dịch tài sản nền tảng) → BM bị disable là **mất toàn bộ page đã claim vào đó**, không phải chỉ mất BM
- Người bán vẫn giữ được đường lấy lại BM (họ là người verify) → page trong BM là của họ về mặt pháp lý nền tảng
- Nếu hệ thống này là tài sản công ty thì rủi ro không nằm ở bro mà nằm ở toàn bộ page team đang chạy

**Đi cách 4 trước.** Nó miễn phí, hợp lệ, và giải quyết đúng vấn đề quy mô mà chợ đen đang giải.

#### Tầng 1 — Page của mình, production (> 50 acc / app Live)

Thêm vào tầng 0:

| Cần | Chi tiết | Khó ở đâu |
|---|---|---|
| **Business Portfolio** (BM) | tạo tại business.facebook.com | nên tạo sớm — một số guide nói BM phải có tuổi vài tuần mới hiện nút Start Verification |
| **Business Verification** | BM → Security Center → Start verification | **bắt buộc cho mọi Advanced Access** |
| Giấy chứng nhận ĐKDN | PDF/JPEG, < 5MB | **tên trên giấy phải khớp CHÍNH XÁC tên trong BM** — đây là lý do reject số 1 |
| Địa chỉ đầy đủ khớp giấy tờ | không được thiếu/sai | lý do reject số 2 |
| Email tên miền công ty | không dùng gmail | |
| **Domain đã verify** trong BM | DNS TXT / meta tag | một số guide nói phải verify domain trước mới verify được business |
| Privacy Policy URL + Terms URL | HTTPS, public | phải thật, Meta có đọc |
| Data Deletion callback | endpoint HTTPS | |
| App icon 1024×1024 | | |
| **Screencast demo** từng permission | quay màn hình luồng dùng thật | reviewer xem video này để duyệt |
| **App Review** cho từng permission | `pages_show_list`, `pages_read_engagement`, `read_insights`, `pages_manage_metadata`, `pages_manage_posts` | submit theo feature, không phải 1 cục |
| App chuyển **Live mode** | | |

⏱ **Business Verification 2–10 ngày làm việc** (có case community báo treo 10+ ngày, và **BV chưa xong là không submit được App Review**) → **App Review 2–7 ngày/lần submit**, reject 1–2 lần là bình thường.
**Tổng thực tế: 2–4 tuần.**

#### Tầng 2 — Đọc page NGƯỜI KHÁC → thêm **PPCA**

Thêm vào tầng 1:

| Cần | Chi tiết |
|---|---|
| **App Review cho PPCA** | Page Public Content Access |
| Business Verification | đã có từ tầng 1 |
| Có thể phải **ký thêm contract** | doc ghi *"You may also need to sign additional contracts"* |
| Justification use case rõ | Meta chỉ cho phép *"analyzing and/or displaying posts and engagement on Pages"* — viết đúng câu này |

⚠️ **Hai cái bẫy phải biết trước:**

1. **Trước khi được duyệt**, app chỉ đọc được page mà **admin của page đó cũng có role admin/developer/tester trên app mình**. → Nghĩa là **không thể test PPCA trên page người khác trước khi được duyệt**. Phải demo bằng page mình.
2. Doc ghi: *"Once you set your app to live mode, it will not be able to see any Page public content without this feature."* → App Live mà **chưa có PPCA là mất luôn quyền đọc public content**, kể cả thứ dev mode đang đọc được. Đừng chuyển Live trước khi PPCA xong.

#### Tầng 3 — IG `view_count` của account khác → **IG Business Discovery**

| Cần | Chi tiết |
|---|---|
| 1 **IG Business hoặc Creator account** | link với 1 FB Page mình quản |
| Advanced Access: `instagram_basic` | App Review |
| Advanced Access: `instagram_manage_insights` | App Review |
| `pages_read_engagement` | đã có từ tầng 1 |
| `ads_management` **hoặc** `ads_read` | **chỉ khi** role trên Page đến từ Business Manager |
| Business Verification | đã có từ tầng 1 |

#### Không cần giấy tờ gì cả

| Việc | Vì sao free |
|---|---|
| **Snapshot time-series page mình** (§5B.12 D) | chỉ cần token page mình → tầng 0 |
| **GA4 Data API** (Module 10) | Google, không liên quan Meta |
| **Website vệ tinh + domain bọc** (Module 6) | tự host |
| **CMS / AI Writer / KPI / Lương** (Module 7, 8, 12, 13) | không gọi Meta |

#### Thứ tự nên làm

```
Ngày 1      : tạo App + add tester           → code tầng 0, chạy thật
Ngày 1 (//) : tạo BM + nộp Business Verification   ← NỘP SỚM NHẤT, vì chờ lâu nhất
Tuần 1–6    : build Module 1–8 + 10–13 (không cần Meta duyệt gì)
BV xong     : submit App Review tầng 1
Tầng 1 xong : submit PPCA (tầng 2) + IG (tầng 3) nếu cần Module 14 spy
```

> ⚠️ **Sai lầm chí tử**: để Business Verification đến cuối mới nộp. Nó là đường tới hạn (critical path) duy nhất mình không kiểm soát được, mà toàn bộ tầng 1–3 phụ thuộc nó. **Nộp ngày đầu tiên.**

---

Bổ sung nguồn cho §5B.0: [On Behalf Of / Partner access](https://developers.facebook.com/docs/business-management-apis/business-manager/guides/on-behalf-of/) · [Add System Users to Your Business Portfolio](https://www.facebook.com/business/help/503306463479099) · [Page Public Content Access](https://developers.secure.facebook.com/documentation/development/features-reference/page-public-content-access) · [Business Manager best practices](https://developers.facebook.com/docs/business-management-apis/business-manager/best-practices)

Nguồn cho §5B.11–5B.12: [Page Public Metadata Access](https://developers.facebook.com/docs/features-reference/page-public-metadata-access/) · [Search for a Page](https://developers.facebook.com/documentation/pages-api/search-pages.md) · [IG User Business Discovery](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/business_discovery) · [Meta Content Library](https://transparency.meta.com/researchtools/meta-content-library/) · [Bellingcat MCL guide](https://bellingcat.gitbook.io/toolkit/more/all-tools/meta-content-library)

Nguồn cho §5B.13: [App Modes](https://developers.facebook.com/docs/development/build-and-test/app-modes) · [App Roles](https://developers.facebook.com/docs/development/build-and-test/app-roles) · [Access Levels](https://developers.facebook.com/documentation/development/graph-api/overview/access-levels) · [App Review submission guide](https://developers.facebook.com/documentation/resp-plat-initiatives/individual-processes/app-review/submission-guide) · [Business Verification](https://developers.facebook.com/docs/development/release/business-verification) · [Requiring business verification for advanced access](https://developers.facebook.com/blog/post/2023/02/01/developer-platform-requiring-business-verification-for-advanced-access/) · [System Users overview](https://developers.facebook.com/docs/business-management-apis/system-users/overview) · [Meta Verified for business](https://about.fb.com/news/2023/09/meta-verified-for-businesses/) (xác nhận: **không** bao gồm Business Verification cho developer — là 2 chương trình khác nhau). *Phần giấy tờ Business Verification lấy từ guide bên thứ ba (wati, 360dialog, myoperator) — Meta không công bố danh sách giấy tờ theo quốc gia ở doc công khai, phải check Business Help Center trước khi nộp.*

**Effort: +18 ngày** — `token_sources` + harvest layer **5 ngày** (§5B.0, làm trước tiên), insights sync layer + probe + phễu click **4 ngày** (§5B.10), Integrity API + webhook 3 ngày, token/rate-limit layer 2 ngày, adapter tên metric 1 ngày, **probe §5B.14 F + claim-queue có throttle + cron rotate token + permission heartbeat 3 ngày**. *Chưa tính thời gian chờ App Review + Business Verification nếu cần PPCA — cái đó tính theo tuần và không kiểm soát được.*

---

### 5B.14 Research vòng 3 — xác nhận Cách 4, và 3 cái bẫy mới phát hiện

#### A. ✅ Cách 4 được xác nhận — System User chạy ở Standard Access, token KHÔNG hết hạn

Doc Access Tokens:

> *"Apps with **Standard access** to the Marketing API receive long-lived tokens that **do not expire based on time**, though they are still subject to invalidation for other reasons. (...) This **also applies to access tokens for System Users** in Business Manager."*

Doc Install Apps & Generate Tokens — **endpoint thật**:

```http
# 1. Install app cho system user
POST https://graph.facebook.com/v{VER}/{SYSTEM_USER_ID}/applications
  business_app = {APP_ID}
  access_token = {BM_ADMIN_TOKEN hoặc ADMIN_SU_TOKEN}

# 2. Generate SU token
POST https://graph.facebook.com/v{VER}/{SYSTEM_USER_ID}/access_tokens
  business_app  = {APP_ID}
  scope         = pages_show_list,pages_read_engagement,read_insights,pages_manage_posts
  appsecret_proof = HMAC-SHA256(access_token, key=APP_SECRET)   # ← BẮT BUỘC
  access_token  = {CALLER_TOKEN}
  # set_token_expires_in_60_days  → BỎ TRỐNG = token vĩnh viễn
```

> *"The app needs **at least Standard access** to the Marketing API."* — không nhắc Business Verification.
> *"Omitting it or setting it to `false` produces a **non-expiring** token."*

**Nhưng doc lại khuyên ngược:**

> *"The article **recommends setting this to `true`** [expiring]. Omitting it or setting it to `false` (...) **causes an error for businesses that require expiring tokens**."*

→ Một số BM có policy bắt token phải hết hạn. Nếu gặp lỗi đó thì phải dùng token 60 ngày + vòng rotate:

```
refresh → deploy token mới → revoke token cũ
GET /oauth/access_token?grant_type=fb_exchange_token&client_id=&client_secret=
    &set_token_expires_in_60_days=true&fb_exchange_token={SU_TOKEN}
GET /oauth/revoke?client_id=&client_secret=&revoke_token={OLD}&access_token={CALLER}
```

→ **`token_sources` phải có cột `rotate_mode ENUM('never_expires','rotate_60d')` + cron rotate ngày 50.** Đừng giả định token vĩnh viễn.

#### B. 🔥 Bảng vòng đời token — sửa lại cho đúng

| Loại token | Hết hạn | Chết khi nào |
|---|---|---|
| User token (web login) | 1–2 giờ | — |
| **Long-lived user token** | **~60 ngày** | không gọi gì trong 60 ngày |
| **Page token** (từ long-lived user token) | **không có hạn cố định** | ⚠️ **admin đổi mật khẩu** · admin mất role page · admin bỏ quyền app · acc checkpoint |
| **System User token** (mặc định) | **không bao giờ** | chỉ khi revoke / SU bị xóa / app bị disable |
| SU token (`set_token_expires_in_60_days=true`) | 60 ngày từ lúc tạo/refresh | quá 60 ngày không refresh = mất, phải tạo lại |

> 🔥 Dòng Page token là **lý do thật** để đi Cách 4. **Acc nuôi đổi mật khẩu là page token chết.** Mà acc nuôi thì đổi mật khẩu liên tục (bị checkpoint, bị hack, nhân viên tự đổi). Mô hình tester = token chết thường xuyên mà không ai biết lý do.

**Thêm 2 cái ăn mòn âm thầm** (doc Auth vs Data):

> *"The expiration period for **data access is 90 days**, based on when the user was last active."* → hết data access thì user vẫn login được nhưng **app không đọc được data của họ**.
> *"If your app does **not use a permission for 90 days**, that permission **may expire**."*

→ Permission ít dùng (vd `read_insights` nếu cron sync chết 3 tháng) **tự rụng**. Cron sync phải đụng mọi permission đang xin ít nhất 1 lần/tháng, không chỉ để chạy việc mà để **giữ quyền**.
→ SU token **không nằm trong doc này** (nó không gắn vào "user last active") → khả năng cao miễn nhiễm, **nhưng chưa xác nhận** → thêm 1 dòng probe.

#### C. 🔥 Cơ chế claim page vào BM — và cái bẫy khóa BM

Endpoint thật (doc Asset Management / Pages):

```http
# Claim page làm page CỦA MÌNH (owned)
POST /v{VER}/{BUSINESS_ID}/owned_pages
  page_id      = {PAGE_ID}
  access_token = {ADMIN_SU_TOKEN hoặc BM_ADMIN_TOKEN}   # phải là admin token
→ access_status = CONFIRMED  nếu được duyệt ngay

# Xin quyền chạy ads hộ (agency, KHÔNG sở hữu)
POST /v{VER}/{BUSINESS_ID}/client_pages
  page_id = , permitted_tasks = , access_token =
```

**Quy tắc 7 ngày:**

> Người gọi đã là Page Admin / `MANAGER` của page **hơn 7 ngày** → BM sở hữu page **ngay lập tức**.
> Role được **7 ngày hoặc ít hơn** → *"chúng tôi sẽ không tự động phê duyệt yêu cầu API."*

→ Page mới tạo / page mới nhận quyền **phải chờ 7 ngày** mới claim được tự động. Luồng onboard page phải có hàng chờ `claim_eligible_at = assigned_at + 7 days`.

**Ba giới hạn cứng:**

| Giới hạn | Hệ quả |
|---|---|
| **1 page chỉ nằm trong 1 BM** | Page đã nằm trong BM người khác (page mua/thuê lại) → **không claim được**, chủ cũ phải nhả ra trước |
| **2 Business Portfolio / 1 profile cá nhân** | nguồn bên thứ ba, chưa xác nhận ở doc Meta |
| Agency access không reshare được | *"Agency không thể chia sẻ lại Trang với một Doanh nghiệp khác"* |

> ⚠️⚠️ **BẪY NGUY HIỂM NHẤT cả vòng research này** — doc Asset Management ghi:
>
> *"Nếu một doanh nghiệp nhận **quá nhiều yêu cầu truy cập Trang bị báo cáo là spam**, chúng tôi sẽ **khóa Trình quản lý kinh doanh**."*
>
> → Claim ồ ạt vài trăm page một lượt = **khóa BM**. Mà khóa BM lúc đó là mất **toàn bộ** page đã claim vào đó, không phải mất mỗi request.
>
> **Bắt buộc**: claim phải có **throttle + hàng đợi**, mỗi page cách nhau, ưu tiên claim bằng `owned_pages` (acc đã là admin > 7 ngày → auto CONFIRMED, **không sinh ra request cho người khác report**) thay vì `client_pages` (sinh request chờ người khác duyệt → mới là loại bị report spam).
>
> → Module 5 cần cột `fanpages.claim_status ENUM('not_claimed','queued','pending','confirmed','failed')` + cron claim **tối đa N page/ngày**, N cấu hình được, mặc định thấp.

#### D. ⚠️ Cái gate thứ 3 chưa ai nhắc — **Tech Provider**

Doc Pages API → Create an App:

> *"If your app must access **business data owned by other portfolios**, you must become a **Tech Provider**."* — và cái đó *"will require additional data questions and approval through App Review before publishing."*

→ Từ trước tới giờ plan chỉ đếm 2 gate: **Business Verification** và **App Review (PPCA)**. Thật ra có **3**:

| Gate | Khi nào bị chặn |
|---|---|
| Business Verification | mọi Advanced Access |
| App Review per-permission | từng permission dùng với người không có role trên app |
| **Tech Provider** | app chạm vào asset **thuộc BM của người khác** |

**Và đây lại là lý do nữa để đi Cách 4:** page **claim vào BM của mình** = asset *của mình* → **không kích hoạt Tech Provider**. Để page nằm rải ở BM của từng acc nuôi / BM người khác = asset *của portfolio khác* → **kích hoạt Tech Provider**, thêm 1 vòng review nữa.

#### E. ❌ Hai thứ đã kiểm tra và loại dứt khoát

| Thứ | Kết luận |
|---|---|
| **Meta Verified for Business** (~$27.99/tháng/page) | Gồm *business authentication + verified badge + impersonation protection + account support*. **KHÔNG** gồm Business Verification cho developer platform. Hai chương trình riêng. **Mua không giúp gì cho API.** |
| **Verify bằng CMND, không có giấy kinh doanh** | Nguồn đá nhau. Một consultant nói BM có option *sole proprietorship / not officially registered* và xác nhận qua phone/SMS/WhatsApp/domain thay vì email. Nhưng forum dev Meta có case nộp ID bị reject vì *"not a legal business"*, và Shopify community có case sole trader bị chặn vì không có CRN. **Miễn phí nên thử, đừng trông vào.** |

#### F. 📋 Script probe — chạy trước khi code, 1 ngày

Thứ tự đúng, dừng ở bước nào fail thì biết chính xác đụng trần nào:

```
P1  Tạo BM mới, KHÔNG verify
P2  Tạo app type Business → Settings → Basic → link vào BM đó
P3  Tạo Admin System User + 1 Employee System User
P4  POST /{SU_ID}/applications          → install app được không?
P5  POST /{SU_ID}/access_tokens (bỏ set_token_expires_in_60_days)
      → ra token không? hay báo lỗi "business requires expiring tokens"?
P6  GET /debug_token?input_token={SU_TOKEN}
      → expires_at == 0 ?   (0 = vĩnh viễn)
      → scopes có đủ pages_read_engagement, read_insights ?
P7  Acc nuôi (admin page > 7 ngày) → POST /{BM_ID}/owned_pages
      → access_status == CONFIRMED ?
P8  GET /{PAGE_ID}?fields=name,fan_count,followers_count       ← node field
P9  GET /{PAGE_ID}/insights?metric=page_views_total&period=day ← insights
P10 Lặp P7 với page mà acc mới nhận quyền < 7 ngày → PHẢI fail (xác nhận luật 7 ngày)
```

**P5, P6, P9 là 3 câu trả lời quyết định kiến trúc.** P9 chạy = Cách 4 xác nhận, toàn bộ Module 5 + 5B chạy không cần một tờ giấy nào.

#### G. Bổ sung data model từ vòng này

```sql
-- thêm vào token_sources (§5B.0)
ALTER TABLE token_sources ADD COLUMN
      rotate_mode   ENUM('never_expires','rotate_60d') DEFAULT 'never_expires',
      next_rotate_at TIMESTAMP NULL,        -- = created_at + 50 ngày nếu rotate_60d
      business_id    VARCHAR(32) NULL,      -- BM chứa system user này
      system_user_id VARCHAR(32) NULL,
      su_kind        ENUM('admin','employee') NULL;

-- thêm vào fanpages
ALTER TABLE fanpages ADD COLUMN
      owner_business_id  VARCHAR(32) NULL,   -- BM đang sở hữu page
      claim_status  ENUM('not_claimed','queued','pending','confirmed','failed')
                    DEFAULT 'not_claimed',
      claim_eligible_at TIMESTAMP NULL,      -- = ngày acc nhận role + 7 ngày
      claim_error       TEXT NULL;

-- cron giữ quyền khỏi rụng sau 90 ngày
permission_heartbeats(id, source_id FK, permission VARCHAR(64),
      last_used_at TIMESTAMP)     -- cron 1 lần/tháng gọi 1 endpoint cho mỗi permission
```

Nguồn vòng 3: [Access Tokens](https://developers.facebook.com/documentation/facebook-login/guides/access-tokens) · [System Users overview](https://developers.facebook.com/docs/business-management-apis/system-users/overview) · [Install Apps, Generate, Refresh, and Revoke Tokens](https://developers.facebook.com/docs/business-management-apis/system-users/install-apps-and-generate-tokens) · [Long-Lived Access Tokens](https://developers.facebook.com/docs/facebook-login/guides/access-tokens/get-long-lived) · [Authentication Versus Data Access](https://developers.facebook.com/docs/facebook-login/auth-vs-data/) · [BM Asset Management — Pages](https://developers.facebook.com/docs/marketing-api/business-manager/asset-management/pages) · [Pages API — Create an App](https://developers.facebook.com/docs/pages-api/create-an-app) · [App Roles](https://developers.facebook.com/docs/development/build-and-test/app-roles) · [Meta Verified for Business](https://about.fb.com/news/2023/09/meta-verified-for-businesses/)

*Chưa xác nhận ở doc Meta, cần probe hoặc check Business Help Center: trần số page trong 1 BM (nguồn bên thứ ba nói ~500 với BM đã verify — không tìm được số chính thức) · trần 2 Business Portfolio/profile · SU token có bị luật data access 90 ngày hay không · Meta có nhận Giấy chứng nhận đăng ký hộ kinh doanh VN hay không.*

---

## MODULE 6 — Websites vệ tinh + Domain bọc + Uptime

### Mục đích
Website là nơi hứng traffic từ Facebook và chạy ads. Domain bọc (cloak) là lớp trung gian để tránh Facebook chặn domain gốc. Uptime monitor để biết ngay khi web sập — web sập = mất tiền.

### Màn hình

**6.1 Danh sách Website Vệ Tinh**
Cột: `Domain | Chủ Đề | Geo/Lang | GA4 Property ID | WP API Key (masked) | Ads Website | Uptime | Fanpage liên kết | Thao tác`
Nút: `Thêm Website Vệ tinh`, mỗi dòng có `Ping` để test ngay.

Modal **Khai Báo Website / Chỉnh Sửa Website Vệ Tinh**:
- Domain
- Chủ đề (Niche), Quốc gia, Ngôn ngữ
- **Google Analytics 4 Property ID** — ghi rõ "(Bắt buộc để sync KPI)"
- **WordPress REST API key / Application Password** — "(Để đăng bài tự động)"
- **Tên miền hiển thị Ads (Ads Website)** — placeholder `e.g. yeuthucung-ads.com (Để trống nếu không có)`
- Uptime status
- Fanpage liên kết (multi-select)

**6.2 Danh Sách Domain Bọc**
Cột: `Domain Bọc (Vercel) | Website Gốc | Chủ đề (Niche) | Quốc gia | Ngôn ngữ | Sửa/Xóa`
Search: "Tìm domain bọc hoặc website gốc..."
Filter theo niche/country/lang. Empty: "Không tìm thấy domain bọc nào phù hợp với bộ lọc."

**6.3 Uptime Alerts**
Banner đỏ trên dashboard: "🚨 Cảnh báo khẩn cấp (Uptime Incident Detected)"
Bảng log: `Website | Trạng thái | Response time | Error | Thời gian`

### API
| Method | Endpoint |
|---|---|
| GET/POST | `/api/websites` |
| GET/PUT/DELETE | `/api/websites/{site_id}` |
| POST | `/api/websites/{site_id}/ping` |
| GET | `/api/websites/alerts/logs` |
| GET/POST | `/api/cloaked-domains` |
| PUT/DELETE | `/api/cloaked-domains/{domain_id}` |

### Business rule
- **Cron uptime** mỗi 5 phút: HTTP GET từng website có `uptime_monitoring_enabled`, timeout 10s.
  - 2 lần fail liên tiếp → `uptime_status = 'down'` + ghi `uptime_alerts` + **bắn Telegram ngay**
  - Về `up` → bắn Telegram "đã khôi phục" + lưu downtime duration
- Domain bọc **bắt buộc** gắn `website_id` — không có domain bọc mồ côi.
- Khi tạo bài, nếu chọn `cloaked_domain_id` thì link trong first comment dùng domain bọc, không dùng domain gốc.
- WP API key mã hóa at-rest.

### DoD
- [ ] Tắt 1 website test → trong 10 phút có Telegram alert + bản ghi `uptime_alerts`
- [ ] Nút Ping trả về response time thật
- [ ] Đăng bài có cloaked domain → link ra đúng domain bọc

**Effort: 4 ngày**

---

## MODULE 7 — CMS Bài viết (lõi của hệ thống)

### Mục đích
Soạn bài → duyệt → đăng đồng thời lên Fanpage Facebook và Website WordPress, kèm first comment chứa link có prefix `l.facebook.com` (kỹ thuật tránh FB hạ reach link ngoài).

### Màn hình

**7.1 Danh Sách Bài Viết (CMS Editor)**
- Search: "Tìm kiếm theo tiêu đề hoặc nội dung..."
- Filter thời gian: `Tất cả thời gian | Hôm nay | Hôm qua | Tuần này | Tháng này | Tùy chọn...` (Từ/Đến)
- Filter trạng thái: 5 badge
  | Status | Badge | Ý nghĩa |
  |---|---|---|
  | `draft` | Bản nháp | đang viết |
  | `pending` | Chờ duyệt | đã submit |
  | `approved` | Đã duyệt | được phép đăng |
  | `published` | Đã đăng | live trên FB/web |
  | `rejected` | Bị từ chối | kèm "Lý do: ..." |
- Trong khi AI viết: badge "🤖 Đang viết bài..." / "AI đang viết bài..."
- Content dài → `Xem thêm` / `Thu gọn`
- Nếu có video → "Đã có Video MP4 — Nhấn để xem hoặc tải video MP4"
- Phân trang: `Đầu | Trước | 1 2 3 | Sau | Cuối`, text "Hiển thị bài viết từ X đến Y trên tổng số N"

**Nút trên mỗi bài (theo status):**
| Nút | Điều kiện |
|---|---|
| `Gửi Duyệt` | status = draft |
| `Đăng ngay` | status = approved |
| `Đăng Fanpage` | status = approved |
| `Copy nội dung First Comment (Ghim đầu - Đã thêm l.facebook.com)` | luôn |
| `Tạo Video` / `Xem / Tạo lại Video AI` | luôn |
| `Sửa` / `Xóa` | author hoặc admin |

**7.2 Editor Viết bài mới**
- Tiêu đề (web) + **Tiêu đề fanpage** (riêng, hiện "📘 Tiêu đề fanpage: ...")
- Content (rich text / markdown)
- Ảnh thumbnail URL
- Fanpage mục tiêu (bắt buộc — "Vui lòng chọn Fanpage mục tiêu đăng bài.")
- Domain bọc (chọn từ cloaked_domains)
- `publish_type`: auto (qua API) | manual (đăng tay)
- Hẹn giờ `scheduled_at`
- **First comment**: text + link, có 2 nút
  - `+ Thêm l.facebook.com` → prefix `https://l.facebook.com/l.php?u=` vào link
  - `Copy nội dung First Comment hiện tại` → ✓ Đã copy
- Placeholder link: "Nhập link website (để trống sẽ tự động lấy link bài viết WordPress)..."

**7.3 Modal Đăng Bài Lên Fanpage Facebook**
- Chọn fanpage, ảnh, hẹn giờ, first comment
- Đăng → "Đăng bài lên Fanpage thành công." / có hẹn giờ → "Đã hẹn giờ đăng bài lên Fanpage thành công."

**7.4 Modal Xác Nhận Đăng Tay Lên Facebook** (publish_type = manual)
- Field "Đường dẫn bài viết Facebook đã đăng (Live Link)"
- Nút `Xác nhận đã đăng` → "Đã xác nhận đăng tay thành công."

**7.5 Màn hình Duyệt bài (manager/admin)**
- Nút `Phê duyệt & Xuất bản (Approve)` / `Từ chối bài viết (Reject)` (bắt buộc lý do)
- Reject → "Đã trả bài viết về nháp của nhân viên."

### Luồng nghiệp vụ
```
draft ──[Gửi Duyệt]──> pending ──[Approve]──> approved ──[Đăng]──> published
  ▲                       │
  └────[Reject + lý do]───┘  (status=rejected, reject_note, về nháp của NV)

Nếu user.requires_review == false:
draft ──[Gửi Duyệt]──> approved  (bỏ qua pending)
```

**Luồng đăng (publish):**
```
1. POST /api/posts/{id}/publish-facebook
2. Backend: acquire lock fanpage
3. Lấy token active của page (fallback nếu token lỗi)
4. Graph API POST /{page_id}/photos (có ảnh) hoặc /{page_id}/feed
   - có scheduled_at → thêm published=false + scheduled_publish_time
5. Lấy post_id FB trả về → tạo first comment:
   Graph API POST /{fb_post_id}/comments  message = first_comment_text + link
6. Ghi post_distributions(platform='facebook', external_link, status='success', api_response)
7. Nếu post có website: POST WordPress REST /wp-json/wp/v2/posts (Basic auth wp_api_key)
   → ghi post_distributions(platform='website')
8. posts.status = 'published'; release lock
9. Lỗi → status='failed', lưu nguyên api_response để debug, KHÔNG đổi post status
```

### API
| Method | Endpoint |
|---|---|
| GET/POST | `/api/posts` |
| GET/PUT/DELETE | `/api/posts/{post_id}` |
| POST | `/api/posts/{post_id}/submit` |
| POST | `/api/posts/{post_id}/review` — `{action:'approve'\|'reject', reject_note}` |
| POST | `/api/posts/{post_id}/publish` |
| POST | `/api/posts/{post_id}/publish-facebook` |
| GET | `/api/posts/recent-first-comments` |
| GET | `/api/posts/logs/audit` |

### Business rule
- Employee/writer chỉ thấy bài của mình; manager thấy của team; admin thấy tất cả.
- Chỉ được chọn fanpage **mình được phân quyền**.
- Không cho đăng nếu `fanpages.activity_status = 'suspended'`.
- First comment link auto prefix `https://l.facebook.com/l.php?u=<urlencoded>` khi bấm nút.
- Mọi lần đăng ghi `post_distributions` — kể cả fail. Đây là audit trail quan trọng nhất.
- Hẹn giờ FB: `scheduled_publish_time` phải cách hiện tại ≥ 10 phút (giới hạn của Graph API).

### DoD
- [ ] Đăng thật 1 bài lên page test → có live link, có first comment đúng với prefix l.facebook.com
- [ ] Đăng fail (token sai) → `post_distributions.status='failed'`, `api_response` lưu full lỗi, post không bị mất
- [ ] Reject → nhân viên thấy badge "Bị từ chối" + "Lý do: ..."
- [ ] `requires_review=false` → submit ra `approved` luôn

**Effort: 10 ngày** (module lớn nhất)

---

## MODULE 8 — AI Writer

### Mục đích
Nhân viên chỉ nhập tiêu đề, AI viết full bài SEO dưới nền (async), xong thì bài tự xuất hiện trong danh sách.

### Màn hình
- Nút `Viết bài mới` → modal: Tiêu đề, Fanpage, Domain bọc, publish_type, hẹn giờ, first comment, ảnh, target_words
- Submit → banner: "🤖 AI đang viết nội dung chuẩn SEO dưới nền... Vui lòng đợi trong giây lát."
- Trong list bài hiện badge "🤖 Đang viết bài..." → poll 5s → xong thì render nội dung

### Luồng
```
1. POST /api/ai/start-generation { title, fanpage_id, target_words, ... }
2. Backend tạo post status='draft', content='' + đẩy background task → trả 202 ngay
3. Worker gọi AI provider (theo system_settings) với prompt SEO
   → nhận content + ai_suggested_title + ai_suggested_caption
4. UPDATE posts SET content, ai_suggested_title, ai_suggested_caption
5. Frontend poll GET /api/posts → thấy content != '' thì bỏ badge
```

### API
| Method | Endpoint |
|---|---|
| POST | `/api/ai/start-generation` |
| GET | `/api/ai/config` |
| POST | `/api/ai/test-connection` |

### Business rule
- Provider adapter pattern — tất cả 4 provider đều OpenAI-compatible (gemini qua `/v1beta/openai`), nên dùng chung client `openai` chỉ đổi `base_url`.
- `target_words` default từ settings, cho override từng bài.
- Timeout 180s; fail → `content` giữ rỗng + ghi `note` lỗi, không xóa post.
- Giữ `original_title` (user nhập) tách khỏi `ai_suggested_title` (AI đề xuất) để so sánh.

### DoD
- [ ] Nhập tiêu đề → sau ~60s có bài đủ số từ mục tiêu ±15%
- [ ] Đổi provider trong settings → lần gen sau dùng provider mới, không cần restart
- [ ] AI lỗi → UI báo rõ, không treo badge mãi mãi

**Effort: 3 ngày**

---

## MODULE 9 — Auto Video Generation

### Mục đích
Biến bài viết thành video MP4 (thumbnail + nhạc nền + tiêu đề overlay) để đăng dạng video — reach video cao hơn ảnh.

### Màn hình — Modal "Tạo Video Tự Động Từ Bài Viết"
- Tiêu đề video (giới hạn, hiện `/200 ký tự`), placeholder "Nhập tiêu đề hiển thị trên video..."
- Ảnh Thumbnail (URL) — bắt buộc
- Nhạc nền: dropdown (`Nhạc nền 1 (Sôi động)`, `Nhạc nền 2`, ...) từ `GET /api/videos/audios`
- Tỉ lệ (aspect): 9:16 / 1:1 / 16:9
- Thời lượng, Zoom, Font, toggle `show_title`
- **Xem trước mô phỏng (Preview)** — render CSS mô phỏng trước khi gửi
- Nút Tạo → "Đang kết xuất (render) video..." (progress)
- Xong → "Video Đã Được Tạo Thành Công!" + `Sao chép link video` + `Lưu vào bài viết` → "✓ Đã lưu link vào bài viết"

### Luồng
```
1. POST /api/videos/create { post_id, title, thumbnail_url, audio, aspect,
                             duration, show_title, zoom, font }  → { job_id }
2. Poll GET /api/videos/status/{job_id} mỗi 3s
   → { status: 'rendering'|'done'|'failed', progress }
3. done → GET /api/videos/file/{job_id} (stream MP4)
4. POST /api/videos/save-to-post { post_id, video_url } → posts.video_url
```

### API
| Method | Endpoint |
|---|---|
| GET | `/api/videos/audios` |
| POST | `/api/videos/create` |
| GET | `/api/videos/status/{job_id}` |
| GET | `/api/videos/file/{job_id}` |
| POST | `/api/videos/save-to-post` |

### Business rule
- Timeout render 5 phút → "Quá thời gian render video (Timeout). Vui lòng thử lại sau."
- Validate trước khi gửi: thiếu tiêu đề → "Vui lòng nhập tiêu đề video."; thiếu thumbnail → "Vui lòng cung cấp link ảnh thumbnail."
- Queue max 3 job song song (FFmpeg ăn CPU).
- Dọn file MP4 > 7 ngày (cron).

### DoD
- [ ] Render 1 video 9:16 có nhạc + title overlay, tải về xem được
- [ ] Timeout có thông báo đúng, không treo UI
- [ ] `Lưu vào bài viết` → `posts.video_url` có giá trị, list hiện "Đã có Video MP4"

**Effort: 5 ngày** (bao gồm cả video service)

---

## MODULE 10 — Traffic Analytics + GA4 + Revenue

### Mục đích
Đo traffic để quy ra tiền. Hai nguồn: nhập tay (traffic ads thủ công) và GA4 sync tự động.

### Màn hình — 3 tab

**10.1 Thống Kê Báo Cáo Traffic Analytics**
- 3 stat card: `Tổng Lượng Views` | `Số Link / Bài Viết` | (thêm) `Views trung bình/link`
- Filter: Khoảng Thời Gian (`Hôm nay | Tuần này | Tháng này | Tháng trước | Tùy chọn ngày | Tất cả`), Lọc theo Fanpage, Chủ Đề, Quốc Gia & Ngôn Ngữ
- Nút `Đồng bộ GA4` | `+ Ghi Nhận Traffic mới`
- Bảng: `Domain/Slug | Fanpage | Chủ Đề | Quốc Gia & Ngôn Ngữ | Lượng Views | Người Đăng | Ghi Chú | Thời Gian | Sửa/Xóa`
- Empty có hướng dẫn: "Vui lòng cấu hình bộ lọc và nhấn nút [Lọc] để hiển thị dữ liệu báo cáo."
- Modal `Ghi Nhận Traffic Ads Mới`

**10.2 Traffic theo ngày (analytics-daily-domains)**
- Filter: Số ngày hiển thị, Từ Ngày / Đến Ngày, Nhà Quảng Cáo, Quốc Gia
- Bảng pivot: domain × ngày → views
- Nút `Đồng bộ GA4` → "Đồng bộ thành công dữ liệu GA4"
- Quyền: không đủ quyền → "Không Có Quyền Truy Cập"

**10.3 Báo cáo doanh thu (analytics-daily-revenue)** — admin/manager only
- Bảng domain × ngày: Revenue + Impressions, **sửa inline** → `Lưu Thay Đổi`
- Tính tự động eCPM = revenue / impressions × 1000
- Drill-down theo quốc gia (`/daily-revenue/breakdown`)
- Tổng: doanh thu / impressions / eCPM trung bình

### API
| Method | Endpoint |
|---|---|
| GET | `/api/traffic-analytics` |
| POST | `/api/traffic-analytics` |
| PUT/DELETE | `/api/traffic-analytics/{analytics_id}` |
| GET | `/api/traffic-analytics/total-views` |
| GET | `/api/traffic/daily` |
| GET | `/api/traffic/report` |
| POST | `/api/traffic/sync` |
| POST | `/api/ga4-domains/sync` |
| GET | `/api/ga4-domains/daily-traffic` |
| POST | `/api/ga4-domains/daily-traffic/sync` |
| GET | `/api/ga4-domains/daily-revenue` |
| GET | `/api/ga4-domains/daily-revenue/breakdown` |
| POST | `/api/ga4-domains/daily-revenue/update` |

### Business rule
- GA4 sync qua `google-analytics-data` SDK, service account từ settings.
  - Metric: `screenPageViews`, `sessions`, `totalUsers`
  - Dimension: `date`, `pagePath`, `country`
  - Upsert theo `UNIQUE(domain_id, date)` — chạy lại không nhân đôi
- Cron: 02:00 hằng ngày sync 3 ngày gần nhất (GA4 có delay dữ liệu ~48h).
- Revenue nhập tay (vì mỗi ads network một kiểu) nhưng sync batch được qua `/daily-revenue/update`.
- **Traffic của nhân sự** = tổng views các bản ghi `traffic_analytics` có `user_id = me` → đây chính là số dùng tính lương, phải khớp tuyệt đối với module Payroll.
- GA4 quota: 25k request/ngày — batch theo domain, không gọi từng ngày một.

### DoD
- [ ] Sync GA4 thật 1 domain → số views khớp với GA4 UI (±2%)
- [ ] Chạy sync 2 lần → không nhân đôi dữ liệu
- [ ] Sửa revenue inline → eCPM tự tính lại đúng
- [ ] Tổng views của 1 nhân sự ở module này = số dùng ở Payroll

**Effort: 7 ngày**

---

## MODULE 11 — Báo cáo & Bảng xếp hạng

### Mục đích
Minh bạch hiệu suất, tạo cạnh tranh nội bộ. Bản gốc có 5 báo cáo khác nhau.

### Màn hình

**11.1 Bảng Xếp Hạng Hiệu Suất Views Nhân Sự**
- Top 3 có badge `Hạng 1 🥇` `Hạng 2 🥈` `Hạng 3 🥉`
- Cột: `Hạng | Họ Tên | Nhóm (Team) | Tổng Lượt Xem (Views) | Tỷ lệ trực quan (progress bar)`
- Filter: tháng, team, nhân sự

**11.2 Bảng Xếp Hạng Chỉ Tiêu Bài Viết Của Nhân Sự**
Cột: `Nhân sự | Số pages | Số bài đăng | Tổng views | Hành động`

**11.3 Bảng Xếp Hạng Phân Quyền Fanpage Nhân Sự**
Ai cầm nhiều page nhất, hiệu quả ra sao.

**11.4 Thống Kê Traffic Nhân Sự Theo Tháng**
- "Theo dõi hiệu suất views, tương tác và phân bổ traffic các trang Fanpage của bạn theo từng tháng."
- Bảng 12 tháng × nhân sự, có badge `⭐ Đạt đỉnh` ở tháng cao nhất
- Tổng cộng cuối bảng, `Xem chi tiết` drill-down xuống từng fanpage
- Toggle `Toàn bộ hệ thống` (admin) vs chỉ mình

**11.5 Báo cáo Team**
- 3 stat: `Tổng số Nhóm (Teams)` | `Tổng số Thành viên` | `Tổng Views các Nhóm (Lọc)`
- **Bộ lọc nhanh** (đặc thù bản gốc): `3 ngày (cách 2 ngày)` | `10 ngày (cách 2 ngày)` | custom Từ/Đến
- Empty: "Không có nhóm nào trong hệ thống."

**11.6 Báo cáo HR**
Danh sách nhân sự + thông tin hồ sơ + thống kê, export Excel.

### API
| Method | Endpoint |
|---|---|
| GET | `/api/users/report/views` |
| GET | `/api/users/report/monthly-traffic` |
| GET | `/api/users/report/hr` |
| GET | `/api/users/all/fanpages-stats` |
| GET | `/api/users/{user_id}/fanpages-report` |
| GET | `/api/fanpages/user-traffic-report` |
| GET | `/api/teams` (kèm `TeamReportResponse`: members_count, total_views, total_clicks, total_reach) |

### Business rule
- Employee chỉ xem được báo cáo của chính mình; Leader/Phó Lead xem được team; admin/manager xem tất cả.
- Query report nặng → **materialized view** hoặc bảng tổng hợp refresh mỗi giờ. Đừng JOIN 6 bảng realtime cho BXH.
- Cache Redis 5 phút cho các BXH.

### DoD
- [ ] BXH khớp với tổng traffic_analytics khi cộng tay
- [ ] Employee không query được report người khác (test bằng token)
- [ ] Trang BXH load < 1s với 100 nhân sự × 12 tháng dữ liệu

**Effort: 5 ngày**

---

## MODULE 12 — KPI Traffic

### Mục đích
Nhân sự **tự cam kết** mức traffic tháng và mức lương cơ bản tương ứng; admin duyệt; hệ thống theo dõi % hoàn thành realtime. Đây là cơ chế nối traffic ↔ lương.

### Màn hình

**12.1 KPI Của Tôi / Đăng Ký & Mục Tiêu KPI Traffic**
- Card tiến độ: `Tiến độ hoàn thành KPI` + progress bar %
- Trạng thái: `🏆 Đã hoàn thành` | `⚡ Đang tiến hành` | `⏳ Đang chờ Admin duyệt` | `❌ Chưa duyệt`
- Hiện `Lương cơ bản mong muốn`, `Ghi chú của bạn`, `Phản hồi từ Admin`
- Chưa đăng ký → "Bạn chưa đăng ký KPI cho tháng [X]"

**Modal Đăng Ký KPI Traffic Tháng:**
- Tháng đăng ký
- Lượng traffic mong muốn đạt KPI (Views) — placeholder `Ví dụ: 50000`, hiện quy đổi "X triệu"
- Lương cơ bản mong muốn
- Ghi chú / Kế hoạch cam kết — placeholder "Ví dụ: Kế hoạch đẩy mạnh viết bài chủ đề Du lịch và tương tác trên 3 Fanpage chính..."
- Nút `Gửi Đăng Ký KPI`

**12.2 Quản Lý & Duyệt KPI Traffic Nhân Sự** (admin)
- 4 stat card: `CHỜ PHÊ DUYỆT` | `ĐÃ PHÊ DUYỆT` | `ĐÃ ĐẠT KPI (≥ 100%)` | tổng đăng ký
- Filter: tháng (`Tất cả các tháng`), trạng thái (`⏳ Chờ duyệt | ✅ Đã duyệt | ❌ Từ chối`), Team, search tên
- Bảng `Danh Sách Đăng Ký KPI & Tiến Trình Hoàn Thành`:
  `Nhân sự | Team | Tháng | Lương Đề Xuất | Lương Duyệt | Traffic Đăng Ký / Duyệt | Tiến Trình Đạt (% Processing Bar) | Trạng thái | Thao tác`
- **Modal Phê Duyệt KPI Traffic**: admin có thể **sửa lại** mức duyệt (`approved_base_salary`, `approved_target_traffic`), ghi `admin_note`, toggle `apply_to_user_profile` (đẩy lương duyệt vào `user_profiles.base_salary` luôn)
- Reject: có quick-reason "Chưa phù hợp với định hướng giai đoạn này"

### API
| Method | Endpoint |
|---|---|
| GET | `/api/kpi/my-registrations` |
| GET | `/api/kpi/active-kpi` |
| POST | `/api/kpi/register` |
| PUT/DELETE | `/api/kpi/{registration_id}` |
| GET | `/api/kpi/admin/overview` |
| POST | `/api/kpi/{registration_id}/approve` |
| POST | `/api/kpi/{registration_id}/reject` |
| PUT | `/api/kpi/admin/{registration_id}` |

### Business rule
```python
actual_traffic = SUM(traffic_analytics.views
                     WHERE user_id = kpi.user_id
                     AND month(created_at) = kpi.month)

target = kpi.approved_target_traffic or kpi.target_traffic
percentage = round(actual_traffic / target * 100, 2)
is_achieved = percentage >= 100
remaining_traffic = max(0, target - actual_traffic)
```
- `UNIQUE(user_id, month)` — 1 người 1 đơn/tháng.
- Chỉ sửa/hủy được đơn khi `status = 'pending'`.
- Validate: traffic > 0, lương > 0 ("Vui lòng nhập lượng traffic mục tiêu hợp lệ (> 0)").
- Khi duyệt + `apply_to_user_profile=true` → update `user_profiles.base_salary`, và module Payroll lấy từ đó.
- `percentage` tính realtime (hoặc cache 5 phút), **không** lưu cứng.

### DoD
- [ ] Đăng ký → admin duyệt với mức sửa lại → nhân viên thấy đúng mức duyệt
- [ ] Traffic tăng → % tự tăng, không cần refresh thủ công
- [ ] Đạt 100% → badge đổi `🏆 Đã hoàn thành`, vào ô đếm "ĐÃ ĐẠT KPI"
- [ ] Không đăng ký được 2 đơn cùng tháng

**Effort: 4 ngày**

---

## MODULE 13 — Chấm công & Bảng lương (HRM)

Module phức tạp nghiệp vụ nhất. **Chỉ admin** được tạo/sửa bảng lương và duyệt giải trình.

### Màn hình — "Quản Lý Chấm Công & Bảng Lương Nhân Sự", 5 tab

#### Tab 13.1 — 📋 Bảng Chấm Công
- Filter: `Chọn tháng`, `Nhân sự` (`-- Tất cả nhân sự --`)
- Nút: `Cấu hình hạn mức NV`, `Đồng bộ Lương Tháng`
  - Tooltip rõ ràng: "Đồng bộ lại giờ làm & dữ liệu lương cho nhân sự đang chọn (giữ nguyên lương cơ bản)" / "...cho toàn bộ nhân sự (giữ nguyên lương cơ bản đã set)"
- 2 sub-view: `Tổng Hợp Nhân Sự (n)` | `Chi Tiết Từng Ngày (n)`
- Bảng chi tiết: `Ngày Làm Việc | Mã NV | Nhân Sự | Giờ Vào Làm | Giờ Ra Về | Tổng Giờ Làm | Đi Trễ | Về Sớm | Trạng Thái | Thao Tác`
- Mỗi dòng có nút `Giải trình` ("Gửi yêu cầu giải trình vi phạm cho ngày này") và `Phân tích lại ngày X`
- Empty: "Chưa có dữ liệu chấm công cho tháng [X]"
- Modal `Tạo Bản Ghi Chấm Công Mới`: Chọn Nhân Sự, Ngày, Check-in, Check-out, Tổng Giờ Làm, Trễ (phút), Về Sớm (phút), Trạng thái, Ghi chú

#### Tab 13.2 — 🕐 Nhật Ký Quẹt Thẻ
- Log thô từ máy chấm công: `Mã NV | Nhân sự | Timestamp | Created at`
- Nút `Phân tích lại chấm công` → chạy lại analyzer từ log thô

#### Tab 13.3 — 📝 Giải Trình Vi Phạm
- 4 stat card:
  - `Tổng Đơn Chờ Duyệt` — "Cần admin kiểm tra & duyệt"
  - `Trạng Thái Giải Trình` — "Có thể gửi thêm yêu cầu giải trình" / "Hết Lượt — Đã sử dụng hết hạn mức tháng này"; note "Lỗi bị từ chối sẽ được hoàn lại lượt"
  - `Phép Năm Quy Định` — "Tổng ngày phép được cấp trong năm"
  - `Phép Năm Đã Sử Dụng`
- Filter: Trạng thái (`Chờ duyệt | Đã duyệt (Đã áp dụng) | Từ chối`), Loại vi phạm (`Đi trễ | Quên Checkin | Quên Checkout | DayOff (Nghỉ có phép)`), `Đặt lại bộ lọc`
- Bảng: `Nhân Sự | Ngày Vi Phạm | Loại Vi Phạm | Giờ Đề Xuất | Lý Do Giải Trình | Trạng Thái | Người Duyệt / Phản Hồi | Thời Gian Gửi | Thao tác`

**Modal Gửi Yêu Cầu Giải Trình Vi Phạm:**
- Hiện quota: "Quỹ ngày phép năm còn lại: X", "Hạn mức tháng [M]: Đã dùng X ngày (Còn lại: Y ngày)", "Hạn mức giải trình tháng [M]: Còn N lượt"
- Ngày Làm Việc *
- Loại Đơn Yêu Cầu * — mỗi loại ghi rõ hệ quả:
  | Loại | Mô tả trên UI |
  |---|---|
  | `late` | Đi trễ (Hủy phạt trễ & tính lại công) |
  | `forgot_checkin` | Quên Checkin (Bổ sung giờ vào sáng & hủy phạt trễ) |
  | `forgot_checkout` | Quên Checkout (Bổ sung giờ về chiều & hủy phạt về sớm) |
  | `leave` | Nghỉ phép năm (Dùng ngày phép quy định) |
- Nếu `leave` → Mốc Thời Gian Nghỉ Phép *: `☀️ Buổi sáng (0.5 ngày phép)` | `🌤️ Buổi chiều (0.5)` | `📅 Cả ngày (1.0)` — "✓ Nghỉ trọn vẹn cả ngày (trừ 1.0 ngày phép)."
- Nếu forgot_* → Giờ Quẹt Thẻ Đề Xuất Bổ Sung (Giờ vào ca sáng) / (Giờ ra ca chiều)
- Lý do giải trình * (bắt buộc — "Vui lòng nhập lý do giải trình vi phạm.")

**Modal Phê Duyệt (admin):**
- Hiện: Giờ đề xuất, Lý do nhân sự gửi
- Quyết Định Phê Duyệt *: `✓ Phê Duyệt` | `✕ Từ Chối`
- Cảnh báo hệ quả rõ ràng:
  - "✓ Khi duyệt, hệ thống sẽ tự động cập nhật công ngày [X], xóa phạt vi phạm và tính lại giờ công tiêu chuẩn."
  - "✕ Khi từ chối, bản ghi công giữ nguyên và số lượt giải trình sẽ được hoàn trả lại cho nhân sự."
- Ghi Chú Phản Hồi Của Admin / Manager (Tùy chọn)

**Modal Cấu Hình Hạn Mức Vi Phạm Nhân Sự:**
- Số lượt giải trình/tháng — "Mặc định hệ thống là 3 lần/tháng"
- Số ngày phép năm — "Mặc định là 12.0 ngày/năm. Admin có thể tùy chỉnh hạn mức phép năm riêng cho từng nhân sự."
- Số Ngày Phép Tối Đa Được Dùng Trong 1 Tháng * — "1.0 ngày/tháng. Nhân sự không được phép sử dụng vượt quá số ngày này trong cùng 1 tháng."

#### Tab 13.4 — 💰 Bảng Lương
- 5 stat card: `Tổng Quỹ Lương Thực Nhận` | `Tổng Lương Cơ Bản` | `Tổng Lương Traffic` | `Tổng Thưởng & Hỗ Trợ` | `Tổng Khấu Trừ / Ứng`
- Bảng: `Nhân Sự | Tháng | Giờ Làm Việc | Lương Cơ Bản | Traffic (Views × Hệ số) | Lương Traffic | Lương Vị Trí | Thưởng Quý | Tiền Phạt | Tiền Ứng | Hỗ Trợ | Thực Nhận | Trạng thái`
- Status: `Bản nháp (Draft)` | `Đã duyệt (Approved)` | `Đã thanh toán (Paid)`

**Modal Tạo/Sửa Bản Ghi Lương** — 3 khối với nút tự tính:
1. **Lương cơ bản**: Lương Hợp Đồng (VNĐ), Tổng Giờ Làm Tháng, Giờ Chuẩn Tháng, Lương CB Thực Hưởng
   - Nút `Tự tính lại lương`
   - Rule hiện trên UI: "Giờ làm ≥ giờ chuẩn (Xh) hưởng 100% lương HĐ, thiếu giờ thì trừ theo tỷ lệ"
2. **Lương traffic**: Tổng Traffic Tháng (Views), Hệ Số Traffic (VNĐ/View), Lương Traffic Hưởng
   - Nút `Tự tính lại traffic`
   - "Công thức: Lương traffic = views × hệ số"
3. **Lương Vị Trí, Thưởng & Khấu Trừ**: Lương Vị Trí, Thưởng Quý, Tiền Phạt (nút `Tự tính lại mức phạt đi trễ: 50.000đ × số lần trễ`), Tiền Ứng, Hỗ Trợ / Phụ Cấp
- Hiện **Thực Nhận Tính Toán** realtime: `Lương CB + Vị trí + Thưởng + Traffic - Phạt - Ứng + Hỗ trợ`
- Trạng Thái Bảng Lương + Ghi Chú Lương

**Modal Cấu Hình Lương Cơ Bản & Hệ Số Traffic Từng Nhân Sự:**
- Lương cơ bản, Hệ Số Traffic (VNĐ/Lượt xem) — placeholder "VD: 10 hoặc 15", Giờ chuẩn tháng
- Bảng `Bảng Danh Sách Hệ Số Nhân Sự Hiện Tại (n)`

#### Tab 13.5 — 🔌 API Máy Chấm Công
Tài liệu tích hợp cho máy quẹt thẻ, có code mẫu Python:
```python
# 1. Gửi sự kiện quẹt thẻ realtime
payload = { "employee_code": "NV001", "timestamp": "2026-12-01T08:15:00" }
requests.post(f"{BASE}/api/attendance/publish", json=payload,
              headers={"X-API-Key": API_KEY})
```
+ Nút `Gửi Thử Log Chấm Công` để test ngay trên UI.

### API
| Method | Endpoint |
|---|---|
| POST | `/api/attendance/publish` — máy chấm công đẩy log |
| GET | `/api/attendance/timekeeper-logs` |
| POST | `/api/attendance/reanalyze-logs` |
| GET/POST | `/api/attendance` |
| GET | `/api/attendance/summary` |
| PUT/DELETE | `/api/attendance/{id}` |
| GET | `/api/attendance/quota-status` |
| POST/GET | `/api/attendance/requests` |
| POST | `/api/attendance/requests/{id}/review` |
| DELETE | `/api/attendance/requests/{id}` |
| POST/PUT | `/api/attendance/user-quota/{user_id}` |
| GET | `/api/payroll` |
| POST | `/api/payroll` |
| PUT/DELETE | `/api/payroll/{id}` |
| POST | `/api/payroll/calculate-auto` |
| POST/PUT | `/api/payroll/sync-user/{user_id}` |
| GET | `/api/payroll/user-salary-configs` |
| POST/PUT | `/api/payroll/user-salary-config/{user_id}` |
| GET/POST/PUT | `/api/payroll/standard-hours` |

### Business rule — công thức chuẩn

```python
# ---------- 1. Analyzer: log thô → bảng công ----------
# Input: timekeeper_logs của 1 user trong 1 ngày
check_in  = MIN(timestamp)
check_out = MAX(timestamp)
total_hours = (check_out - check_in) - break_time

SHIFT_START = time(8, 0)     # cấu hình được
SHIFT_END   = time(17, 30)
late_minutes       = max(0, minutes(check_in  - SHIFT_START))
early_leave_minutes = max(0, minutes(SHIFT_END - check_out))

status = ('late_and_early' if late and early else
          'late' if late else 'early_leave' if early else 'present')
# chỉ có 1 lần quẹt → forgot_checkout, không quẹt → absent

# ---------- 2. Lương cơ bản theo tỷ lệ giờ ----------
if total_working_hours >= standard_working_hours:
    base_salary = contract_base_salary                       # 100%
else:
    base_salary = contract_base_salary * (total_working_hours
                                          / standard_working_hours)

# ---------- 3. Lương traffic ----------
traffic_salary = monthly_traffic * traffic_rate      # views × VNĐ/view

# ---------- 4. Phạt ----------
fines = late_count * 50_000                          # 50k / lần trễ

# ---------- 5. Thực nhận ----------
net_salary = (base_salary + traffic_salary + position_salary
              + quarterly_bonus + allowance
              - fines - advances)
```

**Rule quota:**
- Mặc định 3 lượt giải trình/tháng, 12 ngày phép/năm, tối đa 1 ngày phép/tháng. Admin tùy chỉnh từng người.
- Gửi đơn → trừ 1 lượt ngay. **Bị từ chối → hoàn lại lượt.** Được duyệt → mất lượt.
- Hết lượt → chặn gửi, UI hiện "Hết Lượt".
- Nghỉ phép trừ `annual_leave_days`: nửa ngày = 0.5, cả ngày = 1.0. Vượt `max_leave_per_month` → chặn.

**Rule duyệt giải trình (quan trọng — side effect phải đúng):**
```
Duyệt đơn `late`             → attendance.late_minutes = 0, status về 'present', payroll.fines tính lại
Duyệt đơn `forgot_checkin`   → attendance.check_in = suggested_time, tính lại total_hours + late
Duyệt đơn `forgot_checkout`  → attendance.check_out = suggested_time, tính lại total_hours + early_leave
Duyệt đơn `leave`            → attendance.status = 'day_off', trừ annual_leave_days
Mọi trường hợp duyệt         → TRIGGER đồng bộ lại payroll tháng đó cho user đó
```

- `POST /api/payroll/calculate-auto`: tạo payroll cho toàn bộ user tháng đó, **giữ nguyên `contract_base_salary` đã set tay**, chỉ tính lại giờ + traffic. Đây là điểm bản gốc nhấn mạnh nhiều lần — đừng ghi đè lương hợp đồng.
- `monthly_traffic` lấy từ module 10 — **phải dùng cùng một query** với BXH và KPI, nếu không số sẽ lệch và nhân sự sẽ khiếu nại.

### DoD
- [ ] Máy chấm công POST log → tự sinh bản ghi `attendance` đúng giờ vào/ra/trễ
- [ ] Gửi đơn giải trình trễ → duyệt → `late_minutes = 0` và `fines` giảm 50k
- [ ] Từ chối đơn → lượt được hoàn lại (quota status tăng 1)
- [ ] `calculate-auto` chạy 2 lần → không nhân đôi, không mất `contract_base_salary`
- [ ] `net_salary` khớp công thức khi tính tay 3 case mẫu
- [ ] Manager (không phải admin) bị chặn ở mọi endpoint payroll + review giải trình

**Effort: 12 ngày** (nghiệp vụ nặng, phải test kỹ)

---

## MODULE 14 — Spy Ideas (Bảng Ý Tưởng Viral)

### Mục đích
Nhân sự nộp link bài viral tìm được + phân tích tại sao nó viral, tạo kho ý tưởng chung. Cơ chế gamification 2 vai: **Pioneer** (người đầu tiên tìm ra) và **Deep Diver** (người tìm ra góc nhìn mới cho bài đã có).

### Màn hình

**14.1 Bảng Ý Tưởng (Ideas Board)**
- 3 stat card: `Tổng số Ý Tưởng (Ideas)` | `Kẻ Tiên Phong (Pioneers)` | `Người Đào Sâu (Deep Divers)`
- Grid card ý tưởng: thumbnail, tiêu đề, link FB, likes/comments/shares, ngôn ngữ, topic, country, tác giả, "Thời gian đăng trên Facebook"
- "Phân tích tính viral: ..." + tag `core_emotion`, `click_trigger`
- Bài có con: "Xem thêm N hướng khai thác mới khác từ các thành viên khác"
- Bài con hiện: "Trùng với bài gốc: ID #X"
- Nút `Nộp Ý Tưởng Mới` / `Nộp Idea mới`

**14.2 Modal Báo Cáo Ý Tưởng Mới**
- Paste link FB → tự `POST /api/spy-ideas/check-link`:
  - **Chưa ai nộp** → form Pioneer, tự scrape title/likes/comments/shares/thumb/posted_at
    → nộp xong: "🎉 Chúc mừng! Bạn là Kẻ Tiên Phong nộp ý tưởng này thành công."
  - **Đã có người nộp** → chuyển form Deep Diver, bắt buộc:
    - "🔥 Góc nhìn/Hướng khai thác MỚI của bạn là gì? *" — placeholder "Vui lòng phân tích góc nhìn, chủ đề mới khác biệt so với người nộp trước..."
    → nộp xong: "Đã ghi nhận ý tưởng dạng Người Đào Sâu với góc nhìn mới thành công."
- "Tại sao bạn nghĩ bài này viral? (Yêu cầu phân tích)*" — "Hãy viết bài phân tích sâu lý do bài này thu hút tương tác..."
- Scrape fail → "Không thể tự động lấy dữ liệu do bài viết cài đặt riêng tư hoặc giới hạn. Vui lòng nhập tay!" (các field thành editable)

### API
| Method | Endpoint |
|---|---|
| POST | `/api/spy-ideas/check-link` → `{ exists, submitted_by, parent_id, scraped_data }` |
| GET/POST | `/api/spy-ideas` |
| PATCH | `/api/spy-ideas/{idea_id}` — update tags (core_emotion, click_trigger) |
| DELETE | `/api/spy-ideas/{idea_id}` |

### Business rule
- Normalize link FB trước khi so trùng: bỏ query param tracking, chuẩn hóa `permalink.php?story_fbid=X&id=Y` và `/posts/X` về cùng một key.
- `parent_id IS NULL` = Pioneer; có `parent_id` = Deep Diver.
- Deep Diver **bắt buộc** nhập `analysis` góc nhìn mới (không cho copy phân tích cũ) — validate min 100 ký tự.
- Scrape: dùng Graph API nếu có token, fallback OG meta tags; fail thì cho nhập tay.
- Chỉ tác giả hoặc admin được xóa idea.

### DoD
- [ ] Nộp link mới → thành Pioneer, data scrape tự điền
- [ ] Nộp lại cùng link (khác format URL) → nhận ra trùng, chuyển form Deep Diver
- [ ] Bài private → fallback nhập tay, không crash

**Effort: 4 ngày**

---
---

# PHẦN III — CHỨC NĂNG XUYÊN SUỐT

## X1. Telegram Notification & Báo cáo tự động

4 loại báo cáo (mỗi loại 1 chat ID + 1 toggle riêng):

| Loại | Thời điểm | Nội dung | Gửi tới |
|---|---|---|---|
| **Báo cáo 8h sáng cho Leader** | 08:00 hằng ngày | chỉ tiêu bài hôm qua, ai thiếu bài | `telegram_leader_chat_id` |
| **Báo cáo thiếu bài** | 18:00 hằng ngày | danh sách nhân sự chưa đủ chỉ tiêu hôm nay | `telegram_chat_id` |
| **Báo cáo Traffic 3 ngày** | 09:00 hằng ngày | traffic 3 ngày gần nhất theo nhân sự/domain | `telegram_traffic_chat_id` |
| **Cảnh báo Uptime** | realtime | website down/up | `telegram_admin_chat_id` |

Mỗi loại có nút trigger thủ công trong Settings để test (`/api/settings/trigger-*`).

**Rule:** gửi fail → retry 3 lần (backoff 1s/5s/15s), vẫn fail thì ghi log, không crash cron.

## X2. Cron jobs

| Job | Tần suất | Việc |
|---|---|---|
| `sync_ga4_traffic` | 02:00 | sync 3 ngày gần nhất mọi ga4_domain |
| `check_uptime` | mỗi 5 phút | ping mọi website, alert nếu down |
| `check_fanpage_tokens` | 03:00 | check token mọi page, update status, alert token sắp hết hạn |
| `publish_scheduled_posts` | mỗi phút | đăng bài có `scheduled_at <= now` |
| `telegram_morning_leader` | 08:00 | báo cáo leader |
| `telegram_traffic_report` | 09:00 | báo cáo traffic |
| `telegram_missing_posts` | 18:00 | báo cáo thiếu bài |
| `analyze_timekeeper_logs` | 23:00 | log thô → bảng công |
| `cleanup_video_files` | 04:00 | xóa MP4 > 7 ngày |
| `refresh_report_views` | mỗi giờ | refresh materialized view báo cáo |

## X3. System Logs (audit)

2 tab:
- **Lịch sử Đăng nhập** — `Nhân sự | Email | IP | User Agent | Thời gian`
- **Nhật ký Hoạt động** — `Nhân sự | Action | Mô tả | IP | Thời gian`

Search "Tìm theo tên hoặc email nhân sự...", hiện "Tổng số bản ghi: N".

**Rule:** log mọi hành động ghi/sửa/xóa bằng middleware, không rải rác trong từng router. Retention 180 ngày rồi archive.

## X4. UI/UX — các pattern phải làm đúng

Bản gốc có mấy pattern đáng copy:

1. **Notification toast** — 4 loại `success` / `error` / `warning` / `info`, góc phải trên, auto dismiss 4s, có nút close.
2. **Dark/Light theme** — `data-theme` attribute trên `<html>`, CSS variables, nút "Chuyển sang giao diện Tối". Lưu localStorage.
3. **Sidebar collapse** — nút toggle, tooltip "Mở rộng menu" / "Thu nhỏ menu", lưu state.
4. **Empty state luôn có text tiếng Việt cụ thể** — không bao giờ để bảng trống trơ. Ví dụ: "Bạn chưa được phân quyền quản lý Fanpage nào.", "Chưa cấu hình Access Token riêng biệt nào cho Fanpage này."
5. **Confirm trước mọi hành động xóa** — "Bạn có chắc chắn muốn xóa [X] này?" + nút `Xác nhận xóa` / `Hủy bỏ`.
6. **Validate hiện cảnh báo + disable nút** thay vì để bấm rồi mới báo lỗi (xem rule chỉ tiêu bài ở Module 5).
7. **Glass card** (`glass-card`) + stat card (`stat-card`) + KPI grid — hệ thống component nhất quán.
8. **Copy to clipboard có feedback** — "✓ Đã copy" / "Đã sao chép!", fail thì "Không thể copy vào clipboard. Vui lòng thử lại."
9. **Số lượng trong tiêu đề tab** — `Quản Lý Access Tokens (3)`, `Tổng Hợp Nhân Sự (12)` — người dùng biết ngay có bao nhiêu.
10. **Loading state riêng cho từng bảng** — "Đang tải bảng chấm công...", "Đang tải danh sách tokens..." thay vì 1 spinner toàn trang.

---

# PHẦN IV — ROADMAP

## Phase 1 — Nền tảng (2 tuần)
- Module 1 Auth & RBAC
- Module 3 Nhân sự & Teams
- Module 4 Danh mục & Settings
- Layout + sidebar + theme + toast + table component dùng chung
- **Mốc:** admin login được, tạo nhân sự, tạo danh mục

## Phase 2 — Tài sản (2 tuần)
- Module 5 Fanpages (gồm 2 luồng request + token management + lock)
- Module 6 Websites + Domain bọc + Uptime
- **Mốc:** khai báo được toàn bộ page/web/domain, check token thật

## Phase 3 — Content (2.5 tuần)
- Module 7 CMS Bài viết + đăng Facebook + first comment + WordPress
- Module 8 AI Writer
- **Mốc:** đăng được bài thật lên page thật kèm first comment

## Phase 4 — Đo lường (2 tuần)
- Module 10 Traffic Analytics + GA4 sync + Revenue
- Module 11 Báo cáo & BXH
- Module 2 Dashboard (làm sau khi đã có data thật để hiển thị)
- **Mốc:** số liệu GA4 khớp, BXH chạy

## Phase 5 — HRM & KPI (2.5 tuần)
- Module 12 KPI Traffic
- Module 13 Chấm công & Bảng lương
- **Mốc:** chạy thử 1 kỳ lương hoàn chỉnh, đối chiếu tay

## Phase 6 — Mở rộng (1.5 tuần)
- Module 9 Auto Video
- Module 14 Spy Ideas
- X1 Telegram + X2 Cron + X3 Logs hoàn thiện

**Tổng: ~12.5 tuần (1 fullstack) hoặc ~7 tuần (1 BE + 1 FE song song)**

---

# PHẦN V — RỦI RO & CHỐT KỸ THUẬT

| Rủi ro | Mức | Xử lý |
|---|---|---|
| **Facebook token chết liên tục** | Cao | Multi-token/page + cron check 3h sáng + alert Telegram. Đừng chỉ 1 token/page. |
| **Graph API đổi version / siết permission** | Cao | Wrap toàn bộ call FB trong 1 service duy nhất (`services/facebook.py`), pin version, đổi 1 chỗ. |
| **Số traffic lệch giữa BXH / KPI / Payroll** | Cao | **Chỉ 1 function duy nhất** `get_user_monthly_traffic(user_id, month)`, cả 3 module gọi nó. Đây là bug dễ gặp nhất và gây mất lòng tin nhất. |
| **GA4 delay dữ liệu ~48h** | Trung bình | Luôn sync lại 3 ngày gần nhất, upsert không nhân đôi. |
| **GA4 quota 25k req/ngày** | Trung bình | Batch theo domain, không loop từng ngày. |
| **Query báo cáo nặng khi scale** | Trung bình | Materialized view + Redis cache + index trên `(user_id, created_at)`, `(domain_id, date)`. |
| **Payroll tính sai → mất lòng tin nhân sự** | Cao | Unit test công thức với case thật, log mọi lần recalculate, `calculate-auto` idempotent, không ghi đè `contract_base_salary`. |
| **Lộ secret (FB token, AI key, GA4 JSON, WP password)** | Cao | Mã hóa Fernet at-rest, API trả mask, không log secret, không commit `.env`. |
| **2 người đăng cùng page cùng lúc** | Trung bình | Lock Redis TTL 5 phút (đã có trong Module 5). |
| **FFmpeg render làm chết API** | Trung bình | Service riêng + queue max 3 job (đã tách). |

## 5 quyết định kỹ thuật cần chốt trước khi code

1. **DB**: PostgreSQL (khuyến nghị — có `GENERATED` column cho `net_salary`/`ecpm`, materialized view tốt) hay MySQL?
2. **Clone 1:1 hay cải tiến?** Bản gốc có vài chỗ trùng lặp endpoint (`/settings/company_daily_post_target` vs `/company-daily-post-target`, `/attendance/user-quota` có cả POST/PUT ở 2 path). Nếu làm mới thì chuẩn hóa luôn — đỡ nợ kỹ thuật.
3. **Monorepo hay tách repo** backend/frontend/video-service?
4. **Deploy**: VPS + Docker Compose (đơn giản, rẻ, đủ dùng) hay tách Vercel cho frontend? Lưu ý: domain bọc đang deploy Vercel nên tài khoản Vercel đã có sẵn.
5. **Multi-tenant?** Bản gốc là single-company. Nếu định bán SaaS cho team MMO khác thì phải thêm `company_id` vào **mọi** bảng ngay từ Phase 1 — thêm sau là đại công trình.

---

*Plan này dựa trên 124 endpoints + 107 schemas lấy từ OpenAPI spec public của hệ thống tham khảo, cộng toàn bộ UI string trích từ bundle JS frontend. Các công thức lương/KPI/chỉ tiêu là tái dựng từ text hiển thị trên UI và tên field trong schema — cần đối chiếu lại với nghiệp vụ thực tế của bro trước khi code Module 12-13.*
