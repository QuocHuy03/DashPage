import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { CalendarDays, Download, Star } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { Progress } from "@/components/ui/progress"
import { Switch } from "@/components/ui/switch"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PageHeader } from "@/components/common/page-header"
import { StatCard } from "@/components/common/stat-card"
import { StatGrid } from "@/components/common/stat-grid"
import { DataTable } from "@/components/common/data-table"
import { RankBadge } from "@/components/common/rank-badge"
import { TeamBarChart } from "@/components/charts/team-bar-chart"
import { ds, type LeaderboardRow, type TeamReportRow } from "@/lib/data-source"
import { currentPeriod, recentMonths } from "@/lib/period"
import { qk } from "@/lib/query"
import { atLeast, useAuth } from "@/stores/auth"
import type { DtColumn } from "@/lib/table"
import { n, nc, pct } from "@/lib/format"
import { useAction } from "@/hooks/use-action"
import { ROLE_LABEL } from "@/lib/labels"

function UserMonths({ userId, name }: { userId: number; name: string }) {
  const months = useQuery({
    queryKey: qk.userMonths(userId),
    queryFn: () => ds.userMonths(userId),
  })
  const rows = months.data ?? []
  const max = Math.max(1, ...rows.map((r) => r.ga4_sessions))

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Traffic 12 tháng — {name}</CardTitle>
        <CardDescription>
          Tháng cao nhất có dấu sao để thấy ngay người này đã từng làm được tới đâu.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        {rows.length === 0 ? (
          <p className="text-muted-foreground text-sm">Chưa có dữ liệu.</p>
        ) : (
          rows.map((r) => (
            <div key={r.period} className="flex items-center gap-3 text-sm">
              <span className="num text-muted-foreground w-16 shrink-0">{r.period}</span>
              <div className="bg-muted h-2 min-w-0 flex-1 overflow-hidden rounded-full">
                <div
                  className="bg-chart-1 h-full rounded-full"
                  style={{ width: `${(r.ga4_sessions / max) * 100}%` }}
                />
              </div>
              <span className="num w-20 shrink-0 text-right">{nc(r.ga4_sessions)}</span>
              <span className="w-6 shrink-0">
                {r.is_peak ? <Star className="text-chart-4 size-4" aria-label="Đạt đỉnh" /> : null}
              </span>
            </div>
          ))
        )}
      </CardContent>
    </Card>
  )
}

export default function ReportsPage() {
  const [period, setPeriod] = useState(currentPeriod)
  const [teamId, setTeamId] = useState<string>("all")
  const [drill, setDrill] = useState<{ id: number; name: string } | null>(null)

  const params = useMemo(
    () => ({ period, team_id: teamId === "all" ? undefined : Number(teamId) }),
    [period, teamId],
  )

  /* Man nay mo cho MOI role, nhung 5 trong 8 query o day chi leader tro len
     moi goi duoc, con nut Xuat CSV la endpoint cua manager. Khong chan o day
     thi nhan vien mo man ra la an 4 phat 403 — bang trong, toast do, khong ai
     doan duoc la do quyen. */
  const me = useAuth((s) => s.user)
  const canSeeTeam = atLeast(me, "leader")
  const canExport = atLeast(me, "manager")
  /* F-11-07 — admin xem "Toan bo he thong" (mac dinh) hoac chi so lieu cua minh. */
  const isAdmin = atLeast(me, "admin")
  const [scopeAll, setScopeAll] = useState(true)
  const exportCsv = useAction({
    run: () => ds.downloadHrCsv(period),
    success: "Đã tải báo cáo nhân sự.",
  })
  const onlyMine = isAdmin && !scopeAll
  const mine = <T extends { user_id?: unknown }>(list: T[] | undefined): T[] =>
    onlyMine ? (list ?? []).filter((r) => r.user_id === me?.id) : (list ?? [])
  const quickValue = (data: Record<string, unknown> | undefined) => {
    if (!onlyMine) return Number(data?.ga4_sessions ?? 0)
    const own = ((data?.rows ?? []) as { user_id: number; ga4_sessions: number }[]).find(
      (r) => r.user_id === me?.id,
    )
    return own?.ga4_sessions ?? 0
  }

  const teams = useQuery({ queryKey: qk.teams, queryFn: ds.teams })
  const board = useQuery({
    queryKey: qk.leaderboard(params),
    queryFn: () => ds.leaderboard(params),
  })
  const postsBoard = useQuery({
    queryKey: qk.postsLeaderboard({ period }),
    queryFn: () => ds.postsLeaderboard({ period }),
    enabled: canSeeTeam,
  })
  const pagesBoard = useQuery({
    queryKey: qk.pagesLeaderboard({ period }),
    queryFn: () => ds.pagesLeaderboard({ period }),
    enabled: canSeeTeam,
  })
  const teamReport = useQuery({
    queryKey: qk.teamReport({ period }),
    queryFn: () => ds.teamReport({ period }),
    enabled: canSeeTeam,
  })
  const quick3 = useQuery({
    queryKey: qk.quickRange("3d"),
    queryFn: () => ds.quickRange("3d"),
    enabled: canSeeTeam,
  })
  const quick10 = useQuery({
    queryKey: qk.quickRange("10d"),
    queryFn: () => ds.quickRange("10d"),
    enabled: canSeeTeam,
  })

  const rows = mine(board.data)
  const postsRows = mine(postsBoard.data as Record<string, unknown>[] | undefined)
  const pagesRows = mine(pagesBoard.data as Record<string, unknown>[] | undefined)
  const teamRows = onlyMine
    ? (teamReport.data ?? []).filter((t) => t.team_id === me?.team_id)
    : (teamReport.data ?? [])
  const months = useMemo(() => recentMonths(12), [])

  const boardColumns: DtColumn<LeaderboardRow>[] = [
    {
      accessorKey: "rank",
      header: "Hạng",
      meta: { label: "Hạng", align: "right" },
      enableHiding: false,
      cell: ({ row }) => <RankBadge rank={row.original.rank} />,
    },
    {
      accessorKey: "user_name",
      header: "Nhân sự",
      meta: { label: "Nhân sự" },
      enableHiding: false,
      cell: ({ row }) => (
        <button
          type="button"
          className="min-w-0 text-left hover:underline"
          onClick={() => setDrill({ id: row.original.user_id, name: row.original.user_name })}
        >
          <div className="truncate font-medium">{row.original.user_name}</div>
          <div className="text-muted-foreground text-xs">
            {row.original.team_name ?? "chưa có team"}
          </div>
        </button>
      ),
    },
    {
      accessorKey: "ga4_sessions",
      header: "GA4 sessions",
      meta: { label: "GA4 sessions", align: "right" },
      cell: ({ row }) => nc(row.original.ga4_sessions),
    },
    {
      id: "progress",
      accessorFn: (r) => r.achieved_pct,
      header: "Đạt chỉ tiêu",
      meta: { label: "Đạt chỉ tiêu", width: "17rem" },
      sortFn: "basic",
      cell: ({ row }) => {
        const p = row.original.achieved_pct
        return row.original.target ? (
          <div className="flex w-full min-w-40 items-center gap-2">
            <Progress value={Math.min(100, p)} className="h-2" />
            <span className="num text-muted-foreground w-12 shrink-0 text-right text-xs">
              {p.toFixed(0)}%
            </span>
          </div>
        ) : (
          <span className="text-muted-foreground text-xs">chưa đặt chỉ tiêu</span>
        )
      },
    },
    {
      accessorKey: "posts_count",
      header: "Bài",
      meta: { label: "Bài", align: "right" },
      cell: ({ row }) => n(row.original.posts_count),
    },
    {
      accessorKey: "pages_count",
      header: "Page",
      meta: { label: "Page", align: "right" },
      cell: ({ row }) => n(row.original.pages_count),
    },
  ]

  const teamColumns: DtColumn<TeamReportRow>[] = [
    {
      accessorKey: "team_name",
      header: "Team",
      meta: { label: "Team" },
      enableHiding: false,
      cell: ({ row }) => <span className="font-medium">{row.original.team_name}</span>,
    },
    {
      accessorKey: "members_count",
      header: "Nhân sự",
      meta: { label: "Nhân sự", align: "right" },
      cell: ({ row }) => n(row.original.members_count),
    },
    {
      accessorKey: "pages_count",
      header: "Page",
      meta: { label: "Page", align: "right" },
      cell: ({ row }) => n(row.original.pages_count),
    },
    {
      accessorKey: "posts_count",
      header: "Bài",
      meta: { label: "Bài", align: "right" },
      cell: ({ row }) => n(row.original.posts_count),
    },
    {
      accessorKey: "ga4_sessions",
      header: "GA4 sessions",
      meta: { label: "GA4 sessions", align: "right" },
      cell: ({ row }) => nc(row.original.ga4_sessions),
    },
    {
      accessorKey: "fb_clicks",
      header: "FB clicks",
      meta: { label: "FB clicks", align: "right" },
      cell: ({ row }) => nc(row.original.fb_clicks),
    },
    {
      id: "gap",
      accessorFn: (r) => (r.ga4_sessions ? (r.fb_clicks - r.ga4_sessions) / r.ga4_sessions : 0),
      header: "Chênh FB/GA4",
      meta: { label: "Chênh FB/GA4", align: "right" },
      sortFn: "basic",
      cell: ({ row }) =>
        row.original.ga4_sessions
          ? pct((row.original.fb_clicks - row.original.ga4_sessions) / row.original.ga4_sessions, 0)
          : "—",
    },
  ]

  const pagesColumns: DtColumn<Record<string, unknown>>[] = [
    {
      accessorKey: "user_name",
      header: "Nhân sự",
      meta: { label: "Nhân sự" },
      enableHiding: false,
      cell: ({ row }) => <span className="font-medium">{String(row.original.user_name)}</span>,
    },
    {
      accessorKey: "pages_count",
      header: "Số page",
      meta: { label: "Số page", align: "right" },
      cell: ({ row }) => n(Number(row.original.pages_count)),
    },
    {
      accessorKey: "ga4_sessions",
      header: "GA4 sessions",
      meta: { label: "GA4 sessions", align: "right" },
      cell: ({ row }) => nc(Number(row.original.ga4_sessions)),
    },
    {
      accessorKey: "sessions_per_page",
      header: "Sessions / page",
      meta: { label: "Sessions / page", align: "right" },
      cell: ({ row }) => n(Number(row.original.sessions_per_page)),
    },
    {
      accessorKey: "posts_per_page",
      header: "Bài / page",
      meta: { label: "Bài / page", align: "right" },
      cell: ({ row }) => String(row.original.posts_per_page),
    },
  ]

  const teamChart = teamRows.map((t) => ({
    name: t.team_name,
    value: t.ga4_sessions,
  }))

  return (
    <>
      <PageHeader
        title="Báo cáo & BXH"
        description="Bảng xếp hạng đọc theo cột “Sessions / page”, không chỉ theo tổng — cầm 20 page mà không ai xem thì không bằng cầm 5 page chạy tốt."
        feature="F-11"
        actions={
          <>
            <Select value={teamId} onValueChange={setTeamId}>
              <SelectTrigger className="w-[150px]" aria-label="Chọn team">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Tất cả team</SelectItem>
                {(teams.data ?? []).map((t) => (
                  <SelectItem key={t.id} value={String(t.id)}>
                    {t.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Select value={period} onValueChange={setPeriod}>
              <SelectTrigger className="w-[130px]" aria-label="Chọn tháng">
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
            {isAdmin ? (
              <div className="flex items-center gap-2">
                <Switch id="scope-all" checked={scopeAll} onCheckedChange={setScopeAll} />
                <Label htmlFor="scope-all" className="text-sm font-normal whitespace-nowrap">
                  {scopeAll ? "Toàn bộ hệ thống" : "Chỉ của tôi"}
                </Label>
              </div>
            ) : null}
            {canExport ? (
              <Button
                variant="outline"
                disabled={exportCsv.isPending}
                onClick={() => exportCsv.mutate()}
              >
                <Download className="size-4" />
                {exportCsv.isPending ? "Đang xuất…" : "Xuất CSV"}
              </Button>
            ) : null}
          </>
        }
      />

      <StatGrid>
        <StatCard
          label="Tổng GA4 tháng"
          value={nc(rows.reduce((a, r) => a + r.ga4_sessions, 0))}
          hint="số dùng để tính lương"
        />
        <StatCard
          label="Đạt chỉ tiêu"
          value={`${rows.filter((r) => r.target && r.ga4_sessions >= r.target).length}/${rows.length}`}
          hint="người đạt từ 100%"
        />
        {canSeeTeam ? (
          <>
            <StatCard
              label="3 ngày (cách 2 ngày)"
              value={nc(quickValue(quick3.data))}
              hint="bỏ 2 ngày cuối vì GA4 trễ 48h"
            />
            <StatCard
              label="10 ngày (cách 2 ngày)"
              value={nc(quickValue(quick10.data))}
              hint="bỏ 2 ngày cuối vì GA4 trễ 48h"
            />
          </>
        ) : null}
      </StatGrid>

      <Tabs defaultValue="views">
        <TabsList>
          <TabsTrigger value="views">BXH views</TabsTrigger>
          {canSeeTeam ? (
            <>
              <TabsTrigger value="posts">BXH bài viết</TabsTrigger>
              <TabsTrigger value="pages">BXH phân page</TabsTrigger>
              <TabsTrigger value="teams">Báo cáo team</TabsTrigger>
            </>
          ) : null}
          {canExport ? <TabsTrigger value="hr">Báo cáo HR</TabsTrigger> : null}
        </TabsList>

        <TabsContent value="views" className="mt-4 space-y-4">
          <DataTable
            data={rows}
            columns={boardColumns}
            loading={board.isLoading}
            searchPlaceholder="Tìm nhân sự…"
            pageSize={25}
            emptyTitle="Chưa có dữ liệu xếp hạng"
            emptyDescription="Cần có traffic GA4 trong tháng này. Chạy Đồng bộ GA4 ở màn Traffic."
          />
          {drill ? <UserMonths userId={drill.id} name={drill.name} /> : null}
        </TabsContent>

        <TabsContent value="posts" className="mt-4">
          <DataTable
            data={postsRows}
            columns={
              [
                {
                  accessorKey: "rank",
                  header: "Hạng",
                  meta: { label: "Hạng", align: "right" },
                  cell: ({ row }) => <RankBadge rank={Number(row.original.rank)} />,
                },
                {
                  accessorKey: "user_name",
                  header: "Nhân sự",
                  meta: { label: "Nhân sự" },
                  cell: ({ row }) => (
                    <span className="font-medium">{String(row.original.user_name)}</span>
                  ),
                },
                {
                  accessorKey: "pages_count",
                  header: "Page",
                  meta: { label: "Page", align: "right" },
                  cell: ({ row }) => n(Number(row.original.pages_count)),
                },
                {
                  accessorKey: "posts_count",
                  header: "Bài",
                  meta: { label: "Bài", align: "right" },
                  cell: ({ row }) => n(Number(row.original.posts_count)),
                },
                {
                  accessorKey: "ga4_sessions",
                  header: "GA4 sessions",
                  meta: { label: "GA4 sessions", align: "right" },
                  cell: ({ row }) => nc(Number(row.original.ga4_sessions)),
                },
              ] as DtColumn<Record<string, unknown>>[]
            }
            loading={postsBoard.isLoading}
            searchPlaceholder="Tìm nhân sự…"
            pageSize={25}
          />
        </TabsContent>

        <TabsContent value="pages" className="mt-4">
          <DataTable
            data={pagesRows}
            columns={pagesColumns}
            loading={pagesBoard.isLoading}
            searchPlaceholder="Tìm nhân sự…"
            pageSize={25}
          />
        </TabsContent>

        <TabsContent value="teams" className="mt-4 space-y-4">
          <div className="grid items-start gap-4 *:min-w-0 xl:grid-cols-2">
            <TeamBarChart
              data={teamChart}
              loading={teamReport.isLoading}
              title={`Traffic theo team — ${period}`}
              description="GA4 sessions trong tháng đã chọn, xếp từ cao xuống thấp."
            />
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Đọc bảng này thế nào</CardTitle>
                <CardDescription>
                  Cột “Chênh FB/GA4” là tín hiệu chẩn đoán, không phải tiền. Facebook đếm click,
                  GA4 đếm người thật vào được site — chênh quá cao nghĩa là domain bọc đang chặn
                  người dùng ở đâu đó.
                </CardDescription>
              </CardHeader>
            </Card>
          </div>
          <DataTable
            data={teamRows}
            columns={teamColumns}
            loading={teamReport.isLoading}
            searchPlaceholder="Tìm team…"
            pageSize={25}
          />
        </TabsContent>

        {canExport ? (
          <TabsContent value="hr" className="mt-4">
            <HrTable period={period} />
          </TabsContent>
        ) : null}
      </Tabs>
    </>
  )
}

/* F-11-10 — bang bao cao nhan su, cung du lieu voi file CSV. */
type HrRow = Record<string, unknown>
const hrColumns: DtColumn<HrRow>[] = [
  {
    accessorKey: "full_name",
    header: "Nhân sự",
    meta: { label: "Nhân sự" },
    cell: ({ row }) => (
      <div>
        <div className="font-medium">{String(row.original.full_name)}</div>
        <div className="text-muted-foreground text-xs">
          {[row.original.employee_code, row.original.email].filter(Boolean).join(" · ")}
        </div>
      </div>
    ),
  },
  {
    accessorKey: "role",
    header: "Vai trò",
    meta: { label: "Vai trò" },
    cell: ({ row }) =>
      ROLE_LABEL[row.original.role as keyof typeof ROLE_LABEL] ?? String(row.original.role),
  },
  {
    accessorKey: "team_name",
    header: "Team",
    meta: { label: "Team" },
    cell: ({ row }) => String(row.original.team_name ?? "—"),
  },
  {
    accessorKey: "pages_count",
    header: "Page",
    meta: { label: "Page", align: "right" },
    cell: ({ row }) => n(Number(row.original.pages_count ?? 0)),
  },
  {
    accessorKey: "posts_this_month",
    header: "Bài tháng",
    meta: { label: "Bài tháng", align: "right" },
    cell: ({ row }) => n(Number(row.original.posts_this_month ?? 0)),
  },
  {
    accessorKey: "traffic_this_month",
    header: "GA4 sessions",
    meta: { label: "GA4 sessions", align: "right" },
    cell: ({ row }) => nc(Number(row.original.traffic_this_month ?? 0)),
  },
  {
    accessorKey: "work_days",
    header: "Ngày công",
    meta: { label: "Ngày công", align: "right" },
    cell: ({ row }) => n(Number(row.original.work_days ?? 0)),
  },
  {
    accessorKey: "late_minutes",
    header: "Phút trễ",
    meta: { label: "Phút trễ", align: "right" },
    cell: ({ row }) => n(Number(row.original.late_minutes ?? 0)),
  },
  {
    accessorKey: "is_active",
    header: "Đang làm",
    meta: { label: "Đang làm" },
    cell: ({ row }) => (row.original.is_active ? "Có" : "Không"),
  },
]

function HrTable({ period }: { period: string }) {
  const hr = useQuery({ queryKey: qk.hrReport(period), queryFn: () => ds.hrReport(period) })
  return (
    <DataTable
      data={hr.data ?? []}
      columns={hrColumns}
      loading={hr.isLoading}
      searchPlaceholder="Tìm nhân sự…"
      pageSize={25}
      emptyTitle="Chưa có nhân sự"
    />
  )
}
