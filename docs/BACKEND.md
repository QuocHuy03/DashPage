# DashPage — Backend: plan triển khai

Tài liệu cho người code backend.
Nghiệp vụ & công thức → [PLAN.md](PLAN.md) · danh mục chức năng → [FEATURES.md](FEATURES.md) · frontend → [UI.md](UI.md)

---

## ✅ Tình trạng hiện tại — đã build xong và chạy được

Phần dưới của tài liệu này là **plan ban đầu**. Thực tế đã làm xa hơn plan: toàn bộ
backend + 19 màn frontend đã chạy trên dữ liệu thật.

| | Kết quả |
|---|---|
| Bảng trong DB | **38** (`alembic upgrade head` sạch trên DB trống) |
| Endpoint | **158** dưới `/api` |
| Test | **57 pass** — `cd backend && python -m pytest -q` |
| Màn UI | **19/19 PASS** `npm run smoke` — cả trên DB có dữ liệu lẫn DB rỗng |
| Đường ghi | **71/71** thao tác ghi gọi được thật (tạo/sửa/xóa/duyệt/đăng/tính lương) |

Chạy thử:

```bash
cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
cp .env.example .env
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m app.scripts.bootstrap --password '<mật khẩu>'   # hệ thống RỖNG
.venv/Scripts/python -m uvicorn app.main:app --port 8000

cd ../frontend && npm ci && cp .env.example .env.local
npm run dev
```

Đăng nhập `admin@dashpage.vn` bằng mật khẩu vừa đặt ở bước bootstrap. Chi tiết → [`../backend/README.md`](../backend/README.md).

### Ba điều lệch so với plan, và lý do

1. **DB chạy được trên cả SQLite lẫn PostgreSQL.** Máy dev không có Docker/Postgres,
   mà bắt cài Postgres mới xem được màn hình là rào cản vô ích. Code không dùng thứ
   riêng của DB nào: kiểu `UtcDateTime` làm hai DB xử lý thời gian giống nhau, và hàm
   `_upsert()` chọn đúng phương ngữ `ON CONFLICT`. Đổi sang Postgres = sửa **một dòng**
   `DATABASE_URL`.
2. **Không dùng Redis.** Plan có Redis nhưng thực tế chưa có chỗ nào cần: cache đọc đã
   nằm ở TanStack Query phía client, và hàng đợi job thì đang ở bảng DB (claim, AI,
   video) — đúng thứ cần truy vấn và xem lại được, điều mà Redis không cho.
3. **Trạng thái bài viết dùng đúng vocabulary nghiệp vụ** `draft → pending → approved →
   published / rejected`, thay cho bộ `archived/scheduled` mà frontend mock đang dùng.
   Frontend đã được sửa theo. Hẹn giờ là một **mốc thời gian**, không phải một trạng thái.

### Những thứ CHƯA làm, nói rõ để không ai tưởng là xong

| Phần | Tình trạng | Vì sao |
|---|---|---|
| Gọi Facebook / GA4 / Telegram / WordPress **thật** | Code đầy đủ, chưa chạy với credential thật | Cần App ID/Secret, Service Account JSON, Bot Token — chưa có |
| Engine render video | Job được tạo và chờ ở `queued`, không có worker | Chưa chọn engine. **Không giả lập tiến độ** — báo "xong" khi không có file là tệ hơn chưa có |
| Scrape tự động bài đối thủ | Nhập tay + lưu snapshot; không tự scrape | Chỉ đọc metadata công khai khi có nguồn hợp lệ |
| Gửi email kích hoạt tài khoản | Không có | Chưa có SMTP; admin đặt mật khẩu trực tiếp |
| `probe_meta.py` (F-5B-01) | Chưa chạy | Cần tài khoản Meta thật |
| Công thức lương | Đang theo mặc định trong `salary_rules` | **Phải đối chiếu 3 kỳ lương thật trước khi dùng để trả tiền** |

## 0. Mục tiêu của plan này (viết trước khi build)

Frontend **đã chạy xong** trên dữ liệu mock. Nhiệm vụ của backend không phải "làm 246 chức năng", mà làm theo thứ tự sao cho **tắt được mock càng sớm càng tốt**, rồi bồi dần.

Cột mốc số 1 — gọi là **"gạt công tắc"**:

```
VITE_USE_MOCK=0  →  FE chạy data thật từ Postgres, không sửa một dòng component nào
```

Để làm được, BE chỉ cần **9 endpoint** trả **đúng hình dạng** mà FE đang kỳ vọng. Phần còn lại (Module 8/9/11/13/14, Graph API) bồi sau mà không phá gì.

---

## 1. Chốt kỹ thuật

| # | Quyết định | Chốt | Ghi chú |
|---|---|---|---|
| 1 | **DB** | ✅ **PostgreSQL 16** cho production, SQLite cho dev | Code trung lập với DB — đổi `DATABASE_URL` là xong. Xem phần Tình trạng ở trên |
| 2 | **Clone 1:1 hay chuẩn hoá** | ⚠️ **đề xuất: chuẩn hoá** | Bản gốc có endpoint trùng (`/settings/company_daily_post_target` vs `/company-daily-post-target`). Làm mới mà bê cả nợ sang thì vô nghĩa. FE đã viết theo tên chuẩn rồi |
| 3 | **Repo** | ✅ **cùng repo, `backend/`** | FE/BE đổi cùng nhịp, một người build |
| 4 | **Deploy** | ⚠️ **đề xuất: VPS + Docker Compose** | FE build ra static, Caddy phục vụ luôn trên cùng máy. Tách Vercel chỉ thêm CORS + 2 lần deploy, không được gì cho tool nội bộ |
| 5 | **Multi-tenant** | ❌ **đã làm KHÔNG multi-tenant** | **Vẫn là quyết định đắt nhất.** Schema hiện tại không có `company_id`. Muốn bán cho team khác thì phải thêm vào **mọi bảng + mọi query** — nói sớm chừng nào rẻ chừng đó |

Mục 2, 4, 5 tôi làm theo đề xuất trừ khi bro nói khác. Riêng mục 5 đáng suy nghĩ 60 giây.

### Stack

| | |
|---|---|
| Python | 3.12 |
| Web | FastAPI + Uvicorn |
| ORM | SQLAlchemy 2.0 (style `Mapped[]`, async) |
| Migration | Alembic |
| DB | PostgreSQL 16 |
| Cache / lock / queue | Redis 7 |
| Job nền | APScheduler (Phase A–B) → Celery nếu video service cần |
| Validate | Pydantic v2 |
| Mã hoá secret | `cryptography` Fernet |
| Test | pytest + pytest-asyncio + httpx |

---

## 2. Cây thư mục

```
E:\DashPage\
  frontend/                  ← đã xong
  backend/
    app/
      main.py                tạo app, mount router, CORS, exception handler
      config.py              pydantic-settings, đọc .env
      db.py                  engine async + session dependency
      deps.py                get_current_user · require_role · get_api_key_client
      security.py            hash password, JWT, Fernet encrypt/decrypt
      models/                SQLAlchemy — 1 file / nhóm bảng
        user.py  team.py  fanpage.py  website.py  post.py
        traffic.py  kpi.py  attendance.py  payroll.py  setting.py
      schemas/               Pydantic — TRÙNG TÊN FIELD với frontend/src/types/index.ts
        user.py  fanpage.py  website.py  post.py  traffic.py  kpi.py  dashboard.py
      api/
        deps.py
        v1/
          auth.py  dashboard.py  fanpages.py  posts.py  websites.py
          employees.py  teams.py  traffic.py  kpi.py
      services/
        facebook.py          MỌI call Graph API đi qua đây, pin version 1 chỗ
        ga4.py               Google Analytics Data API
        metrics.py           get_user_monthly_traffic() — nguồn sự thật DUY NHẤT
        payroll.py           công thức lương, idempotent
        telegram.py
        locks.py             lock Redis có TTL
      jobs/
        scheduler.py
        sync_ga4.py  check_tokens.py  uptime.py  claim_queue.py
      seed/
        bootstrap.py         khởi tạo hệ thống rỗng (không sinh dữ liệu nghiệp vụ)
    alembic/
    tests/
    pyproject.toml
    Dockerfile
    .env.example
  docker-compose.yml         postgres · redis · backend · caddy
```

---

## 3. Hợp đồng API — frontend là nguồn sự thật

`frontend/src/types/index.ts` **là** đặc tả. Pydantic schema phải khớp **từng tên field**, sai một chữ là FE vỡ.

### 9 endpoint của cột mốc "gạt công tắc"

| Endpoint | Trả về | Type FE |
|---|---|---|
| `POST /api/auth/login-json` | `{ access_token, token_type, user }` | `User` |
| `GET /api/auth/me` | user hiện tại | `User` |
| `GET /api/dashboard/queues` | mảng hàng đợi cần xử lý | `QueueItem[]` |
| `GET /api/fanpages` | danh sách fanpage | `Fanpage[]` |
| `GET /api/posts` | danh sách bài | `Post[]` |
| `GET /api/websites` | danh sách website | `Website[]` |
| `GET /api/employees` | danh sách nhân sự | `Employee[]` |
| `GET /api/teams` | danh sách team | `Team[]` |
| `GET /api/traffic?days=7\|30\|90` | chuỗi ngày | `TrafficPoint[]` |
| `GET /api/kpi` | bảng KPI đã xếp hạng | `KpiRow[]` |

### Ba chỗ phải để ý trong hợp đồng

**a) Field tổng hợp, không phải cột trong bảng.** `Fanpage` có `posts_this_month`, `views_this_month`, `views_last_month`, `assignee_name`, `team_name`, `website_domain`. Đây là kết quả join + aggregate, không lưu thẳng.

→ Phase A: tính bằng subquery trong một lần truy vấn (240 page thì thừa sức).
→ Phase B: nếu chậm thì thêm **materialized view** `fanpage_monthly_stats`, refresh bằng cron. Tuyệt đối **không** N+1 query theo từng page.

**b) `token_health` là suy ra, không lưu.** FE nhận 4 giá trị `ok | expiring | dead | missing`. BE suy từ `token_sources`:

```
missing   không có token nào gắn với page
dead      lần check gần nhất thất bại
expiring  expires_at < now + 7 ngày
ok        còn lại
```

**c) `Fanpage[]` và `Post[]` hiện trả MẢNG TRẦN, không bọc phân trang.** FE đang phân trang phía client (25 dòng/trang trên 240 page — chạy tốt).

> ⚠️ **Nợ hợp đồng đã biết.** Qua ~1.500 fanpage thì mảng trần sẽ nặng. Type `Paged<T>` đã có sẵn trong `types/index.ts` nhưng chưa dùng. Phase B đổi sang `GET /api/fanpages?page=&per_page=&q=&status=` trả `Paged<Fanpage>`, và `DataTable` chuyển sang `manualPagination`. **Đổi khi số page thật vượt 800, không đổi sớm** — làm server-side pagination lúc có 240 dòng là tối ưu sớm.

### Quy ước chung

- Ngày giờ: **ISO 8601 UTC** (`2026-12-02T03:14:00Z`). FE format bằng `Intl` theo `vi-VN`, BE không tự format.
- Lỗi: `{ "detail": "..." }` — interceptor của FE đã đọc đúng field này.
- `401` → FE tự xoá token và đá về `/login`. BE chỉ cần trả đúng mã.
- Secret (FB token, AI key, GA4 JSON, WP password) **luôn trả dạng mask** (`sk-...a93f`). Không có endpoint nào trả secret thô.

---

## 4. Schema Phase A

```sql
-- ── Người & tổ chức ────────────────────────────────────────────
CREATE TABLE teams (
  id            SERIAL PRIMARY KEY,
  name          VARCHAR(80) NOT NULL UNIQUE,
  leader_id     INT NULL,                      -- FK users, set sau khi có users
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TYPE user_role AS ENUM ('admin','manager','leader','employee','writer');

CREATE TABLE users (
  id             SERIAL PRIMARY KEY,
  email          CITEXT NOT NULL UNIQUE,
  password_hash  TEXT NOT NULL,
  full_name      VARCHAR(120) NOT NULL,
  role           user_role NOT NULL DEFAULT 'employee',
  position       VARCHAR(40) NULL,             -- 'Leader' | 'Phó Lead' | ...
  team_id        INT NULL REFERENCES teams(id) ON DELETE SET NULL,
  avatar_url     TEXT NULL,
  is_active      BOOLEAN NOT NULL DEFAULT true,
  joined_at      DATE NOT NULL DEFAULT CURRENT_DATE,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON users (team_id) WHERE is_active;

-- Tool ngoài dùng X-API-Key thay vì JWT (F-01-05)
CREATE TABLE api_keys (
  id          SERIAL PRIMARY KEY,
  name        VARCHAR(80) NOT NULL,
  key_hash    TEXT NOT NULL UNIQUE,
  scopes      TEXT[] NOT NULL DEFAULT '{}',
  last_used_at TIMESTAMPTZ NULL,
  revoked_at  TIMESTAMPTZ NULL
);

-- ── Tài sản ───────────────────────────────────────────────────
CREATE TYPE website_status AS ENUM ('live','building','down');

CREATE TABLE websites (
  id               SERIAL PRIMARY KEY,
  domain           VARCHAR(190) NOT NULL UNIQUE,
  wrap_domain      VARCHAR(190) NULL,
  ga4_property_id  VARCHAR(32) NULL,
  wp_app_password  TEXT NULL,                  -- Fernet, API trả mask
  status           website_status NOT NULL DEFAULT 'building',
  niche            VARCHAR(60) NULL,
  country          VARCHAR(8) NULL,
  lang             VARCHAR(8) NULL,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TYPE page_status  AS ENUM ('active','paused','restricted','removed');
CREATE TYPE claim_status AS ENUM ('not_claimed','queued','pending','confirmed','failed');

CREATE TABLE fanpages (
  id                 SERIAL PRIMARY KEY,
  page_id            VARCHAR(32) NOT NULL UNIQUE,   -- ID thật bên Facebook
  name               VARCHAR(190) NOT NULL,
  category           VARCHAR(80) NULL,
  status             page_status NOT NULL DEFAULT 'active',
  followers          INT NOT NULL DEFAULT 0,
  target_this_month  INT NOT NULL DEFAULT 30,       -- chỉ tiêu bài/tháng
  website_id         INT NULL REFERENCES websites(id) ON DELETE SET NULL,
  assignee_id        INT NULL REFERENCES users(id) ON DELETE SET NULL,
  owner_business_id  VARCHAR(32) NULL,
  claim_status       claim_status NOT NULL DEFAULT 'not_claimed',
  claim_eligible_at  TIMESTAMPTZ NULL,
  claim_error        TEXT NULL,
  -- khoá biên tập: FE đọc locked_by / locked_until (F-05-13)
  locked_by_id       INT NULL REFERENCES users(id) ON DELETE SET NULL,
  locked_until       TIMESTAMPTZ NULL,
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  removed_at         TIMESTAMPTZ NULL,
  views_at_removal   BIGINT NULL                    -- F-05-28 snapshot lúc gỡ
);
CREATE INDEX ON fanpages (assignee_id) WHERE status <> 'removed';
CREATE INDEX ON fanpages (website_id);

-- ── Nội dung ──────────────────────────────────────────────────
CREATE TYPE post_status AS ENUM ('draft','archived','scheduled','published','rejected');

CREATE TABLE posts (
  id            SERIAL PRIMARY KEY,
  title         VARCHAR(300) NOT NULL,
  slug          VARCHAR(220) NOT NULL,
  body          TEXT NULL,
  status        post_status NOT NULL DEFAULT 'draft',
  fanpage_id    INT NULL REFERENCES fanpages(id) ON DELETE SET NULL,
  website_id    INT NULL REFERENCES websites(id) ON DELETE SET NULL,
  author_id     INT NOT NULL REFERENCES users(id),
  video_url     TEXT NULL,
  thumbnail_url TEXT NULL,
  word_count    INT NOT NULL DEFAULT 0,
  views         BIGINT NOT NULL DEFAULT 0,
  scheduled_at  TIMESTAMPTZ NULL,
  published_at  TIMESTAMPTZ NULL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- Index này đỡ cho đếm "bài tháng này" ở cả dashboard, BXH lẫn payroll
CREATE INDEX ON posts (fanpage_id, published_at);
CREATE INDEX ON posts (author_id, created_at);
CREATE INDEX ON posts (status) WHERE status IN ('archived','scheduled');

-- ── Đo lường ──────────────────────────────────────────────────
-- 1 dòng = 1 website × 1 ngày. Upsert, không nhân đôi khi sync lại.
CREATE TABLE traffic_daily (
  website_id    INT NOT NULL REFERENCES websites(id) ON DELETE CASCADE,
  date          DATE NOT NULL,
  ga4_sessions  INT NOT NULL DEFAULT 0,        -- số DÙNG ĐỂ TÍNH LƯƠNG
  page_views    INT NOT NULL DEFAULT 0,
  fb_clicks     INT NOT NULL DEFAULT 0,        -- FB báo, chỉ để chẩn đoán
  synced_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (website_id, date)
);
CREATE INDEX ON traffic_daily (date);

-- Traffic quy về người: 1 dòng = 1 user × 1 ngày, nguồn cho BXH/KPI/lương
CREATE TABLE user_traffic_daily (
  user_id       INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  date          DATE NOT NULL,
  ga4_sessions  INT NOT NULL DEFAULT 0,
  PRIMARY KEY (user_id, date)
);

CREATE TABLE kpi_registrations (
  id                     SERIAL PRIMARY KEY,
  user_id                INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  month                  DATE NOT NULL,              -- ngày 1 của tháng
  desired_traffic        INT NOT NULL,
  desired_base_salary    BIGINT NOT NULL,
  approved_target_traffic INT NULL,                  -- admin sửa được (F-12-08)
  approved_base_salary   BIGINT NULL,
  coefficient            NUMERIC(10,4) NOT NULL DEFAULT 0.08,  -- đ/view
  note                   TEXT NULL,
  admin_feedback         TEXT NULL,
  state                  VARCHAR(20) NOT NULL DEFAULT 'pending',
  UNIQUE (user_id, month)
);

-- ── Hệ thống ──────────────────────────────────────────────────
CREATE TABLE settings (
  key         VARCHAR(80) PRIMARY KEY,
  value       JSONB NOT NULL,
  is_secret   BOOLEAN NOT NULL DEFAULT false,
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE activity_logs (
  id          BIGSERIAL PRIMARY KEY,
  user_id     INT NULL REFERENCES users(id) ON DELETE SET NULL,
  action      VARCHAR(80) NOT NULL,
  entity      VARCHAR(40) NULL,
  entity_id   VARCHAR(40) NULL,
  detail      JSONB NULL,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON activity_logs (created_at DESC);
```

Phase A **chưa** cần: `token_sources`, `permission_heartbeats`, `spy_*_snapshots`, `attendance_*`, `payroll_*`. Schema của chúng nằm ở PLAN.md §5B.14 và Module 13 — đụng tới khi tới phase tương ứng.

---

## 5. Auth & phân quyền

**Hai đường xác thực song song** (F-01-05):

| | Dùng cho | Header |
|---|---|---|
| JWT | giao diện web | `Authorization: Bearer <token>` |
| API key | tool ngoài | `X-API-Key: <key>` |

- **Không** self-signup, **không** quên mật khẩu (F-01-09). Admin tạo tài khoản.
- Access token sống **8 giờ** (ca làm việc), không refresh token ở Phase A.
- **Độ dài mật khẩu tối thiểu là MỘT con số** — `core/security.py::MIN_PASSWORD_LENGTH`
  (hiện 10). `EmployeeCreate`, `EmployeeUpdate`, `PasswordChangeIn` và script
  `bootstrap` đều đọc từ đó. Trước đây bootstrap bắt 10 còn schema cho 8, nên luật
  chặt hơn chỉ là một bước làm khó lúc khởi tạo: đổi mật khẩu phát là lách được.
- **Token không thu hồi được từ server** (không có blacklist ở phase này). Đổi mật
  khẩu *không* đá các phiên đang mở ở máy khác ra — `/auth/logout` chỉ ghi log. UI
  nói thẳng điều này trong dialog đổi mật khẩu thay vì làm ra vẻ đã vô hiệu hoá.
- **`GET /settings/ai/config` mở cho mọi người đăng nhập**, không chỉ admin. Hàm
  dựng nó tên là `public_config` và theo thiết kế đã không trả API key. Để
  `RequireAdmin` thì màn AI Writer — mở cho mọi role — đọc không được, `api_key_set`
  thành `false`, màn báo "Chưa cấu hình AI" và giấu nút Viết bài mới: tính năng
  hỏng với 4/5 role trong khi AI đang cấu hình đầy đủ. Phần riêng của admin là
  `base_url` (admin tự gõ, có thể là proxy riêng) và danh mục `providers` — hai
  khoá này bị loại khỏi response của người không phải admin.
- **`FanpageOut` trả cả ba chiều phân loại** (`niche` / `country` / `language`, kèm id).
  Model có ba cột đó từ đầu và `GET /fanpages` nhận đủ ba tham số lọc, nhưng response
  không trả tên ra — nên UI không lọc được theo chủ đề / quốc gia / ngôn ngữ dù backend
  đã sẵn sàng. Ba `aliased(CatalogItem)` riêng, vì join thẳng `CatalogItem` ba lần sẽ bị
  gộp thành một.
- **`/fanpages/{id}/holders`** (GET / POST / DELETE) — gán, gỡ **một** người khỏi **một**
  page. `/fanpages/assign` là chuyện khác: nó nhận cả danh sách page của một người và
  *thay thế toàn bộ*, nên muốn thêm một người vào một page thì phải đọc danh sách cũ, chèn
  rồi gửi lại — hai người thao tác cùng lúc là mất của người gửi trước. DELETE đi qua
  `holdings.remove` nên vẫn chốt `views_at_removal` vào lịch sử cầm page (F-05-28).
- **`/fanpages/bulk/check-token` và `/fanpages/bulk/sync-status`** — thao tác hàng loạt,
  trần **50 page/lần** vì mỗi page là ít nhất một cuộc gọi sang Facebook; chọn 240 page
  bấm một phát là dính rate limit của Meta và cả lô hỏng chứ không chỉ vài page cuối.
  Một page lỗi không làm hỏng cả lô: bắt lỗi từng page, trả về nguyên nhân riêng.
  Quyền giữ đúng như nút trên từng dòng (leader / manager), không nghĩ ra luật mới.
  Logic hỏi Page Integrity API đã tách khỏi router sang `services/facebook.sync_page_status`
  để hai đường gọi (một page / hàng loạt) không lệch nhau.
- **Bản ghi traffic phải gắn vào website, fanpage HOẶC bài viết.** Không trường nào
  bắt buộc riêng lẻ, nên trước đây `POST /traffic/records` với body rỗng tạo ra một
  dòng không thuộc về ai — nằm trong đúng bảng mà báo cáo và bảng lương đọc.
  `model_validator` chặn ở schema; nút Ghi nhận trên UI cũng tắt khi chưa chọn gì.
- **FE không tin role lưu ở máy người dùng.** localStorage chỉ giữ token; mỗi lần
  mở app FE gọi `GET /auth/me` để lấy lại danh tính và quyền, nên server là nơi duy
  nhất quyết định role. Chi tiết → [`UI.md §6`](UI.md).
- **Quyền hiệu dụng tính ở một chỗ duy nhất** — mirror đúng `effectiveRole()` bên FE:

```python
PROMOTED = {"Leader", "Phó Lead", "Phó Leader"}
RANK = {"writer": 0, "employee": 1, "leader": 2, "manager": 3, "admin": 4}

def effective_role(user) -> str:
    if user.role == "employee" and user.position in PROMOTED:
        return "leader"
    return user.role
```

> ⚠️ FE **đã có** hàm này. Hai bên phải cho cùng kết quả. Có một test so sánh 2 bảng chân trị là đủ chặn lệch.

### Cổng chặn quan trọng nhất của cả hệ thống

`F-05-14` / `F-05-15` — bản gốc chỉ chặn ở frontend nên **bypass được bằng DevTools**. BE **phải** kiểm lại:

```python
# Writer chỉ được đẩy bài sang 'archived' (chờ duyệt),
# và chỉ khi hôm nay chưa đạt chỉ tiêu bài của công ty.
can_submit = (
    effective_role(user) == "writer"
    and requested_status == "archived"
    and user_today_posted < company_daily_post_target
)
```

Mọi đổi `status` của post đi qua **một** hàm `transition_post_status()`, không rải `if` trong từng endpoint.

---

## 6. Bốn luật chống bug đã biết trước

Lấy từ PLAN.md PHẦN V — đây là những lỗi làm mất lòng tin, không chỉ là bug kỹ thuật.

1. **Traffic chỉ có một nguồn sự thật.** `services/metrics.py :: get_user_monthly_traffic(user_id, month)`. Dashboard, BXH, KPI, Payroll **đều gọi hàm này**. Ba module tự tính ra ba số khác nhau là bug chí mạng và rất dễ xảy ra.
2. **Mọi call Graph API đi qua `services/facebook.py`.** Pin version ở một hằng số. Meta đổi version thì sửa một dòng.
3. **GA4 trễ ~48h → luôn sync lại 3 ngày gần nhất**, bằng `INSERT ... ON CONFLICT DO UPDATE`. Không bao giờ `INSERT` trần.
4. **Payroll idempotent.** Chạy lại `calculate-auto` 10 lần ra cùng kết quả. **Không ghi đè `contract_base_salary`.** Log mọi lần tính lại.

---

## 7. Lộ trình

Ước lượng cho **một người full-time**. Nếu bro code song song thì chia theo phase, không chia theo file.

### Phase A — Gạt công tắc · ~5 ngày

| | Việc | Ngày |
|---|---|---|
| A1 | `docker-compose.yml` (postgres + redis + backend + caddy), skeleton FastAPI, `config.py`, `db.py`, healthcheck | 0,5 |
| A2 | Models + migration đầu tiên cho schema §4 | 1 |
| A3 | Auth: hash mật khẩu, JWT, `X-API-Key`, `deps.py`, `effective_role`. Endpoint `login-json` + `me` | 1 |
| A4 | `seed.py` sinh **đúng bộ dữ liệu mock của FE** (6 team, 32 nhân sự, 14 website, 240 fanpage, 420 bài, 90 ngày traffic) | 0,5 |
| A5 | 7 endpoint đọc còn lại + Pydantic schema khớp từng field | 1,5 |
| A6 | CORS, `{detail}` cho mọi lỗi, `VITE_USE_MOCK=0`, chạy `npm run smoke` với BE thật | 0,5 |

**Xong Phase A nghĩa là:** `docker compose up` → mở FE → đăng nhập bằng tài khoản trong DB → 8 màn đầy đủ chạy data thật. Chưa sửa được gì, nhưng **nhìn được hết**.

### Phase B — Ghi dữ liệu · ~6 ngày

CRUD thật cho những gì FE đã có nút bấm:

| | Việc | Ngày |
|---|---|---|
| B1 | Fanpage: tạo/sửa/gỡ · đổi người phụ trách · gắn website · **cascade khi gỡ trong 1 transaction** (F-05-29) + snapshot views (F-05-28) | 1,5 |
| B2 | Khoá biên tập bằng Redis **có TTL** (F-05-13) — bản gốc thiếu TTL nên page treo cả ngày | 0,5 |
| B3 | Post: CRUD + `transition_post_status()` + **cổng chặn kiểm ở BE** (F-05-15) | 1,5 |
| B4 | Website + domain bọc CRUD, nút Ping test | 1 |
| B5 | Nhân sự + Team CRUD, admin tạo tài khoản | 1 |
| B6 | `settings` + Fernet + API trả mask, `activity_logs` ghi mọi hành động ghi | 0,5 |

Cuối Phase B: đổi `GET /api/fanpages` sang `Paged<Fanpage>` **nếu** số page thật đã vượt 800.

### Phase C — Đo lường thật · ~5 ngày

| | Việc | Ngày |
|---|---|---|
| C1 | `services/ga4.py` — GA4 Data API, batch theo domain, không loop từng ngày (quota 25k/ngày) | 1,5 |
| C2 | Cron sync GA4, upsert 3 ngày gần nhất | 0,5 |
| C3 | `get_user_monthly_traffic()` + `user_traffic_daily` | 1 |
| C4 | `/api/traffic` trả số thật, `/api/dashboard/queues` tính từ DB | 0,5 |
| C5 | KPI: đăng ký · duyệt có sửa · tính % đạt từ traffic thật | 1,5 |

### Phase D — Graph API · ~4 ngày · **CHẶN BỞI PROBE**

> 🔴 **Không bắt đầu Phase D trước khi chạy `scripts/probe_meta.py`.** Kết quả P5/P6/P9 quyết định kiến trúc token: System User token vĩnh viễn hay phải rotate 60 ngày. Code trước rồi sửa sau là làm lại từ đầu.

| | Việc | Ngày |
|---|---|---|
| D1 | `token_sources` + harvest qua `/me/accounts` (F-5B-02, F-5B-03) | 1 |
| D2 | System User token + `rotate_mode` + cron rotate ngày thứ 50 (F-5B-04, F-5B-05) | 1 |
| D3 | Claim page vào BM + **throttle hàng đợi N page/ngày** (F-5B-06, F-5B-07) — claim ồ ạt bị **khoá BM**, mất sạch page đã claim | 1 |
| D4 | `permission_heartbeats` giữ quyền khỏi rụng sau 90 ngày · `debug_token` · đọc `X-Business-Use-Case-Usage` để backoff (F-5B-08, F-5B-11, F-5B-12) | 1 |

### Phase E — HRM & Lương · ~6 ngày

Module 13 (25 chức năng) — nặng nhất và **nhạy cảm nhất**. Công thức lương trong PLAN.md là **tái dựng từ UI của hệ thống tham khảo**, chưa đối chiếu nghiệp vụ thật.

> ⚠️ **Trước khi code Phase E phải chốt công thức với bro bằng 3 case thật** (một người đủ giờ, một người thiếu giờ, một người có phạt + ứng). Tính sai lương là mất lòng tin, không phải mất một sprint.

### Phase F — Còn lại · ~5 ngày

AI Writer (job nền + poll) · Auto Video (queue tối đa 3 job, service riêng để FFmpeg không giết API) · Spy Ideas · Báo cáo & export Excel · Telegram alert.

### Tổng

| Phase | Ngày |
|---|---|
| A — gạt công tắc | 5 |
| B — ghi dữ liệu | 6 |
| C — đo lường thật | 5 |
| D — Graph API *(chặn bởi probe)* | 4 |
| E — HRM & lương *(chặn bởi chốt công thức)* | 6 |
| F — còn lại | 5 |
| **Tổng** | **~31 ngày công** |

Cộng FE đã xong thì khớp với ước lượng ~12,5 tuần solo trong PLAN.md PHẦN IV.

---

## 8. Deploy

File thật đã có sẵn ở gốc repo: [`docker-compose.yml`](../docker-compose.yml),
[`Caddyfile`](../Caddyfile), [`backend/Dockerfile`](../backend/Dockerfile).

```bash
cp backend/.env.example backend/.env    # ĐỔI SECRET_KEY và FERNET_KEY
cd frontend && npm ci && npm run build
cd .. && docker compose up -d
```

Bốn service: `db` (Postgres 16) · `api` (tự chạy `alembic upgrade head` khi khởi
động) · `web` (Caddy phục vụ `frontend/dist` **và** proxy `/api`) · `backup`
(`pg_dump` hằng ngày, giữ 14 bản).

- Một VPS, một tên miền. FE và API **cùng origin** → không CORS, không hai lần deploy.
- Caddy tự lo HTTPS khi đổi `:80` trong Caddyfile thành tên miền thật.
- `ENABLE_SCHEDULER=1` chỉ đặt ở **một** bản chạy. Hai scheduler cùng trỏ vào một DB
  sẽ cùng gọi Facebook và cùng ghi traffic.
- Mất `FERNET_KEY` là mất toàn bộ token đã mã hóa — backup tách khỏi database.
- Mất DB là mất toàn bộ lịch sử traffic; GA4 không cho lấy lại quá 14 tháng.

## 9. Định nghĩa "xong" cho mỗi phase

Một phase xong khi đủ cả bốn:

1. `alembic upgrade head` chạy sạch trên DB trống
2. `pytest` xanh, có test cho mọi công thức tiền và mọi cổng chặn quyền
3. `npm run smoke` (19 route) xanh **với `VITE_USE_MOCK=0`**
4. Mã chức năng tương ứng trong [FEATURES.md](FEATURES.md) đã tick

---

## 10. Ba thứ vẫn cần bro quyết

Đã build theo hướng đề xuất để không đứng chờ. Ba câu này vẫn còn giá trị:

| | Câu hỏi | Hệ quả nếu đổi ý |
|---|---|---|
| 1 | **Multi-tenant hay không?** | Hiện **không**. Đổi ý thì phải thêm `company_id` vào 38 bảng và mọi query — càng muộn càng đắt |
| 2 | **Chạy `scripts/probe_meta.py` rồi gửi output** | Chưa xác nhận được kiến trúc token/claim thật. Code Graph API đã viết xong nhưng chưa gọi thật lần nào |
| 3 | **Chốt công thức lương bằng 3 kỳ thật** | Bảng lương đang chạy với mức mặc định. **Đừng dùng để trả tiền trước khi đối chiếu tay 3 kỳ** |

Câu 2 nên làm sớm: Business Verification (nếu Meta yêu cầu) là thứ duy nhất không
nằm trong tay mình, mất vài ngày đến vài tuần.
