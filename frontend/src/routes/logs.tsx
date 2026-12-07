import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Badge } from "@/components/ui/badge"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { PageHeader } from "@/components/common/page-header"
import { DataTable } from "@/components/common/data-table"
import { ds, type ActivityLogRow } from "@/lib/data-source"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { dateTime, relative } from "@/lib/format"

const ENTITIES = [
  { value: "all", label: "Tất cả" },
  { value: "fanpage", label: "Fanpage" },
  { value: "post", label: "Bài viết" },
  { value: "user", label: "Nhân sự" },
  { value: "token_source", label: "Token" },
  { value: "payroll", label: "Bảng lương" },
  { value: "explanation", label: "Giải trình" },
  { value: "setting", label: "Cấu hình" },
  { value: "request", label: "HTTP (ghi/sửa/xóa)" },
]

const LEVEL_TONE: Record<string, string> = {
  info: "border-border text-muted-foreground bg-muted",
  warning: "border-warning/40 text-foreground bg-warning/15",
  error: "border-critical/40 text-critical bg-critical/10",
}

export default function LogsPage() {
  const [entity, setEntity] = useState("all")
  const [level, setLevel] = useState("all")

  const params = useMemo(
    () => ({
      entity: entity === "all" ? undefined : entity,
      level: level === "all" ? undefined : level,
      limit: 300,
    }),
    [entity, level],
  )

  const logs = useQuery({ queryKey: qk.logs(params), queryFn: () => ds.logs(params) })

  const columns: DtColumn<ActivityLogRow>[] = [
    {
      accessorKey: "created_at",
      header: "Lúc",
      meta: { label: "Lúc" },
      enableHiding: false,
      cell: ({ row }) => (
        <div className="min-w-0">
          <div className="num text-sm">{relative(row.original.created_at)}</div>
          <div className="text-muted-foreground num text-xs">
            {dateTime(row.original.created_at)}
          </div>
        </div>
      ),
    },
    {
      accessorKey: "actor_name",
      header: "Ai",
      meta: { label: "Ai" },
      cell: ({ row }) =>
        row.original.actor_name ? (
          <span className="font-medium">{row.original.actor_name}</span>
        ) : row.original.actor_id ? (
          <span className="text-muted-foreground text-sm">#{row.original.actor_id}</span>
        ) : (
          <span className="text-muted-foreground text-sm">hệ thống</span>
        ),
    },
    {
      accessorKey: "action",
      header: "Hành động",
      meta: { label: "Hành động" },
      cell: ({ row }) => (
        <code className="text-xs">{row.original.action}</code>
      ),
    },
    {
      accessorKey: "entity",
      header: "Đối tượng",
      meta: { label: "Đối tượng" },
      cell: ({ row }) => (
        <span className="text-muted-foreground text-xs">
          {row.original.entity}
          {row.original.entity_id ? ` #${row.original.entity_id}` : ""}
        </span>
      ),
    },
    {
      accessorKey: "summary",
      header: "Nội dung",
      meta: { label: "Nội dung", grow: true },
      cell: ({ row }) => <span className="text-sm">{row.original.summary ?? "—"}</span>,
    },
    {
      accessorKey: "level",
      header: "Mức",
      meta: { label: "Mức" },
      cell: ({ row }) => (
        <Badge variant="outline" className={LEVEL_TONE[row.original.level] ?? ""}>
          {row.original.level}
        </Badge>
      ),
    },
    {
      accessorKey: "ip",
      header: "IP",
      meta: { label: "IP" },
      cell: ({ row }) => (
        <span className="text-muted-foreground font-mono text-xs">{row.original.ip ?? "—"}</span>
      ),
    },
  ]

  return (
    <>
      <PageHeader
        title="Log hệ thống"
        description="Chỉ ghi thêm, không sửa, không xóa. Mọi request ghi/sửa/xóa đều vào đây — kể cả khi endpoint quên gọi log, middleware vẫn ghi."
        feature="F-X3"
        actions={
          <>
            <Select value={entity} onValueChange={setEntity}>
              <SelectTrigger className="w-[190px]" aria-label="Lọc theo đối tượng">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {ENTITIES.map((e) => (
                  <SelectItem key={e.value} value={e.value}>
                    {e.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Select value={level} onValueChange={setLevel}>
              <SelectTrigger className="w-[130px]" aria-label="Lọc theo mức">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Mọi mức</SelectItem>
                <SelectItem value="info">info</SelectItem>
                <SelectItem value="warning">warning</SelectItem>
                <SelectItem value="error">error</SelectItem>
              </SelectContent>
            </Select>
          </>
        }
      />

      <DataTable
        data={logs.data ?? []}
        columns={columns}
        loading={logs.isLoading}
        searchPlaceholder="Tìm trong nội dung log…"
        pageSize={25}
        emptyTitle={
          entity !== "all" || level !== "all" ? "Không có log nào khớp bộ lọc" : "Chưa có log nào"
        }
        emptyDescription="Thử bỏ bộ lọc, hoặc thực hiện một thao tác ghi/sửa để sinh log."
      />
    </>
  )
}
