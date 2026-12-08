# DashPage — DANH MỤC CHỨC NĂNG

Checklist build. Mỗi dòng = 1 chức năng làm được / test được độc lập.
Chi tiết nghiệp vụ, schema, công thức → [PLAN.md](PLAN.md).
Frontend đã dựng, stack & quy ước UI → [UI.md](UI.md).
Lộ trình backend theo giai đoạn → [BACKEND.md](BACKEND.md).

> ## ✅ Đã build: 188/246 chức năng (+13/13 mục module G)
>
> Backend 99 test pass. Frontend 19/19 màn PASS smoke test
> trên dữ liệu thật từ backend — **không còn lớp mock trong mã nguồn**. Smoke test
> xanh cả trên DB có dữ liệu lẫn DB vừa khởi tạo rỗng. 71/71 thao tác ghi gọi được thật.
>
> **58 mục còn lại** được đánh dấu ⏳ kèm lý do ngay tại dòng của nó. 7 mục cần credential
> thật (Meta, SMTP) hoặc engine render video / scraper; số còn lại sửa trong **đợt 5** —
> xem [GAP_PLAN.md](GAP_PLAN.md) (rà soát 08/12/2026).
>
> **+13 mục module G** (11 chức năng bản gốc có mà mình thiếu + 2 lỗi) — xem
> [GAP_PLAN.md](GAP_PLAN.md).
>
> Cách chạy → [`../backend/README.md`](../backend/README.md) · tình trạng chi tiết → [BACKEND.md](BACKEND.md)

## Cách đọc

| | |
|---|---|
**ID** | `F-<module>-<số>`. Dùng làm mã task, mã commit, mã test case |
| **Ai dùng** | `A` admin · `M` manager · `L` leader (nâng quyền qua `profile.position`) · `E` employee · `W` writer · `SYS` cron/hệ thống · `EXT` tool ngoài qua `X-API-Key` |
| **P** | Phase theo roadmap PLAN.md PHẦN IV |
| **☐** | tick khi xong cả BE + FE + test |

**Tổng: 246 chức năng / 14 module + 1 module nâng cấp + 4 nhóm xuyên suốt.**

| Module | Tên | Số CN | Phase |
|---|---|---|---|
| 1 | Auth & Phân quyền | 9 | 1 |
| 2 | Dashboard | 14 | 4 |
| 3 | Nhân sự & Teams | 17 | 1 |
| 4 | Danh mục & Settings | 18 | 1 |
| 5 | Quản lý Fanpages | 35 | 2 |
| 5B | Nâng cấp Graph API | 14 | 2–6 |
| 6 | Websites + Domain bọc | 12 | 2 |
| 7 | CMS Bài viết | 21 | 3 |
| 8 | AI Writer | 6 | 3 |
| 9 | Auto Video | 8 | 6 |
| 10 | Traffic + GA4 + Revenue | 15 | 4 |
| 11 | Báo cáo & BXH | 10 | 4 |
| 12 | KPI Traffic | 11 | 5 |
| 13 | Chấm công & Lương | 25 | 5 |
| 14 | Spy Ideas | 8 | 6 |
| X | Xuyên suốt (Telegram/Cron/Log/UI) | 23 | mọi phase |

---

# MODULE 1 — Auth & Phân quyền · Phase 1

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-01-01 | Đăng nhập bằng email + password, trả JWT | tất cả |
| ☑ | F-01-02 | `POST /api/auth/login` (form-data, chuẩn OAuth2) cho tool ngoài | EXT |
| ☑ | F-01-03 | `POST /api/auth/login-json` (JSON) cho frontend | tất cả |
| ☐ | F-01-04 | `GET /api/auth/me` trả user + profile + role + danh sách fanpage — ⏳ *đợt 5c: /auth/me chưa kèm danh sách page* | tất cả |
| ☑ | F-01-05 | Xác thực song song: JWT cho UI, `X-API-Key` cho tool ngoài | EXT |
| ☑ | F-01-06 | RBAC 4 role + nâng quyền theo `profile.position` ∈ {Leader, Phó Lead, Phó Leader} | SYS |
| ☑ | F-01-07 | User profile bar: tên, badge role, nút đăng xuất | tất cả |
| ☑ | F-01-08 | Toggle dark/light theme, lưu lựa chọn | tất cả |
| ☑ | F-01-09 | **Không** có self-signup, **không** có forgot-password — admin tạo tài khoản | A |

---

# MODULE 2 — Dashboard · Phase 4

> Làm **sau** Phase 1–3 vì cần data thật để hiển thị.

### Dashboard nhân viên / writer

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-02-01 | Banner cảnh báo chỉ tiêu ngày: "Đã đăng X/Y bài · Còn thiếu Z" | E W |
| ☑ | F-02-02 | 4 stat card: Fanpage đang quản lý / Chỉ tiêu ngày / Đã đăng hôm nay / Bài còn thiếu | E W |
| ☑ | F-02-03 | **Tính `bai_con_thieu` = Σ per-page `max(0, limit − today)`**, KHÔNG phải `max(0, Σlimit − Σtoday)` | SYS |
| ☑ | F-02-04 | Khối hiệu suất views: 3 ngày / 10 ngày / tháng | E W |
| ☐ | F-02-05 | Khối tiến độ KPI tháng + progress bar % + lương cơ bản nếu đạt — ⏳ *đợt 5c: chưa hiện lương cơ bản nếu đạt* | E W |
| ☑ | F-02-06 | Bảng chi tiết từng fanpage: Chỉ tiêu/ngày · Hôm nay · Tuần này · Tháng | E W |
| ☑ | F-02-07 | State: chưa được phân page → "Bạn chưa được phân quyền quản lý Fanpage nào." | E W |
| ☑ | F-02-08 | State: đạt chỉ tiêu → banner xanh "✅ Đã Đạt Chỉ Tiêu!" | E W |
| ☐ | F-02-09 | State: chưa đăng ký KPI → CTA "Đăng Ký KPI Ngay →" — ⏳ *đợt 5c: nút đăng ký KPI dựa sai điều kiện* | E W |
| ☑ | F-02-10 | State: KPI chờ duyệt → "⏳ Đang chờ duyệt" | E W |

### Dashboard admin / manager / leader

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-02-11 | 4 stat card hệ thống: tổng nhân sự / fanpage / website / website DOWN | A M L |
| ☑ | F-02-12 | Banner đỏ "🚨 Cảnh báo khẩn cấp (Uptime Incident Detected)" | A M L |
| ☑ | F-02-13 | BXH lượt xem nhân sự, badge 🥇🥈🥉, filter tháng này / tháng vừa rồi | A M L |
| ☐ | F-02-14 | Log hoạt động gần nhất (distribution logs) — ⏳ *đợt 5a: đang hiện log chung, chưa phải log phân phối* | A M L |
---

# MODULE 3 — Nhân sự & Teams · Phase 1

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-03-01 | Danh sách nhân sự: bảng + search theo tên/username/email + phân trang | A M |
| ☑ | F-03-02 | Cột Kiểm duyệt: toggle `requires_review` (Yêu cầu duyệt / Bỏ qua duyệt) | A |
| ☐ | F-03-03 | Tạo nhân sự: name, username, email, password, role, team, `requires_review`, ghi chú — ⏳ *đợt 5c: form tạo thiếu username + bật/tắt duyệt bài* | A |
| ☐ | F-03-04 | Nút "Tạo tài khoản & Gửi Email kích hoạt" — ⏳ *chưa có SMTP nên không gửi email kích hoạt* | A |
| ☑ | F-03-05 | Sửa nhân sự | A |
| ☑ | F-03-06 | Vô hiệu hóa nhân sự (**soft-delete**, giữ audit trail) | A |
| ☑ | F-03-07 | Modal hồ sơ chi tiết: 12 field (mã NV, chức vụ, SĐT, ngày sinh, ngày vào làm, quê quán, trường, ngành, Telegram, ghi chú…) | A M |
| ☑ | F-03-08 | Field trống hiện "Chưa cập nhật" / "Chưa thiết lập" | A M |
| ☑ | F-03-09 | **Modal phân quyền fanpage**: checkbox từng page + input `bài/ngày` riêng từng page | A M L |
| ☑ | F-03-10 | Gỡ quyền page khỏi 1 nhân sự | A M L |
| ☑ | F-03-11 | Payload `{user_id, fanpages:[{fanpage_id, daily_post_limit}], role_on_page}` | SYS |
| ☑ | F-03-12 | Xem API Key (ẩn mặc định, nút "Hiện API Key") + nút Sao chép | A |
| ☑ | F-03-13 | Cấp lại API Key, có cảnh báo "key hiện tại sẽ mất hiệu lực" | A |
| ☑ | F-03-14 | Thu hồi API Key | A |
| ☐ | F-03-15 | Modal tài liệu kết nối cho hệ thống ngoài — tab cURL + tab Python, 4 ví dụ sẵn — ⏳ *đợt 5b: manager không vào được; chưa là modal cURL/Python* | A M |
| ☐ | F-03-16 | CRUD Teams — ⏳ *đợt 5c: chưa sửa được team (tên, leader)* | A M |
| ☐ | F-03-17 | Gán nhân sự vào team — ⏳ *đợt 5b: manager không gán được nhân sự vào team* | A M |
---

# MODULE 4 — Danh mục & Settings · Phase 1

### Danh mục

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☐ | F-04-01 | CRUD Chủ đề (Categories) — tên + slug — ⏳ *đợt 5b/5c: manager thấy nút nhưng backend chỉ admin; chưa sửa được tên/slug* | A |
| ☐ | F-04-02 | CRUD Ngôn ngữ (Languages) — mã + tên — ⏳ *đợt 5b/5c: như F-04-01* | A |
| ☐ | F-04-03 | CRUD Quốc gia (Countries) — mã + tên — ⏳ *đợt 5b/5c: như F-04-01* | A |
| ☑ | F-04-04 | Chặn xóa danh mục đang được fanpage/website tham chiếu | SYS |

### Cấu hình

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-04-05 | Chỉ tiêu bài viết công ty (số bài/ngày, default **25**) | A |
| ☑ | F-04-06 | `GET /api/settings/company-daily-post-target` trả **cả** `target` **và** `user_today_posted` | SYS |
| ☑ | F-04-07 | Cấu hình AI: provider (openai/gemini/deepseek/openrouter) | A |
| ☑ | F-04-08 | Dropdown model theo provider, có nhãn "(Khuyên dùng)" | A |
| ☑ | F-04-09 | Base URL tự fill theo provider | A |
| ☑ | F-04-10 | API key AI (masked khi trả về) + Target Words | A |
| ☑ | F-04-11 | Nút "Kiểm Tra Kết Nối AI" | A |
| ☑ | F-04-12 | Telegram: Bot Token + 4 Chat ID (chung / admin / leader / traffic) | A |
| ☑ | F-04-13 | 4 toggle bật/tắt từng loại thông báo Telegram | A |
| ☑ | F-04-14 | 4 nút test Telegram: tin thử · báo cáo 8h leader · báo cáo thiếu bài · traffic 3 ngày | A |
| ☑ | F-04-15 | Dán JSON Service Account GA4 | A |
| ☑ | F-04-16 | CRUD GA4 Domain: Tên domain · GA4 ID · Nhà quảng cáo · Quốc gia | A |
| ☑ | F-04-17 | Đổi trạng thái GA4 domain bằng cách click trực tiếp trên bảng | A |
| ☑ | F-04-18 | Mã hóa secret khi lưu (Fernet) + mask khi trả API + không ghi log | SYS |

---

# MODULE 5 — Quản lý Fanpages · Phase 2

> ⚠️ Module khó nhất. Logic cốt lõi ở F-05-14. Chi tiết: PLAN.md Module 5.

### Tab 5.1 — Danh sách

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-05-01 | Bảng fanpage 10 cột | tất cả |
| ☑ | F-05-02 | **6 filter**: search (tên HOẶC `fb_page_id`) · chủ đề · quốc gia · ngôn ngữ · tình trạng hoạt động · tình trạng tương tác | tất cả |
| ☑ | F-05-03 | **3 trục trạng thái độc lập** — `status` (token) · `activity_status` (3 giá trị) · `engagement_status` | SYS |
| ☑ | F-05-04 | Badge màu: `active`→success · `archived`→info · `suspended`→danger | tất cả |
| ☐ | F-05-05 | Tích hợp fanpage mới: FB Page ID · tên · niche · geo · lang · token · 3 trạng thái · website liên kết — ⏳ *đợt 5c: form thiếu chủ đề/quốc gia/ngôn ngữ/engagement* | A M |
| ☑ | F-05-06 | Menu 7 thao tác/dòng: Thống kê · Cập nhật trạng thái · Cập nhật số bài · Check token · Sửa · Xóa · Khóa/Mở khóa | theo role |
| ☑ | F-05-07 | Sửa / xóa fanpage (soft-delete) | A M |

### Khóa biên tập

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-05-08 | **Khóa thủ công** — user tự bấm, KHÔNG auto khi đăng bài | E W |
| ☑ | F-05-09 | Mở khóa | chủ khóa, A |
| ☐ | F-05-10 | `GET /api/fanpages/lock-statuses` → cột hiển thị 3 state: 🔓 Trống · 🔒 Bạn đang giữ Khóa · 🔒 {tên người khác} — ⏳ *đợt 5c: chưa có cột trạng thái khóa 3 giá trị* | tất cả |
| ☑ | F-05-11 | Tooltip "Khóa bởi: {name}" khi người khác giữ khóa | tất cả |
| ☑ | F-05-12 | Trả **409 Conflict** khi khóa page người khác đang giữ | SYS |
| ☑ | F-05-13 | ⚠️ **Thêm TTL cho khóa** — bản gốc không có, page bị treo cả ngày nếu người khóa quên mở | SYS |

### Tab 5.3 (a) — Yêu cầu đổi trạng thái

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-05-14 | **🎯 CỔNG CHẶN CỐT LÕI** — chặn khi **đồng thời** `role==='writer'` AND `requested==='archived'` AND `user_today_posted < company_target` | SYS |
| ☐ | F-05-15 | Check cổng chặn ở **cả FE và BE** — bản gốc chỉ có FE nên bypass được bằng gọi API trực tiếp — ⏳ *đợt 5c: UI chưa kiểm chặn trước* | SYS |
| ☑ | F-05-16 | Xin `suspended` **KHÔNG** bị chặn (sự cố ngoài ý muốn, phải báo được) | SYS |
| ☑ | F-05-17 | Modal prefill `activity_status` + `engagement_status` hiện tại của page | E W |
| ☑ | F-05-18 | Gửi request `POST /api/fanpages/status-requests` | E W |
| ☑ | F-05-19 | Duyệt / từ chối request (bắt buộc `rejection_note` khi từ chối) | A M L |
| ☑ | F-05-20 | Duyệt → cập nhật `activity_status` + `engagement_status` | SYS |
### Tab 5.3 (b) — Yêu cầu đổi chỉ tiêu bài

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-05-21 | Modal load tất cả page đang cầm, `old_limit`/`new_limit` default **4** | E W |
| ☑ | F-05-22 | **4 validation theo đúng thứ tự**, fail cái nào dừng tại đó | SYS |
| ☑ | F-05-23 | VL#2 báo **đích danh page nào** sai (`new_limit < 1`), không báo chung | SYS |
| ☑ | F-05-24 | VL#3 chặn request rỗng (không page nào đổi) | SYS |
| ☑ | F-05-25 | VL#4 so `Σ new_limit` với `company_target` — **so cấu hình, KHÔNG so bài đã đăng** | SYS |
| ☑ | F-05-26 | Duyệt → cập nhật `user_fanpages.daily_post_limit` từng page trong `limits[]` | SYS |
### Tab 5.4 — Lịch sử cầm page

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-05-27 | Bảng lịch sử, sort theo `removed_at`, có `tfoot` tổng views | A M L |
| ☑ | F-05-28 | **Snapshot `traffic_this_month` tại thời điểm gỡ page** — query lại sau sẽ ra số của người đang cầm | SYS |
| ☑ | F-05-29 | Cascade duyệt archived/suspended trong **1 transaction**: update status → gỡ `user_fanpages` → insert `page_holding_history` | SYS |
| ☐ | F-05-30 | Map badge `reason`: archived→Lưu kho (vàng) · suspended→Đình chỉ (đỏ) · khác→Thu hồi({reason}) (xám) — ⏳ *đợt 5c: map nhãn lịch sử sai (luôn ra 'Thu hồi')* | A M L |
### Tab 5.2 + 5.5 + token

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-05-31 | Tab 5.2 báo cáo traffic theo page, filter tháng/năm, so sánh kỳ | tất cả |
| ☑ | F-05-32 | Tab 5.5 tổng quan page **bị đình chỉ** theo 3 chiều quốc gia / ngôn ngữ / chủ đề | A M L |
| ☑ | F-05-33 | Modal thống kê page — 3 sub-tab: Nhân sự & Domain bọc · Quản lý Access Tokens · Biểu đồ | A M L |
| ☐ | F-05-34 | CRUD nhiều token/page, check từng token — ⏳ *đợt 5b: manager không quản lý được token page* | A M |
| ☑ | F-05-35 | Gán / gỡ nhân sự trực tiếp từ modal thống kê page | A M L |

---

# MODULE 5B — Nâng cấp Graph API · Phase 2–6

> Research 12/2026. Chi tiết PLAN.md §5B.0–5B.14. **Chạy F-5B-01 trước tiên.**

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☐ | F-5B-01 | **Chạy `scripts/probe_meta.py` P1–P11** — xác nhận kiến trúc trước khi code — ⏳ *chưa chạy probe_meta.py — cần tài khoản Meta thật* | A |
| ☑ | F-5B-02 | Bảng `token_sources` — nguồn token (user / system_user / partner_bm) | SYS |
| ☑ | F-5B-03 | Harvest token qua `/me/accounts`, gắn `source_id` vào từng page token | SYS |
| ☑ | F-5B-04 | **System User token** + `rotate_mode` (never_expires / rotate_60d) | SYS |
| ☐ | F-5B-05 | Cron rotate SU token ngày thứ 50 (refresh → deploy → revoke) — ⏳ *cron mới NHẮC rotate, chưa tự refresh → deploy → revoke* | SYS |
| ☑ | F-5B-06 | **Claim page vào BM** `POST /{BM_ID}/owned_pages` + `claim_status` + `claim_eligible_at = +7 ngày` | A |
| ☑ | F-5B-07 | ⚠️ **Throttle hàng đợi claim, N page/ngày** — claim ồ ạt bị **khóa BM** | SYS |
| ☑ | F-5B-08 | `permission_heartbeats` — cron tháng đụng mọi permission để **giữ quyền khỏi rụng sau 90 ngày** | SYS |
| ☑ | F-5B-09 | **Page Integrity API** `/{PAGE_ID}/page_status` → auto-map sang `activity_status` | SYS |
| ☐ | F-5B-10 | Webhook `business_integrity` thay polling (realtime) — ⏳ *chưa có webhook business_integrity (đang polling)* | SYS |
| ☑ | F-5B-11 | Check token đúng cách bằng `debug_token` (không phải gọi thử endpoint) | SYS |
| ☑ | F-5B-12 | Layer rate limit đọc `X-Business-Use-Case-Usage` + backoff | SYS |
| ☐ | F-5B-13 | **`spy_page_snapshots`** — poll `fan_count`/`followers_count` hằng ngày, tự dựng time-series — ⏳ *đợt 5a: chưa có code ghi spy_page_snapshots* | SYS |
| ☑ | F-5B-14 | **`spy_post_snapshots`** + `velocity = Δreactions/Δt` → xếp hạng theo **tốc độ** viral | SYS |

---

# MODULE 6 — Websites + Domain bọc + Uptime · Phase 2

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-06-01 | Danh sách website vệ tinh, 9 cột | A M |
| ☐ | F-06-02 | Khai báo website: domain · niche · geo · lang — ⏳ *đợt 5c: form thiếu chủ đề + ngôn ngữ* | A M |
| ☑ | F-06-03 | **GA4 Property ID** — bắt buộc để sync KPI | A M |
| ☑ | F-06-04 | **WordPress REST API key / Application Password** — để đăng bài tự động | A M |
| ☑ | F-06-05 | Tên miền hiển thị Ads (Ads Website), để trống được | A M |
| ☐ | F-06-06 | Liên kết fanpage ↔ website (multi-select) — ⏳ *đợt 5c: chưa chọn nhiều fanpage liên kết* | A M |
| ☑ | F-06-07 | Nút Ping test từng website ngay trên bảng | A M |
| ☑ | F-06-08 | CRUD domain bọc (Vercel): domain bọc → website gốc | A M |
| ☑ | F-06-09 | Search + filter domain bọc theo niche/country/lang | A M |
| ☑ | F-06-10 | Cron uptime check + ghi log | SYS |
| ☑ | F-06-11 | Bảng log uptime: website · trạng thái · response time · error · thời gian | A M |
| ☑ | F-06-12 | Bắn Telegram khi website DOWN | SYS |

---

# MODULE 7 — CMS Bài viết · Phase 3

> Lõi hệ thống.

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☐ | F-07-01 | Danh sách bài viết + search tiêu đề/nội dung — ⏳ *đợt 5c: chỉ tìm theo tiêu đề* | tất cả |
| ☑ | F-07-02 | Filter thời gian: Tất cả · Hôm nay · Hôm qua · Tuần này · Tháng này · Tùy chọn (Từ/Đến) | tất cả |
| ☑ | F-07-03 | **5 trạng thái**: draft · pending · approved · published · rejected (+ "Lý do: …") | SYS |
| ☑ | F-07-04 | Content dài → Xem thêm / Thu gọn | tất cả |
| ☐ | F-07-05 | Phân trang Đầu/Trước/1 2 3/Sau/Cuối + "Hiển thị X đến Y trên tổng N" — ⏳ *đợt 5c: phân trang chưa có số trang + 'Hiển thị X–Y / N'* | tất cả |
| ☑ | F-07-06 | Nút theo status: Gửi Duyệt (draft) · Đăng ngay / Đăng Fanpage (approved) | E W |
| ☑ | F-07-07 | Editor: tiêu đề web **+ tiêu đề fanpage riêng** | E W |
| ☑ | F-07-08 | Content rich text / markdown + ảnh thumbnail URL | E W |
| ☑ | F-07-09 | Chọn fanpage mục tiêu — **bắt buộc** | E W |
| ☑ | F-07-10 | Chọn domain bọc từ `cloaked_domains` | E W |
| ☑ | F-07-11 | `publish_type`: auto (qua API) / manual (đăng tay) | E W |
| ☑ | F-07-12 | Hẹn giờ `scheduled_at` | E W |
| ☑ | F-07-13 | **First comment**: text + link | E W |
| ☑ | F-07-14 | Nút "+ Thêm l.facebook.com" → prefix `https://l.facebook.com/l.php?u=` | E W |
| ☐ | F-07-15 | Nút copy first comment (cả ở list và ở editor) — ⏳ *đợt 5c: editor chưa có nút copy first comment* | E W |
| ☐ | F-07-16 | Link trống → tự lấy link bài WordPress — ⏳ *đợt 5a: không form nào gửi website_id nên không đẩy WordPress* | SYS |
| ☑ | F-07-17 | Đăng lên Fanpage qua Graph API + đăng first comment | SYS |
| ☐ | F-07-18 | Hẹn giờ đăng → "Đã hẹn giờ đăng bài lên Fanpage thành công." — ⏳ *đợt 5c: 'Đăng ngay' bỏ qua giờ hẹn; thiếu thông báo hẹn giờ* | SYS |
| ☑ | F-07-19 | Xác nhận **đăng tay**: nhập Live Link → "Đã xác nhận đăng tay thành công." | E W |
| ☐ | F-07-20 | Màn duyệt bài: Phê duyệt & Xuất bản / Từ chối (bắt buộc lý do) → về nháp — ⏳ *đợt 5c: chưa có 'Phê duyệt & Xuất bản'; lý do từ chối dùng window.prompt* | A M L |
| ☐ | F-07-21 | Đẩy bài lên WordPress qua REST API — ⏳ *đợt 5a: không form nào gửi website_id* | SYS |
---

# MODULE 8 — AI Writer · Phase 3

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☐ | F-08-01 | Modal "Viết bài mới": tiêu đề · fanpage · domain bọc · publish_type · hẹn giờ · first comment · ảnh · target_words — ⏳ *đợt 5c: modal thiếu domain bọc, hẹn giờ, thumbnail, link first comment* | E W |
| ☑ | F-08-02 | Sinh bài **bất đồng bộ** (background job), trả về ngay | SYS |
| ☑ | F-08-03 | Banner "🤖 AI đang viết nội dung chuẩn SEO dưới nền…" | E W |
| ☐ | F-08-04 | Badge "🤖 Đang viết bài…" trong list + **poll 5s** → render khi xong — ⏳ *đợt 5c: badge + poll chưa có ở danh sách bài* | E W |
| ☑ | F-08-05 | Gọi được 4 provider (openai / gemini / deepseek / openrouter) qua 1 interface | SYS |
| ☑ | F-08-06 | `GET /api/ai/config` trả config **không lộ key** | SYS |

---

# MODULE 9 — Auto Video · Phase 6

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-09-01 | Modal tạo video từ bài viết | E W |
| ☑ | F-09-02 | Tiêu đề video, đếm ký tự `/200` | E W |
| ☑ | F-09-03 | Ảnh thumbnail URL — bắt buộc | E W |
| ☑ | F-09-04 | Chọn nhạc nền từ `GET /api/videos/audios` | E W |
| ☐ | F-09-05 | Tỉ lệ 9:16 / 1:1 / 16:9 + thời lượng + zoom + font + toggle `show_title` — ⏳ *đợt 5c: thiếu zoom + font* | E W |
| ☑ | F-09-06 | **Preview mô phỏng bằng CSS** trước khi render | E W |
| ☐ | F-09-07 | Render bất đồng bộ + progress + poll `status/{job_id}` — ⏳ *chưa nối engine render — job dừng ở queued, KHÔNG giả lập tiến độ* | SYS |
| ☐ | F-09-08 | Copy link video + "Lưu vào bài viết" — ⏳ *đợt 5c: thiếu nút copy link video* | E W |
---

# MODULE 10 — Traffic + GA4 + Revenue · Phase 4

### Tab 10.1 — Traffic Analytics

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-10-01 | 3 stat card: Tổng views · Số link/bài · Views TB/link | tất cả |
| ☑ | F-10-02 | Filter: khoảng thời gian (6 preset + tùy chọn) · fanpage · chủ đề · quốc gia & ngôn ngữ | tất cả |
| ☐ | F-10-03 | Bảng 9 cột: Domain/Slug · Fanpage · Chủ đề · Geo/Lang · Views · Người đăng · Ghi chú · Thời gian · Sửa/Xóa — ⏳ *đợt 5b: nút xóa hiện cho mọi vai trò; leader xóa được mà không sửa được* | tất cả |
| ☑ | F-10-04 | Ghi nhận traffic thủ công (modal "Ghi Nhận Traffic Ads Mới") | A M |
| ☑ | F-10-05 | Nút "Đồng bộ GA4" thủ công | A M |
| ☑ | F-10-06 | Empty state có hướng dẫn, không để trắng | tất cả |

### Tab 10.2 — Traffic theo ngày

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☐ | F-10-07 | Bảng pivot domain × ngày → views — ⏳ *đợt 5b: tab Pivot hiện cho E W* | A M L |
| ☑ | F-10-08 | Filter: số ngày · Từ/Đến · nhà quảng cáo · quốc gia | A M L |
| ☐ | F-10-09 | Chặn quyền → "Không Có Quyền Truy Cập" — ⏳ *đợt 5b: E W không bị chặn ở Pivot* | SYS |
### Tab 10.3 — Doanh thu

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-10-10 | Bảng domain × ngày: Revenue + Impressions | A M |
| ☑ | F-10-11 | **Sửa inline** → "Lưu Thay Đổi" | A M |
| ☑ | F-10-12 | Tự tính `eCPM = revenue / impressions × 1000` | SYS |
| ☑ | F-10-13 | Drill-down theo quốc gia | A M |
| ☑ | F-10-14 | Dòng tổng: doanh thu · impressions · eCPM trung bình | A M |

### Sync

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-10-15 | Cron sync GA4 Data API hằng ngày, idempotent (chạy lại không nhân đôi số) | SYS |

---

# MODULE 11 — Báo cáo & BXH · Phase 4

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-11-01 | BXH hiệu suất views nhân sự + badge Hạng 1/2/3 + progress bar | tất cả |
| ☑ | F-11-02 | Filter BXH: tháng · team · nhân sự | tất cả |
| ☑ | F-11-03 | BXH chỉ tiêu bài viết: nhân sự · số page · số bài · tổng views | A M L |
| ☑ | F-11-04 | BXH phân quyền fanpage (ai cầm nhiều page nhất, hiệu quả ra sao) | A M L |
| ☑ | F-11-05 | Bảng traffic nhân sự 12 tháng + badge "⭐ Đạt đỉnh" ở tháng cao nhất | tất cả |
| ☐ | F-11-06 | Drill-down từ nhân sự → từng fanpage — ⏳ *đợt 5c: chưa có drill-down nhân sự → fanpage* | A M L |
| ☑ | F-11-07 | Toggle "Toàn bộ hệ thống" vs chỉ mình | A |
| ☐ | F-11-08 | Báo cáo team: 3 stat + members_count / total_views / total_clicks / total_reach — ⏳ *đợt 5c: thiếu stat card + reach* | A M L |
| ☐ | F-11-09 | **Bộ lọc nhanh đặc thù**: "3 ngày (cách 2 ngày)" · "10 ngày (cách 2 ngày)" · custom — ⏳ *đợt 5c: thiếu khoảng ngày tùy chọn* | A M L |
| ☐ | F-11-10 | Báo cáo HR + export Excel — ⏳ *đợt 5a: nút Xuất CSV trả 401, chưa có bảng HR trên màn* | A M |
---

# MODULE 12 — KPI Traffic · Phase 5

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-12-01 | Đăng ký KPI tháng: tháng · traffic mong muốn · lương cơ bản mong muốn · ghi chú cam kết | E W |
| ☑ | F-12-02 | Hiện quy đổi "X triệu" khi nhập số views | E W |
| ☑ | F-12-03 | Card tiến độ KPI + progress bar % | E W |
| ☑ | F-12-04 | 4 trạng thái KPI: 🏆 Đã hoàn thành · ⚡ Đang tiến hành · ⏳ Chờ duyệt · ❌ Chưa duyệt | E W |
| ☑ | F-12-05 | Hiện phản hồi từ admin | E W |
| ☐ | F-12-06 | Bảng quản lý KPI + 4 stat card (chờ duyệt / đã duyệt / đã đạt ≥100% / tổng) — ⏳ *đợt 5c: stat card chưa lấy từ /stats* | A |
| ☐ | F-12-07 | Filter: tháng · trạng thái · team · search tên — ⏳ *đợt 5c: thiếu lọc trạng thái + team* | A |
| ☑ | F-12-08 | **Duyệt có sửa**: admin đổi `approved_base_salary` + `approved_target_traffic` khác mức đề xuất | A |
| ☑ | F-12-09 | Toggle `apply_to_user_profile` → đẩy lương duyệt vào `user_profiles.base_salary` | A |
| ☐ | F-12-10 | Từ chối + quick-reason sẵn — ⏳ *đợt 5c: thiếu lý do chọn nhanh* | A |
| ☑ | F-12-11 | Tính % đạt KPI từ traffic thật (nối Module 10) | SYS |

---

# MODULE 13 — Chấm công & Lương · Phase 5

### Tab 13.1 — Bảng chấm công

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-13-01 | Filter tháng + nhân sự | A M |
| ☑ | F-13-02 | 2 sub-view: Tổng hợp nhân sự / Chi tiết từng ngày | A M |
| ☐ | F-13-03 | Bảng 10 cột: ngày · mã NV · nhân sự · giờ vào · giờ ra · tổng giờ · đi trễ · về sớm · trạng thái · thao tác — ⏳ *đợt 5c: thiếu cột Mã NV + Về sớm* | A M |
| ☑ | F-13-04 | Tạo bản ghi chấm công thủ công | A |
| ☐ | F-13-05 | Nút "Phân tích lại ngày X" cho từng dòng — ⏳ *đợt 5b/5c: chưa có nút phân tích lại 1 ngày; nút hiện cho manager nhưng backend chỉ admin* | A |
| ☑ | F-13-06 | Nút "Đồng bộ Lương Tháng" — giữ nguyên lương cơ bản đã set | A |

### Tab 13.2 — Nhật ký quẹt thẻ

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-13-07 | `POST /api/attendance/publish` — máy chấm công đẩy log thô | EXT |
| ☐ | F-13-08 | Xem log thô: mã NV · nhân sự · timestamp · created_at — ⏳ *đợt 5c: thiếu created_at* | A M |
| ☑ | F-13-09 | **Phân tích lại từ log thô** → sinh lại bảng công (log thô là nguồn sự thật) | A |

### Tab 13.3 — Giải trình vi phạm

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-13-10 | 4 stat card: đơn chờ duyệt · trạng thái giải trình · phép năm quy định · phép năm đã dùng | tất cả |
| ☑ | F-13-11 | **4 loại đơn**: late · forgot_checkin · forgot_checkout · leave — mỗi loại ghi rõ hệ quả trên UI | E W |
| ☑ | F-13-12 | Nghỉ phép theo mốc: ☀️ sáng 0.5 · 🌤️ chiều 0.5 · 📅 cả ngày 1.0 | E W |
| ☑ | F-13-13 | forgot_* → nhập giờ quẹt thẻ đề xuất bổ sung | E W |
| ☑ | F-13-14 | Lý do giải trình **bắt buộc** | E W |
| ☑ | F-13-15 | **Hạn mức giải trình/tháng** (default 3 lượt), hết → "Hết Lượt" | SYS |
| ☑ | F-13-16 | **Từ chối thì hoàn lại lượt** cho nhân sự | SYS |
| ☑ | F-13-17 | **Hạn mức phép năm** (default 12 ngày/năm) + **trần dùng trong 1 tháng** (default 1.0 ngày) | SYS |
| ☐ | F-13-18 | Cấu hình hạn mức riêng cho từng nhân sự — ⏳ *đợt 5c: chưa đặt được hạn mức riêng từng người* | A |
| ☑ | F-13-19 | Duyệt → **tự cập nhật công, xóa phạt, tính lại giờ chuẩn** trong 1 transaction | SYS |
| ☐ | F-13-20 | Filter đơn theo trạng thái + loại vi phạm + đặt lại bộ lọc — ⏳ *đợt 5c: thiếu lọc + đặt lại* | A M |
### Tab 13.4 — Bảng lương

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☐ | F-13-21 | 5 stat card quỹ lương + bảng 13 cột — ⏳ *đợt 5c: thiếu cột Hỗ trợ* | A M |
| ☑ | F-13-22 | **Lương CB theo tỷ lệ giờ**: đủ giờ chuẩn → 100% HĐ, thiếu giờ → trừ theo tỷ lệ | SYS |
| ☑ | F-13-23 | **Lương traffic = views × hệ số** (hệ số VNĐ/view riêng từng nhân sự) | SYS |
| ☑ | F-13-24 | Tự tính phạt đi trễ `50.000đ × số lần trễ` | SYS |
| ☐ | F-13-25 | Thực nhận realtime = `CB + vị trí + thưởng + traffic − phạt − ứng + hỗ trợ`; 3 trạng thái Draft/Approved/Paid — ⏳ *đợt 5a/5b: chưa có màn quy tắc lương (thưởng tự động = 0); nút hiện cho manager nhưng backend chỉ admin* | A M |
---

# MODULE 14 — Spy Ideas · Phase 6

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-14-01 | 3 stat card: tổng ý tưởng · Kẻ Tiên Phong · Người Đào Sâu | tất cả |
| ☐ | F-14-02 | Grid card ý tưởng: thumb · tiêu đề · link FB · like/comment/share · lang · topic · country · tác giả · thời gian đăng FB — ⏳ *đợt 5c: thẻ thiếu ngôn ngữ, tác giả, giờ đăng FB* | tất cả |
| ☑ | F-14-03 | **Check link trùng** `POST /api/spy-ideas/check-link` → phân nhánh Pioneer / Deep Diver | SYS |
| ☐ | F-14-04 | Nhánh Pioneer: tự scrape title/likes/comments/shares/thumb/posted_at — ⏳ *chưa tự scrape — nhập tay, có lưu snapshot để tính tốc độ* | SYS |
| ☑ | F-14-05 | Nhánh Deep Diver: **bắt buộc** nhập "góc nhìn/hướng khai thác MỚI" | E W |
| ☐ | F-14-06 | Scrape fail → cho nhập tay (field thành editable), không chặn user — ⏳ *đợt 5c: nhập tay thiếu trường* | E W |
| ☑ | F-14-07 | Bài con hiện "Trùng với bài gốc: ID #X" + bài gốc hiện "Xem thêm N hướng khai thác" | tất cả |
| ☑ | F-14-08 | Tag `core_emotion` + `click_trigger`, sửa bằng PATCH | A M |
---

# X — XUYÊN SUỐT

### X1 — Telegram

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-X1-01 | Báo cáo 8h sáng cho leader | SYS |
| ☑ | F-X1-02 | Báo cáo thiếu bài | SYS |
| ☑ | F-X1-03 | Báo cáo traffic 3 ngày | SYS |
| ☑ | F-X1-04 | Cảnh báo website DOWN | SYS |
| ☑ | F-X1-05 | Thông báo request mới cần duyệt | SYS |
| ☐ | F-X1-06 | Tôn trọng 4 toggle bật/tắt ở F-04-13 — ⏳ *đợt 5c: thông báo 'yêu cầu mới' dùng chung công tắc báo cáo 8h* | SYS |
### X2 — Cron (10 job)

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-X2-01 | Sync GA4 hằng ngày | SYS |
| ☑ | F-X2-02 | Uptime check định kỳ | SYS |
| ☑ | F-X2-03 | Check token fanpage định kỳ (qua `debug_token`) | SYS |
| ☑ | F-X2-04 | Đăng bài đã hẹn giờ | SYS |
| ☑ | F-X2-05 | Tổng hợp views theo ngày | SYS |
| ☑ | F-X2-06 | Tính lại KPI % | SYS |
| ☑ | F-X2-07 | Phân tích log chấm công | SYS |
| ☑ | F-X2-08 | Snapshot page counters (F-5B-13) | SYS |
| ☐ | F-X2-09 | Rotate SU token ngày 50 (F-5B-05) — ⏳ *job rotate mới gửi cảnh báo, chưa tự đổi token* | SYS |
| ☑ | F-X2-10 | Permission heartbeat tháng (F-5B-08) | SYS |

### X3 — Log & Audit

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-X3-01 | Middleware tự ghi `user_activity_logs` cho **mọi** endpoint ghi/sửa/xóa | SYS |
| ☑ | F-X3-02 | Soft-delete cho `posts`, `users`, `fanpages` | SYS |
| ☐ | F-X3-03 | Log phân phối bài (`/api/posts/logs/audit`) — ⏳ *đợt 5a: chưa có màn log phân phối bài* | A M |
### X4 — UI dùng chung

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-X4-01 | Layout + sidebar (thu nhỏ/mở rộng) + theme dark/light | tất cả |
| ☑ | F-X4-02 | Component bảng dùng chung: phân trang · sort · search · empty state có hướng dẫn | tất cả |
| ☑ | F-X4-03 | Toast thống nhất 4 mức: success / error / warning / info | tất cả |
| ☑ | F-X4-04 | Badge system: role · status · reason (màu nhất quán toàn hệ thống) | tất cả |

---

# MODULE G — Đối chiếu bản gốc (12/2026)

> Tìm ra khi so ~120 lời gọi API trong bundle JS của bản gốc với backend. Kế hoạch
> triển khai: [GAP_PLAN.md](GAP_PLAN.md).

| ☐ | ID | Chức năng | Ai dùng |
|---|---|---|---|
| ☑ | F-G-01 | **Slug mang mã nhận diện** `{tiêu-đề}-{ts}-{base36(fb_page_id)}-{username}` + kéo GA4 theo `pagePath` → quy traffic **theo từng bài**, thay cho chia đều theo số page | SYS |
| ☑ | F-G-02 | `POST /api/upload` — upload ảnh, chèn nhiều ảnh vào bài | E W |
| ☑ | F-G-03 | Editor WYSIWYG (TinyMCE self-host), dán ảnh tự upload | E W |
| ☑ | F-G-04 | Màn Lịch sử đăng nhập: search + phân trang, ghi cả đăng nhập thất bại | A |
| ☑ | F-G-05 | Gợi ý first comment gần đây, lọc theo ngôn ngữ | E W |
| ☑ | F-G-06 | Tính lương cho **1 nhân sự** + xóa dòng lương (kỳ còn draft) | A |
| ☑ | F-G-07 | Giờ công chuẩn **theo từng tháng** | A |
| ☑ | F-G-08 | Sửa / xóa bản ghi chấm công | A |
| ☑ | F-G-09 | Sửa bản ghi traffic thủ công | A M |
| ☑ | F-G-10 | Nhân sự tự sửa đăng ký KPI khi còn chờ duyệt | E W |
| ☑ | F-G-11 | Xóa spy idea | E W A M |
| ☑ | F-G-12 | 🐞 Recompute traffic tháng cũ dùng holdings **hiện tại** → traffic người đã bị gỡ page chuyển sang người mới | SYS |
| ☑ | F-G-13 | 🐞 AI sinh markdown nhưng đẩy thẳng lên WordPress → phải chuyển sang HTML | SYS |

---

## Thứ tự build

```
Phase 1  F-01-*  F-03-*  F-04-*  F-X4-*          → admin login, tạo nhân sự, tạo danh mục
Phase 2  F-05-*  F-06-*  F-5B-01..08             → khai báo page/web, check token thật
Phase 3  F-07-*  F-08-*                          → đăng bài thật lên page thật
Phase 4  F-10-*  F-11-*  F-02-*                  → số GA4 khớp, BXH chạy
Phase 5  F-12-*  F-13-*                          → chạy thử 1 kỳ lương, đối chiếu tay
Phase 6  F-09-*  F-14-*  F-5B-09..14  F-X1..X3   → mở rộng
```

**F-5B-01 (probe) chạy trước Phase 2** — kết quả quyết định F-5B-02..08 làm thế nào.

## 7 chức năng không có ở bản gốc

Đây là phần bổ sung, không phải clone:

| ID | Chức năng | Vì sao thêm |
|---|---|---|
| F-05-13 | TTL cho khóa biên tập | bản gốc không có → page treo cả ngày |
| F-05-15 | Check cổng chặn ở BE | bản gốc chỉ FE → bypass được bằng gọi API trực tiếp |
| F-5B-04/05 | System User + rotate | page token chết khi acc nuôi đổi mật khẩu |
| F-5B-07 | Throttle claim | claim ồ ạt bị khóa BM, mất sạch page |
| F-5B-08 | Permission heartbeat | permission không dùng 90 ngày tự rụng |
| F-5B-09/10 | Integrity API + webhook | tự biết page bị hạn chế, không chờ nhân sự báo |
| F-5B-13/14 | Snapshot + velocity | xếp hạng theo **tốc độ** viral, không phải tổng tương tác |
