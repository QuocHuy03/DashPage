import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import {
  CalendarDays,
  CheckCircle2,
  Pencil,
  Plus,
  RefreshCw,
  Send,
  Sunrise,
  Sunset,
  Trash2,
  XCircle,
} from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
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
import { Textarea } from "@/components/ui/textarea"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PageHeader } from "@/components/common/page-header"
import { StatCard } from "@/components/common/stat-card"
import { StatGrid } from "@/components/common/stat-grid"
import { DataTable } from "@/components/common/data-table"
import { useAction } from "@/hooks/use-action"
import {
  ds,
  type AttendanceRow,
  type AttendanceSummaryRow,
  type Explanation,
} from "@/lib/data-source"
import { currentPeriod, recentMonths, todayInput } from "@/lib/period"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { date as fmtDate, dateTime, n } from "@/lib/format"
import { useAuth } from "@/stores/auth"
import { atLeast } from "@/stores/auth"

const ATT_LABEL: Record<string, string> = {
  present: "Đủ công",
  late: "Đi trễ",
  absent: "Vắng",
  leave: "Nghỉ phép",
  half_day: "Nửa ngày",
  holiday: "Ngày lễ",
}

const ATT_TONE: Record<string, string> = {
  present: "border-good/35 text-good-fg bg-good/10 dark:text-good",
  late: "border-warning/40 text-foreground bg-warning/15",
  absent: "border-critical/40 text-critical bg-critical/10",
  leave: "border-border text-muted-foreground bg-muted",
  half_day: "border-border text-muted-foreground bg-muted",
  holiday: "border-border text-muted-foreground bg-muted",
}

/** F-13-11 — moi loai don ghi RO HE QUA, de nguoi gui biet minh dang xin gi. */
const KIND_INFO: Record<string, { label: string; effect: string }> = {
  late: {
    label: "Đi trễ",
    effect: "Được duyệt thì xóa phút trễ của ngày đó, không bị phạt lần trễ.",
  },
  forgot_checkin: {
    label: "Quên quẹt thẻ vào",
    effect: "Phải nhập giờ vào đề xuất. Được duyệt thì tính đủ công ngày đó.",
  },
  forgot_checkout: {
    label: "Quên quẹt thẻ ra",
    effect: "Phải nhập giờ ra đề xuất. Được duyệt thì tính đủ công ngày đó.",
  },
  leave: {
    label: "Nghỉ phép",
    effect: "Trừ vào phép năm. Nửa ngày tính 0.5 công, cả ngày tính 1.0 công.",
  },
}

function ExplanationDialog() {
  const [open, setOpen] = useState(false)
  const [kind, setKind] = useState("late")
  const [targetDate, setTargetDate] = useState(todayInput)
  const [proposedTime, setProposedTime] = useState("")
  const [slot, setSlot] = useState("full")
  const [reason, setReason] = useState("")

  const send = useAction({
    run: () =>
      ds.createExplanation({
        kind,
        target_date: targetDate,
        proposed_time: kind.startsWith("forgot") ? proposedTime || null : null,
        leave_slot: kind === "leave" ? slot : null,
        reason,
      }),
    success: "Đã gửi đơn, chờ duyệt.",
    invalidate: [qk.explanations(), qk.explanationQuota, qk.queues],
    onDone: () => {
      setOpen(false)
      setReason("")
    },
  })

  const info = KIND_INFO[kind]

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button>
          <Send className="size-4" /> Gửi giải trình
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Đơn giải trình</DialogTitle>
          <DialogDescription>
            Mỗi tháng có hạn mức số đơn. Đơn bị từ chối sẽ được hoàn lại lượt.
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="ekind">Loại đơn</Label>
            <Select value={kind} onValueChange={setKind}>
              <SelectTrigger id="ekind">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {Object.entries(KIND_INFO).map(([k, v]) => (
                  <SelectItem key={k} value={k}>
                    {v.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <p className="text-muted-foreground text-xs">{info.effect}</p>
          </div>

          <div className="grid gap-2">
            <Label htmlFor="edate">Ngày</Label>
            <Input
              id="edate"
              type="date"
              value={targetDate}
              onChange={(e) => setTargetDate(e.target.value)}
            />
          </div>

          {kind.startsWith("forgot") ? (
            <div className="grid gap-2">
              <Label htmlFor="etime">Giờ quẹt thẻ đề xuất</Label>
              <Input
                id="etime"
                type="time"
                value={proposedTime}
                onChange={(e) => setProposedTime(e.target.value)}
              />
            </div>
          ) : null}

          {kind === "leave" ? (
            <div className="grid gap-2">
              <Label htmlFor="eslot">Mốc nghỉ</Label>
              <Select value={slot} onValueChange={setSlot}>
                <SelectTrigger id="eslot">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="morning">
                    <Sunrise className="size-4" aria-hidden />
                    Buổi sáng — 0.5 công
                  </SelectItem>
                  <SelectItem value="afternoon">
                    <Sunset className="size-4" aria-hidden />
                    Buổi chiều — 0.5 công
                  </SelectItem>
                  <SelectItem value="full">
                    <CalendarDays className="size-4" aria-hidden />
                    Cả ngày — 1.0 công
                  </SelectItem>
                </SelectContent>
              </Select>
            </div>
          ) : null}

          <div className="grid gap-2">
            <Label htmlFor="ereason">Lý do (bắt buộc)</Label>
            <Textarea
              id="ereason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Nói rõ chuyện gì đã xảy ra…"
              rows={3}
            />
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)}>
            Hủy
          </Button>
          <Button
            onClick={() => send.mutate()}
            disabled={reason.trim().length < 3 || send.isPending}
          >
            {send.isPending ? "Đang gửi…" : "Gửi đơn"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function ManualAttendanceDialog() {
  const [open, setOpen] = useState(false)
  const [userId, setUserId] = useState("")
  const [day, setDay] = useState(todayInput)
  const [checkIn, setCheckIn] = useState("08:30")
  const [checkOut, setCheckOut] = useState("17:30")
  const [status, setStatus] = useState("present")
  const employees = useQuery({ queryKey: qk.employees(), queryFn: () => ds.employees() })

  const save = useAction({
    run: () =>
      ds.saveAttendance({
        user_id: Number(userId),
        date: day,
        check_in: checkIn || null,
        check_out: checkOut || null,
        status,
      }),
    success: "Đã lưu bản ghi chấm công.",
    invalidate: [qk.attendance(), qk.attendanceSummary()],
    onDone: () => setOpen(false),
  })

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="outline">
          <Plus className="size-4" /> Chấm công tay
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Tạo bản ghi chấm công</DialogTitle>
          <DialogDescription>
            Dùng khi máy chấm công không ghi được. Bản ghi tay sẽ bị ghi đè nếu chạy lại phân tích
            từ log thô — log thô là nguồn sự thật.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="auser">Nhân sự</Label>
            <Select value={userId} onValueChange={setUserId}>
              <SelectTrigger id="auser">
                <SelectValue placeholder="Chọn nhân sự…" />
              </SelectTrigger>
              <SelectContent className="max-h-72">
                {(employees.data ?? []).map((e) => (
                  <SelectItem key={e.id} value={String(e.id)}>
                    {e.full_name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="adate">Ngày</Label>
              <Input id="adate" type="date" value={day} onChange={(e) => setDay(e.target.value)} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="astatus">Trạng thái</Label>
              <Select value={status} onValueChange={setStatus}>
                <SelectTrigger id="astatus">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {Object.entries(ATT_LABEL).map(([k, v]) => (
                    <SelectItem key={k} value={k}>
                      {v}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-2">
              <Label htmlFor="ain">Giờ vào</Label>
              <Input
                id="ain"
                type="time"
                value={checkIn}
                onChange={(e) => setCheckIn(e.target.value)}
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="aout">Giờ ra</Label>
              <Input
                id="aout"
                type="time"
                value={checkOut}
                onChange={(e) => setCheckOut(e.target.value)}
              />
            </div>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)}>
            Hủy
          </Button>
          <Button onClick={() => save.mutate()} disabled={!userId || save.isPending}>
            {save.isPending ? "Đang lưu…" : "Lưu"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/** F-G-08 — sua mot ban ghi cham cong. Gio vao/ra doi thi backend tu tinh lai tre / som / gio. */
function EditAttendanceDialog({ row, onClose }: { row: AttendanceRow | null; onClose: () => void }) {
  // Remount theo row.id (key o noi goi) nen state khoi tao tu dung dong dang sua.
  const [checkIn, setCheckIn] = useState((row?.check_in ?? "").slice(0, 5))
  const [checkOut, setCheckOut] = useState((row?.check_out ?? "").slice(0, 5))
  const [status, setStatus] = useState(row?.status ?? "present")
  const [workDays, setWorkDays] = useState(String(row?.work_days ?? 1))
  const [note, setNote] = useState(row?.note ?? "")

  const save = useAction({
    run: () =>
      ds.updateAttendance(row!.id, {
        check_in: checkIn || null,
        check_out: checkOut || null,
        status,
        work_days: Number(workDays),
        note: note.trim() || null,
      }),
    success: "Đã sửa bản ghi chấm công.",
    invalidate: [["attendance"]],
    onDone: onClose,
  })

  const wd = Number(workDays)
  return (
    <Dialog open={row !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            Sửa chấm công — {row?.user_name} · {row ? fmtDate(row.date) : ""}
          </DialogTitle>
          <DialogDescription>
            Đổi giờ vào/ra thì số phút trễ, về sớm và tổng giờ tự tính lại. Bản ghi thành "nhập
            tay" — chạy lại phân tích từ log quẹt thẻ sẽ ghi đè nó.
          </DialogDescription>
        </DialogHeader>
        <div className="grid grid-cols-2 gap-3">
          <div className="grid gap-2">
            <Label htmlFor="ein">Giờ vào</Label>
            <Input id="ein" type="time" value={checkIn} onChange={(e) => setCheckIn(e.target.value)} />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="eout">Giờ ra</Label>
            <Input
              id="eout"
              type="time"
              value={checkOut}
              onChange={(e) => setCheckOut(e.target.value)}
            />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="estatus">Trạng thái</Label>
            <Select value={status} onValueChange={setStatus}>
              <SelectTrigger id="estatus">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {Object.entries(ATT_LABEL).map(([k, v]) => (
                  <SelectItem key={k} value={k}>
                    {v}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="ewd">Ngày công (0 – 1)</Label>
            <Input
              id="ewd"
              type="number"
              min={0}
              max={1}
              step={0.5}
              value={workDays}
              onChange={(e) => setWorkDays(e.target.value)}
            />
          </div>
          <div className="col-span-2 grid gap-2">
            <Label htmlFor="enote">Ghi chú</Label>
            <Textarea
              id="enote"
              rows={2}
              placeholder="Lý do sửa"
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button
            onClick={() => save.mutate()}
            disabled={save.isPending || !(wd >= 0 && wd <= 1) || workDays === ""}
          >
            {save.isPending ? "Đang lưu…" : "Lưu"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export default function AttendancePage() {
  const user = useAuth((s) => s.user)
  const canManage = atLeast(user, "manager")
  // Sua / xoa ban ghi chi admin (backend RequireAdmin).
  const canEdit = atLeast(user, "admin")
  const [period, setPeriod] = useState(currentPeriod)
  const [editing, setEditing] = useState<AttendanceRow | null>(null)

  const summary = useQuery({
    queryKey: qk.attendanceSummary(period),
    queryFn: () => ds.attendanceSummary(period),
  })
  const detail = useQuery({
    queryKey: qk.attendance({ period }),
    queryFn: () => ds.attendance({ period }),
  })
  const explanations = useQuery({
    queryKey: qk.explanations(),
    queryFn: () => ds.explanations(),
  })
  const quota = useQuery({ queryKey: qk.explanationQuota, queryFn: ds.explanationQuota })
  const logs = useQuery({
    queryKey: qk.attendanceLogs(),
    queryFn: () => ds.attendanceLogs(),
    enabled: canManage,
  })

  const reanalyze = useAction({
    run: () => ds.analyzeAttendance({ period }),
    success: (r) => String(r.message ?? "Đã phân tích lại."),
    invalidate: [qk.attendance({ period }), qk.attendanceSummary(period)],
  })
  /* F-13-05 — phan tich lai MOT ngay cua MOT nguoi tu log tho. */
  const reanalyzeDay = useAction({
    run: (r: AttendanceRow) => ds.analyzeAttendance({ user_id: r.user_id, day: r.date }),
    success: (r) => String(r.message ?? "Đã phân tích lại ngày."),
    invalidate: [qk.attendance({ period }), qk.attendanceSummary(period)],
  })
  const review = useAction({
    run: (args: { id: number; approve: boolean; note?: string }) =>
      ds.reviewExplanation(args.id, args.approve, args.note),
    success: (_r, args) => (args.approve ? "Đã duyệt đơn và cập nhật công." : "Đã từ chối, hoàn lại lượt."),
    invalidate: [qk.explanations(), qk.explanationQuota, qk.attendance({ period }), qk.queues],
  })

  const removeAttendance = useAction({
    run: (row: AttendanceRow) => ds.deleteAttendance(row.id),
    success: (_r, row) => `Đã xóa chấm công ${fmtDate(row.date)} của ${row.user_name ?? ""}.`,
    invalidate: [["attendance"]],
  })

  const months = useMemo(() => recentMonths(12), [])

  const summaryColumns: DtColumn<AttendanceSummaryRow>[] = [
    {
      accessorKey: "user_name",
      header: "Nhân sự",
      meta: { label: "Nhân sự" },
      enableHiding: false,
      cell: ({ row }) => (
        <div className="min-w-0">
          <div className="truncate font-medium">{row.original.user_name ?? "—"}</div>
          <div className="text-muted-foreground font-mono text-xs">
            {row.original.employee_code ?? "chưa có mã"}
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
      accessorKey: "work_hours",
      header: "Tổng giờ",
      meta: { label: "Tổng giờ", align: "right" },
      cell: ({ row }) => row.original.work_hours.toFixed(1),
    },
    {
      accessorKey: "late_minutes",
      header: "Phút trễ",
      meta: { label: "Phút trễ", align: "right" },
      cell: ({ row }) =>
        row.original.late_minutes > 0 ? (
          <span className="text-serious">{n(row.original.late_minutes)}</span>
        ) : (
          <span className="text-muted-foreground">0</span>
        ),
    },
    {
      accessorKey: "days_recorded",
      header: "Số ngày có ghi nhận",
      meta: { label: "Số ngày có ghi nhận", align: "right" },
      cell: ({ row }) => n(row.original.days_recorded),
    },
  ]

  const detailColumns: DtColumn<AttendanceRow>[] = [
    {
      accessorKey: "date",
      header: "Ngày",
      meta: { label: "Ngày" },
      enableHiding: false,
      cell: ({ row }) => <span className="num text-sm">{fmtDate(row.original.date)}</span>,
    },
    {
      accessorKey: "user_name",
      header: "Nhân sự",
      meta: { label: "Nhân sự" },
      cell: ({ row }) => <span className="font-medium">{row.original.user_name ?? "—"}</span>,
    },
    {
      accessorKey: "check_in",
      header: "Vào",
      meta: { label: "Vào", align: "right" },
      cell: ({ row }) => (row.original.check_in ?? "—").slice(0, 5),
    },
    {
      accessorKey: "check_out",
      header: "Ra",
      meta: { label: "Ra", align: "right" },
      cell: ({ row }) => (row.original.check_out ?? "—").slice(0, 5),
    },
    {
      accessorKey: "work_hours",
      header: "Giờ",
      meta: { label: "Giờ", align: "right" },
      cell: ({ row }) => row.original.work_hours.toFixed(1),
    },
    {
      accessorKey: "late_minutes",
      header: "Trễ (phút)",
      meta: { label: "Trễ (phút)", align: "right" },
      cell: ({ row }) =>
        row.original.late_minutes > 0 ? (
          <span className="text-serious">{row.original.late_minutes}</span>
        ) : (
          "—"
        ),
    },
    {
      accessorKey: "status",
      header: "Trạng thái",
      meta: { label: "Trạng thái" },
      cell: ({ row }) => (
        <Badge variant="outline" className={ATT_TONE[row.original.status] ?? ""}>
          {ATT_LABEL[row.original.status] ?? row.original.status}
        </Badge>
      ),
    },
    {
      accessorKey: "source",
      header: "Nguồn",
      meta: { label: "Nguồn" },
      cell: ({ row }) => (
        <span className="text-muted-foreground text-xs">
          {row.original.source === "device"
            ? "máy chấm công"
            : row.original.source === "explained"
              ? "đã duyệt giải trình"
              : "nhập tay"}
        </span>
      ),
    },
    ...(canEdit
      ? ([
          {
            id: "actions",
            header: "",
            meta: { label: "Thao tác", align: "right" },
            enableSorting: false,
            enableHiding: false,
            cell: ({ row }) => (
              <div className="flex justify-end gap-1">
                <Button
                  size="sm"
                  variant="ghost"
                  title={`Phân tích lại ngày ${fmtDate(row.original.date)}`}
                  disabled={reanalyzeDay.isPending}
                  onClick={() => reanalyzeDay.mutate(row.original)}
                >
                  <RefreshCw className="size-3.5" />
                  <span className="sr-only">Phân tích lại ngày</span>
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setEditing(row.original)}>
                  <Pencil className="size-3.5" />
                  <span className="sr-only">Sửa</span>
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  className="text-critical hover:text-critical"
                  disabled={removeAttendance.isPending}
                  onClick={() => {
                    if (
                      window.confirm(
                        `Xóa chấm công ${fmtDate(row.original.date)} của ${row.original.user_name ?? "người này"}? Log quẹt thẻ vẫn giữ, phân tích lại sẽ sinh lại ngày này.`,
                      )
                    ) {
                      removeAttendance.mutate(row.original)
                    }
                  }}
                >
                  <Trash2 className="size-3.5" />
                  <span className="sr-only">Xóa</span>
                </Button>
              </div>
            ),
          },
        ] satisfies DtColumn<AttendanceRow>[])
      : []),
  ]

  const explColumns: DtColumn<Explanation>[] = [
    {
      accessorKey: "user_name",
      header: "Người gửi",
      meta: { label: "Người gửi" },
      enableHiding: false,
      cell: ({ row }) => <span className="font-medium">{row.original.user_name ?? "—"}</span>,
    },
    {
      accessorKey: "kind",
      header: "Loại",
      meta: { label: "Loại" },
      cell: ({ row }) => KIND_INFO[row.original.kind]?.label ?? row.original.kind,
    },
    {
      accessorKey: "target_date",
      header: "Ngày",
      meta: { label: "Ngày" },
      cell: ({ row }) => <span className="num text-sm">{fmtDate(row.original.target_date)}</span>,
    },
    {
      accessorKey: "reason",
      header: "Lý do",
      meta: { label: "Lý do" },
      cell: ({ row }) => <span className="text-sm">{row.original.reason}</span>,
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
                ? "border-good/35 text-good-fg bg-good/10 dark:text-good"
                : s === "rejected"
                  ? "border-critical/40 text-critical bg-critical/10"
                  : "border-warning/40 text-foreground bg-warning/15"
            }
          >
            {s === "approved" ? "Đã duyệt" : s === "rejected" ? "Từ chối" : "Chờ duyệt"}
          </Badge>
        )
      },
    },
    {
      id: "actions",
      header: "",
      meta: { label: "Thao tác", align: "right" },
      enableSorting: false,
      cell: ({ row }) =>
        canManage && row.original.status === "pending" ? (
          <div className="flex justify-end gap-1">
            <Button
              size="sm"
              variant="ghost"
              onClick={() => review.mutate({ id: row.original.id, approve: true })}
            >
              <CheckCircle2 className="size-3.5" /> Duyệt
            </Button>
            <Button
              size="sm"
              variant="ghost"
              className="text-critical hover:text-critical"
              onClick={() => {
                const note = window.prompt("Lý do từ chối (bắt buộc):")
                if (note && note.trim()) {
                  review.mutate({ id: row.original.id, approve: false, note })
                }
              }}
            >
              <XCircle className="size-3.5" /> Từ chối
            </Button>
          </div>
        ) : null,
    },
  ]

  const q = quota.data

  return (
    <>
      <PageHeader
        title="Chấm công"
        description="Log quẹt thẻ là nguồn sự thật. Bảng công bên dưới là kết quả phân tích từ log, nên phân tích lại lúc nào cũng được."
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
            <ExplanationDialog />
          </>
        }
      />

      <StatGrid>
        <StatCard
          label="Đơn chờ duyệt"
          value={n(q?.pending_count ?? 0)}
          higherIsBetter={false}
          hint="của bạn"
        />
        <StatCard
          label="Lượt giải trình còn lại"
          value={`${q?.explanation_left ?? 0}/${q?.explanation_quota ?? 0}`}
          hint="hết lượt thì tháng sau mới gửi được"
        />
        <StatCard
          label="Phép năm đã dùng"
          value={`${q?.annual_leave_used ?? 0}/${q?.annual_leave_quota ?? 0}`}
          higherIsBetter={false}
          hint="ngày"
        />
        <StatCard
          label="Phép trong tháng"
          value={`${q?.monthly_leave_used ?? 0}/${q?.monthly_leave_cap ?? 0}`}
          higherIsBetter={false}
          hint="trần dùng trong 1 tháng"
        />
      </StatGrid>

      <Tabs defaultValue="summary">
        <TabsList>
          <TabsTrigger value="summary">Tổng hợp nhân sự</TabsTrigger>
          <TabsTrigger value="detail">Chi tiết từng ngày</TabsTrigger>
          <TabsTrigger value="explanations">
            Giải trình ({(explanations.data ?? []).filter((e) => e.status === "pending").length})
          </TabsTrigger>
          {canManage ? <TabsTrigger value="logs">Nhật ký quẹt thẻ</TabsTrigger> : null}
        </TabsList>

        <TabsContent value="summary" className="mt-4">
          <DataTable
            data={summary.data ?? []}
            columns={summaryColumns}
            loading={summary.isLoading}
            searchPlaceholder="Tìm nhân sự…"
            pageSize={25}
            actions={
              // Cham cong tay + phan tich lai la RequireAdmin (F-13-05).
              canEdit ? (
                <>
                  <ManualAttendanceDialog />
                  <Button
                    variant="outline"
                    onClick={() => reanalyze.mutate()}
                    disabled={reanalyze.isPending}
                  >
                    <RefreshCw className="size-4" />
                    {reanalyze.isPending ? "Đang phân tích…" : "Phân tích lại tháng"}
                  </Button>
                </>
              ) : null
            }
            emptyTitle={`Tháng ${period} chưa có dữ liệu công`}
            emptyDescription="Đẩy log quẹt thẻ vào qua API, hoặc chấm công tay, rồi bấm Phân tích lại tháng."
          />
        </TabsContent>

        <TabsContent value="detail" className="mt-4">
          <DataTable
            data={detail.data ?? []}
            columns={detailColumns}
            loading={detail.isLoading}
            searchPlaceholder="Tìm nhân sự…"
            pageSize={25}
            emptyTitle="Chưa có bản ghi nào trong tháng"
          />
        </TabsContent>

        <TabsContent value="explanations" className="mt-4">
          <DataTable
            data={explanations.data ?? []}
            columns={explColumns}
            loading={explanations.isLoading}
            searchPlaceholder="Tìm người gửi…"
            pageSize={25}
            emptyTitle="Chưa có đơn giải trình"
            emptyDescription="Nhân sự gửi đơn khi đi trễ, quên quẹt thẻ hoặc xin nghỉ phép."
          />
        </TabsContent>

        {canManage ? (
          <TabsContent value="logs" className="mt-4 space-y-4">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Log quẹt thẻ thô</CardTitle>
                <CardDescription>
                  Máy chấm công đẩy lên qua <code className="text-xs">POST /api/attendance/publish</code>{" "}
                  với header <code className="text-xs">X-API-Key</code>. Log chỉ ghi thêm, không sửa
                  — nhờ vậy bảng công sinh lại được bất kỳ lúc nào.
                </CardDescription>
              </CardHeader>
              <CardContent className="p-0">
                {(logs.data ?? []).length === 0 ? (
                  <p className="text-muted-foreground px-6 pb-6 text-sm">
                    Chưa nhận được log nào.
                  </p>
                ) : (
                  <ul className="divide-border divide-y text-sm">
                    {(logs.data ?? []).slice(0, 100).map((l, i) => (
                      <li key={i} className="flex items-center justify-between gap-3 px-4 py-2.5">
                        <span className="min-w-0">
                          <span className="font-mono text-xs">{String(l.employee_code)}</span>
                          <span className="ml-2 font-medium">{String(l.user_name ?? "—")}</span>
                        </span>
                        <span className="text-muted-foreground num text-xs">
                          {dateTime(String(l.punched_at))}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        ) : null}
      </Tabs>

      <EditAttendanceDialog
        key={editing?.id ?? 0}
        row={editing}
        onClose={() => setEditing(null)}
      />
    </>
  )
}
