import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { CalendarDays, CheckCircle2, Medal, Pencil, Send, XCircle } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Progress } from "@/components/ui/progress"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { PageHeader } from "@/components/common/page-header"
import { StatCard } from "@/components/common/stat-card"
import { StatGrid } from "@/components/common/stat-grid"
import { DataTable } from "@/components/common/data-table"
import { useAction } from "@/hooks/use-action"
import { KPI_STATUS_LABEL } from "@/lib/labels"
import { ds, type KpiRegistration } from "@/lib/data-source"
import { currentPeriod, recentMonths } from "@/lib/period"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { money, n, nc, pct } from "@/lib/format"
import { cn } from "@/lib/utils"
import { atLeast, useAuth } from "@/stores/auth"
import type { KpiRow } from "@/types"

const MEDAL = ["text-chart-4", "text-muted-foreground", "text-chart-2"]

const KPI_TONE: Record<string, string> = {
  completed: "border-good/35 text-good-fg bg-good/10 dark:text-good",
  in_progress: "border-chart-1/40 text-foreground bg-chart-1/10",
  waiting_approval: "border-warning/40 text-foreground bg-warning/15",
  rejected: "border-critical/40 text-critical bg-critical/10",
  not_registered: "border-border text-muted-foreground bg-muted",
}

function RegisterDialog({ period }: { period: string }) {
  const [open, setOpen] = useState(false)
  const [target, setTarget] = useState("")
  const [salary, setSalary] = useState("")
  const [commitment, setCommitment] = useState("")

  const send = useAction({
    run: () =>
      ds.registerKpi({
        period,
        target_traffic: Number(target) || 0,
        desired_base_salary: Number(salary) || 0,
        commitment,
      }),
    success: "Đã gửi đăng ký KPI, chờ admin duyệt.",
    invalidate: [qk.kpiRegistrations(), qk.kpi(), qk.dashboard("me")],
    onDone: () => setOpen(false),
  })

  const millions = Number(target) ? (Number(target) / 1_000_000).toFixed(2) : null

  return (
    <>
      <Button onClick={() => setOpen(true)}>
        <Send className="size-4" /> Đăng ký KPI
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Đăng ký KPI tháng {period}</DialogTitle>
            <DialogDescription>
              Mức đăng ký và mức được duyệt lưu riêng — admin có thể duyệt khác mức bạn đề xuất, và
              cả hai con số đều giữ lại để sau này đối chiếu.
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-4">
            <div className="grid gap-2">
              <Label htmlFor="ktarget">Traffic mong muốn (sessions)</Label>
              <Input
                id="ktarget"
                type="number"
                value={target}
                onChange={(e) => setTarget(e.target.value)}
              />
              {millions ? (
                <p className="text-muted-foreground text-xs">≈ {millions} triệu lượt</p>
              ) : null}
            </div>
            <div className="grid gap-2">
              <Label htmlFor="ksalary">Lương cơ bản mong muốn (VNĐ)</Label>
              <Input
                id="ksalary"
                type="number"
                value={salary}
                onChange={(e) => setSalary(e.target.value)}
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="kcommit">Ghi chú cam kết</Label>
              <Textarea
                id="kcommit"
                rows={3}
                value={commitment}
                onChange={(e) => setCommitment(e.target.value)}
                placeholder="Cam kết đủ bài mỗi ngày, không để page bị hạn chế…"
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>
              Hủy
            </Button>
            <Button onClick={() => send.mutate()} disabled={!target || send.isPending}>
              {send.isPending ? "Đang gửi…" : "Gửi đăng ký"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  )
}

/** F-G-10 — tự sửa đăng ký của mình khi chưa duyệt. Nơi gọi đặt key theo reg.id. */
function EditKpiDialog({ reg, onClose }: { reg: KpiRegistration | null; onClose: () => void }) {
  const [target, setTarget] = useState(String(reg?.target_traffic ?? ""))
  const [salary, setSalary] = useState(String(reg?.desired_base_salary ?? ""))
  const [commitment, setCommitment] = useState(reg?.commitment ?? "")

  const save = useAction({
    run: () =>
      ds.updateKpiRegistration(reg!.id, {
        target_traffic: Number(target) || 0,
        desired_base_salary: Number(salary) || 0,
        commitment: commitment.trim() || null,
      }),
    success:
      reg?.status === "rejected"
        ? "Đã sửa và gửi lại đăng ký KPI, chờ admin duyệt."
        : "Đã sửa đăng ký KPI.",
    invalidate: [qk.kpiRegistrations(), qk.kpi(), qk.dashboard("me")],
    onDone: onClose,
  })

  return (
    <Dialog open={reg !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Sửa đăng ký KPI tháng {reg?.period}</DialogTitle>
          <DialogDescription>
            {reg?.status === "rejected"
              ? "Đăng ký bị từ chối — sửa theo phản hồi của admin rồi lưu là gửi lại chờ duyệt."
              : "Còn chờ duyệt nên sửa được. Duyệt rồi thì phải nhờ admin mở lại."}
          </DialogDescription>
        </DialogHeader>
        {reg?.admin_feedback ? (
          <p className="bg-muted rounded-md p-2 text-sm">
            <span className="text-muted-foreground">Phản hồi admin: </span>
            {reg.admin_feedback}
          </p>
        ) : null}
        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="ektarget">Traffic mong muốn (sessions)</Label>
            <Input
              id="ektarget"
              type="number"
              value={target}
              onChange={(e) => setTarget(e.target.value)}
            />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="eksalary">Lương cơ bản mong muốn (VNĐ)</Label>
            <Input
              id="eksalary"
              type="number"
              value={salary}
              onChange={(e) => setSalary(e.target.value)}
            />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="ekcommit">Ghi chú cam kết</Label>
            <Textarea
              id="ekcommit"
              rows={3}
              value={commitment}
              onChange={(e) => setCommitment(e.target.value)}
            />
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button onClick={() => save.mutate()} disabled={!target || save.isPending}>
            {save.isPending ? "Đang lưu…" : "Lưu"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function ApproveDialog({
  reg,
  onClose,
}: {
  reg: KpiRegistration | null
  onClose: () => void
}) {
  const [target, setTarget] = useState("")
  const [salary, setSalary] = useState("")
  const [coef, setCoef] = useState("")
  const [apply, setApply] = useState(false)
  const [feedback, setFeedback] = useState("")

  const review = useAction({
    run: (approve: boolean) =>
      ds.reviewKpi(reg!.id, {
        approve,
        approved_target_traffic: target ? Number(target) : reg!.target_traffic,
        approved_base_salary: salary ? Number(salary) : reg!.desired_base_salary,
        coefficient: coef ? Number(coef) : null,
        apply_to_user_profile: apply,
        feedback,
      }),
    success: (_r, approve) => (approve ? "Đã duyệt KPI." : "Đã từ chối đăng ký."),
    invalidate: [qk.kpiRegistrations(), qk.kpi(), qk.employees()],
    onDone: onClose,
  })

  return (
    <Dialog open={reg !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Duyệt KPI — {reg?.user_name}</DialogTitle>
          <DialogDescription>
            Đề xuất: {nc(reg?.target_traffic ?? 0)} sessions ·{" "}
            {money(reg?.desired_base_salary ?? 0)}. Sửa lại bên dưới nếu muốn duyệt mức khác.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="atarget">Traffic duyệt</Label>
              <Input
                id="atarget"
                type="number"
                value={target}
                onChange={(e) => setTarget(e.target.value)}
                placeholder={String(reg?.target_traffic ?? 0)}
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="asalary">Lương cơ bản duyệt</Label>
              <Input
                id="asalary"
                type="number"
                value={salary}
                onChange={(e) => setSalary(e.target.value)}
                placeholder={String(reg?.desired_base_salary ?? 0)}
              />
            </div>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="acoef">Hệ số VNĐ/session (tùy chọn)</Label>
            <Input
              id="acoef"
              type="number"
              value={coef}
              onChange={(e) => setCoef(e.target.value)}
              placeholder="để trống = dùng hệ số của nhân sự"
            />
          </div>
          <div className="flex items-start justify-between gap-4 rounded-md border p-3">
            <div className="min-w-0">
              <Label htmlFor="aapply" className="font-normal">
                Đẩy lương duyệt vào hồ sơ nhân sự
              </Label>
              <p className="text-muted-foreground text-xs">
                Đây là chỗ DUY NHẤT lương hợp đồng bị ghi lại. Bảng lương không bao giờ tự ghi đè
                nó.
              </p>
            </div>
            <Switch id="aapply" checked={apply} onCheckedChange={setApply} />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="afb">Phản hồi cho nhân sự</Label>
            <Textarea
              id="afb"
              rows={2}
              value={feedback}
              onChange={(e) => setFeedback(e.target.value)}
              placeholder="Bắt buộc khi từ chối."
            />
          </div>
        </div>
        <DialogFooter>
          <Button
            variant="outline"
            className="text-critical hover:text-critical"
            onClick={() => review.mutate(false)}
            disabled={review.isPending || feedback.trim().length < 3}
          >
            <XCircle className="size-4" /> Từ chối
          </Button>
          <Button onClick={() => review.mutate(true)} disabled={review.isPending}>
            <CheckCircle2 className="size-4" /> Duyệt
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export default function KpiPage() {
  const me = useAuth((s) => s.user)
  const isAdmin = atLeast(me, "admin")
  const [period, setPeriod] = useState(currentPeriod)
  const [reviewing, setReviewing] = useState<KpiRegistration | null>(null)
  const [editingReg, setEditingReg] = useState<KpiRegistration | null>(null)
  const myId = me?.id

  const { data, isLoading } = useQuery({
    queryKey: qk.kpi({ period }),
    queryFn: () => ds.kpi({ period }),
  })
  const regs = useQuery({
    queryKey: qk.kpiRegistrations({ period }),
    queryFn: () => ds.kpiRegistrations({ period }),
  })
  const regStats = useQuery({
    queryKey: qk.kpiStats(period),
    queryFn: () => ds.kpiStats(period),
    enabled: isAdmin,
  })

  const months = useMemo(() => recentMonths(12), [])

  const stats = useMemo(() => {
    const rows = data ?? []
    const done = rows.filter((r) => r.target && r.traffic >= r.target).length
    return {
      people: rows.length,
      done,
      traffic: rows.reduce((a, r) => a + r.traffic, 0),
      payout: rows.reduce((a, r) => a + r.salary, 0),
    }
  }, [data])

  const columns: DtColumn<KpiRow>[] = useMemo(
    () => [
      {
        accessorKey: "rank",
        header: "Hạng",
        meta: { label: "Hạng", align: "right" },
        enableHiding: false,
        cell: ({ row }) => (
          <span className="inline-flex items-center gap-1">
            {row.original.rank <= 3 ? (
              <Medal className={cn("size-4", MEDAL[row.original.rank - 1])} aria-hidden />
            ) : null}
            <span className="num">{row.original.rank}</span>
          </span>
        ),
      },
      {
        accessorKey: "employee_name",
        header: "Nhân sự",
        meta: { label: "Nhân sự" },
        enableHiding: false,
        cell: ({ row }) => (
          <div className="min-w-0">
            <p className="truncate font-medium">{row.original.employee_name}</p>
            <p className="text-muted-foreground truncate text-xs">
              {row.original.team_name ?? "—"}
            </p>
          </div>
        ),
      },
      {
        accessorKey: "kpi_status",
        header: "Trạng thái KPI",
        meta: { label: "Trạng thái KPI" },
        cell: ({ row }) => (
          <Badge variant="outline" className={KPI_TONE[row.original.kpi_status] ?? ""}>
            {KPI_STATUS_LABEL[row.original.kpi_status] ?? row.original.kpi_status}
          </Badge>
        ),
      },
      {
        accessorKey: "traffic",
        header: "Traffic",
        meta: { label: "Traffic", align: "right" },
        cell: ({ row }) => n(row.original.traffic),
      },
      {
        id: "progress",
        accessorFn: (r) => (r.target ? r.traffic / r.target : 0),
        header: "Đạt chỉ tiêu",
        meta: { label: "Đạt chỉ tiêu", width: "17rem" },
        sortFn: "basic",
        cell: ({ row }) => {
          if (!row.original.target) {
            return <span className="text-muted-foreground text-xs">chưa đặt chỉ tiêu</span>
          }
          const ratio = row.original.traffic / row.original.target
          return (
            <div className="flex w-full min-w-40 items-center gap-2">
              <Progress value={Math.min(100, ratio * 100)} className="h-1.5" />
              <span
                className={cn(
                  "num w-10 shrink-0 text-right text-xs",
                  ratio >= 1
                    ? "text-good-fg dark:text-good"
                    : ratio < 0.6
                      ? "text-critical"
                      : undefined,
                )}
              >
                {pct(ratio, 0)}
              </span>
            </div>
          )
        },
      },
      {
        accessorKey: "coefficient",
        header: "Hệ số",
        meta: { label: "Hệ số", align: "right" },
        cell: ({ row }) => `${n(row.original.coefficient)} đ/session`,
      },
      {
        accessorKey: "salary",
        header: "Lương traffic",
        meta: { label: "Lương traffic", align: "right" },
        cell: ({ row }) => <span className="font-medium">{money(row.original.salary)}</span>,
      },
    ],
    [],
  )

  const regColumns: DtColumn<KpiRegistration>[] = useMemo(
    () => [
      {
        accessorKey: "user_name",
        header: "Nhân sự",
        meta: { label: "Nhân sự" },
        enableHiding: false,
        cell: ({ row }) => (
          <div className="min-w-0">
            <p className="truncate font-medium">{row.original.user_name ?? "—"}</p>
            <p className="text-muted-foreground truncate text-xs">
              {row.original.team_name ?? "—"}
            </p>
          </div>
        ),
      },
      {
        accessorKey: "target_traffic",
        header: "Đề xuất",
        meta: { label: "Đề xuất", align: "right" },
        cell: ({ row }) => (
          <div className="leading-tight">
            <p className="num text-sm">{nc(row.original.target_traffic)}</p>
            <p className="text-muted-foreground num text-xs">
              {money(row.original.desired_base_salary)}
            </p>
          </div>
        ),
      },
      {
        accessorKey: "approved_target_traffic",
        header: "Được duyệt",
        meta: { label: "Được duyệt", align: "right" },
        cell: ({ row }) =>
          row.original.approved_target_traffic ? (
            <div className="leading-tight">
              <p className="num text-sm">{nc(row.original.approved_target_traffic)}</p>
              <p className="text-muted-foreground num text-xs">
                {money(row.original.approved_base_salary ?? 0)}
              </p>
            </div>
          ) : (
            <span className="text-muted-foreground text-xs">—</span>
          ),
      },
      {
        accessorKey: "status",
        header: "Trạng thái",
        meta: { label: "Trạng thái" },
        cell: ({ row }) => {
          const s = row.original.status
          return (
            <Badge
              variant="outline"
              className={
                s === "approved"
                  ? KPI_TONE.completed
                  : s === "rejected"
                    ? KPI_TONE.rejected
                    : KPI_TONE.waiting_approval
              }
            >
              {s === "approved" ? "Đã duyệt" : s === "rejected" ? "Từ chối" : "Chờ duyệt"}
            </Badge>
          )
        },
      },
      {
        accessorKey: "commitment",
        header: "Cam kết",
        meta: { label: "Cam kết" },
        cell: ({ row }) => (
          <span className="text-muted-foreground text-xs">{row.original.commitment ?? "—"}</span>
        ),
      },
      {
        accessorKey: "admin_feedback",
        header: "Phản hồi admin",
        meta: { label: "Phản hồi admin" },
        cell: ({ row }) => (
          <span className="text-xs">{row.original.admin_feedback ?? "—"}</span>
        ),
      },
      {
        id: "actions",
        header: "",
        meta: { label: "Thao tác", align: "right" },
        enableSorting: false,
        cell: ({ row }) => (
          <div className="flex justify-end gap-1">
            {row.original.user_id === myId && row.original.status !== "approved" ? (
              <Button size="sm" variant="ghost" onClick={() => setEditingReg(row.original)}>
                <Pencil className="size-3.5" /> Sửa
              </Button>
            ) : null}
            {isAdmin && row.original.status === "pending" ? (
              <Button size="sm" variant="outline" onClick={() => setReviewing(row.original)}>
                Duyệt
              </Button>
            ) : null}
          </div>
        ),
      },
    ],
    [isAdmin, myId],
  )

  return (
    <>
      <PageHeader
        title="KPI Traffic"
        description="Traffic × hệ số = lương traffic. Hệ số lấy theo thứ tự: mức đã duyệt trong tháng → hệ số riêng của nhân sự → hệ số chung công ty."
        feature="F-12"
        actions={
          <>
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
            <RegisterDialog period={period} />
          </>
        }
      />

      <StatGrid>
        <StatCard label="Nhân sự tính KPI" value={n(stats.people)} hint="đang hoạt động" />
        <StatCard
          label="Đạt chỉ tiêu"
          value={`${n(stats.done)} / ${n(stats.people)}`}
          hint="traffic ≥ mức đã duyệt"
        />
        <StatCard label="Tổng traffic" value={nc(stats.traffic)} hint={`tháng ${period}`} />
        <StatCard label="Quỹ lương traffic" value={money(stats.payout)} hint="tạm tính realtime" />
      </StatGrid>

      <Tabs defaultValue="board">
        <TabsList>
          <TabsTrigger value="board">Tiến độ KPI</TabsTrigger>
          <TabsTrigger value="regs" className="gap-1.5">
            Đăng ký
            {isAdmin && Number(regStats.data?.pending ?? 0) > 0 ? (
              <Badge variant="secondary" className="px-1.5 text-[10px]">
                {String(regStats.data?.pending)}
              </Badge>
            ) : null}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="board" className="mt-4">
          <DataTable
            data={data ?? []}
            columns={columns}
            loading={isLoading}
            searchPlaceholder="Tìm nhân sự…"
            pageSize={25}
          />
        </TabsContent>

        <TabsContent value="regs" className="mt-4">
          <DataTable
            data={regs.data ?? []}
            columns={regColumns}
            loading={regs.isLoading}
            searchPlaceholder="Tìm nhân sự…"
            pageSize={25}
            emptyTitle={`Chưa ai đăng ký KPI tháng ${period}`}
            emptyDescription='Nhân sự bấm "Đăng ký KPI" để gửi mức traffic và lương mong muốn.'
          />
        </TabsContent>
      </Tabs>

      <ApproveDialog
        key={reviewing?.id ?? 0}
        reg={reviewing}
        onClose={() => setReviewing(null)}
      />
      <EditKpiDialog
        key={`edit-${editingReg?.id ?? 0}`}
        reg={editingReg}
        onClose={() => setEditingReg(null)}
      />
    </>
  )
}
