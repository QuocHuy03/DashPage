import { useMemo } from "react"
import { useQuery } from "@tanstack/react-query"
import { Badge } from "@/components/ui/badge"
import { TableCell, TableRow } from "@/components/ui/table"
import { DataTable } from "@/components/common/data-table"
import { ds, type HoldingHistoryRow } from "@/lib/data-source"
import { dateTime, nc } from "@/lib/format"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { cn } from "@/lib/utils"

/**
 * F-05-30 — mot `reason` tho cua backend doc ra khong hieu gi.
 *
 * CAN THAN: khoa o day phai la gia tri THUC SU duoc ghi vao DB, khong phai chu
 * trong ban mo ta tinh nang. Ban mo ta viet "archived / suspended" theo tu vung
 * cua he thong CU; DashPage dung PageStatus `paused` / `restricted`. Lay y
 * nguyen chu trong spec thi hai truong hop quan trong nhat — page bi cat kho va
 * page bi Meta chan, ca hai deu di qua cascade F-05-29 — roi het vao nhanh du
 * phong va hien "Thu hoi (paused)".
 *
 * Nguon cua danh sach nay: moi cho goi `holdings.remove(reason=...)` trong
 * backend, cong voi `requested_status` ma cascade truyen vao.
 */
const REASON: Record<string, { label: string; tone: string }> = {
  // cascade F-05-29: duyet yeu cau doi trang thai -> go nguoi dang cam
  paused: { label: "Lưu kho", tone: "border-warning/40 bg-warning/15 text-foreground" },
  restricted: { label: "Đình chỉ", tone: "border-critical/40 bg-critical/10 text-critical" },
  removed: { label: "Page đã gỡ", tone: "border-border bg-muted text-muted-foreground" },
  active: { label: "Mở lại", tone: "border-good/35 bg-good/10 text-good-fg dark:text-good" },
  // cac duong go khac
  deleted: { label: "Page bị xóa", tone: "border-critical/40 bg-critical/10 text-critical" },
  reassigned: { label: "Chuyển người", tone: "border-border bg-muted text-muted-foreground" },
  unassigned: { label: "Gỡ tay", tone: "border-border bg-muted text-muted-foreground" },
  deactivated: { label: "Nhân sự nghỉ", tone: "border-border bg-muted text-muted-foreground" },
  manual: { label: "Gỡ tay", tone: "border-border bg-muted text-muted-foreground" },
}

function ReasonBadge({ reason }: { reason: string | null }) {
  if (!reason) return <span className="text-muted-foreground text-sm">—</span>
  const hit = REASON[reason]
  return (
    <Badge
      variant="outline"
      className={cn("font-normal", hit?.tone ?? "border-border bg-muted text-muted-foreground")}
    >
      {hit?.label ?? `Thu hồi (${reason})`}
    </Badge>
  )
}

/**
 * F-05-27 — lich su cam page.
 *
 * Cot "Luot xem luc go" la so CHOT tai thoi diem go (F-05-28), khong phai so
 * hien tai cua page. Hoi lai sau mot thang van ra dung con so ma nguoi do lam
 * ra, chu khong phai con so cua nguoi dang cam bay gio.
 */
export function HoldingHistoryTab() {
  const { data, isLoading } = useQuery({
    queryKey: qk.holdingHistory,
    queryFn: ds.holdingHistory,
  })

  const columns: DtColumn<HoldingHistoryRow>[] = useMemo(
    () => [
      {
        accessorKey: "fanpage_name",
        header: "Fanpage",
        meta: { label: "Fanpage", grow: true },
        enableHiding: false,
        cell: ({ row }) => (
          <div className="min-w-0">
            <div className="truncate font-medium">
              {row.original.fanpage_name ?? `#${row.original.fanpage_id}`}
            </div>
            <div className="text-muted-foreground truncate text-xs">
              {row.original.daily_post_limit} bài/ngày
            </div>
          </div>
        ),
      },
      {
        accessorKey: "user_name",
        header: "Người cầm",
        meta: { label: "Người cầm", width: "12rem" },
        cell: ({ row }) => (
          <span className="truncate text-sm">
            {row.original.user_name ?? `#${row.original.user_id}`}
          </span>
        ),
      },
      {
        accessorKey: "removed_reason",
        header: "Lý do gỡ",
        meta: { label: "Lý do gỡ", width: "10rem" },
        filterFn: "arrIncludesSome",
        cell: ({ row }) => <ReasonBadge reason={row.original.removed_reason} />,
      },
      {
        accessorKey: "assigned_at",
        header: "Nhận",
        meta: { label: "Nhận", width: "11rem" },
        cell: ({ row }) => (
          <span className="text-muted-foreground num text-sm">
            {dateTime(row.original.assigned_at)}
          </span>
        ),
      },
      {
        accessorKey: "removed_at",
        header: "Gỡ",
        meta: { label: "Gỡ", width: "11rem" },
        cell: ({ row }) => (
          <span className="num text-sm">{dateTime(row.original.removed_at)}</span>
        ),
      },
      {
        accessorKey: "views_at_removal",
        header: "Lượt xem lúc gỡ",
        meta: { label: "Lượt xem lúc gỡ", align: "right", width: "10rem" },
        cell: ({ row }) => (
          <span className="num">{nc(row.original.views_at_removal ?? 0)}</span>
        ),
      },
    ],
    [],
  )

  return (
    <DataTable
      data={data ?? []}
      columns={columns}
      loading={isLoading}
      searchPlaceholder="Tìm page hoặc người cầm…"
      pageSize={25}
      emptyTitle="Chưa có lượt gỡ page nào"
      emptyDescription="Lịch sử ghi lại khi một page được chuyển người, lưu kho hoặc bị đình chỉ."
      footer={(rows) => (
        <TableRow>
          <TableCell colSpan={5} className="font-medium">
            Tổng {rows.length} lượt gỡ
          </TableCell>
          <TableCell className="num text-right font-medium">
            {nc(rows.reduce((a, r) => a + (r.views_at_removal ?? 0), 0))}
          </TableCell>
        </TableRow>
      )}
    />
  )
}
