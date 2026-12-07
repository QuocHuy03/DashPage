import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { CalendarDays } from "lucide-react"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { TableCell, TableRow } from "@/components/ui/table"
import { DataTable } from "@/components/common/data-table"
import { ds } from "@/lib/data-source"
import { nc } from "@/lib/format"
import { currentPeriod, recentMonths } from "@/lib/period"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { cn } from "@/lib/utils"
import type { Fanpage } from "@/types"

/** Chenh lech giua hai ky, hien kem dau. Khong co ky truoc thi khong bia ra %. */
function Delta({ now, prev }: { now: number; prev: number }) {
  if (prev === 0) {
    return <span className="text-muted-foreground text-sm">{now > 0 ? "mới" : "—"}</span>
  }
  const d = (now - prev) / prev
  return (
    <span
      className={cn(
        "num text-sm",
        d > 0 ? "text-good-fg dark:text-good" : d < 0 ? "text-critical" : "text-muted-foreground",
      )}
    >
      {d > 0 ? "+" : ""}
      {(d * 100).toFixed(0)}%
    </span>
  )
}

/**
 * F-05-31 — traffic theo tung page, chon thang va so voi thang lien truoc.
 *
 * Khac tab "Danh sach": o do moi dong la mot page CAN quan ly (token, khoa,
 * nguoi cam). O day moi dong la mot page LAM RA bao nhieu, xep tu cao xuong —
 * hai cau hoi khac nhau nen khong nhet chung vao mot bang 14 cot.
 */
export function PageTrafficTab() {
  const [period, setPeriod] = useState(currentPeriod)
  const months = useMemo(() => recentMonths(12), [])

  const { data, isLoading } = useQuery({
    queryKey: qk.fanpages({ period }),
    queryFn: () => ds.fanpages({ period }),
  })

  const rows = useMemo(
    () => [...(data ?? [])].sort((a, b) => b.views_this_month - a.views_this_month),
    [data],
  )

  const columns: DtColumn<Fanpage>[] = useMemo(
    () => [
      {
        accessorKey: "name",
        header: "Fanpage",
        meta: { label: "Fanpage", grow: true },
        enableHiding: false,
        cell: ({ row }) => (
          <div className="min-w-0">
            <div className="truncate font-medium">{row.original.name}</div>
            <div className="text-muted-foreground truncate text-xs">
              {row.original.assignee_name ?? "chưa ai cầm"}
              {row.original.niche ? ` · ${row.original.niche}` : ""}
            </div>
          </div>
        ),
      },
      {
        accessorKey: "website_domain",
        header: "Website",
        meta: { label: "Website", width: "12rem" },
        cell: ({ row }) => (
          <span className="text-muted-foreground truncate text-sm">
            {row.original.website_domain ?? "chưa gắn"}
          </span>
        ),
      },
      {
        accessorKey: "posts_this_month",
        header: "Bài",
        meta: { label: "Bài", align: "right", width: "6rem" },
        cell: ({ row }) => <span className="num">{nc(row.original.posts_this_month)}</span>,
      },
      {
        accessorKey: "views_last_month",
        header: "Kỳ trước",
        meta: { label: "Kỳ trước", align: "right", width: "9rem" },
        cell: ({ row }) => (
          <span className="num text-muted-foreground">{nc(row.original.views_last_month)}</span>
        ),
      },
      {
        accessorKey: "views_this_month",
        header: "Kỳ này",
        meta: { label: "Kỳ này", align: "right", width: "9rem" },
        cell: ({ row }) => <span className="num font-medium">{nc(row.original.views_this_month)}</span>,
      },
      {
        id: "delta",
        accessorFn: (r) =>
          r.views_last_month ? (r.views_this_month - r.views_last_month) / r.views_last_month : 0,
        header: "Thay đổi",
        meta: { label: "Thay đổi", align: "right", width: "8rem" },
        sortFn: "basic",
        cell: ({ row }) => (
          <Delta now={row.original.views_this_month} prev={row.original.views_last_month} />
        ),
      },
    ],
    [],
  )

  return (
    <DataTable
      data={rows}
      columns={columns}
      loading={isLoading}
      searchPlaceholder="Tìm fanpage…"
      pageSize={25}
      emptyTitle="Chưa có số liệu traffic tháng này"
      emptyDescription="Số hiện ra sau khi gắn GA4 Property cho website và chạy Đồng bộ GA4."
      toolbar={
        <Select value={period} onValueChange={setPeriod}>
          <SelectTrigger className="w-[9.5rem]" aria-label="Chọn tháng">
            <CalendarDays className="size-4" />
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {months.map((m) => (
              <SelectItem key={m} value={m}>
                {m}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      }
      footer={(visible) => {
        const now = visible.reduce((a, r) => a + r.views_this_month, 0)
        const prev = visible.reduce((a, r) => a + r.views_last_month, 0)
        return (
          <TableRow>
            <TableCell colSpan={2} className="font-medium">
              Tổng {visible.length} page
            </TableCell>
            <TableCell className="num text-right font-medium">
              {nc(visible.reduce((a, r) => a + r.posts_this_month, 0))}
            </TableCell>
            <TableCell className="num text-muted-foreground text-right">{nc(prev)}</TableCell>
            <TableCell className="num text-right font-medium">{nc(now)}</TableCell>
            <TableCell className="text-right">
              <Delta now={now} prev={prev} />
            </TableCell>
          </TableRow>
        )
      }}
    />
  )
}
