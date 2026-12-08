import { useMemo, useState, type ReactNode } from "react"
import { useQuery } from "@tanstack/react-query"
import {
  ArrowRight,
  BookOpen,
  Copy,
  KeyRound,
  MoreHorizontal,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
  UserCog,
} from "lucide-react"
import { toast } from "sonner"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ScrollArea } from "@/components/ui/scroll-area"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PageHeader } from "@/components/common/page-header"
import { DataTable } from "@/components/common/data-table"
import { useAction } from "@/hooks/use-action"
import { ROLE_LABEL } from "@/lib/labels"
import { ds } from "@/lib/data-source"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { date, dateTime, initials, money, n, nc } from "@/lib/format"
import { atLeast, useAuth } from "@/stores/auth"
import type { Employee, Role, Team } from "@/types"

const ROLES: Role[] = ["admin", "manager", "leader", "employee", "writer"]
const POSITIONS = ["Leader", "Phó Lead", "Phó Leader", "Nhân viên", "Writer"]

/* F-03-07 — thong tin ca nhan sua duoc trong form, hien trong modal ho so. */
const PROFILE_FIELDS = [
  { key: "phone", label: "Số điện thoại" },
  { key: "birth_date", label: "Ngày sinh" },
  { key: "hometown", label: "Quê quán" },
  { key: "telegram", label: "Telegram" },
  { key: "school", label: "Trường" },
  { key: "major", label: "Ngành" },
  { key: "note", label: "Ghi chú" },
] as const
type ProfileKey = (typeof PROFILE_FIELDS)[number]["key"]
const EMPTY_PROFILE = Object.fromEntries(PROFILE_FIELDS.map((f) => [f.key, ""])) as Record<
  ProfileKey,
  string
>

/** F-03-08 — field trong hien chu xam thay vi o rong. */
function Empty({ text = "Chưa cập nhật" }: { text?: string }) {
  return <span className="text-muted-foreground italic">{text}</span>
}

function ProfileDialog({ employee, onClose }: { employee: Employee | null; onClose: () => void }) {
  const detail = useQuery({
    queryKey: qk.employee(employee?.id ?? 0),
    queryFn: () => ds.employee(employee!.id),
    enabled: Boolean(employee),
  })
  const d = (detail.data ?? {}) as Record<string, unknown>
  const str = (k: string) => {
    const v = d[k]
    return v == null || v === "" ? <Empty /> : String(v)
  }
  const num = (k: string, fmt: (v: number) => string = n) => {
    const v = d[k]
    return v == null || v === 0 ? <Empty text="Chưa thiết lập" /> : fmt(Number(v))
  }
  const rows: [string, ReactNode][] = [
    ["Mã nhân viên", str("employee_code")],
    ["Email", str("email")],
    ["Quyền", employee ? ROLE_LABEL[employee.role] : null],
    ["Chức danh", str("position")],
    ["Team", str("team_name")],
    ["Số điện thoại", str("phone")],
    ["Ngày sinh", d.birth_date ? date(String(d.birth_date)) : <Empty />],
    ["Ngày vào làm", d.joined_at ? date(String(d.joined_at)) : <Empty />],
    ["Quê quán", str("hometown")],
    ["Trường", str("school")],
    ["Ngành", str("major")],
    ["Telegram", str("telegram")],
    ["Lương hợp đồng", num("contract_base_salary", money)],
    ["Phụ cấp chức danh", num("position_allowance", money)],
    ["Hệ số VNĐ/session", d.traffic_coefficient == null ? <Empty text="Dùng hệ số chung" /> : n(Number(d.traffic_coefficient))],
    ["Chỉ tiêu traffic/tháng", num("monthly_traffic_target")],
    ["Phép năm", d.annual_leave_quota == null ? <Empty text="Theo cấu hình chung" /> : n(Number(d.annual_leave_quota))],
    ["Quota giải trình/tháng", d.explanation_quota == null ? <Empty text="Theo cấu hình chung" /> : n(Number(d.explanation_quota))],
    ["Đăng nhập gần nhất", d.last_login_at ? dateTime(String(d.last_login_at)) : <Empty text="Chưa đăng nhập" />],
  ]
  return (
    <Dialog open={Boolean(employee)} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>Hồ sơ — {employee?.full_name}</DialogTitle>
          <DialogDescription>
            {employee?.is_active ? "Đang làm" : "Đã nghỉ"}
          </DialogDescription>
        </DialogHeader>
        {detail.isLoading ? (
          <p className="text-muted-foreground text-sm">Đang tải…</p>
        ) : detail.isError ? (
          <p className="text-destructive text-sm">Không tải được hồ sơ.</p>
        ) : (
          <>
            <dl className="grid grid-cols-[10rem_1fr] gap-x-4 gap-y-2 text-sm">
              {rows.map(([label, value]) => (
                <div key={label} className="contents">
                  <dt className="text-muted-foreground">{label}</dt>
                  <dd className="min-w-0 break-words">{value}</dd>
                </div>
              ))}
            </dl>
            <div className="grid gap-1 text-sm">
              <p className="text-muted-foreground">Ghi chú</p>
              <p className="whitespace-pre-wrap">{str("note")}</p>
            </div>
          </>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Đóng
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function EmployeeFormDialog({
  employee,
  open,
  onClose,
}: {
  employee: Employee | null
  open: boolean
  onClose: () => void
}) {
  const editing = Boolean(employee)
  const detail = useQuery({
    queryKey: qk.employee(employee?.id ?? 0),
    queryFn: () => ds.employee(employee!.id),
    enabled: editing && open,
  })
  const d = (detail.data ?? {}) as Record<string, unknown>

  const [fullName, setFullName] = useState(employee?.full_name ?? "")
  const [email, setEmail] = useState(employee?.email ?? "")
  const [password, setPassword] = useState("")
  const [role, setRole] = useState<string>(employee?.role ?? "employee")
  const [position, setPosition] = useState<string>(employee?.position ?? "Nhân viên")
  const [teamId, setTeamId] = useState(employee?.team_id ? String(employee.team_id) : "")
  const [code, setCode] = useState(employee?.employee_code ?? "")
  const [salary, setSalary] = useState("")
  const [coef, setCoef] = useState("")
  const [target, setTarget] = useState("")
  const [profile, setProfile] = useState<Record<ProfileKey, string>>(EMPTY_PROFILE)
  const setField = (k: ProfileKey, v: string) => setProfile((p) => ({ ...p, [k]: v }))

  const teams = useQuery({ queryKey: qk.teams, queryFn: ds.teams })

  // Nap luong/he so khi fetch xong ho so chi tiet.
  const loaded = editing && detail.data
  if (loaded && salary === "" && d.contract_base_salary !== undefined) {
    setSalary(String(d.contract_base_salary ?? 0))
    setCoef(d.traffic_coefficient ? String(d.traffic_coefficient) : "")
    setTarget(String(d.monthly_traffic_target ?? 0))
    setProfile(
      Object.fromEntries(
        PROFILE_FIELDS.map((f) => [f.key, d[f.key] == null ? "" : String(d[f.key])]),
      ) as Record<ProfileKey, string>,
    )
  }

  const save = useAction({
    run: () => {
      const body: Record<string, unknown> = {
        full_name: fullName,
        email,
        role,
        position,
        team_id: teamId ? Number(teamId) : null,
        employee_code: code || null,
        contract_base_salary: Number(salary) || 0,
        traffic_coefficient: coef ? Number(coef) : null,
        monthly_traffic_target: Number(target) || 0,
        ...Object.fromEntries(PROFILE_FIELDS.map((f) => [f.key, profile[f.key].trim() || null])),
      }
      if (editing) {
        if (password) body.new_password = password
        return ds.updateEmployee(employee!.id, body)
      }
      return ds.createEmployee({ ...body, password })
    },
    success: editing ? "Đã lưu nhân sự." : "Đã tạo tài khoản.",
    invalidate: [qk.employees(), qk.teams],
    onDone: onClose,
  })

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{editing ? `Sửa ${employee!.full_name}` : "Tạo tài khoản nhân sự"}</DialogTitle>
          <DialogDescription>
            Hệ thống không có tự đăng ký và không có quên mật khẩu — tài khoản chỉ được admin tạo ở
            đây, nên mỗi tài khoản luôn có người chịu trách nhiệm.
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="efull">Họ tên</Label>
            <Input id="efull" value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="eemail">Email</Label>
              <Input
                id="eemail"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="ecode">Mã nhân viên</Label>
              <Input
                id="ecode"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                placeholder="NV001"
              />
            </div>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="epass">
              {editing ? "Mật khẩu mới (để trống = giữ nguyên)" : "Mật khẩu"}
            </Label>
            <Input
              id="epass"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="new-password"
            />
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="erole">Role</Label>
              <Select value={role} onValueChange={setRole}>
                <SelectTrigger id="erole">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {ROLES.map((r) => (
                    <SelectItem key={r} value={r}>
                      {ROLE_LABEL[r]}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-2">
              <Label htmlFor="epos">Chức danh</Label>
              <Select value={position} onValueChange={setPosition}>
                <SelectTrigger id="epos">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {POSITIONS.map((p) => (
                    <SelectItem key={p} value={p}>
                      {p}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-2">
              <Label htmlFor="eteam">Team</Label>
              <Select value={teamId} onValueChange={setTeamId}>
                <SelectTrigger id="eteam">
                  <SelectValue placeholder="—" />
                </SelectTrigger>
                <SelectContent>
                  {(teams.data ?? []).map((t) => (
                    <SelectItem key={t.id} value={String(t.id)}>
                      {t.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
          <p className="text-muted-foreground text-xs">
            Role <strong>employee</strong> + chức danh <strong>Leader / Phó Lead / Phó Leader</strong>{" "}
            được nâng quyền thành leader ở cả frontend và backend.
          </p>

          <div className="grid grid-cols-3 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="esal">Lương hợp đồng</Label>
              <Input
                id="esal"
                type="number"
                value={salary}
                onChange={(e) => setSalary(e.target.value)}
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="ecoef">Hệ số VNĐ/session</Label>
              <Input
                id="ecoef"
                type="number"
                value={coef}
                onChange={(e) => setCoef(e.target.value)}
                placeholder="dùng hệ số chung"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="etar">Chỉ tiêu traffic/tháng</Label>
              <Input
                id="etar"
                type="number"
                value={target}
                onChange={(e) => setTarget(e.target.value)}
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            {PROFILE_FIELDS.map((f) => (
              <div key={f.key} className={f.key === "note" ? "col-span-2 grid gap-2" : "grid gap-2"}>
                <Label htmlFor={`ep-${f.key}`}>{f.label}</Label>
                {f.key === "note" ? (
                  <Textarea
                    id={`ep-${f.key}`}
                    rows={2}
                    value={profile[f.key]}
                    onChange={(e) => setField(f.key, e.target.value)}
                  />
                ) : (
                  <Input
                    id={`ep-${f.key}`}
                    type={f.key === "birth_date" ? "date" : "text"}
                    value={profile[f.key]}
                    onChange={(e) => setField(f.key, e.target.value)}
                  />
                )}
              </div>
            ))}
          </div>

          <p className="text-muted-foreground text-xs">
            Bảng lương CHỈ ĐỌC lương hợp đồng, không bao giờ ghi đè. Chạy lại bảng lương không làm
            mất con số bạn set ở đây.
          </p>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button
            onClick={() => save.mutate()}
            disabled={!fullName || !email || (!editing && password.length < 8) || save.isPending}
          >
            {save.isPending ? "Đang lưu…" : editing ? "Lưu" : "Tạo tài khoản"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function AssignPagesDialog({
  employee,
  onClose,
}: {
  employee: Employee | null
  onClose: () => void
}) {
  const open = employee !== null
  const pages = useQuery({ queryKey: qk.fanpages(), queryFn: () => ds.fanpages(), enabled: open })
  const holdings = useQuery({
    queryKey: qk.holdings(employee?.id ?? 0),
    queryFn: () => ds.holdingsOf(employee!.id),
    enabled: open,
  })

  const [picked, setPicked] = useState<Record<number, number> | null>(null)
  const current = useMemo(
    () => Object.fromEntries((holdings.data ?? []).map((h) => [h.fanpage_id, h.daily_post_limit])),
    [holdings.data],
  )
  const state = picked ?? (current as Record<number, number>)

  const save = useAction({
    run: () =>
      ds.assignPages({
        user_id: employee!.id,
        fanpages: Object.entries(state).map(([id, limit]) => ({
          fanpage_id: Number(id),
          daily_post_limit: limit,
        })),
        replace: true,
      }),
    success: "Đã cập nhật phân quyền fanpage.",
    invalidate: [qk.fanpages(), qk.employees(), qk.holdings(employee?.id ?? 0)],
    onDone: () => {
      setPicked(null)
      onClose()
    },
  })

  const total = Object.values(state).reduce((a, b) => a + b, 0)

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) {
          setPicked(null)
          onClose()
        }
      }}
    >
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>Phân quyền fanpage — {employee?.full_name}</DialogTitle>
          <DialogDescription>
            Mỗi page có chỉ tiêu bài/ngày RIÊNG. Tổng chỉ tiêu của người này ={" "}
            <strong className="num">{total}</strong> bài/ngày — và "còn thiếu bao nhiêu bài" được
            tính từng page rồi mới cộng, không phải lấy tổng trừ tổng.
          </DialogDescription>
        </DialogHeader>

        <ScrollArea className="h-[22rem] rounded-md border">
          <ul className="divide-border divide-y">
            {(pages.data ?? []).map((p) => {
              const on = p.id in state
              return (
                <li key={p.id} className="flex items-center gap-3 px-3 py-2">
                  <Checkbox
                    checked={on}
                    onCheckedChange={(v) => {
                      const next = { ...state }
                      if (v) next[p.id] = 4
                      else delete next[p.id]
                      setPicked(next)
                    }}
                    aria-label={`Phân ${p.name}`}
                  />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">{p.name}</p>
                    <p className="text-muted-foreground truncate text-xs">
                      {p.page_id}
                      {p.assignee_name && p.assignee_id !== employee?.id
                        ? ` · đang do ${p.assignee_name} cầm`
                        : ""}
                    </p>
                  </div>
                  <Input
                    type="number"
                    min={1}
                    max={50}
                    className="w-20"
                    value={on ? state[p.id] : ""}
                    disabled={!on}
                    onChange={(e) => setPicked({ ...state, [p.id]: Number(e.target.value) || 1 })}
                    aria-label={`Chỉ tiêu bài/ngày của ${p.name}`}
                  />
                </li>
              )
            })}
          </ul>
        </ScrollArea>

        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => {
              setPicked(null)
              onClose()
            }}
          >
            Hủy
          </Button>
          <Button onClick={() => save.mutate()} disabled={save.isPending}>
            {save.isPending ? "Đang lưu…" : `Lưu (${Object.keys(state).length} page)`}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function ApiKeysTab() {
  const keys = useQuery({ queryKey: qk.apiKeys, queryFn: ds.apiKeys })
  const [newKey, setNewKey] = useState<string | null>(null)
  const [name, setName] = useState("")

  const create = useAction({
    run: () => ds.createApiKey({ name: name || "Key không tên" }),
    success: "Đã cấp API key. Lưu lại ngay — không xem lại được.",
    invalidate: [qk.apiKeys],
    onDone: (r) => {
      setNewKey(String((r as Record<string, unknown>).key))
      setName("")
    },
  })
  const rotate = useAction({
    run: (id: number) => ds.rotateApiKey(id),
    success: "Đã cấp lại key. Key cũ mất hiệu lực ngay.",
    invalidate: [qk.apiKeys],
    onDone: (r) => setNewKey(String((r as Record<string, unknown>).key)),
  })
  const revoke = useAction({
    run: (id: number) => ds.revokeApiKey(id),
    success: "Đã thu hồi key.",
    invalidate: [qk.apiKeys],
  })

  return (
    <div className="space-y-4">
      {newKey ? (
        <Card className="border-good/40">
          <CardHeader>
            <CardTitle className="text-base">Key mới — chỉ hiện một lần</CardTitle>
            <CardDescription>
              Hệ thống chỉ lưu bản hash, nên không có cách xem lại. Copy ngay bây giờ.
            </CardDescription>
          </CardHeader>
          <CardHeader className="flex-row items-center gap-2 pt-0">
            <code className="bg-muted min-w-0 flex-1 truncate rounded px-2 py-1.5 text-xs">
              {newKey}
            </code>
            <Button
              size="sm"
              variant="outline"
              onClick={async () => {
                await navigator.clipboard.writeText(newKey)
                toast.success("Đã copy API key.")
              }}
            >
              <Copy className="size-3.5" /> Copy
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setNewKey(null)}>
              Đã lưu
            </Button>
          </CardHeader>
        </Card>
      ) : null}

      <div className="flex flex-wrap items-end gap-2">
        <div className="grid gap-1.5">
          <Label htmlFor="kname">Tên key</Label>
          <Input
            id="kname"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Máy chấm công tầng 3"
            className="w-64"
          />
        </div>
        <Button size="sm" onClick={() => create.mutate()} disabled={create.isPending}>
          <KeyRound className="size-4" /> Cấp key
        </Button>
      </div>

      <DataTable
        data={(keys.data ?? []) as Record<string, unknown>[]}
        columns={
          [
            {
              accessorKey: "name",
              header: "Tên",
              meta: { label: "Tên" },
              cell: ({ row }) => <span className="font-medium">{String(row.original.name)}</span>,
            },
            {
              accessorKey: "prefix",
              header: "Nhận dạng",
              meta: { label: "Nhận dạng" },
              cell: ({ row }) => (
                <code className="text-xs">{String(row.original.prefix)}…</code>
              ),
            },
            {
              accessorKey: "is_active",
              header: "Hiệu lực",
              meta: { label: "Hiệu lực" },
              cell: ({ row }) => (
                <Badge variant="outline" className="font-normal">
                  {row.original.is_active ? "còn" : "đã thu hồi"}
                </Badge>
              ),
            },
            {
              accessorKey: "last_used_at",
              header: "Dùng lần cuối",
              meta: { label: "Dùng lần cuối" },
              cell: ({ row }) =>
                row.original.last_used_at ? (
                  <span className="text-muted-foreground text-xs">
                    {date(String(row.original.last_used_at))}
                  </span>
                ) : (
                  <span className="text-muted-foreground text-xs">chưa dùng</span>
                ),
            },
            {
              id: "actions",
              header: "",
              meta: { label: "Thao tác", align: "right" },
              enableSorting: false,
              cell: ({ row }) => (
                <div className="flex justify-end gap-1">
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      if (window.confirm("Cấp lại key? Key hiện tại sẽ mất hiệu lực ngay.")) {
                        rotate.mutate(Number(row.original.id))
                      }
                    }}
                  >
                    <RefreshCw className="size-3.5" /> Cấp lại
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="text-critical hover:text-critical"
                    onClick={() => revoke.mutate(Number(row.original.id))}
                  >
                    <Trash2 className="size-3.5" />
                    <span className="sr-only">Thu hồi</span>
                  </Button>
                </div>
              ),
            },
          ] as DtColumn<Record<string, unknown>>[]
        }
        loading={keys.isLoading}
        pageSize={10}
        emptyTitle="Chưa cấp API key nào"
        emptyDescription="Key dùng cho máy chấm công, tool ngoài và cron ngoài gọi vào hệ thống."
      />
    </div>
  )
}

/* F-03-16 — sua ten / leader; F-03-17 — gan nhan su vao team (RequireManager).
   Khong co "xoa khoi team": nguoi nao cung thuoc mot team, nen chuyen di la gan
   vao team khac. */
function TeamDialog({
  team,
  employees,
  onClose,
}: {
  team: Team
  employees: Employee[]
  onClose: () => void
}) {
  const [name, setName] = useState(team.name)
  const [leaderId, setLeaderId] = useState(team.leader_id ? String(team.leader_id) : "none")
  const [pick, setPick] = useState("")
  const members = employees.filter((e) => e.team_id === team.id)
  const others = employees.filter((e) => e.team_id !== team.id)

  const save = useAction({
    run: () =>
      ds.updateTeam(team.id, {
        name: name.trim(),
        leader_id: leaderId === "none" ? null : Number(leaderId),
      }),
    success: "Đã lưu team.",
    invalidate: [qk.teams, qk.employees()],
    onDone: onClose,
  })
  const add = useAction({
    run: (userId: number) => ds.addMember(team.id, userId),
    success: (r) => String((r as Record<string, unknown>).message ?? "Đã thêm vào team."),
    invalidate: [qk.teams, qk.employees()],
    onDone: () => setPick(""),
  })

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Sửa team</DialogTitle>
          <DialogDescription>Đổi tên, leader và thành viên của {team.name}.</DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="tname">Tên team</Label>
            <Input id="tname" value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="grid gap-2">
            <Label>Leader</Label>
            <Select value={leaderId} onValueChange={setLeaderId}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent className="max-h-72">
                <SelectItem value="none">Chưa có leader</SelectItem>
                {employees.map((e) => (
                  <SelectItem key={e.id} value={String(e.id)}>
                    {e.full_name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-2">
            <Label>Thành viên ({members.length})</Label>
            <ul className="max-h-40 overflow-y-auto rounded-md border text-sm">
              {members.map((m) => (
                <li key={m.id} className="border-b px-3 py-1.5 last:border-b-0">
                  {m.full_name}
                </li>
              ))}
              {!members.length ? (
                <li className="text-muted-foreground px-3 py-2">Chưa có thành viên.</li>
              ) : null}
            </ul>
            <div className="flex gap-2">
              <Select value={pick} onValueChange={setPick}>
                <SelectTrigger className="flex-1">
                  <SelectValue placeholder="Chọn nhân sự để chuyển vào team…" />
                </SelectTrigger>
                <SelectContent className="max-h-72">
                  {others.map((e) => (
                    <SelectItem key={e.id} value={String(e.id)}>
                      {e.full_name}
                      {e.team_name ? ` (đang ở ${e.team_name})` : ""}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Button
                variant="outline"
                disabled={!pick || add.isPending}
                onClick={() => add.mutate(Number(pick))}
              >
                <Plus className="size-4" /> Thêm
              </Button>
            </div>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Đóng
          </Button>
          <Button disabled={!name.trim() || save.isPending} onClick={() => save.mutate()}>
            {save.isPending ? "Đang lưu…" : "Lưu"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/* F-03-15 — tai lieu ket noi cho he thong ngoai: modal, tab cURL / Python.
   Manager mo duoc (endpoint RequireManager); cap key van chi admin. */
function IntegrationDocsDialog() {
  const [open, setOpen] = useState(false)
  const docs = useQuery({
    queryKey: qk.integrationDocs,
    queryFn: ds.integrationDocs,
    enabled: open,
  })
  const examples = (docs.data?.examples ?? []) as Record<string, string>[]
  const copy = async (text: string) => {
    await navigator.clipboard.writeText(text)
    toast.success("Đã copy.")
  }
  const block = (code: string) => (
    <div className="relative">
      <pre className="bg-muted scroll-thin overflow-x-auto rounded p-2 pr-10 text-[11px]">{code}</pre>
      <Button
        size="icon"
        variant="ghost"
        className="absolute top-1 right-1 size-6"
        onClick={() => copy(code)}
        aria-label="Copy"
      >
        <Copy className="size-3" />
      </Button>
    </div>
  )

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <Button variant="outline" onClick={() => setOpen(true)}>
        <BookOpen className="size-4" /> Tài liệu API
      </Button>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>Tài liệu kết nối cho hệ thống ngoài</DialogTitle>
          <DialogDescription>
            {String(docs.data?.auth ?? "Gửi header X-API-Key: <key>.")} Địa chỉ gốc:{" "}
            <code className="text-xs">{String(docs.data?.base_url ?? "…")}</code>
          </DialogDescription>
        </DialogHeader>
        <Tabs defaultValue="curl">
          <TabsList>
            <TabsTrigger value="curl">cURL</TabsTrigger>
            <TabsTrigger value="python">Python</TabsTrigger>
          </TabsList>
          {(["curl", "python"] as const).map((lang) => (
            <TabsContent key={lang} value={lang} className="mt-3 space-y-4">
              {examples.map((ex) => (
                <div key={ex.name} className="space-y-1.5">
                  <p className="text-sm font-medium">{ex.name}</p>
                  {block(ex[lang])}
                </div>
              ))}
            </TabsContent>
          ))}
        </Tabs>
      </DialogContent>
    </Dialog>
  )
}

export default function EmployeesPage() {
  const me = useAuth((s) => s.user)
  const isAdmin = atLeast(me, "admin")
  const canAssign = atLeast(me, "leader")
  const canView = atLeast(me, "manager")
  const [viewing, setViewing] = useState<Employee | null>(null)

  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<Employee | null>(null)
  const [assigning, setAssigning] = useState<Employee | null>(null)
  const [teamName, setTeamName] = useState("")

  const employees = useQuery({ queryKey: qk.employees(), queryFn: () => ds.employees() })
  const teams = useQuery({ queryKey: qk.teams, queryFn: ds.teams })

  const toggleReview = useAction({
    run: (id: number) => ds.toggleReview(id),
    success: (r) => String((r as Record<string, unknown>).message ?? "Đã đổi."),
    invalidate: [qk.employees()],
  })
  const deactivate = useAction({
    run: (id: number) => ds.deactivateEmployee(id),
    success: (r) => String((r as Record<string, unknown>).message ?? "Đã vô hiệu hóa."),
    invalidate: [qk.employees(), qk.fanpages()],
  })
  const createTeam = useAction({
    run: () => ds.createTeam({ name: teamName }),
    success: "Đã tạo team.",
    invalidate: [qk.teams],
    onDone: () => setTeamName(""),
  })
  const [editingTeam, setEditingTeam] = useState<Team | null>(null)
  const deleteTeam = useAction({
    run: (id: number) => ds.deleteTeam(id),
    success: "Đã xóa team. Nhân sự vẫn giữ nguyên.",
    invalidate: [qk.teams, qk.employees()],
  })

  const empColumns: DtColumn<Employee>[] = useMemo(
    () => [
      {
        accessorKey: "full_name",
        header: "Nhân sự",
        meta: { label: "Nhân sự" },
        enableHiding: false,
        cell: ({ row }) => (
          <div className="flex min-w-0 items-center gap-2.5">
            <Avatar className="size-7 rounded-md">
              <AvatarFallback className="rounded-md text-[10px]">
                {initials(row.original.full_name)}
              </AvatarFallback>
            </Avatar>
            <div className="min-w-0">
              {canView ? (
                <button
                  type="button"
                  className="block max-w-full truncate text-left font-medium hover:underline"
                  onClick={() => setViewing(row.original)}
                >
                  {row.original.full_name}
                </button>
              ) : (
                <p className="truncate font-medium">{row.original.full_name}</p>
              )}
              <p className="text-muted-foreground truncate text-xs">
                {row.original.employee_code ? `${row.original.employee_code} · ` : ""}
                {row.original.email}
              </p>
            </div>
          </div>
        ),
      },
      {
        accessorKey: "role",
        header: "Quyền",
        meta: { label: "Quyền", width: "13rem" },
        cell: ({ row }) => {
          const roleLabel = ROLE_LABEL[row.original.role]
          const pos = row.original.position
          /* Chuc danh chi dang hien khi no NOI THEM dieu gi. "Writer / Writer"
             la mot badge thua va trong nhu loi; con "Nhan vien -> Leader" moi
             la thong tin that: nguoi nay duoc nang quyen theo chuc danh. */
          const promoted = pos && pos !== roleLabel && pos !== "Nhân viên"
          return (
            <div className="flex items-center gap-1 whitespace-nowrap">
              <Badge variant="secondary">{roleLabel}</Badge>
              {promoted ? (
                <>
                  <ArrowRight className="text-muted-foreground size-3" aria-hidden />
                  <Badge variant="outline" className="font-normal">
                    {pos}
                  </Badge>
                </>
              ) : null}
            </div>
          )
        },
      },
      { accessorKey: "team_name", header: "Team", meta: { label: "Team" } },
      {
        accessorKey: "requires_review",
        header: "Kiểm duyệt",
        meta: { label: "Kiểm duyệt" },
        cell: ({ row }) =>
          isAdmin ? (
            <Switch
              checked={row.original.requires_review}
              onCheckedChange={() => toggleReview.mutate(row.original.id)}
              aria-label={`Yêu cầu duyệt bài của ${row.original.full_name}`}
            />
          ) : (
            <span className="text-muted-foreground text-xs">
              {row.original.requires_review ? "cần duyệt" : "bỏ qua duyệt"}
            </span>
          ),
      },
      {
        accessorKey: "pages_count",
        header: "Page",
        meta: { label: "Page", align: "right" },
        cell: ({ row }) => n(row.original.pages_count),
      },
      {
        accessorKey: "posts_this_month",
        header: "Bài tháng này",
        meta: { label: "Bài tháng này", align: "right" },
        cell: ({ row }) => n(row.original.posts_this_month),
      },
      {
        accessorKey: "traffic_this_month",
        header: "Traffic",
        meta: { label: "Traffic", align: "right" },
        cell: ({ row }) => nc(row.original.traffic_this_month),
      },
      {
        accessorKey: "is_active",
        header: "Tình trạng",
        meta: { label: "Tình trạng" },
        cell: ({ row }) =>
          row.original.is_active ? (
            <Badge
              variant="outline"
              className="border-good/35 text-good-fg bg-good/10 dark:text-good"
            >
              Đang làm
            </Badge>
          ) : (
            <Badge variant="outline" className="text-muted-foreground font-normal">
              Đã nghỉ
            </Badge>
          ),
      },
      {
        accessorKey: "joined_at",
        header: "Vào từ",
        meta: { label: "Vào từ" },
        sortFn: "datetime",
        cell: ({ row }) => date(row.original.joined_at),
      },
      {
        id: "actions",
        header: "",
        meta: { label: "Thao tác", align: "right" },
        enableSorting: false,
        enableHiding: false,
        cell: ({ row }) => (
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                className="size-7"
                aria-label={`Thao tác với ${row.original.full_name}`}
              >
                <MoreHorizontal className="size-4" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-52">
              {canView ? (
                <DropdownMenuItem onClick={() => setViewing(row.original)}>
                  Xem hồ sơ
                </DropdownMenuItem>
              ) : null}
              {canAssign ? (
                <DropdownMenuItem onClick={() => setAssigning(row.original)}>
                  <UserCog className="size-4" /> Phân quyền fanpage
                </DropdownMenuItem>
              ) : null}
              {isAdmin ? (
                <>
                  <DropdownMenuItem
                    onClick={() => {
                      setEditing(row.original)
                      setFormOpen(true)
                    }}
                  >
                    Sửa hồ sơ
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem
                    variant="destructive"
                    onClick={() => {
                      if (
                        window.confirm(
                          `Vô hiệu hóa ${row.original.full_name}? Các fanpage đang cầm sẽ được gỡ.`,
                        )
                      ) {
                        deactivate.mutate(row.original.id)
                      }
                    }}
                  >
                    Vô hiệu hóa
                  </DropdownMenuItem>
                </>
              ) : null}
            </DropdownMenuContent>
          </DropdownMenu>
        ),
      },
    ],
    [canAssign, canView, deactivate, isAdmin, toggleReview],
  )

  const teamColumns: DtColumn<Team>[] = useMemo(
    () => [
      { accessorKey: "name", header: "Team", meta: { label: "Team" }, enableHiding: false },
      { accessorKey: "leader_name", header: "Leader", meta: { label: "Leader" } },
      {
        accessorKey: "members_count",
        header: "Thành viên",
        meta: { label: "Thành viên", align: "right" },
        cell: ({ row }) => n(row.original.members_count),
      },
      {
        accessorKey: "pages_count",
        header: "Page",
        meta: { label: "Page", align: "right" },
        cell: ({ row }) => n(row.original.pages_count),
      },
      {
        accessorKey: "traffic_this_month",
        header: "Traffic tháng này",
        meta: { label: "Traffic tháng này", align: "right" },
        cell: ({ row }) => nc(row.original.traffic_this_month),
      },
      {
        id: "actions",
        header: "",
        meta: { label: "Thao tác", align: "right" },
        enableSorting: false,
        cell: ({ row }) =>
          atLeast(me, "manager") ? (
            <div className="flex justify-end gap-1">
              <Button
                size="sm"
                variant="ghost"
                onClick={() => setEditingTeam(row.original)}
                aria-label={`Sửa team ${row.original.name}`}
              >
                <Pencil className="size-3.5" />
              </Button>
              <Button
                size="sm"
                variant="ghost"
                className="text-critical hover:text-critical"
                onClick={() => {
                  if (window.confirm(`Xóa team ${row.original.name}?`)) {
                    deleteTeam.mutate(row.original.id)
                  }
                }}
              >
                <Trash2 className="size-3.5" />
                <span className="sr-only">Xóa</span>
              </Button>
            </div>
          ) : null,
      },
    ],
    [deleteTeam, me],
  )

  return (
    <>
      <PageHeader
        title="Nhân viên & Teams"
        description="Quyền hiệu dụng tính từ role cộng với chức danh: Leader / Phó Lead được nâng quyền tự động, ở cả frontend và backend."
        feature="F-03"
        actions={
          <>
            {canView ? <IntegrationDocsDialog /> : null}
            {isAdmin ? (
              <Button
                onClick={() => {
                  setEditing(null)
                  setFormOpen(true)
                }}
              >
                <Plus className="size-4" /> Thêm nhân sự
              </Button>
            ) : null}
          </>
        }
      />

      <Tabs defaultValue="employees">
        <TabsList className="mb-4">
          <TabsTrigger value="employees" className="gap-1.5">
            Nhân sự
            <span className="text-muted-foreground num text-xs">{employees.data?.length ?? 0}</span>
          </TabsTrigger>
          <TabsTrigger value="teams" className="gap-1.5">
            Teams
            <span className="text-muted-foreground num text-xs">{teams.data?.length ?? 0}</span>
          </TabsTrigger>
          {isAdmin ? <TabsTrigger value="keys">API Key</TabsTrigger> : null}
        </TabsList>

        <TabsContent value="employees">
          <DataTable
            data={employees.data ?? []}
            columns={empColumns}
            loading={employees.isLoading}
            searchPlaceholder="Tìm tên, email hoặc mã NV…"
          />
        </TabsContent>

        <TabsContent value="teams">
          <DataTable
            data={teams.data ?? []}
            columns={teamColumns}
            loading={teams.isLoading}
            searchPlaceholder="Tìm team…"
            pageSize={10}
            actions={
              atLeast(me, "manager") ? (
                <div className="flex items-end gap-2">
                  <Input
                    value={teamName}
                    onChange={(e) => setTeamName(e.target.value)}
                    placeholder="Tên team mới"
                    className="w-44"
                    aria-label="Tên team mới"
                  />
                  <Button
                    onClick={() => createTeam.mutate()}
                    disabled={!teamName.trim() || createTeam.isPending}
                  >
                    <Plus className="size-4" /> Tạo
                  </Button>
                </div>
              ) : null
            }
          />
        </TabsContent>

        {isAdmin ? (
          <TabsContent value="keys">
            <ApiKeysTab />
          </TabsContent>
        ) : null}
      </Tabs>

      <EmployeeFormDialog
        key={editing?.id ?? "new"}
        employee={editing}
        open={formOpen}
        onClose={() => {
          setFormOpen(false)
          setEditing(null)
        }}
      />
      <AssignPagesDialog employee={assigning} onClose={() => setAssigning(null)} />
      <ProfileDialog employee={viewing} onClose={() => setViewing(null)} />
      {editingTeam ? (
        <TeamDialog
          key={editingTeam.id}
          team={editingTeam}
          employees={(employees.data ?? []).filter((e) => e.is_active)}
          onClose={() => setEditingTeam(null)}
        />
      ) : null}
    </>
  )
}
