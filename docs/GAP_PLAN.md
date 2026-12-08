# DashPage — PLAN BÙ KHOẢNG TRỐNG SO VỚI BẢN GỐC

Ngày lập: 2026-12-07. Danh mục chức năng: [FEATURES.md](FEATURES.md), module **G**.

## 0. Nguồn và phạm vi

Bản gốc (`cms.lowimedia.us`, API `apicms.lowimedia.us`) là Next.js. Bundle JS tải ở
trang đăng nhập chứa luôn code giao diện của app, nên trích được **~120 lời gọi API
kèm method**. Đem so theo *chức năng* (không theo path — API của mình đặt tên khác)
với 158 route của backend thì ra 11 chức năng thiếu (F-G-01..11) và 2 lỗi phát sinh
khi đọc code (F-G-12, F-G-13).

Không có trong phạm vi: các mục ⏳ cần credential thật (Meta, SMTP, engine video) —
giữ nguyên lý do ở FEATURES.md.

Kế hoạch có 4 đợt. **Đợt 1 phải làm trước** vì quyết định số tiền lương.

| Đợt | Nội dung | Mục |
|---|---|---|
| 1 | Quy traffic chính xác theo bài | F-G-01, F-G-12 |
| 2 | Soạn bài: upload + editor WYSIWYG + HTML | F-G-02, F-G-03, F-G-13, F-G-05 |
| 3 | Lương & chấm công | F-G-06, F-G-07, F-G-08 |
| 4 | Lặt vặt + các mục ⏳ "code được ngay" | F-G-04, F-G-09..11 + 14 mục ⏳ |

---

## Đợt 1 — Quy traffic theo bài (F-G-01, F-G-12)

### Vấn đề

[traffic.py `recompute_user_traffic`](../backend/app/services/traffic.py) lấy traffic
**cả website** rồi chia đều cho số fanpage đang trỏ về website đó, mỗi page tính cho
người **đang** cầm page. Hệ quả:

1. Người viết bài viral chỉ nhận `1/N` traffic của bài mình; người không đăng gì vẫn
   nhận phần chia.
2. Tính lại tháng cũ (resync GA4, nút recompute) dùng holdings **hiện tại** — traffic
   tháng trước của người đã bị gỡ page bị chuyển sang người mới (F-G-12). Trái luật
   "Snapshot traffic tại thời điểm gỡ page" (F-05-28).

Bản gốc giải quyết bằng **slug mang mã nhận diện**: hàm sinh slug ở editor tạo

```
{tieu-de-khong-dau}-{unix_ts 10 số}-{base36(bytes của fb_page_id)}-{username}
```

cắt tổng ≤ 100 ký tự (cắt phần tiêu đề, giữ phần đuôi), giữ lại timestamp cũ khi sửa
bài. Từ `pagePath` của GA4 là biết bài, page và người đăng.

### Thiết kế

**Slug** — `backend/app/services/slug.py` (mới):

- `build_post_slug(title, fb_page_id, username, existing_slug=None) -> str` — chép
  đúng thuật toán bản gốc (để URL cũ trên WordPress vẫn parse được nếu có dữ liệu
  chuyển sang). Base36 phải encode **bytes UTF-8 của chuỗi** `fb_page_id` như bản gốc,
  không phải số nguyên.
- `parse_post_slug(slug) -> (ts, page_code, username) | None`.
- `posts.py`: thay `slugify(title)` ở tạo/sửa bài bằng `build_post_slug`. Slug **khóa
  lại** sau khi đã đăng WordPress (đổi slug = đổi URL = mất traffic).
- Thêm `posts.slug` unique index (partial, `is_deleted = false`).

**GA4 theo đường dẫn** — `ga4.py`:

- Thêm `run_page_report(property_id, start, end)` với dimensions
  `date, hostName, pagePath`, metrics `sessions, totalUsers, screenPageViews`;
  phân trang bằng `offset` khi `rowCount > limit`.
- Giữ nguyên `run_report` theo ngày → `traffic_daily` vẫn là **tổng website**. Lý do:
  báo cáo theo pagePath của GA4 bị gộp `(other)` khi vượt ngưỡng cardinality, cộng lại
  sẽ thấp hơn tổng thật. Tổng website và phần quy được là hai con số khác nhau.

**Bảng mới `traffic_page_daily`** (migration Alembic mới):

| cột | ghi chú |
|---|---|
| `website_id`, `date`, `page_path` | khóa chính → upsert idempotent như luật 2 |
| `host` | để phân biệt domain bọc |
| `ga4_sessions`, `ga4_users`, `page_views` | |
| `post_id`, `fanpage_id`, `user_id` | kết quả quy, NULL nếu không quy được |
| `match` | `post` / `slug_parse` / `none` |

**Thứ tự quy** (`services/attribution.py`, mới):

1. `page_path` → slug → khớp `posts.slug` → lấy `post.fanpage_id`, `post.author_id`.
2. Không khớp bài (bài tạo ngoài hệ thống) → `parse_post_slug` → fanpage theo
   `fb_page_id`, user theo `username`.
3. Không quy được → `match='none'`, **không tính cho ai** (vào báo cáo công ty) —
   cùng luật với website không có fanpage hiện nay.

**`recompute_user_traffic`** viết lại: `SUM(traffic_page_daily)` group by
`user_id, date` với `user_id IS NOT NULL`. Bỏ cách chia đều theo page. Vì traffic gắn
theo **tác giả bài** nên tự hết bug F-G-12 (không còn phụ thuộc holdings hiện tại).

> ✅ **Đã chốt 2026-12-07: tính cho TÁC GIẢ BÀI** (như bản gốc). Page đổi người cầm thì
> bài cũ vẫn tính cho người viết.

**Màn Traffic** — thêm khối "Không quy được": top `page_path` có `match='none'`,
để admin biết bao nhiêu traffic đang rơi ra ngoài lương.

### Test (`tests/test_attribution.py`)

- Slug: khớp từng ký tự với output hàm JS gốc cho 5 bộ dữ liệu mẫu (tiếng Việt có dấu,
  tiêu đề dài > 100, sửa bài giữ timestamp, username viết hoa, fb_page_id 15–17 số).
- Quy traffic: 2 bài cùng website khác tác giả → mỗi người đúng số của bài mình.
- Idempotent: sync cùng khoảng 2 lần → tổng không đổi.
- F-G-12: gỡ page giữa tháng rồi recompute tháng → người cũ giữ nguyên số.
- Tổng `user_traffic_daily` ≤ tổng `traffic_daily` cho mọi ngày.

### Chuyển đổi

Bài cũ đã đăng giữ slug cũ (không đổi URL). Kéo lại GA4 theo pagePath bằng endpoint
có sẵn `POST /api/traffic/sync-ga4?days=90` (không cần script riêng); các bài cũ
khớp được ở bước 1 vì `posts.slug` đã có sẵn.

**Lưu ý vận hành:** sau khi deploy, traffic theo người chỉ có từ những ngày đã kéo theo
pagePath. Chạy backfill 90 ngày **trước** khi tính lương tháng đang chạy. Tool ngoài
đẩy qua `/traffic/ingest` phải gửi thêm mảng `pages` (theo đường dẫn); chỉ gửi `rows`
thì traffic vào báo cáo công ty, không vào lương ai.

### Đã làm (2026-12-07)

| File | Việc |
|---|---|
| `services/slug.py` | Sinh / đọc slug theo thuật toán bản gốc; `refresh_post_slug` khóa slug khi đã lên WP |
| `services/attribution.py` | Quy đường dẫn → bài / fanpage / tác giả |
| `services/traffic.py` | `upsert_traffic_page_daily`; `recompute_user_traffic` viết lại theo tác giả |
| `services/ga4.py` | `run_page_report` (date × hostName × pagePath, phân trang) |
| `services/jobs.py` | `sync_ga4` kéo thêm theo đường dẫn; route `/traffic/sync-ga4` gọi chung hàm này |
| `routers/traffic.py` | `/ingest` nhận thêm `pages`; `GET /traffic/unattributed` |
| `routers/posts.py`, `studio.py`, `ai_writer.py` | Sinh slug mới khi tạo / đổi tiêu đề / fanpage / tác giả; bỏ qua `slug` client gửi |
| migration `7a1f3c9d2b10` | Bảng `traffic_page_daily` |
| `frontend/routes/traffic.tsx` | Tab "Không quy được" + % trên tab |
| `tests/test_attribution.py` | 11 test: slug, quy theo tác giả, idempotent, F-G-12, bỏ slug client |

Chưa làm trong đợt này: unique index `posts.slug` (bỏ — timestamp trong slug đã làm
trùng gần như không thể, còn index unique sẽ làm migration hỏng nếu DB cũ có slug trùng);
cột "posts_count" theo người vẫn là 0 như trước.

**Xong khi**: số traffic của mỗi nhân sự trên Dashboard / BXH / KPI / Bảng lương bằng
tổng traffic các bài của họ trên GA4 (đối chiếu tay 3 người, 1 tháng).

---

## Đợt 2 — Soạn bài (F-G-02, F-G-03, F-G-13, F-G-05)

### F-G-02 — Upload file

- `POST /api/upload?filename=...` — body là file thô (giống bản gốc, để TinyMCE
  `images_upload_handler` gọi thẳng). Trả `{url}`.
- Lưu đĩa `MEDIA_DIR/{yyyy}/{mm}/{uuid}{ext}`; `MEDIA_URL` mặc định `/media`.
  Docker: thêm volume `media` cho `api` và `web`, Caddy `handle /media/*` phục vụ tĩnh.
- Chặn: chỉ `image/jpeg|png|webp|gif`, kiểm **magic bytes** không tin
  `Content-Type`, giới hạn `UPLOAD_MAX_MB` (mặc định 10), tên file do server sinh
  (không dùng `filename` làm path). Chỉ user đã đăng nhập.
- Bảng `media_files` (id, path, mime, size, uploaded_by, created_at) để biết file nào
  của ai, sau này dọn file mồ côi.

### F-G-03 + F-G-13 — Editor WYSIWYG, nội dung là HTML

- Frontend: `@tinymce/tinymce-react`, **self-host** `public/tinymce/` (bản gốc dùng
  đúng cách này, `licenseKey: "gpl"` — dùng nội bộ nên GPL không thành vấn đề). Thay
  `Textarea` nội dung trong [posts.tsx](../frontend/src/routes/posts.tsx).
  Nút "Chèn nhiều ảnh" upload tuần tự rồi chèn `<img>` vào cuối nội dung như bản gốc.
- Ô thumbnail: thêm nút upload cạnh ô URL.
- Backend: `posts.body` lưu **HTML**. Làm sạch phía server bằng `nh3` (whitelist thẻ
  bài viết, bỏ `script`/`on*`/`javascript:`) ở tạo/sửa bài.
- F-G-13: `ai_writer` đang sinh markdown và [publishing.py](../backend/app/services/publishing.py)
  đẩy nguyên markdown lên WordPress → WP hiện ký tự `#`, `**`. Sửa: chuyển markdown →
  HTML (`markdown-it-py`) ngay khi AI trả bài, rồi qua `nh3`. Bài cũ chưa đăng có
  body markdown → convert một lần trong migration.

### F-G-05 — Gợi ý first comment gần đây

- `GET /api/posts/recent-first-comments?lang_code=` — 20 cặp (text, link) gần nhất,
  không trùng, lọc theo ngôn ngữ của fanpage đích.
- Editor: dropdown "Dùng lại comment gần đây" cạnh ô first comment.

### Đã làm đợt 2 (2026-12-07)

| File | Việc |
|---|---|
| `services/content_html.py` | `clean_html` (nh3 whitelist), `markdown_to_html`, `to_post_html`, `text_word_count`, `absolutize_media` |
| `routers/media.py` | `POST /api/upload?filename=` — body thô, kiểm magic bytes, giới hạn dung lượng (413), ghi `media_files` |
| `main.py` | Phục vụ ảnh tĩnh tại `/api/media` (StaticFiles) |
| `routers/posts.py` | Làm sạch / chuyển HTML khi tạo & sửa bài, đếm lại số từ; `GET /posts/recent-first-comments?fanpage_id=` |
| `services/ai_writer.py` | Markdown AI → HTML ngay khi nhận bài (F-G-13) |
| `services/publishing.py` | Đổi link ảnh `/api/media/...` thành tuyệt đối trước khi đẩy WordPress |
| migration `b4e8d1a6c2f3` | Bảng `media_files`; convert body markdown của bài chưa đăng sang HTML |
| `frontend/components/editor/rich-editor.tsx` | TinyMCE 8 bundle qua Vite (lazy), skin sáng/tối, dán/kéo ảnh tự upload, nút "Chèn nhiều ảnh" |
| `frontend/routes/posts.tsx` | Editor thay Textarea; nút "Tải ảnh" thumbnail + xem trước; dropdown "Gần đây" cho first comment |
| `tests/test_content.py` | XSS, markdown→HTML, upload (định dạng / rỗng / quá cỡ / chưa đăng nhập), làm sạch body, recent first comments |

Khác plan:

- Ảnh phục vụ ở **`/api/media`** bởi chính FastAPI, không qua Caddy `/media` — Caddy
  đã proxy `/api/*` nên không phải sửa Caddyfile, và chạy dev (Vite proxy) cũng thấy ảnh.
- TinyMCE được Vite **bundle** (chunk lazy ~515 KB gzip, chỉ tải khi mở form bài) thay
  vì chép vào `public/tinymce/`.
- Recent first comments lọc theo `fanpage_id` (backend tự suy ra ngôn ngữ của page).
- Dialog bài viết chuyển sang **non-modal** (có lớp nền tự vẽ): Radix modal giữ focus
  làm ô nhập trong hộp thoại của TinyMCE (chèn link, ảnh) không gõ được.

Triển khai:

- Đặt `PUBLIC_BASE_URL` (vd `https://dash.example.com`) — thiếu thì ảnh trong bài đẩy
  lên WordPress là link tương đối, WP không hiển thị được.
- docker-compose đã thêm volume `media` cho `api` (`MEDIA_DIR=/data/media`); backup
  volume này cùng DB.
- `alembic upgrade head` (chạy migration `b4e8d1a6c2f3`).

Đã kiểm trên trình duyệt (DB thử): gõ nội dung, chèn link qua hộp thoại, dán ảnh tự
upload, upload thumbnail, lưu bài → body HTML sạch (`<script>`, `onclick` bị bỏ, link có
`rel="noopener noreferrer"`), số từ đúng. **Chưa kiểm**: đăng thật lên WordPress.

**Xong khi**: viết bài có ảnh chèn giữa nội dung → duyệt → đăng WP → bài trên WP hiển
thị đúng định dạng và ảnh.

---

## Đợt 3 — Lương & chấm công (F-G-06, F-G-07, F-G-08)

- **F-G-07 Giờ công chuẩn theo tháng**: bảng `standard_hours(period PK, work_days,
  hours_per_day, note)`. `GET/PUT /api/payroll/standard-hours?month=`. Payroll đọc
  tháng đó, **không có thì rơi về `salary_rules`** như hiện nay. Tháng đã `paid` thì
  khóa sửa.
- **F-G-06 Tính lương 1 người + xóa**: `POST /api/payroll/compute?period=&user_id=`
  (tái dùng `payroll.compute`, lọc 1 user; vẫn giữ luật "giữ lương cơ bản đã set").
  `DELETE /api/payroll/items/{id}` chỉ khi run còn `draft`. Nút "Tính lại" từng dòng
  ở [payroll.tsx](../frontend/src/routes/payroll.tsx).
- **F-G-08 Sửa/xóa bản ghi chấm công**: `PATCH`/`DELETE /api/attendance/{id}`
  (admin). Sửa giờ vào/ra → tính lại trễ/sớm/tổng giờ bằng hàm phân tích sẵn có.
  Bị chặn khi tháng đã `paid`. Ghi audit (tự động qua middleware).

Test: thêm vào `tests/test_hrm.py` — tính 1 người không đụng dòng người khác; xóa
item ở run `approved` → 409; sửa giờ vào → số lần trễ cập nhật; giờ chuẩn tháng riêng
cho ra lương khác tháng dùng mặc định.

### Đã làm đợt 3 (2026-12-07)

| File | Việc |
|---|---|
| `models/hrm.py` | Bảng `standard_hours` (period PK, work_days, hours_per_day, note) |
| `services/payroll.py` | `standard_for` (tháng > rule > cấu hình), `ensure_period_open`, `refresh_run_totals`, `delete_item`; `compute` chỉ xóa dòng của người được tính lại, giữ tạm ứng / hỗ trợ |
| `services/attendance.py` | `apply_times` (giờ làm / trễ / về sớm từ giờ vào-ra); `analyze_day` dùng giờ/ngày của tháng nếu có |
| `routers/hrm.py` | `POST /payroll/compute?user_id=`; `DELETE /payroll/items/{id}`; `GET/PUT/DELETE /payroll/standard-hours?month=`; `PATCH/DELETE /attendance/{id}`; chấm công tay cũng bị khóa khi tháng đã trả |
| migration `c7d3e5a1f9b2` | Bảng `standard_hours` |
| `frontend/routes/payroll.tsx` | Nút "N công chuẩn" mở hộp thoại giờ công chuẩn; mỗi dòng có "Tính lại" và "Xóa" (khi Nháp) |
| `frontend/routes/attendance.tsx` | Tab "Chi tiết từng ngày": sửa / xóa bản ghi (admin) |
| `tests/test_money.py`, `tests/test_hrm.py` | 6 test: tính 1 người, giữ tạm ứng, xóa dòng, giờ chuẩn tháng, sửa giờ → trễ, khóa tháng đã trả |

Sửa thêm 2 lỗi có sẵn phát hiện khi làm:

- `compute(user_ids=...)` cũ xóa **cả** bảng lương rồi chỉ ghi lại người được chọn —
  nếu gọi cho 1 người là mất dòng của mọi người khác.
- Bấm "Tính lại" làm mất tạm ứng / hỗ trợ đã nhập tay; hộp thoại "Sửa dòng lương" mở
  lên luôn là 0, bấm Lưu là xóa tạm ứng đang có.

Khác plan:

- Audit ghi trực tiếp bằng `audit.log` (như các route khác), không qua middleware.
- Sửa bản ghi chấm công đặt `source = "manual"`; chạy lại phân tích từ log thô vẫn ghi đè
  (giữ luật F-13-09 "log thô là nguồn sự thật"). Muốn giữ kết quả lâu dài thì đi đường
  giải trình.
- Thêm `DELETE /payroll/standard-hours` để quay về mặc định.

Đã kiểm trên trình duyệt (DB thử): đặt 20 công chuẩn → lương cơ bản 5/20 hợp đồng; nhập
tạm ứng rồi "Tính lại" một người vẫn giữ; xóa dòng lương, số người giảm; sửa giờ vào
09:00 → trễ 25 phút; xóa bản ghi chấm công.

---

## Đợt 4 — Lặt vặt

| ID | Việc | Ghi chú |
|---|---|---|
| F-G-04 | Màn **Lịch sử đăng nhập** trong [logs.tsx](../frontend/src/routes/logs.tsx) | `auth.login` đã ghi vào audit log; thêm tab + search theo tên/IP. Ghi thêm đăng nhập **thất bại** (`auth.login_failed`, có IP) |
| F-G-09 | Sửa bản ghi traffic thủ công | `PATCH /api/traffic/records/{id}` + nút Sửa |
| F-G-10 | Nhân sự tự sửa đăng ký KPI | `PATCH /api/kpi/registrations/{id}` — chỉ chủ đơn, chỉ khi `pending` |
| F-G-11 | Xóa spy idea | `DELETE /api/spy-ideas/{id}` — chủ ý tưởng hoặc A/M; ý tưởng gốc có bài con thì chặn |

Cộng 14 mục ⏳ đã có ở FEATURES.md và làm được không cần credential: F-02-06, F-03-07,
F-03-08, F-04-08, F-04-09, F-04-17, F-06-09, F-07-02, F-07-04, F-10-02, F-10-08,
F-10-13, F-11-07, F-X1-05. (F-10-13 drill-down quốc gia cần thêm dimension `country`
khi kéo GA4 — làm chung đợt 1 cho đỡ một lần sửa `ga4.py`.)

### Đã làm đợt 4a (2026-12-07)

| File | Việc |
|---|---|
| `routers/auth.py` | Đăng nhập thất bại ghi `auth.login_failed` (level warning, payload `{login, reason}` — không lưu mật khẩu). Ghi bằng **session riêng** commit ngay, vì session của request bị rollback khi trả 401 |
| `routers/system.py` | `GET /logs/logins` (chỉ admin): search tên / email / IP, lọc thành công / thất bại, khoảng ngày, phân trang, trả `total` |
| `routers/traffic.py` | `PATCH /traffic/records/{id}` (A M) — sửa views / ngày / đích; bỏ hết đích thì 422 |
| `routers/kpi.py` | `PATCH /kpi/registrations/{id}` — chỉ chủ đơn, đơn đã duyệt thì 409, đơn bị từ chối sửa xong quay về chờ duyệt. **Sửa lỗi**: đăng ký lại cùng kỳ từng ghi đè số liệu của đơn đã duyệt → nay trả 409 |
| `routers/studio.py` | `DELETE /spy-ideas/{id}` — chủ ý tưởng hoặc A/M; còn bài con thì 409; xóa kèm snapshot |
| `frontend/routes/logs.tsx` | Tab "Lịch sử đăng nhập" (admin) |
| `frontend/routes/traffic.tsx`, `kpi.tsx`, `spy-ideas.tsx` | Nút Sửa bản ghi traffic, Sửa đăng ký KPI, Xóa spy idea |
| `tests/test_gap4.py` | 4 test — tổng 89 pass |

### Đã làm đợt 4b (2026-12-07)

| ID | Việc |
|---|---|
| F-02-06 | Bảng từng fanpage ở dashboard nhân viên: Chỉ tiêu/ngày · Hôm nay · Tuần này · Tháng (`holdings.list_holdings` trả thêm `posted_week`, `posted_month`) |
| F-03-07/08 | Modal "Hồ sơ" ở màn Nhân sự (bấm tên hoặc menu "Xem hồ sơ", A/M); field trống hiện "Chưa cập nhật" / "Chưa thiết lập". Form sửa có thêm 7 field cá nhân |
| F-04-08/09 | Cấu hình AI: chọn provider → tự điền base URL + model khuyên dùng; dropdown model theo provider có nhãn "(Khuyên dùng)" (`ai_writer.PROVIDER_MODELS`) |
| F-04-17 | Bấm badge trạng thái ở bảng Websites để đổi trạng thái ngay |
| F-04-16 (bổ sung) | Website có thêm **Nhà quảng cáo** + **Quốc gia** — migration `d2f6a8c4e1b7` (cột `websites.advertiser`) |
| F-06-09 | Domain bọc: chọn chủ đề / quốc gia / ngôn ngữ khi thêm; lọc theo 3 trục (API nhận `niche_id`, `country_id`, `language_id`) |
| F-07-02 | Màn Bài viết: lọc Tất cả · Hôm nay · Hôm qua · Tuần này · Tháng này · Tùy chọn Từ/Đến (giữ trên URL). **Sửa lỗi**: lọc "Đến ngày" trước đây dừng ở 00:00 nên mất cả ngày cuối |
| F-07-04 | "Xem nội dung" ngay trong bảng bài viết, nội dung dài có Xem thêm / Thu gọn (chỉ tải thân bài khi bấm) |
| F-10-02 | Tab Ghi nhận tay: 6 mốc thời gian + tùy chọn, lọc fanpage / chủ đề / quốc gia / ngôn ngữ, 3 stat card; bảng đủ cột Chủ đề, Geo/Lang |
| F-10-08 | Pivot domain × ngày có cột từng ngày (≤31 ngày), lọc số ngày / Từ-Đến / nhà quảng cáo / quốc gia |
| F-10-13 | `GET /traffic/revenue/by-country` + bảng doanh thu theo quốc gia (tỉ trọng, eCPM tính trên tổng) |
| F-11-07 | Admin có công tắc "Toàn bộ hệ thống" / "Chỉ của tôi" ở Báo cáo |
| F-X1-05 | Gửi Telegram (loại `request`) khi có yêu cầu mới: đổi trạng thái page, đổi chỉ tiêu, đơn giải trình/nghỉ phép, đăng ký KPI. Chạy qua BackgroundTasks với session riêng, lỗi Telegram không làm hỏng việc gửi đơn |

Test: `tests/test_gap4b.py` (6 test) — tổng 95 pass.

---

## Đợt 5 — Sửa sau đợt rà soát 08/12/2026

Rà lại 259 dòng ☑ của FEATURES.md với code thật (backend + màn hình + quyền theo
vai trò). Kết quả: ~56 dòng tick nhưng chưa đạt — có API mà không màn nào gọi, nút
hiện cho vai trò không có quyền, hoặc làm thiếu một phần. Các dòng đó đã được bỏ
tick, ghi chú `⏳ *đợt 5…*` ngay tại dòng. Xong mục nào tick lại mục đó.

Thứ tự: 5a (lỗi nặng) → 5b (quyền) → 5c (phần thiếu theo màn) → 5d (tài liệu).

### 5a — Lỗi nặng

| # | ID | Việc | Ghi chú |
|---|---|---|---|
| ✅ 1 | bảo mật | `GET /attendance?user_id=` bỏ qua `visible_ids` → ai cũng đọc được chấm công người khác | Chặn 403 nếu `user_id` ngoài phạm vi xem. Rà luôn các router khác có cùng mẫu `if user_id: … elif ids` |
| ✅ 2 | F-05-19, F-05-20, F-05-29 | Tab **"Yêu cầu"** ở /fanpages: danh sách yêu cầu đổi trạng thái, Duyệt / Từ chối (bắt buộc lý do) cho L+; người gửi xem được yêu cầu của mình | Link hàng đợi `/fanpages?tab=requests` phải mở đúng tab |
| ✅ 3 | F-05-21..26 | Modal **"Xin đổi chỉ tiêu"** (E W) — từ menu dòng "Cập nhật số bài" và dashboard; duyệt trong cùng tab "Yêu cầu"; hàng đợi đếm cả yêu cầu chỉ tiêu | 4 validation ở `gates.py` đã có |
| ✅ 4 | F-11-10 | Nút Xuất CSV tải bằng request có token (blob) thay cho link trần đang trả 401; thêm bảng báo cáo HR trên màn | |
| ✅ 5 | F-14-01/02/05/06/07, F-G-11 | Mở Spy Ideas cho mọi vai trò (nav đang chỉ A M L) | Backend vốn cho `Me` |
| ✅ 6 | F-13-25 | Màn **quy tắc lương** (salary rules: thưởng đạt chỉ tiêu, phạt trễ, giờ/ngày) — thiếu thì thưởng tự động luôn = 0 | Dialog trong /luong |
| ✅ 7 | F-07-16, F-07-21 | Form bài + AI Writer chọn **website** (mặc định theo website của fanpage) để đẩy WordPress | Cần WordPress thật để kiểm cuối |
| ✅ 8 | (phụ) | **Xóa bài** + **lịch sử sửa bài** (revisions) trong menu bài viết | Backend có sẵn |
| ✅ 9 | (phụ) | **Chuông thông báo trong app**: tạo thông báo khi yêu cầu/bài/KPI/đơn được duyệt hoặc từ chối; chuông ở header có số chưa đọc, "Đánh dấu đã đọc" | `notify_user()` hiện không ai gọi |
| ✅ 10 | F-5B-13 | Job ghi `spy_page_snapshots` (fan_count/followers của page spy) | Cần tài khoản Facebook để kiểm cuối |
| ✅ 11 | F-14-08 | Dialog gắn tag `core_emotion` / `click_trigger` cho spy idea (L+) | |
| ✅ 12 | F-X3-03, F-02-14 | Màn log phân phối bài (A M) + khối "Hoạt động gần nhất" dùng log phân phối | |

### 5b — Quyền: nút hiện mà bấm bị 403, hoặc vai trò được giao mà không vào được

| ID | Hiện tại | Sửa |
|---|---|---|
| ✅ F-04-01..03 | Manager thấy nút thêm/xóa danh mục, backend chỉ admin | Ẩn nút với manager (giữ quyền xem) |
| ✅ F-13-25, F-13-05 | Manager thấy Chốt lương / Đã trả / Mở khóa / Tính lương / Tính lại / Sửa / Xóa; Chấm công tay / Phân tích lại | Ẩn với manager (backend chỉ admin, đúng spec) |
| ✅ F-05-06 | E W thấy "Kiểm token", "Mở khóa của người khác" | Ẩn theo quyền / chủ khóa |
| ✅ F-10-03 | Nút xóa bản ghi traffic hiện mọi vai trò; leader xóa được mà không sửa được | Ẩn xóa với E W; sửa mở cho L+ |
| ✅ F-10-07, F-10-09 | Tab Pivot hiện cho E W | Ẩn tab + backend chặn RequireLeader |
| ✅ F-03-15 | Manager không vào được tài liệu tích hợp API | Tách thành modal cURL / Python mở cho A M |
| ✅ F-03-17 | Manager không gán được nhân sự vào team | Thao tác "Chuyển team" trong tab Teams (RequireManager) |
| ✅ F-05-34 | Manager không quản lý được token page (màn Graph API chỉ admin) | Tab token trong modal thống kê page cho A M: thêm / xóa / kiểm |

### 5c — Phần còn thiếu, gom theo màn

| Màn | ID | Việc |
|---|---|---|
| Dashboard | F-01-04, F-02-05, F-02-09 | Hiện "lương cơ bản nếu đạt" (desired_base_salary của đơn KPI); nút "Đăng ký KPI ngay" theo `kpi_status`; `/auth/me` kèm danh sách page |
| Nhân sự | F-03-03, F-03-16, F-13-18 | Form tạo có username + bật/tắt duyệt bài; sửa team (tên, leader); hạn mức phép năm + quota giải trình riêng từng người |
| Danh mục | F-04-01..03 | Sửa tên / slug mục danh mục |
| Fanpages | F-05-05, F-05-10, F-05-15, F-05-30 | Form có chủ đề / quốc gia / ngôn ngữ / engagement; cột trạng thái khóa 3 giá trị; kiểm chặn trước ở UI; sửa map nhãn lịch sử cầm page (paused/restricted/deleted) |
| Websites | F-06-02, F-06-06 | Form có chủ đề + ngôn ngữ; chọn nhiều fanpage liên kết |
| Bài viết | F-07-01, F-07-05, F-07-15, F-07-18, F-07-20 | Tìm cả nội dung (gửi `search` lên API); phân trang có số trang + "Hiển thị X–Y / N"; nút copy first comment trong editor; tôn trọng `scheduled_at` khi đăng + thông báo "Đã hẹn giờ…"; "Phê duyệt & Xuất bản", lý do từ chối bằng dialog |
| AI Writer | F-08-01, F-08-04 | Thêm domain bọc, hẹn giờ, thumbnail, link first comment; badge "Đang viết…" + poll ở danh sách bài |
| Auto Video | F-09-05, F-09-08 | Zoom + font; nút copy link video |
| Báo cáo | F-11-06, F-11-08, F-11-09 | Drill-down nhân sự → fanpage; báo cáo team có stat card + reach; khoảng ngày tùy chọn |
| KPI | F-12-06, F-12-07, F-12-10 | 4 stat từ `/kpi/registrations/stats`; lọc trạng thái + team; lý do từ chối chọn nhanh; admin mở lại đơn đã duyệt |
| Chấm công | F-13-03, F-13-05, F-13-08, F-13-20 | Cột Mã NV + Về sớm; nút "Phân tích lại ngày"; log thô có created_at; lọc đơn theo trạng thái + loại + đặt lại |
| Lương | F-13-21 | Cột "Hỗ trợ" (đủ 13 cột) |
| Spy Ideas | F-14-02, F-14-06 | Thẻ hiện ngôn ngữ, tác giả, giờ đăng FB; form nhập tay đủ thumbnail / chủ đề / quốc gia / ngôn ngữ / giờ đăng |
| Telegram | F-X1-06 | Công tắc riêng cho thông báo "yêu cầu mới" (đang dùng chung công tắc báo cáo 8h) |

F-03-12 ("Hiện API key"): **giữ thiết kế hiện tại** — key chỉ hiện một lần lúc tạo, DB chỉ lưu hash.
Sửa câu chữ ở FEATURES.md thay vì sửa code.

### 5d — Tài liệu & kiểm cuối

- Tick lại từng dòng khi xong cả BE + màn + quyền + test.
- Smoke test 19 màn với **cả admin lẫn nhân viên** (đợt trước chỉ chạy admin — vì thế mới lọt lỗi quyền).
- Thêm test quyền: mỗi endpoint mới có ít nhất 1 test vai trò bị chặn.

### Cần tài khoản thật để kiểm cuối (code có, chưa chạy thật)

- **Facebook / Meta**: đăng bài + first comment (F-07-13/17/18, F-X2-04); check token `debug_token`
  (F-5B-11, F-X2-03); harvest `/me/accounts` (F-5B-03); System User token (F-5B-04); claim page vào BM
  + throttle (F-5B-06/07); permission heartbeat (F-5B-08, F-X2-10); `page_status` (F-5B-09); snapshot
  page (F-X2-08, F-5B-13); rate limit header (F-5B-12); velocity spy (F-5B-14). Còn ⏳: probe_meta
  (F-5B-01), rotate SU token (F-5B-05, F-X2-09), webhook business_integrity (F-5B-10), scrape Pioneer (F-14-04).
- **GA4**: đồng bộ GA4 + kéo theo `pagePath` (F-10-05, F-X2-01, F-G-01).
- **WordPress**: đẩy bài (F-07-16/21). **SMTP**: email kích hoạt (F-03-04).

---

## Quy ước khi làm

- Mỗi mục 1 commit, message bắt đầu bằng ID (`F-G-01: ...`).
- Mỗi thay đổi schema = 1 migration Alembic, chạy được trên cả SQLite và Postgres.
- Xong mục nào tick ☑ ở FEATURES.md và cập nhật số tổng đầu file.
- Chạy `pytest` + smoke test 19 màn trước khi tick.
