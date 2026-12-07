import { useDeferredValue, useMemo, useState } from "react"
import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { Badge } from "@/components/ui/badge"
import { Input } from "@/components/ui/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { PageHeader } from "@/components/common/page-header"
import { DataTable } from "@/components/common/data-table"
import { ds, type ActivityLogRow, type LoginEvent } from "@/lib/data-source"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { dateTime, n, relative } from "@/lib/format"
import { atLeast, useAuth } from "@/stores/auth"

const LOGIN_LIMIT = 1000

const FAIL_LABEL: Record<string, string> = {
  unknown_user: "Không có tài khoản",
  bad_password: "Sai mật khẩu",
  disabled: "Tài khoản đã khóa",
}

/** F-G-04 — lịch sử đăng nhập, cả lần thất bại. Lọc ở server, bảng chia trang. */
function LoginHistoryTab() {
  const [q, setQ] = useState("")
  const [result, setResult] = useState("all")
  const [from, setFrom] = useState("")
  const [to, setTo] = useState("")
  // Gõ tới đâu lọc tới đó nhưng không bắn request theo từng phím.
  const query = useDeferredValue(q.trim())

  const params = useMemo(
    () => ({
      q: query || undefined,
      result,
      date_from: from || undefined,
      date_to: to || undefined,
      limit: LOGIN_LIMIT,
    }),
    [query, result, from, to],
  )
  const data = useQuery({
    queryKey: qk.loginHistory(params),
    queryFn: () => ds.loginHistory(params),
    placeholderData: keepPreviousData,
  })
  const items = data.data?.items ?? []
  const total = data.data?.total ?? 0

  const columns: DtColumn<LoginEvent>[] = [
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
      accessorKey: "user_name",
      header: "Tài khoản",
      meta: { label: "Tài khoản" },
      cell: ({ row }) => (
        <div className="min-w-0">
          <div className="truncate font-medium">
            {row.original.user_name ?? row.original.login ?? "—"}
          </div>
          {!row.original.ok && row.original.login && row.original.user_name ? (
            <div className="text-muted-foreground truncate text-xs">{row.original.login}</div>
          ) : null}
        </div>
      ),
    },
    {
      accessorKey: "ok",
      header: "Kết quả",
      meta: { label: "Kết quả" },
      cell: ({ row }) =>
        row.original.ok ? (
          <Badge variant="outline" className="border-good/35 text-good-fg bg-good/10 dark:text-good">
            Thành công
          </Badge>
        ) : (
          <Badge variant="outline" className="border-critical/40 text-critical bg-critical/10">
            {FAIL_LABEL[row.original.reason ?? ""] ?? "Thất bại"}
          </Badge>
        ),
    },
    {
      accessorKey: "ip",
      header: "IP",
      meta: { label: "IP", grow: true },
      cell: ({ row }) => (
        <span className="text-muted-foreground font-mono text-xs">{row.original.ip ?? "—"}</span>
      ),
    },
  ]

  return (
    <DataTable
      data={items}
      columns={columns}
      loading={data.isLoading}
      pageSize={25}
      emptyTitle="Không có lần đăng nhập nào khớp bộ lọc"
      emptyDescription="Thử bỏ bớt bộ lọc hoặc nới khoảng ngày."
      toolbar={
        <div className="flex flex-wrap items-center gap-2">
          <Input
            className="w-55"
            placeholder="Tên, email hoặc IP…"
            aria-label="Tìm theo tên, email hoặc IP"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <Select value={result} onValueChange={setResult}>
            <SelectTrigger className="w-37.5" aria-label="Lọc theo kết quả">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Mọi kết quả</SelectItem>
              <SelectItem value="ok">Thành công</SelectItem>
              <SelectItem value="failed">Thất bại</SelectItem>
            </SelectContent>
          </Select>
          <Input
            type="date"
            className="w-37.5"
            aria-label="Từ ngày"
            value={from}
            onChange={(e) => setFrom(e.target.value)}
          />
          <Input
            type="date"
            className="w-37.5"
            aria-label="Đến ngày"
            value={to}
            onChange={(e) => setTo(e.target.value)}
          />
          <span className="text-muted-foreground text-xs">
            {total > items.length
              ? `${n(items.length)} / ${n(total)} lần mới nhất — lọc hẹp hơn để xem phần còn lại`
              : `${n(total)} lần`}
          </span>
        </div>
      }
    />
  )
}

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
  const isAdmin = atLeast(useAuth((s) => s.user), "admin")
  const [tab, setTab] = useState("activity")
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
          tab !== "activity" ? null : (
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
          )
        }
      />

      <Tabs value={tab} onValueChange={setTab}>
        {isAdmin ? (
          <TabsList className="mb-3">
            <TabsTrigger value="activity">Hoạt động</TabsTrigger>
            <TabsTrigger value="logins">Lịch sử đăng nhập</TabsTrigger>
          </TabsList>
        ) : null}
        <TabsContent value="activity">
          <DataTable
            data={logs.data ?? []}
            columns={columns}
            loading={logs.isLoading}
            searchPlaceholder="Tìm trong nội dung log…"
            pageSize={25}
            emptyTitle={
              entity !== "all" || level !== "all"
                ? "Không có log nào khớp bộ lọc"
                : "Chưa có log nào"
            }
            emptyDescription="Thử bỏ bộ lọc, hoặc thực hiện một thao tác ghi/sửa để sinh log."
          />
        </TabsContent>
        {isAdmin ? (
          <TabsContent value="logins">
            <LoginHistoryTab />
          </TabsContent>
        ) : null}
      </Tabs>
    </>
  )
}
