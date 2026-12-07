# DashPage — Frontend

React 19 · Vite 8 · TypeScript 7 · Tailwind 4 · shadcn/ui (radix-nova)

Quyết định kỹ thuật & quy ước → [`../docs/UI.md`](../docs/UI.md)
Danh mục chức năng → [`../docs/FEATURES.md`](../docs/FEATURES.md)
Backend → [`../backend/README.md`](../backend/README.md)

## Chạy

```bash
npm install
cp .env.example .env.local
npm run dev            # http://localhost:5173
```

**Cần backend chạy ở `127.0.0.1:8000`.** Không còn lớp mock: mọi màn gọi API
thật, và màn nào chưa có dữ liệu thì hiện trạng thái rỗng kèm việc cần làm tiếp,
chứ không vẽ số giả.

Backend nghe ở cổng khác? Sửa `API_PROXY` trong `.env.local` — không cần sửa code.

## Lệnh

| | |
|---|---|
| `npm run dev` | Dev server |
| `npm run build` | Typecheck + build production |
| `npm run typecheck` | Chỉ typecheck |
| `npm run lint` | oxlint |
| `npm run check` | typecheck + lint + build |
| `npm run preview` | Phục vụ `dist/` ở cổng 4173 |
| `npm run smoke` | Mở 19 route bằng Chrome headless, bắt console error + tràn ngang |

`npm run smoke` **đăng nhập thật vào backend** rồi seed token, nên nó kiểm cả API
lẫn giao diện. Không gọi được backend thì nó **thoát với mã 2**, không chạy tiếp:
một smoke test báo PASS 19/19 trong lúc backend đang chết còn tệ hơn là không chạy.

```bash
npm run build && npm run preview                       # cửa sổ 1
chrome --headless=new --remote-debugging-port=9222 \
       --user-data-dir=/tmp/cdp about:blank            # cửa sổ 2
API=http://127.0.0.1:8000 SMOKE_PASSWORD=... npm run smoke   # cửa sổ 3
```

## Kiến trúc dữ liệu

```
component → useQuery(qk.X)  →  ds.X()  →  axios /api/...
                               ▲
                     src/lib/data-source.ts — CHỖ DUY NHẤT quyết định data từ đâu
```

- `src/lib/data-source.ts` — toàn bộ lời gọi API. Thêm endpoint thì thêm ở đây.
- `src/lib/query.ts` — khóa cache tập trung (`qk`). Invalidate theo tiền tố.
- `src/hooks/use-action.ts` — mọi thao tác GHI đi qua đây: gọi API + toast + làm mới
  cache. Dễ quên nhất là bước làm mới cache, và hậu quả là người dùng thấy số cũ rồi
  bấm lưu lại lần nữa.

## Thêm component shadcn

```bash
npx shadcn@latest add <ten>
```

Component mới import `cn` từ package `cn` — đúng chuẩn dự án, không sửa lại.
File trong `src/components/ui/` **sửa được**; `table.tsx` và `progress.tsx` đã sửa,
xem lý do trong `docs/UI.md`.

## Thêm một màn

1. Tạo `src/routes/<ten>.tsx`, `export default`.
2. Khai route trong `src/routes/router.tsx` (dùng helper `page()` để tự tách chunk).
3. Thêm mục vào `src/config/nav.ts` kèm `roles` và mã `feature`.
4. Mở màn bằng `<PageHeader title description feature />`.
5. Thêm đường dẫn vào `ROUTES` trong `scripts/ui-smoke.mjs`.

## Hai thứ dễ làm sai

- **`queryFn: ds.fanpages` là sai** — TanStack truyền context vào queryFn, context sẽ
  biến thành query string rác. Luôn viết `queryFn: () => ds.fanpages()`.
- **Đừng gọi `new Date()` trong thân render.** Dùng `src/lib/period.ts`
  (`currentPeriod`, `recentMonths`, `todayInput`) — kết quả ổn định giữa các lần render.
