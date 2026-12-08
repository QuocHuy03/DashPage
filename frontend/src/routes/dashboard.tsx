import { useMemo, useState } from "react"
import { Link } from "react-router"
import { useQuery } from "@tanstack/react-query"
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Eye,
  FileText,
  Medal,
  Table2,
  Users,
} from "lucide-react"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { PageHeader } from "@/components/common/page-header"
import { StatCard } from "@/components/common/stat-card"
import { StatGrid } from "@/components/common/stat-grid"
import { RankBadge } from "@/components/common/rank-badge"
import { EmptyState } from "@/components/common/empty-state"
import { QueuePanel } from "@/components/common/queue-panel"
import { TrafficChart } from "@/components/charts/traffic-chart"
import { TeamBarChart } from "@/components/charts/team-bar-chart"
import { TableSkeleton } from "@/components/common/loading"
import { LimitRequestDialog } from "@/components/fanpages/requests-tab"
import { useQueues } from "@/hooks/use-queues"
import { KPI_STATUS_LABEL } from "@/lib/labels"
import { ds } from "@/lib/data-source"
import { qk } from "@/lib/query"
import { delta, money, n, nc } from "@/lib/format"
import { atLeast, useAuth } from "@/stores/auth"

/**
 * Dashboard cua NHAN VIEN / WRITER.
 * Cau hoi can tra loi trong 5 giay: hom nay toi con phai dang may bai, va o page nao.
 */
function MyDashboard() {
  const me = useQuery({ queryKey: qk.dashboard("me"), queryFn: ds.myDashboard })
  const [limitOpen, setLimitOpen] = useState(false)
  const d = me.data

  if (me.isLoading) return <TableSkeleton rows={6} />

  if (!d || d.pages_count === 0) {
    return (
      <Alert>
        <AlertTriangle className="size-4" />
        <AlertTitle>Bạn chưa được phân quyền quản lý Fanpage nào.</AlertTitle>
        <AlertDescription>
          Nhắn leader hoặc quản lý phân page cho bạn. Chưa có page thì chưa có chỉ tiêu bài, và
          traffic cũng chưa quy về bạn được.
        </AlertDescription>
      </Alert>
    )
  }

  const done = d.missing_today === 0

  return (
    <div className="space-y-4">
      <LimitRequestDialog open={limitOpen} onClose={() => setLimitOpen(false)} />
      {done ? (
        <Alert className="border-good/40 bg-good/5">
          <CheckCircle2 className="text-good size-4" />
          <AlertTitle>Đã đạt chỉ tiêu bài hôm nay</AlertTitle>
          <AlertDescription>
            Đã đăng {n(d.posted_today)}/{n(d.daily_target)} bài trên {n(d.pages_count)} page.
          </AlertDescription>
        </Alert>
      ) : (
        <Alert>
          <Clock className="size-4" />
          <AlertTitle>
            Đã đăng {n(d.posted_today)}/{n(d.daily_target)} bài · còn thiếu {n(d.missing_today)}
          </AlertTitle>
          <AlertDescription>
            Số còn thiếu tính TỪNG PAGE rồi cộng lại — đăng dồn vào một page không bù được cho
            page khác.
          </AlertDescription>
        </Alert>
      )}

      <StatGrid>
        <StatCard label="Fanpage đang quản" value={n(d.pages_count)} icon={Table2} />
        <StatCard label="Chỉ tiêu hôm nay" value={n(d.daily_target)} hint="tổng các page" />
        <StatCard label="Đã đăng hôm nay" value={n(d.posted_today)} icon={FileText} />
        <StatCard
          label="Bài còn thiếu"
          value={n(d.missing_today)}
          higherIsBetter={false}
          hint="cộng theo từng page"
        />
      </StatGrid>

      <div className="grid items-start gap-4 *:min-w-0 lg:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-base">Hiệu suất views</CardTitle>
            <CardDescription>GA4 sessions quy về bạn.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {[
              ["3 ngày", d.views_3d],
              ["10 ngày", d.views_10d],
              ["Tháng này", d.views_month],
            ].map(([label, value]) => (
              <div key={String(label)} className="flex items-center justify-between">
                <span className="text-muted-foreground">{label}</span>
                <span className="num font-medium">{nc(Number(value))}</span>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader className="pb-2">
            <CardTitle className="flex flex-wrap items-center gap-2 text-base">
              Tiến độ KPI tháng
              <Badge variant="outline" className="font-normal">
                {KPI_STATUS_LABEL[d.kpi_status] ?? d.kpi_status}
              </Badge>
            </CardTitle>
            <CardDescription>
              {d.kpi_target
                ? `${nc(d.kpi_traffic)} / ${nc(d.kpi_target)} sessions`
                : "Chưa có chỉ tiêu được duyệt cho tháng này."}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {d.kpi_target ? (
              <>
                <Progress value={Math.min(100, d.kpi_pct)} className="h-2" />
                <p className="text-muted-foreground text-sm">
                  Đạt {d.kpi_pct.toFixed(0)}% · lương traffic tạm tính{" "}
                  <strong className="num text-foreground">{money(d.kpi_salary)}</strong>
                </p>
              </>
            ) : (
              <Button asChild size="sm">
                <Link to="/kpi">Đăng ký KPI ngay →</Link>
              </Button>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-2">
          <div className="space-y-1.5">
            <CardTitle className="text-base">Chi tiết từng fanpage</CardTitle>
            <CardDescription>Chỉ tiêu bài/ngày riêng của từng page · số bài đã đăng hôm nay, tuần này, tháng này.</CardDescription>
          </div>
          <Button size="sm" variant="outline" onClick={() => setLimitOpen(true)}>
            Xin đổi chỉ tiêu
          </Button>
        </CardHeader>
        <CardContent className="overflow-x-auto px-0 pb-0">
          <table className="w-full text-sm">
            <thead className="text-muted-foreground border-t text-xs">
              <tr>
                <th className="px-6 py-2 text-left font-medium">Fanpage</th>
                <th className="px-3 py-2 text-right font-medium">Chỉ tiêu/ngày</th>
                <th className="px-3 py-2 text-right font-medium">Hôm nay</th>
                <th className="px-3 py-2 text-right font-medium">Tuần này</th>
                <th className="px-3 py-2 text-right font-medium">Tháng</th>
                <th className="px-6 py-2 text-right font-medium">
                  <span className="sr-only">Tình trạng hôm nay</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y border-t">
              {d.pages.map((p) => (
                <tr key={p.fanpage_id}>
                  <td className="max-w-0 px-6 py-2.5">
                    <p className="truncate font-medium">{p.fanpage_name}</p>
                    <p className="text-muted-foreground truncate text-xs">{p.page_id}</p>
                  </td>
                  <td className="num px-3 py-2.5 text-right">{n(p.daily_post_limit)}</td>
                  <td className="num px-3 py-2.5 text-right">{n(p.posted_today)}</td>
                  <td className="num px-3 py-2.5 text-right">{n(p.posted_week)}</td>
                  <td className="num px-3 py-2.5 text-right">{n(p.posted_month)}</td>
                  <td className="px-6 py-2.5 text-right">
                    {p.missing_today > 0 ? (
                      <Badge variant="outline" className="border-warning/40 bg-warning/15 num">
                        thiếu {p.missing_today}
                      </Badge>
                    ) : (
                      <Badge
                        variant="outline"
                        className="border-good/35 text-good-fg bg-good/10 dark:text-good"
                      >
                        đủ
                      </Badge>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  )
}

/** Dashboard cua ADMIN / MANAGER / LEADER: he thong dang the nao. */
function SystemDashboard() {
  const [range, setRange] = useState<7 | 30 | 90>(30)
  const queues = useQueues()
  const overview = useQuery({ queryKey: qk.overview, queryFn: ds.overview })
  const traffic = useQuery({ queryKey: qk.traffic(range), queryFn: () => ds.traffic(range) })
  const fanpages = useQuery({ queryKey: qk.fanpages(), queryFn: () => ds.fanpages() })
  const teams = useQuery({ queryKey: qk.teams, queryFn: ds.teams })
  const board = useQuery({ queryKey: qk.leaderboard(), queryFn: () => ds.leaderboard() })
  /* F-02-14 — "Hoat dong gan nhat" la log PHAN PHOI BAI (leader goi duoc),
     khong phai log he thong (chi admin) — leader truoc day an 403 o khoi nay. */
  const logs = useQuery({ queryKey: qk.postLogs(8), queryFn: () => ds.postLogs(8) })

  const o = overview.data
  const topPages = useMemo(
    () => [...(fanpages.data ?? [])].sort((a, b) => b.views_this_month - a.views_this_month).slice(0, 8),
    [fanpages.data],
  )
  // Xep hang nguoi co 0 view thanh "dan dau" la noi doi — loc truoc khi cat 3.
  const top3 = (board.data ?? []).filter((r) => r.ga4_sessions > 0).slice(0, 3)

  return (
    <>
      <StatGrid>
        <StatCard
          label="Nhân sự đang làm"
          value={n(o?.employees_active ?? 0)}
          icon={Users}
        />
        <StatCard
          label="Fanpage đang chạy"
          value={`${n(o?.pages_active ?? 0)} / ${n(o?.pages_total ?? 0)}`}
          hint={`${n(o?.pages_restricted ?? 0)} page bị hạn chế`}
          icon={Table2}
        />
        <StatCard
          label="GA4 sessions tháng này"
          value={nc(o?.ga4_sessions_this_month ?? 0)}
          delta={delta(o?.ga4_sessions_this_month ?? 0, o?.ga4_sessions_last_month ?? 0)}
          icon={Eye}
        />
        <StatCard
          label="Website DOWN"
          value={`${n(o?.websites_down ?? 0)} / ${n(o?.websites_total ?? 0)}`}
          higherIsBetter={false}
          hint="cron uptime báo"
        />
      </StatGrid>

      {o && o.websites_down > 0 ? (
        <Alert className="border-critical/40 bg-critical/5 mt-4">
          <AlertTriangle className="text-critical size-4" />
          <AlertTitle>{o.websites_down} website đang không vào được</AlertTitle>
          <AlertDescription>
            Traffic của các site này đang bằng 0 trong lúc DOWN —{" "}
            <Link to="/websites?status=down" className="underline">
              xem và ping lại
            </Link>
            .
          </AlertDescription>
        </Alert>
      ) : null}

      <div className="mt-4 grid items-start gap-4 *:min-w-0 lg:grid-cols-3">
        <QueuePanel items={queues.data} loading={queues.isLoading} />
        <div className="lg:col-span-2">
          <TrafficChart
            data={traffic.data ?? []}
            loading={traffic.isLoading}
            range={range}
            onRangeChange={setRange}
          />
        </div>
      </div>

      <div className="mt-4 grid items-start gap-4 *:min-w-0 lg:grid-cols-2">
        <TeamBarChart
          data={(teams.data ?? []).map((t) => ({ name: t.name, value: t.traffic_this_month }))}
          loading={teams.isLoading}
        />

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Bảng xếp hạng views</CardTitle>
            <CardDescription>Ba người dẫn đầu tháng này.</CardDescription>
          </CardHeader>
          <CardContent className="px-0">
            {top3.length === 0 ? (
              <EmptyState
                icon={Medal}
                title="Chưa ai có lượt xem tháng này"
                description="Bảng xếp hạng hiện ra khi GA4 trả về số đầu tiên."
              />
            ) : (
            <ul className="divide-y border-t">
              {top3.map((r) => (
                <li key={r.user_id} className="flex items-center gap-3 px-6 py-2.5">
                  <RankBadge rank={r.rank} compact={false} className="w-9 shrink-0" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">{r.user_name}</p>
                    <p className="text-muted-foreground truncate text-xs">
                      {r.team_name ?? "chưa có team"}
                    </p>
                  </div>
                  <span className="num text-sm font-medium">{nc(r.ga4_sessions)}</span>
                </li>
              ))}
            </ul>
            )}
          </CardContent>
          <CardContent className="pt-0">
            <Button asChild variant="outline" size="sm" className="w-full">
              <Link to="/bao-cao">Xem bảng xếp hạng đầy đủ</Link>
            </Button>
          </CardContent>
        </Card>
      </div>

      <div className="mt-4 grid items-start gap-4 *:min-w-0 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Fanpage dẫn đầu</CardTitle>
            <CardDescription>Theo lượt xem tháng này.</CardDescription>
          </CardHeader>
          <CardContent className="px-0 pb-0">
            {fanpages.isLoading ? (
              <TableSkeleton rows={6} />
            ) : (
              <ul className="divide-y border-t">
                {topPages.map((p, i) => (
                  <li key={p.id} className="flex items-center gap-3 px-6 py-2.5">
                    <span className="text-muted-foreground num w-5 text-right text-xs">
                      {i + 1}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">{p.name}</p>
                      <p className="text-muted-foreground truncate text-xs">
                        {p.assignee_name ?? "Chưa gán"}
                        {p.team_name ? ` · ${p.team_name}` : ""}
                      </p>
                    </div>
                    <span className="num text-sm font-medium">{nc(p.views_this_month)}</span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
          <CardContent className="pt-3">
            <Button asChild variant="outline" size="sm" className="w-full">
              <Link to="/fanpages">Xem tất cả fanpage</Link>
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Hoạt động gần nhất</CardTitle>
            <CardDescription>Phân phối bài: ai vừa viết, gửi duyệt, duyệt, đăng bài nào.</CardDescription>
          </CardHeader>
          <CardContent className="px-0 pb-0">
            <ul className="divide-y border-t text-sm">
              {(logs.data ?? []).map((l) => (
                <li key={l.id} className="flex items-center gap-3 px-6 py-2.5">
                  <div className="min-w-0 flex-1">
                    <p className="truncate">{l.summary ?? l.action}</p>
                    <p className="text-muted-foreground truncate text-xs">
                      {l.actor_name ?? "hệ thống"}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          </CardContent>
          <CardContent className="pt-3">
            <Button asChild variant="outline" size="sm" className="w-full">
              <Link to="/bai-viet?log=1">Xem toàn bộ log phân phối</Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    </>
  )
}

export default function DashboardPage() {
  const user = useAuth((s) => s.user)
  // Hai dashboard khac han nhau, khong gop: nhan vien can biet hom nay dang
  // may bai; quan ly can biet he thong co gi dang chay sai.
  const isManager = atLeast(user, "leader")

  return (
    <>
      <PageHeader
        title={`Chào ${user?.full_name.split(" ").slice(-1)[0] ?? ""}`}
        description={
          isManager
            ? "Tình trạng hệ thống hôm nay. Việc cần xử lý nằm ngay dưới, trước mọi biểu đồ."
            : "Hôm nay bạn cần đăng bao nhiêu bài, và ở page nào."
        }
        feature="F-02"
      />
      {isManager ? <SystemDashboard /> : <MyDashboard />}
    </>
  )
}
