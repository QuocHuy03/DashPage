# DashPage — Frontend: nghiên cứu & quyết định

Tài liệu cho người sẽ code tiếp màn hình trong `frontend/`.
Danh mục chức năng → [FEATURES.md](FEATURES.md) · nghiệp vụ & schema → [PLAN.md](PLAN.md).
Lộ trình backend & hợp đồng API → [BACKEND.md](BACKEND.md).

---

## 1. Stack — và vì sao

Bản chốt ngày 2026-12-02, lấy đúng version mà `npm create vite@latest` và `shadcn init` sinh ra hôm nay.

| Mảng | Chọn | Lý do |
|---|---|---|
| Build | **Vite 8.4** (Rolldown) | Mặc định hiện tại. Rolldown thay Rollup → chia chunk bằng `codeSplitting`, **không phải `manualChunks`** |
| UI runtime | **React 19.3** | Mặc định hiện tại |
| Ngôn ngữ | **TypeScript 7.0** | Mặc định hiện tại. Bật `erasableSyntaxOnly` → **không dùng `enum`, không dùng parameter property** |
| Lint | **oxlint** | Vite 8 scaffold bỏ ESLint, dùng oxlint |
| Component | **shadcn/ui CLI v4**, preset `radix-nova` | Code nằm trong repo, sửa được. Chọn base `radix` (chín nhất) thay vì `base`/`aria` |
| Class merge | **`cn` 0.5** | shadcn v4 không còn dùng `clsx` + `tailwind-merge`; `cn` là engine mới, cùng API, nhanh hơn ~30×. Đã **gỡ `clsx` + `tailwind-merge`** để chỉ còn 1 implementation |
| CSS | **Tailwind 4.3** | Không có `tailwind.config.js`. Token nằm trong `src/index.css` dưới `@theme inline` |
| Router | **React Router 8.5**, *data mode* | SPA thuần, BE là FastAPI riêng. **Không** dùng framework mode — không cần SSR, không muốn thêm Node server |
| Server state | **TanStack Query 5** | Cache + dedupe + retry. `staleTime` 60s vì dashboard nội bộ không đổi theo giây |
| Bảng | **TanStack Table 9** | v9 là API mới: `useTable` + `tableFeatures({...})`, **không phải** `useReactTable` + `getCoreRowModel` của v8. Có entry `@tanstack/react-table/legacy` nếu cần API cũ — dự án này dùng API v9 gốc |
| Biểu đồ | **Recharts 3** | shadcn `chart` bọc sẵn Recharts |
| Client state | **Zustand 5** | Chỉ giữ auth + theme. Mọi thứ khác là server state → Query lo |
| Form | **react-hook-form 7 + Zod 4** | shadcn v4 thay `form` bằng `field` — registry `form` giờ rỗng, dùng `components/ui/field.tsx` |

### Bẫy đã dính, ghi lại để khỏi dính lại

- `output.manualChunks` dạng object **không còn hỗ trợ** (Rolldown). Dùng `output.codeSplitting.groups`. (`advancedChunks` cũng chạy nhưng đã deprecated.)
- shadcn `Table` **tự có** container `overflow-x-auto` bên trong. Bọc thêm một `div overflow-auto` bên ngoài → **2 vùng cuộn lồng nhau**, header `sticky` và cột ghim hỏng. Đã thêm prop `containerClassName` / `containerStyle` vào `components/ui/table.tsx` để dùng **một** container duy nhất.
- Flex/grid item thiếu `min-w-0` → bảng rộng kéo phình cả layout, sinh scroll ngang toàn trang. Đã đặt `min-w-0` ở `SidebarInset` và `*:min-w-0` ở các grid có card chứa bảng/biểu đồ.
- `ResponsiveContainer` của Recharts cần **chiều cao tuyệt đối**. `h-full` trong flex → cao 0 → biểu đồ trống trơn.
- Recharts 3 tự xếp legend theo giá trị series. Muốn ép thứ tự phải tự sort `payload` (xem `OrderedLegend` trong `traffic-chart.tsx`) — prop `payload` của `Legend` đã bị gỡ khỏi type.
- `queryFn: ds.fanpages` **là sai**. TanStack Query truyền context vào `queryFn`, nên khi hàm có tham số thì context biến thành query string rác (`?0=[object Object]`). Luôn viết `queryFn: () => ds.fanpages()`.
- Gọi `new Date()` trong thân render bị linter chặn, và đúng là nên chặn — kết quả đổi theo từng lần render. Dùng `src/lib/period.ts`.
- `relative()` phải phân biệt quá khứ và tương lai. Hạn token, giờ hẹn đăng, hạn mở khóa đều là mốc **tương lai**; hiện "−8 ngày trước" cho một mốc chưa tới là nói ngược nghĩa. Đã sửa, nhưng đây là loại lỗi typecheck không bao giờ bắt được — chỉ nhìn ảnh mới thấy.
- `StatCard` từng in "so với kỳ trước" ngay cả khi **không có** số so sánh nào. Nhãn nói dối còn tệ hơn không có nhãn: người đọc tưởng con số bên cạnh là mức thay đổi. Giờ chỉ hiện khi thật sự có delta.
- **Bảng phải có MỘT cột nuốt chỗ thừa.** Không chỉ định thì trình duyệt chia đều phần dư cho mọi cột, và bảng 5 cột trên màn rộng thành ra thưa thớt — đọc một dòng phải lướt mắt qua cả gang tay khoảng trắng. `DataTable` mặc định cho cột định danh đầu tiên giãn ra; cột nào khác thì khai `meta.grow`. Màn Log là ví dụ: cột đầu là **mốc thời gian**, để nó giãn thì sai, nên `Nội dung` mới là cột `grow`.
- **`pageSize` phải nằm trong `[10, 25, 50, 100]`.** Truyền 20 hay 15 thì `Select` không khớp item nào và ô "Mỗi trang" hiện **rỗng** — từng rỗng ở 13 bảng mà typecheck, lint lẫn smoke test đều không kêu. `DataTable` giờ tự chèn giá trị đang dùng vào danh sách, nhưng vẫn nên giữ 10 hoặc 25.
- **Đừng đổ thẳng chuỗi của backend ra màn hình.** Badge trạng thái ở màn Auto Video từng in `queued` giữa một app toàn tiếng Việt. Mỗi màn có bảng trạng thái cần một `STATUS_LABEL`.
- **Docstring không phải chữ cho người dùng.** Màn "Telegram & Cron" từng đổ `fn.__doc__` ra làm mô tả job, mà docstring trong repo này theo quy ước viết **không dấu** — thành ra cả một màn tiếng Việt không dấu. Chữ cho người vận hành nằm ở `jobs.DESCRIPTIONS`.
- **Badge chỉ hiện khi nó NÓI THÊM điều gì.** Cột Quyền từng in hai badge "Writer / Writer" trùng y hệt. Giờ chỉ hiện chức danh khi nó khác role — `Nhân viên → Leader` mới là thông tin.
- **Đừng tin role lưu trong localStorage.** Store từng `persist` cả object `user` (có `role`) — mở DevTools sửa thành `"admin"` là thấy nguyên bộ nav admin. Backend vẫn chặn, nhưng UI thì đang **nói dối** về quyền của người đang dùng. Giờ localStorage chỉ giữ **token**; danh tính và quyền lấy từ `/auth/me` mỗi lần mở app.
- **Ẩn link không phải là chặn.** Sidebar lọc theo role cho dễ nhìn; gõ tay `/luong` vào thanh địa chỉ thì vẫn vào được màn Lương, rồi từng request 403 lần lượt — màn hiện ra nửa vời, người dùng nhận một mớ toast đỏ không ai đoán được là do quyền. Chỗ chặn thật là `allowedIn()` ở `AppShell`.
- **Menu không được dẫn vào màn người dùng không mở được.** Menu tài khoản từng đưa *mọi* role tới `/cau-hinh` (chỉ admin vào được) — một cái bẫy do chính UI đặt ra.
- **Chặn được vào màn KHÔNG có nghĩa là mọi thứ trong màn chạy được.** `allowedIn()` là lớp ngoài. Bên trong, màn mở cho mọi role vẫn có thể gọi endpoint chỉ leader/manager mới vào được — và khi đó màn mở ra bình thường rồi bắn 403 lặng lẽ. Đo thật: `/bao-cao` bắn **4 phát 403** với nhân viên và writer; `/ai-writer` bắn 403 với **4/5 role** rồi kết luận sai là "Chưa cấu hình AI" và giấu luôn nút Viết bài mới. Query nào chỉ một số role gọi được thì phải có `enabled:` theo role, và panel tương ứng phải ẩn đi.
- **Chọn nhiều dòng phải khoá theo ID, không theo chỉ số dòng.** `DataTable` nhận `rowId` kèm `selection`; thiếu `rowId` thì khoá chọn là *chỉ số* dòng, nên gõ một chữ vào ô tìm là dấu tick nhảy sang page khác — người dùng chọn 5 page rồi bấm "Kiểm token" lên 5 page hoàn toàn khác. Đã đo: lọc còn 1 dòng, dấu tick vẫn nằm đúng page đã chọn.
- **Ô tìm chỉ lọc theo GIÁ TRỊ accessor, không theo chữ đã render.** Cột Fanpage dùng `accessorKey: "name"` nhưng ô bên dưới có hiển thị `page_id` — nên placeholder mời "Tìm tên page hoặc page ID", gõ page ID vào thì ra **0 dòng**. Muốn tìm được theo thứ gì thì thứ đó phải nằm trong accessor: ``accessorFn: (r) => `${r.name} ${r.page_id}` ``.
- **Ô lọc rỗng là một cái bẫy.** Bộ lọc chủ đề / quốc gia / ngôn ngữ lấy giá trị **từ dữ liệu đang có**, và tự ẩn khi không có giá trị nào — một ô mở ra chỉ thấy mỗi "Tất cả" làm người dùng tưởng hệ thống hỏng.
- **Nút tải file không đi qua `fetch`.** "Xuất CSV" ở màn Báo cáo là thẻ `<a href>` trỏ thẳng vào `/reports/hr.csv` (manager trở lên). Leader bấm là tải về một trang 403 — không interceptor nào, không toast nào bắt được. Nút như vậy phải tự ẩn theo quyền.
- **Hai vạch ngang cạnh nhau phải trùng nhau.** Khối thương hiệu đầu sidebar cao 64px còn thanh header 56px, nên đường kẻ dưới hai bên lệch 8px — nhỏ nhưng nhìn là thấy luộm thuộm. Cả hai giờ đều `h-14`, đo lại `seamDiff = 0`.

---

## 2. Thông tin xếp theo thứ bậc nào

Theo hướng dẫn thiết kế dashboard vận hành hiện hành: **kim tự tháp ngược**, và **việc cần quyết định đứng trước số đẹp**.

Thứ tự trên màn Dashboard:

```
1. 4 ô số          — đọc trong 5 giây: hệ thống đang ổn hay không
2. Tiến độ bài     — một thanh, một câu
3. "Cần xử lý"     — hàng đợi việc đang CHẶN (token chết, page bị khoá, bài tồn)
4. Biểu đồ traffic — xu hướng, sau khi đã biết có gì hỏng
5. Bảng xếp hạng   — chi tiết, drill-down
```

Nguyên tắc giữ xuyên suốt:

- **Dày bên trong khối, thoáng giữa các khối.** Hàng bảng `py-2`, khoảng cách card `gap-4`.
- **Mỗi màn có một câu mô tả nói màn đó để LÀM GÌ**, không phải khẩu hiệu. Xem prop `description` của `PageHeader`.
- **Badge trên sidebar = việc gấp**, chỉ đếm mức `critical` + `serious`. Cộng hết mọi mức lại sẽ ra con số to hơn cả tổng fanpage → nhìn tưởng là số lượng.
- Màn chưa code **không** hiện "coming soon" mà hiện **danh sách chức năng sẽ nằm ở đó**, sinh thẳng từ `FEATURES.md` (`ModuleOutline`).

---

## 3. Màu — đã chạy validator, không ước lượng

Preset `radix-nova` cho bảng màu biểu đồ **toàn thang xám** → 5 series không phân biệt được. Đã thay bằng bảng categorical 8 slot và **kiểm bằng script**, không nhìn bằng mắt:

| | Light (trên `#ffffff` = card) | Dark (trên `#171717` = card) |
|---|---|---|
| Dải sáng | PASS 8/8 | PASS 8/8 |
| Sàn chroma | PASS 8/8 | PASS 8/8 |
| Tách màu cho người mù màu | PASS — cặp kề nhau xấu nhất ΔE 9.1 | PASS — ΔE 8.4 |
| Sàn mắt thường | PASS — ΔE 19.6 | PASS — ΔE 19.3 |
| Tương phản nền | **WARN** 3 slot < 3:1 | PASS 8/8 |

WARN ở light mode ràng buộc một điều **bắt buộc**: mọi biểu đồ phải có **legend + nhãn trực tiếp hoặc chế độ bảng**. Đó là lý do `TrafficChart` có nút chuyển sang bảng, và `TeamBarChart` gắn nhãn số ngay đầu thanh.

Luật không được phá:

- **Thứ tự slot cố định, không xoay vòng.** Series thứ 9 thì gộp vào "Khác" hoặc tách biểu đồ, không sinh màu mới.
- **Một trục Y.** Không bao giờ hai thang đo trên một biểu đồ. GA4 sessions và FB clicks cùng đơn vị nên dùng chung trục hợp lệ.
- **Màu trạng thái (`good`/`warning`/`serious`/`critical`) không bao giờ làm màu series**, và luôn đi kèm **icon + chữ** — xem `status-badge.tsx`.
- **Chữ mặc đồ chữ**, không mặc màu series. Số và nhãn dùng `foreground`/`muted-foreground`.
- Màu đổi theo mode là **chọn riêng cho từng nền**, không phải lật ngược tự động.

Token nằm ở `src/index.css`: `--chart-1..8`, `--good`/`--warning`/`--serious`/`--critical`, `--grid`, `--axis`.

---

## 4. Tối ưu đã làm

| Việc | Kết quả |
|---|---|
| Mỗi route một chunk (`lazy` trong `routes/router.tsx`) | Vào Dashboard không tải code màn Lương. Màn nặng nhất (`fanpages`) 7,5 kB |
| Tách vendor theo nhóm (`vite.config.ts` → `codeSplitting.groups`) | Sửa 1 màn không invalidate cache thư viện. `vendor-chart` (Recharts, 109 kB gzip) **chỉ tải khi vào màn có biểu đồ** |
| Mock data `import()` động | Bỏ ~60 kB khỏi bundle chính khi chạy với BE thật |
| Gỡ `clsx` + `tailwind-merge` | Entry 143 kB → **112 kB** |
| Khai báo feature TanStack Table một lần (`lib/table.ts`) | Không bundle feature không dùng, nhiều bảng dùng chung |
| `isAnimationActive={false}` cho biểu đồ | Dashboard không cần hiệu ứng vào; bỏ luôn jank khi re-render |
| `staleTime` 60s + tắt `refetchOnWindowFocus` | Đổi tab không bắn lại request |
| `AppSidebar` bọc `memo`, selector Zustand hẹp | Đổi route không render lại 20 mục nav |
| Script inline trong `index.html` đặt class `dark` trước khi vẽ | Không nháy trắng khi đang ở dark mode |

Chưa làm, để dành khi có dữ liệu thật:

- **Ảo hoá hàng** (`@tanstack/react-virtual` đã cài sẵn). Hiện phân trang 25 dòng nên chưa cần; khi nào có view "tất cả 1000 page" thì bật.
- `cn build` / plugin `cn/vite` — biên dịch sẵn bảng merge class, bớt ~11 kB gzip. Chưa bật vì thêm một mắt xích build.

---

## 5. Quy ước code

```
src/
  config/nav.ts          nav + lọc theo role + guard theo role + breadcrumb (1 nguồn)
  lib/
    api.ts               axios + interceptor 401 (gọi ngược về store qua setUnauthorizedHandler)
    jwt.ts               đọc `exp` của token — biết hết hạn TRƯỚC khi gọi API
    data-source.ts       MỘT chỗ gọi API, không màn nào tự gọi axios
    query.ts             QueryClient + qk (khoá cache tập trung)
    table.ts             feature TanStack Table + kiểu DtColumn<T>
    labels.ts            nhãn tiếng Việt (tách khỏi component để HMR không reload cả cây)
    format.ts            số/ngày/tiền vi-VN
  stores/auth.ts         status/user/reason + bootstrap() + effectiveRole() + atLeast()
  components/
    layout/              shell, sidebar, header, command palette, đổi mật khẩu
    common/              PageHeader · StatCard · DataTable · QueuePanel · EmptyState ·
                         status badge · AuthSplash · Forbidden
    fanpages/            modal thống kê page · 3 tab phụ · dialog giao page hàng loạt
    charts/              biểu đồ, mỗi cái tự quản lý config màu
    ui/                  shadcn — SỬA ĐƯỢC, đã sửa table.tsx + progress.tsx
  routes/                1 file = 1 màn, export default
```

- **Quyền kiểm ở một chỗ**: `effectiveRole()` trong `stores/auth.ts` (nâng `employee` + chức danh Leader lên `leader`). Đừng viết lại logic này trong màn.
- **Chặn màn theo role**: `allowedIn(pathname, role)` trong `config/nav.ts`, gọi một lần ở `AppShell`. Nó đọc đúng bảng `NAV` dùng để vẽ sidebar, nên không thể lệch — thêm màn mới chỉ cần khai `roles` ở `nav.ts` là cả sidebar lẫn guard đều biết.
- **Cột bảng**: khai báo `meta: { label, align, pin }`. `label` hiện trong menu ẩn/hiện cột, `align: "right"` tự bật `tabular-nums`, `pin` ghim cột khi cuộn ngang.
- **Nối BE**: `data-source.ts` là chỗ duy nhất gọi API. Thêm endpoint thì thêm một hàm ở đây.
- Mã chức năng (`F-05-14`) ghi trong `feature` của `PageHeader` và trong `nav.ts` → tra ngược `FEATURES.md` khi test.

---

## 6. Đăng nhập & phân quyền

**localStorage chỉ giữ một thứ: `dashpage.token`.** Không giữ `user`, không giữ
`role`. Mỗi lần mở app, `App.tsx` gọi `useAuth.bootstrap()` đúng một lần:

```
có token?            không  -> status "anon", về /login, không kêu ca gì
exp đã qua?          rồi    -> xoá token, status "anon", reason "expired"
GET /auth/me         401    -> xoá token, status "anon", reason "revoked"
                     200    -> status "authed", user LẤY TỪ SERVER
```

Trong lúc chờ, `status` là `"booting"` và app hiện `AuthSplash` — không vẽ sidebar
rồi sửa lại sau khi biết role, vì như vậy người dùng thấy nav nhảy, thậm chí thoáng
thấy một mục họ không có quyền.

Vì role đến từ server mỗi lần mở app:

- sửa localStorage thành `role: "admin"` **không có tác dụng gì**;
- admin đổi quyền cho ai đó thì lần mở app sau là có hiệu lực, không cần họ đăng xuất;
- tài khoản bị khoá giữa chừng: request kế tiếp 401 → `setUnauthorizedHandler` đưa
  về `/login` kèm lý do, thay vì `location.assign()` reload trắng như trước.

**Bốn lớp chặn, cùng một bảng luật.** `NAV` trong `config/nav.ts` khai `roles` cho
từng màn; `visibleNav()` lọc sidebar, `allowedIn()` chặn đường dẫn ở `AppShell`,
còn backend chặn thật ở `services/rbac.py`. Thêm màn mới chỉ sửa `nav.ts` —
không khai quyền lần thứ hai ở router.

Lớp thứ tư nằm **bên trong màn**: query nào chỉ một số role gọi được thì phải
`enabled: atLeast(me, "leader")`, và panel/nút tương ứng ẩn đi. Vào được màn
không có nghĩa là gọi được mọi endpoint của nó.

Đã đo bằng cách mở **từng màn mà từng role được phép vào** rồi bắt mọi response
403 và mọi toast — 60 lượt mở, 5 role. Lần đo đầu ra 6 màn hỏng; giờ sạch.

Tab bên trong một màn cũng vậy: màn Fanpages có 4 tab, hai tab cuối gọi endpoint
`RequireLeader` nên **không render cho nhân viên/writer**, không phải render rồi
để nó 403.

Quyền đang dùng hiện ngay **đầu sidebar** dưới dạng chip. Cần thế vì cùng một màn
chạy khác nhau theo role, và `effectiveRole()` còn nâng `employee` + chức danh
Leader lên `leader` — tooltip của chip nói rõ trường hợp được nâng đó.

Mật khẩu: tối thiểu **10 ký tự**, một con số duy nhất ở
`backend/app/core/security.py::MIN_PASSWORD_LENGTH` (schema tạo user, schema đổi
mật khẩu và script `bootstrap` đều đọc từ đó). Người dùng tự đổi trong menu tài
khoản. Token **không thu hồi được từ server** — đổi mật khẩu không đá các phiên
đang mở ở máy khác ra, và dialog nói thẳng điều đó.

---

## 7. Đã dựng tới đâu

**19/19 màn đã dựng xong và chạy bằng dữ liệu thật** (không còn lớp mock):

| Nhóm | Màn |
|---|---|
| Tổng quan | Dashboard (tách **hai** bản: nhân viên và quản lý) · Báo cáo & BXH |
| Nội dung | Bài viết (editor + duyệt + đăng) · AI Writer · Auto Video · Spy Ideas |
| Tài sản | Fanpages · Websites & domain bọc · Graph API & Token |
| Đo lường | Traffic & GA4 (+ doanh thu) · KPI Traffic |
| Nhân sự | Nhân viên & Teams (+ API Key) · Chấm công · Lương |
| Hệ thống | Danh mục · Cấu hình · Telegram & Cron · Log hệ thống |

**Dashboard tách làm hai là có chủ ý.** Nhân viên cần biết *hôm nay còn phải đăng mấy
bài, ở page nào*; quản lý cần biết *hệ thống có gì đang chạy sai*. Gộp một màn thì
mỗi bên luôn phải lướt qua số không liên quan đến mình.

**Dùng chung đã xong:** shell (sidebar thu gọn, breadcrumb, Ctrl+K, dark/light) ·
`DataTable` (tìm, sắp xếp, phân trang, ẩn/hiện cột, ghim cột, header dính) ·
`StatCard` · `QueuePanel` · badge trạng thái 5 nhóm · 2 biểu đồ · skeleton ·
empty state · error boundary theo route · `useAction` cho mọi thao tác ghi.

### Mọi thao tác GHI đi qua `useAction`

```ts
const remove = useAction({
  run: (id: number) => ds.deleteFanpage(id),
  success: "Đã gỡ page khỏi hệ thống.",
  invalidate: [qk.fanpages(), qk.queues],
})
```

Ba việc trong một chỗ: gọi API, báo toast, làm mới cache. Dễ quên nhất là **làm mới
cache** — quên thì người dùng thấy số cũ sau khi lưu, tưởng là lưu hỏng rồi bấm lại.

### Kiểm tra

```bash
npm run check   # tsc + oxlint + build
npm run smoke   # mở 19 route bằng Chrome, bắt console error + tràn ngang
```

`npm run smoke` **đăng nhập thật vào backend** rồi seed token vào localStorage, nên
nó kiểm cả hợp đồng API lẫn giao diện. Bị đẩy về `/login` là FAIL có thông báo rõ,
không phải "màn trắng không rõ vì sao".

Một thứ smoke test **không** bắt được: bố cục sai và màu sai. Ba lỗi trong đợt này
(`relative()` hiện ngược thời gian, nhãn "so với kỳ trước" nói dối, biểu đồ cao 0px)
chỉ lộ ra khi chụp ảnh màn hình và nhìn.

---

## Nguồn

- [shadcn/ui — cài trên Vite](https://ui.shadcn.com/docs/installation/vite) · [sidebar](https://ui.shadcn.com/docs/components/sidebar) · [blocks dashboard](https://ui.shadcn.com/blocks/dashboard)
- [React Router v8](https://remix.run/blog/react-router-v8) · [changelog](https://reactrouter.com/8.0.0/changelog)
- [Tailwind CSS v4.1](https://tailwindcss.com/blog/tailwindcss-v4-1)
- Hướng dẫn thiết kế dashboard dày dữ liệu: [Noir Book](https://noirbook.org/topics/dashboard-design) · [polado.io](https://polado.io/en/blog/admin-dashboard-ux-design-operational-screens) · [brandson.digital](https://www.brandson.digital/insights/saas-dashboard-data-dense-patterns) · [5of10](https://5of10.com/articles/dashboard-design-best-practices/)
