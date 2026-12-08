import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Scale } from "lucide-react"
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { useAction } from "@/hooks/use-action"
import { ds } from "@/lib/data-source"
import { qk } from "@/lib/query"
import { ROLE_LABEL } from "@/lib/labels"
import { money, n } from "@/lib/format"

/* F-13-25 — cong thuc luong. Khong co ban nao thi thuong dat chi tieu / phat tre
   tu dong luon = 0. Backend KHONG cho sua ban cu (thang da chay giu ban rule
   trong breakdown), nen man nay chi co "them ban moi co ngay hieu luc". */

interface SalaryRule {
  id: number
  name: string
  role: string | null
  effective_from: string
  traffic_rate: number
  post_rate: number
  target_bonus: number
  late_penalty_per_time: number
  traffic_cap: number
  standard_work_days: number
  standard_hours_per_day: number
  shift_start: string | null
  shift_end: string | null
  late_grace_minutes: number
  is_active: boolean
}

const NUMBER_FIELDS = [
  ["traffic_rate", "Đơn giá / session GA4 (đ)", "30"],
  ["post_rate", "Đơn giá / bài (đ)", "0"],
  ["target_bonus", "Thưởng đạt chỉ tiêu (đ)", "0"],
  ["late_penalty_per_time", "Phạt mỗi lần trễ (đ)", "50000"],
  ["traffic_cap", "Trần tiền traffic (0 = không trần)", "0"],
  ["standard_work_days", "Ngày công chuẩn", "26"],
  ["standard_hours_per_day", "Giờ mỗi ngày", "8"],
  ["late_grace_minutes", "Phút trễ được bỏ qua", "5"],
] as const

type NumberKey = (typeof NUMBER_FIELDS)[number][0]

const today = () => new Date().toISOString().slice(0, 10)

const emptyForm = () => ({
  name: "",
  role: "all",
  effective_from: today(),
  shift_start: "08:00",
  shift_end: "17:00",
  ...(Object.fromEntries(NUMBER_FIELDS.map(([k, , d]) => [k, d])) as Record<NumberKey, string>),
})

export function SalaryRulesDialog() {
  const [open, setOpen] = useState(false)
  const [form, setForm] = useState(emptyForm)
  const rules = useQuery({
    queryKey: qk.salaryRules,
    queryFn: () => ds.salaryRules() as Promise<unknown> as Promise<SalaryRule[]>,
    enabled: open,
  })

  const create = useAction({
    run: () =>
      ds.createSalaryRule({
        name: form.name.trim(),
        role: form.role === "all" ? null : form.role,
        effective_from: form.effective_from,
        shift_start: form.shift_start || null,
        shift_end: form.shift_end || null,
        ...Object.fromEntries(NUMBER_FIELDS.map(([k]) => [k, Number(form[k]) || 0])),
      }),
    success: 'Đã thêm công thức lương. Bấm "Tính lại" để áp vào bảng lương.',
    invalidate: [qk.salaryRules, ["payroll"]],
    onDone: () => setForm(emptyForm()),
  })

  const valid = form.name.trim().length >= 2 && Boolean(form.effective_from)

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <Button variant="outline" onClick={() => setOpen(true)}>
        <Scale className="size-4" /> Công thức lương
      </Button>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>Công thức lương</DialogTitle>
          <DialogDescription>
            Mỗi tháng dùng bản mới nhất có ngày hiệu lực ≤ đầu tháng (ưu tiên bản theo vai trò).
            Không sửa bản cũ — tháng đã tính giữ nguyên bản đã dùng; muốn đổi thì thêm bản mới.
          </DialogDescription>
        </DialogHeader>

        <div className="overflow-x-auto rounded-md border">
          <table className="w-full text-sm">
            <thead className="text-muted-foreground bg-muted/40 text-xs">
              <tr>
                <th className="px-3 py-2 text-left font-medium">Tên</th>
                <th className="px-3 py-2 text-left font-medium">Áp dụng</th>
                <th className="px-3 py-2 text-left font-medium">Hiệu lực từ</th>
                <th className="px-3 py-2 text-right font-medium">đ/session</th>
                <th className="px-3 py-2 text-right font-medium">Thưởng đạt</th>
                <th className="px-3 py-2 text-right font-medium">Phạt/lần trễ</th>
                <th className="px-3 py-2 text-right font-medium">Công chuẩn</th>
                <th className="px-3 py-2 text-left font-medium">Ca</th>
              </tr>
            </thead>
            <tbody>
              {(rules.data ?? []).map((r) => (
                <tr key={r.id} className="border-t">
                  <td className="px-3 py-2 font-medium">
                    {r.name}
                    {!r.is_active ? (
                      <Badge variant="outline" className="ml-2 text-[10px]">
                        tắt
                      </Badge>
                    ) : null}
                  </td>
                  <td className="px-3 py-2">
                    {r.role ? ROLE_LABEL[r.role as keyof typeof ROLE_LABEL] ?? r.role : "Mọi người"}
                  </td>
                  <td className="px-3 py-2">{r.effective_from}</td>
                  <td className="num px-3 py-2 text-right">{n(r.traffic_rate)}</td>
                  <td className="num px-3 py-2 text-right">{money(Number(r.target_bonus))}</td>
                  <td className="num px-3 py-2 text-right">
                    {money(Number(r.late_penalty_per_time))}
                  </td>
                  <td className="num px-3 py-2 text-right">
                    {n(r.standard_work_days)} × {n(r.standard_hours_per_day)}h
                  </td>
                  <td className="px-3 py-2">
                    {r.shift_start ? `${r.shift_start.slice(0, 5)}–${r.shift_end?.slice(0, 5) ?? "?"}` : "—"}
                  </td>
                </tr>
              ))}
              {!rules.isLoading && !rules.data?.length ? (
                <tr>
                  <td colSpan={8} className="text-muted-foreground px-3 py-6 text-center">
                    Chưa có công thức nào — thưởng đạt chỉ tiêu và phạt trễ tự động đang bằng 0.
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>

        <div className="space-y-3 rounded-md border p-4">
          <p className="text-sm font-medium">Thêm bản mới</p>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="grid gap-1.5">
              <Label htmlFor="rule-name">Tên</Label>
              <Input
                id="rule-name"
                placeholder="vd: Công thức 2027"
                value={form.name}
                onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
              />
            </div>
            <div className="grid gap-1.5">
              <Label>Áp dụng cho</Label>
              <Select value={form.role} onValueChange={(v) => setForm((f) => ({ ...f, role: v }))}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Mọi người</SelectItem>
                  {Object.entries(ROLE_LABEL).map(([k, v]) => (
                    <SelectItem key={k} value={k}>
                      {v}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="rule-from">Hiệu lực từ</Label>
              <Input
                id="rule-from"
                type="date"
                value={form.effective_from}
                onChange={(e) => setForm((f) => ({ ...f, effective_from: e.target.value }))}
              />
            </div>
            {NUMBER_FIELDS.map(([k, label]) => (
              <div key={k} className="grid gap-1.5">
                <Label htmlFor={`rule-${k}`}>{label}</Label>
                <Input
                  id={`rule-${k}`}
                  type="number"
                  min={0}
                  value={form[k]}
                  onChange={(e) => setForm((f) => ({ ...f, [k]: e.target.value }))}
                />
              </div>
            ))}
            <div className="grid gap-1.5">
              <Label htmlFor="rule-start">Giờ vào ca</Label>
              <Input
                id="rule-start"
                type="time"
                value={form.shift_start}
                onChange={(e) => setForm((f) => ({ ...f, shift_start: e.target.value }))}
              />
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="rule-end">Giờ ra ca</Label>
              <Input
                id="rule-end"
                type="time"
                value={form.shift_end}
                onChange={(e) => setForm((f) => ({ ...f, shift_end: e.target.value }))}
              />
            </div>
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)}>
            Đóng
          </Button>
          <Button disabled={!valid || create.isPending} onClick={() => create.mutate()}>
            {create.isPending ? "Đang lưu…" : "Thêm công thức"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
