import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import {
  CalendarDays,
  Calculator,
  Clock,
  Info,
  Lock,
  Pencil,
  RefreshCw,
  Trash2,
} from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { PageHeader } from "@/components/common/page-header"
import { StatCard } from "@/components/common/stat-card"
import { StatGrid } from "@/components/common/stat-grid"
import { DataTable } from "@/components/common/data-table"
import { useAction } from "@/hooks/use-action"
import { SalaryRulesDialog } from "@/components/payroll/salary-rules-dialog"
import { atLeast, useAuth } from "@/stores/auth"
import { ds, type PayrollItem, type StandardHours } from "@/lib/data-source"
import { currentPeriod, recentMonths } from "@/lib/period"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { money, n, nc } from "@/lib/format"

const STATUS_LABEL: Record<string, string> = {
  draft: "Nháp",
  approved: "Đã chốt",
  paid: "Đã trả",
}

const STATUS_TONE: Record<string, string> = {
  draft: "border-border text-muted-foreground bg-muted",
  approved: "border-warning/40 text-foreground bg-warning/15",
  paid: "border-good/35 text-good-fg bg-good/10 dark:text-good",
}

function AdjustDialog({
  item,
  onClose,
}: {
  item: PayrollItem | null
  onClose: () => void
}) {
  // Mo len voi so dang co, khong phai 0 — neu khong bam Luu la xoa mat tam ung da nhap.
  // Component duoc remount theo item.id (xem key o duoi) nen state khoi tao lai moi dong.
  const [advance, setAdvance] = useState(String(item?.advance ?? 0))
  const [support, setSupport] = useState(String(item?.support ?? 0))
  const [bonus, setBonus] = useState(String(item?.bonus ?? 0))

  const save = useAction({
    run: () =>
      ds.adjustPayrollItem(item!.id, {
        advance: Number(advance) || 0,
        support: Number(support) || 0,
        bonus: Number(bonus) || 0,
      }),
    success: "Đã cập nhật dòng lương.",
    invalidate: [["payroll"]],
    onDone: onClose,
  })

  return (
    <Dialog open={item !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Sửa dòng lương — {item?.user_name}</DialogTitle>
          <DialogDescription>
            Chỉ sửa được tạm ứng, hỗ trợ và thưởng. Lương cơ bản, lương traffic và phạt do hệ thống
            tính — muốn đổi thì sửa công thức lương hoặc bảng công, không sửa tay ở đây.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="bonus">Thưởng thêm (VNĐ)</Label>
            <Input
              id="bonus"
              type="number"
              value={bonus}
              onChange={(e) => setBonus(e.target.value)}
            />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="advance">Tạm ứng (trừ vào lương)</Label>
            <Input
              id="advance"
              type="number"
              value={advance}
              onChange={(e) => setAdvance(e.target.value)}
            />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="support">Hỗ trợ (cộng thêm)</Label>
            <Input
              id="support"
              type="number"
              value={support}
              onChange={(e) => setSupport(e.target.value)}
            />
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button onClick={() => save.mutate()} disabled={save.isPending}>
            {save.isPending ? "Đang lưu…" : "Lưu"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

const STANDARD_SOURCE: Record<StandardHours["source"], string> = {
  month: "đặt riêng cho tháng này",
  rule: "theo công thức lương",
  config: "theo cấu hình chung",
}

/** F-G-07 — giờ công chuẩn riêng của tháng (tháng có lễ / Tết). */
function StandardHoursDialog({
  period,
  paid,
  canEdit,
}: {
  period: string
  paid: boolean
  canEdit: boolean
}) {
  const locked = paid || !canEdit
  const [open, setOpen] = useState(false)
  const std = useQuery({
    queryKey: qk.standardHours(period),
    queryFn: () => ds.standardHours(period),
  })
  const [days, setDays] = useState("")
  const [hours, setHours] = useState("")
  const [note, setNote] = useState("")

  const openWith = (o: boolean) => {
    if (o && std.data) {
      setDays(String(std.data.work_days))
      setHours(String(std.data.hours_per_day))
      setNote(std.data.note ?? "")
    }
    setOpen(o)
  }

  const save = useAction({
    run: () =>
      ds.saveStandardHours(period, {
        work_days: Number(days),
        hours_per_day: Number(hours) || 8,
        note: note.trim() || null,
      }),
    success: `Đã đặt giờ công chuẩn tháng ${period}. Bấm "Tính lại" để áp vào bảng lương.`,
    invalidate: [["payroll"]],
    onDone: () => setOpen(false),
  })
  const reset = useAction({
    run: () => ds.resetStandardHours(period),
    success: `Tháng ${period} quay về giờ công chuẩn mặc định.`,
    invalidate: [["payroll"]],
    onDone: () => setOpen(false),
  })

  const d = std.data
  const valid = Number(days) > 0 && Number(days) <= 31 && (hours === "" || (Number(hours) > 0 && Number(hours) <= 24))

  return (
    <Dialog open={open} onOpenChange={openWith}>
      <Button variant="outline" onClick={() => openWith(true)} disabled={!d}>
        <Clock className="size-4" />
        {d ? `${d.work_days} công chuẩn` : "Giờ công chuẩn"}
      </Button>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Giờ công chuẩn tháng {period}</DialogTitle>
          <DialogDescription>
            Lương cơ bản = lương hợp đồng × ngày công / ngày công chuẩn. Tháng có lễ, Tết thì đặt
            riêng ở đây; để mặc định thì dùng số trong công thức lương. Hiện đang{" "}
            <strong>{d ? STANDARD_SOURCE[d.source] : "…"}</strong>.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="std-days">Ngày công chuẩn</Label>
              <Input
                id="std-days"
                type="number"
                min={1}
                max={31}
                step={0.5}
                value={days}
                onChange={(e) => setDays(e.target.value)}
                disabled={locked}
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="std-hours">Giờ mỗi ngày</Label>
              <Input
                id="std-hours"
                type="number"
                min={1}
                max={24}
                step={0.5}
                value={hours}
                onChange={(e) => setHours(e.target.value)}
                disabled={locked}
              />
            </div>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="std-note">Ghi chú</Label>
            <Input
              id="std-note"
              placeholder="vd: nghỉ Tết 5 ngày"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              disabled={locked}
            />
          </div>
          {!canEdit ? (
            <p className="text-muted-foreground text-sm">Chỉ admin đổi được giờ công chuẩn.</p>
          ) : locked ? (
            <p className="text-muted-foreground text-sm">
              Bảng lương tháng này đã trả — mở khóa về Nháp mới đổi được.
            </p>
          ) : (
            <p className="text-muted-foreground text-sm">
              Đổi xong bấm <strong>Tính lại</strong> để áp vào bảng lương.
            </p>
          )}
        </div>
        <DialogFooter>
          {d?.source === "month" ? (
            <Button
              variant="outline"
              className="sm:mr-auto"
              onClick={() => reset.mutate()}
              disabled={locked || reset.isPending}
            >
              Dùng mặc định
            </Button>
          ) : null}
          <Button variant="outline" onClick={() => setOpen(false)}>
            Hủy
          </Button>
          <Button onClick={() => save.mutate()} disabled={locked || !valid || save.isPending}>
            {save.isPending ? "Đang lưu…" : "Lưu"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function BreakdownDialog({ item, onClose }: { item: PayrollItem | null; onClose: () => void }) {
  const bd = (item?.breakdown ?? {}) as Record<string, unknown>
  return (
    <Dialog open={item !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Cách tính — {item?.user_name}</DialogTitle>
          <DialogDescription>
            Bản ghi cách tính được lưu cùng dòng lương, nên 3 tháng sau vẫn giải thích được con số
            này từ đâu ra.
          </DialogDescription>
        </DialogHeader>
        <dl className="grid gap-2 text-sm">
          {[
            ["Lương hợp đồng", money(item?.contract_salary ?? 0)],
            [
              "Tỷ lệ ngày công",
              `${n(item?.work_days ?? 0)} / ${String(bd.standard_work_days ?? "?")} = ${String(bd.work_ratio ?? "—")}${bd.standard_source === "month" ? " (chuẩn riêng tháng)" : ""}`,
            ],
            ["Lương cơ bản thực nhận", money(item?.base_salary ?? 0)],
            ["Phụ cấp vị trí", money(item?.position_allowance ?? 0)],
            [
              "Traffic",
              `${nc(item?.traffic_sessions ?? 0)} sessions × ${bd.coefficient ?? "?"}đ = ${money(item?.traffic_amount ?? 0)}`,
            ],
            [
              "Bài viết",
              `${n(item?.posts_count ?? 0)} bài × ${money(Number(bd.post_rate ?? 0))} = ${money(item?.posts_amount ?? 0)}`,
            ],
            ["Thưởng đạt chỉ tiêu", money(item?.bonus ?? 0)],
            [
              "Phạt đi trễ",
              `${n(item?.late_times ?? 0)} lần × ${money(Number(bd.late_penalty_per_time ?? 0))} = −${money(item?.penalty ?? 0)}`,
            ],
            ["Tạm ứng", `−${money(item?.advance ?? 0)}`],
            ["Hỗ trợ", money(item?.support ?? 0)],
          ].map(([k, v]) => (
            <div key={k} className="flex items-baseline justify-between gap-4 border-b pb-1.5">
              <dt className="text-muted-foreground">{k}</dt>
              <dd className="num text-right font-medium">{v}</dd>
            </div>
          ))}
          <div className="flex items-baseline justify-between gap-4 pt-1">
            <dt className="font-semibold">Thực nhận</dt>
            <dd className="num text-right text-base font-semibold">{money(item?.total ?? 0)}</dd>
          </div>
        </dl>
        <p className="text-muted-foreground mt-2 font-mono text-xs">{String(bd.formula ?? "")}</p>
      </DialogContent>
    </Dialog>
  )
}

export default function PayrollPage() {
  // Cong thuc luong la endpoint RequireAdmin.
  const isAdmin = atLeast(useAuth((s) => s.user), "admin")
  const [period, setPeriod] = useState(currentPeriod)
  const [adjusting, setAdjusting] = useState<PayrollItem | null>(null)
  const [viewing, setViewing] = useState<PayrollItem | null>(null)

  const run = useQuery({
    queryKey: qk.payroll(period),
    queryFn: () => ds.payroll(period),
    retry: false,
  })

  const compute = useAction({
    run: () => ds.computePayroll(period),
    success: (r) => `Đã tính lương ${r.period}: ${r.headcount} người, tổng ${money(r.total_amount)}.`,
    invalidate: [qk.payroll(period), qk.payrollRuns],
  })
  const setStatus = useAction({
    run: (status: string) => ds.setPayrollStatus(period, status),
    success: "Đã đổi trạng thái bảng lương.",
    invalidate: [qk.payroll(period), qk.payrollRuns],
  })
  // F-G-06 — tinh lai / xoa mot dong.
  const recomputeOne = useAction({
    run: (item: PayrollItem) => ds.computePayroll(period, item.user_id),
    success: (_r, item) => `Đã tính lại lương ${item.user_name ?? ""}.`,
    invalidate: [qk.payroll(period), qk.payrollRuns],
  })
  const removeItem = useAction({
    run: (item: PayrollItem) => ds.deletePayrollItem(item.id),
    success: (_r, item) => `Đã xóa dòng lương ${item.user_name ?? ""}.`,
    invalidate: [qk.payroll(period), qk.payrollRuns],
  })

  const months = useMemo(() => recentMonths(12), [])

  // id === 0 nghia la backend bao "thang nay chua tinh luong" (khong phai loi).
  const data = run.data && run.data.id > 0 ? run.data : null
  // Memo de mang khong doi tham chieu moi lan render, neu khong useMemo o duoi
  // tinh lai lien tuc.
  const items = useMemo(() => data?.items ?? [], [data])
  const totals = useMemo(() => {
    const sum = (f: (i: PayrollItem) => number) => items.reduce((a, i) => a + f(i), 0)
    return {
      base: sum((i) => i.base_salary),
      traffic: sum((i) => i.traffic_amount),
      posts: sum((i) => i.posts_amount),
      penalty: sum((i) => i.penalty),
      total: sum((i) => i.total),
    }
  }, [items])

  const columns: DtColumn<PayrollItem>[] = [
    {
      accessorKey: "user_name",
      header: "Nhân sự",
      meta: { label: "Nhân sự" },
      enableHiding: false,
      cell: ({ row }) => (
        <div className="min-w-0">
          <div className="truncate font-medium">{row.original.user_name ?? "—"}</div>
          <div className="text-muted-foreground text-xs">
            {row.original.team_name ?? "chưa có team"}
          </div>
        </div>
      ),
    },
    {
      accessorKey: "work_days",
      header: "Ngày công",
      meta: { label: "Ngày công", align: "right" },
      cell: ({ row }) => row.original.work_days.toFixed(1),
    },
    {
      accessorKey: "base_salary",
      header: "Lương CB",
      meta: { label: "Lương CB", align: "right" },
      cell: ({ row }) => money(row.original.base_salary),
    },
    {
      accessorKey: "position_allowance",
      header: "Phụ cấp",
      meta: { label: "Phụ cấp", align: "right" },
      cell: ({ row }) => money(row.original.position_allowance),
    },
    {
      accessorKey: "traffic_sessions",
      header: "Sessions",
      meta: { label: "Sessions", align: "right" },
      cell: ({ row }) => nc(row.original.traffic_sessions),
    },
    {
      accessorKey: "traffic_amount",
      header: "Lương traffic",
      meta: { label: "Lương traffic", align: "right" },
      cell: ({ row }) => money(row.original.traffic_amount),
    },
    {
      accessorKey: "posts_count",
      header: "Bài",
      meta: { label: "Bài", align: "right" },
      cell: ({ row }) => n(row.original.posts_count),
    },
    {
      accessorKey: "bonus",
      header: "Thưởng",
      meta: { label: "Thưởng", align: "right" },
      cell: ({ row }) => money(row.original.bonus),
    },
    {
      accessorKey: "penalty",
      header: "Phạt",
      meta: { label: "Phạt", align: "right" },
      cell: ({ row }) =>
        row.original.penalty > 0 ? (
          <span className="text-critical">−{money(row.original.penalty)}</span>
        ) : (
          "—"
        ),
    },
    {
      accessorKey: "advance",
      header: "Tạm ứng",
      meta: { label: "Tạm ứng", align: "right" },
      cell: ({ row }) =>
        row.original.advance > 0 ? `−${money(row.original.advance)}` : "—",
    },
    {
      accessorKey: "total",
      header: "Thực nhận",
      meta: { label: "Thực nhận", align: "right" },
      enableHiding: false,
      cell: ({ row }) => <span className="font-semibold">{money(row.original.total)}</span>,
    },
    {
      id: "actions",
      header: "",
      meta: { label: "Thao tác", align: "right" },
      enableSorting: false,
      cell: ({ row }) => (
        <div className="flex justify-end gap-1">
          <Button size="sm" variant="ghost" onClick={() => setViewing(row.original)}>
            <Info className="size-3.5" />
            <span className="sr-only">Cách tính</span>
          </Button>
          {/* Moi thao tac ghi o bang luong la RequireAdmin (F-13-25). */}
          {isAdmin && data?.status !== "paid" ? (
            <>
              <Button
                size="sm"
                variant="ghost"
                title="Tính lại riêng người này"
                onClick={() => recomputeOne.mutate(row.original)}
                disabled={recomputeOne.isPending}
              >
                <RefreshCw className="size-3.5" />
                <span className="sr-only">Tính lại</span>
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setAdjusting(row.original)}>
                <Pencil className="size-3.5" />
                <span className="sr-only">Sửa</span>
              </Button>
            </>
          ) : null}
          {isAdmin && data?.status === "draft" ? (
            <Button
              size="sm"
              variant="ghost"
              title="Xóa dòng lương"
              className="text-critical hover:text-critical"
              onClick={() => {
                if (
                  window.confirm(
                    `Xóa dòng lương của ${row.original.user_name ?? "người này"}? Bấm "Tính lại" cả bảng thì dòng này sẽ có lại.`,
                  )
                ) {
                  removeItem.mutate(row.original)
                }
              }}
              disabled={removeItem.isPending}
            >
              <Trash2 className="size-3.5" />
              <span className="sr-only">Xóa</span>
            </Button>
          ) : null}
        </div>
      ),
    },
  ]

  return (
    <>
      <PageHeader
        title="Bảng lương"
        description="Chạy lại cùng một tháng luôn ra cùng kết quả. Lương cơ bản đã set trong hồ sơ không bao giờ bị ghi đè."
        feature="F-13"
        actions={
          <>
            <Select value={period} onValueChange={setPeriod}>
              <SelectTrigger className="w-[140px]" aria-label="Chọn tháng">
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
            {isAdmin ? <SalaryRulesDialog /> : null}
            <StandardHoursDialog
              period={period}
              paid={run.data?.status === "paid" && run.data.id > 0}
              canEdit={isAdmin}
            />
            {isAdmin ? (
              <Button onClick={() => compute.mutate()} disabled={compute.isPending}>
                <Calculator className="size-4" />
                {compute.isPending ? "Đang tính…" : data ? "Tính lại" : "Tính lương"}
              </Button>
            ) : null}
          </>
        }
      />

      {data ? (
        <>
          <StatGrid cols={5}>
            <StatCard label="Tổng quỹ lương" value={money(totals.total)} hint={`${data.headcount} người`} />
            <StatCard label="Lương cơ bản" value={money(totals.base)} />
            <StatCard label="Lương traffic" value={money(totals.traffic)} hint="GA4 × hệ số" />
            <StatCard label="Lương bài viết" value={money(totals.posts)} />
            <StatCard
              label="Tổng phạt"
              value={money(totals.penalty)}
              higherIsBetter={false}
              hint="phạt đi trễ"
            />
          </StatGrid>

          <Card className="mb-4 py-4">
            <CardHeader className="flex-row flex-wrap items-center justify-between gap-3">
              <div className="space-y-1">
                <CardTitle className="flex items-center gap-2 text-base">
                  Bảng lương {data.period}
                  <Badge variant="outline" className={STATUS_TONE[data.status]}>
                    {STATUS_LABEL[data.status]}
                  </Badge>
                </CardTitle>
                <CardDescription>
                  {data.status === "paid"
                    ? "Đã trả — không tính lại được. Muốn sửa phải mở khóa về Nháp, và việc đó được ghi log."
                    : "Còn sửa được. Chốt rồi mới chuyển sang Đã trả."}
                </CardDescription>
              </div>
              <div className={isAdmin ? "flex shrink-0 gap-2" : "hidden"}>
                {data.status === "draft" ? (
                  <Button size="sm" variant="outline" onClick={() => setStatus.mutate("approved")}>
                    Chốt bảng lương
                  </Button>
                ) : null}
                {data.status === "approved" ? (
                  <>
                    <Button size="sm" variant="outline" onClick={() => setStatus.mutate("draft")}>
                      Mở lại
                    </Button>
                    <Button size="sm" onClick={() => setStatus.mutate("paid")}>
                      <Lock className="size-4" /> Đánh dấu đã trả
                    </Button>
                  </>
                ) : null}
                {data.status === "paid" ? (
                  <Button size="sm" variant="outline" onClick={() => setStatus.mutate("draft")}>
                    Mở khóa để sửa
                  </Button>
                ) : null}
              </div>
            </CardHeader>
          </Card>

          <DataTable
            data={items}
            columns={columns}
            loading={run.isLoading}
            searchPlaceholder="Tìm nhân sự…"
            pageSize={25}
            emptyTitle="Bảng lương chưa có dòng nào"
          />
        </>
      ) : (
        <Alert>
          <Calculator className="size-4" />
          <AlertTitle>Chưa có bảng lương tháng {period}</AlertTitle>
          <AlertDescription>
            {isAdmin ? (
              <>
                Bấm <strong>Tính lương</strong> để hệ thống lấy ngày công, traffic GA4 và số bài đã
                duyệt rồi dựng bảng. Trước khi tính, kiểm tra bảng chấm công tháng này đã đủ chưa —
                lương cơ bản tính theo tỷ lệ ngày công.
              </>
            ) : (
              "Admin chưa tính lương tháng này."
            )}
          </AlertDescription>
        </Alert>
      )}

      <AdjustDialog key={adjusting?.id ?? 0} item={adjusting} onClose={() => setAdjusting(null)} />
      <BreakdownDialog item={viewing} onClose={() => setViewing(null)} />
    </>
  )
}
