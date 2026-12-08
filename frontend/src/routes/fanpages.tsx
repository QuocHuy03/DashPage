import { useMemo, useState } from "react"
import { useSearchParams } from "react-router"
import { useQuery } from "@tanstack/react-query"
import {
  BarChart3,
  Download,
  ExternalLink,
  KeyRound,
  Lock,
  LockOpen,
  MoreHorizontal,
  Plus,
  RefreshCw,
  SendHorizontal,
  UserPlus,
} from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { PageHeader } from "@/components/common/page-header"
import { DataTable } from "@/components/common/data-table"
import { StatCard } from "@/components/common/stat-card"
import { StatGrid } from "@/components/common/stat-grid"
import { ClaimBadge, PageStatusBadge, TokenBadge } from "@/components/common/status-badge"
import { useAction } from "@/hooks/use-action"
import { ENGAGEMENT_LABEL, PAGE_STATUS_LABEL, TOKEN_LABEL } from "@/lib/labels"
import { ds } from "@/lib/data-source"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { delta, n, nc, relative } from "@/lib/format"
import { cn } from "@/lib/utils"
import { atLeast, useAuth } from "@/stores/auth"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { HoldingHistoryTab } from "@/components/fanpages/holding-history-tab"
import { BulkAssignDialog } from "@/components/fanpages/bulk-assign-dialog"
import { PageStatsDialog } from "@/components/fanpages/page-stats-dialog"
import { PageTrafficTab } from "@/components/fanpages/page-traffic-tab"
import { LimitRequestDialog, RequestsTab } from "@/components/fanpages/requests-tab"
import { SuspendedTab } from "@/components/fanpages/suspended-tab"
import type { EngagementStatus, Fanpage, PageStatus, TokenHealth } from "@/types"

function PostProgress({ row }: { row: Fanpage }) {
  const missing = Math.max(0, row.target_this_month - row.posts_this_month)
  const ratio = row.target_this_month ? row.posts_this_month / row.target_this_month : 0
  return (
    <div className="flex items-center justify-end gap-2">
      <span className="num text-sm">
        {n(row.posts_this_month)}
        <span className="text-muted-foreground">/{n(row.target_this_month)}</span>
      </span>
      {/* F-02-03 — thieu bao nhieu bai tinh TUNG PAGE, khong tinh theo tong */}
      {missing > 0 ? (
        <Badge
          variant="outline"
          className={cn(
            "num shrink-0 px-1.5 font-normal",
            ratio < 0.5
              ? "border-critical/40 text-critical bg-critical/10"
              : "border-warning/40 bg-warning/15",
          )}
        >
          thiếu {missing}
        </Badge>
      ) : null}
    </div>
  )
}

function FanpageFormDialog({
  page,
  open,
  onOpenChange,
  trigger,
}: {
  page?: Fanpage
  open?: boolean
  onOpenChange?: (open: boolean) => void
  trigger?: React.ReactNode
}) {
  const editing = Boolean(page)
  const [pageId, setPageId] = useState(page?.page_id ?? "")
  const [name, setName] = useState(page?.name ?? "")
  const [category, setCategory] = useState(page?.category ?? "")
  const [status, setStatus] = useState<string>(page?.status ?? "active")
  const [websiteId, setWebsiteId] = useState(page?.website_id ? String(page.website_id) : "")
  const [target, setTarget] = useState(String(page?.target_this_month ?? 20))
  const [assigneeId, setAssigneeId] = useState(page?.assignee_id ? String(page.assignee_id) : "")
  const [dailyLimit, setDailyLimit] = useState(String(page?.daily_post_limit || 4))
  const [token, setToken] = useState("")

  const websites = useQuery({ queryKey: qk.websites, queryFn: ds.websites })
  const employees = useQuery({ queryKey: qk.employees(), queryFn: () => ds.employees() })

  const save = useAction({
    run: () =>
      editing
        ? ds.updateFanpage(page!.id, {
            name,
            category: category || null,
            status,
            website_id: websiteId ? Number(websiteId) : null,
            target_this_month: Number(target) || 20,
          })
        : ds.createFanpage({
            page_id: pageId,
            name,
            category: category || null,
            status,
            website_id: websiteId ? Number(websiteId) : null,
            target_this_month: Number(target) || 20,
            assignee_id: assigneeId ? Number(assigneeId) : null,
            daily_post_limit: Number(dailyLimit) || 4,
            token: token || null,
          }),
    success: editing ? "Đã lưu fanpage." : "Đã thêm fanpage.",
    invalidate: [qk.fanpages(), qk.queues, qk.tokens()],
    onDone: () => onOpenChange?.(false),
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      {trigger ? <DialogTrigger asChild>{trigger}</DialogTrigger> : null}
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{editing ? `Sửa ${page!.name}` : "Tích hợp fanpage mới"}</DialogTitle>
          <DialogDescription>
            {editing
              ? "Đổi người phụ trách ở menu thao tác của dòng, không đổi ở đây — việc đó cần ghi lại lịch sử cầm page."
              : "Gắn luôn người phụ trách và token để page chạy được ngay. Cả hai đều thêm sau được."}
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-4">
          {!editing ? (
            <div className="grid gap-2">
              <Label htmlFor="fpid">Facebook Page ID</Label>
              <Input
                id="fpid"
                value={pageId}
                onChange={(e) => setPageId(e.target.value)}
                placeholder="1000000000000"
              />
            </div>
          ) : null}

          <div className="grid gap-2">
            <Label htmlFor="fname">Tên page</Label>
            <Input id="fname" value={name} onChange={(e) => setName(e.target.value)} />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="fcat">Chủ đề</Label>
              <Input id="fcat" value={category} onChange={(e) => setCategory(e.target.value)} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="fstatus">Trạng thái</Label>
              <Select value={status} onValueChange={setStatus}>
                <SelectTrigger id="fstatus">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {(Object.keys(PAGE_STATUS_LABEL) as PageStatus[]).map((k) => (
                    <SelectItem key={k} value={k}>
                      {PAGE_STATUS_LABEL[k]}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="fsite">Website liên kết</Label>
              <Select value={websiteId} onValueChange={setWebsiteId}>
                <SelectTrigger id="fsite">
                  <SelectValue placeholder="Chưa gắn" />
                </SelectTrigger>
                <SelectContent className="max-h-72">
                  {(websites.data ?? []).map((w) => (
                    <SelectItem key={w.id} value={String(w.id)}>
                      {w.domain}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-2">
              <Label htmlFor="ftarget">Chỉ tiêu bài/tháng</Label>
              <Input
                id="ftarget"
                type="number"
                value={target}
                onChange={(e) => setTarget(e.target.value)}
              />
            </div>
          </div>

          {!editing ? (
            <>
              <div className="grid grid-cols-2 gap-3">
                <div className="grid gap-2">
                  <Label htmlFor="fassignee">Người phụ trách</Label>
                  <Select value={assigneeId} onValueChange={setAssigneeId}>
                    <SelectTrigger id="fassignee">
                      <SelectValue placeholder="Chưa phân" />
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
                <div className="grid gap-2">
                  <Label htmlFor="flimit">Chỉ tiêu bài/ngày</Label>
                  <Input
                    id="flimit"
                    type="number"
                    value={dailyLimit}
                    onChange={(e) => setDailyLimit(e.target.value)}
                  />
                </div>
              </div>
              <div className="grid gap-2">
                <Label htmlFor="ftoken">Page access token (tùy chọn)</Label>
                <Input
                  id="ftoken"
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  placeholder="EAAG…"
                  autoComplete="off"
                  spellCheck={false}
                />
                <p className="text-muted-foreground text-xs">
                  Token được mã hóa khi lưu; về sau chỉ thấy bản che.
                </p>
              </div>
            </>
          ) : null}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange?.(false)}>
            Hủy
          </Button>
          <Button
            onClick={() => save.mutate()}
            disabled={!name || (!editing && !pageId) || save.isPending}
          >
            {save.isPending ? "Đang lưu…" : editing ? "Lưu" : "Thêm fanpage"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function StatusRequestDialog({
  page,
  onClose,
}: {
  page: Fanpage | null
  onClose: () => void
}) {
  /* F-05-17 — prefill TRANG THAI HIEN TAI cua page, ca hai truc.
     Mac dinh cung "restricted" cho moi page nghia la nguoi dung phai tu nho
     page nay dang o trang thai nao; va vi dialog khong bi thao giua cac lan mo,
     lua chon cua page truoc con dinh lai o page sau. */
  const [status, setStatus] = useState<string>(page?.status ?? "restricted")
  const [engagement, setEngagement] = useState<string>(page?.engagement_status ?? "unknown")
  const [reason, setReason] = useState("")

  const send = useAction({
    run: () =>
      ds.createStatusRequest({
        fanpage_id: page!.id,
        requested_status: status,
        requested_engagement: engagement,
        reason,
      }),
    success: "Đã gửi yêu cầu, chờ leader duyệt.",
    invalidate: [qk.statusRequests(), qk.queues],
    onDone: onClose,
  })

  return (
    <Dialog open={page !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Xin đổi trạng thái — {page?.name}</DialogTitle>
          <DialogDescription>
            Xin <strong>Bị hạn chế</strong> (sự cố) luôn gửi được. Xin <strong>Tạm dừng</strong>{" "}
            (cất vào kho) bị chặn khi bạn là writer và chưa đăng đủ bài trong ngày — đó là cổng chặn
            cố ý, không phải lỗi.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="sreq">Trạng thái muốn đổi sang</Label>
            <Select value={status} onValueChange={setStatus}>
              <SelectTrigger id="sreq">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="restricted">Bị hạn chế — page gặp sự cố</SelectItem>
                <SelectItem value="paused">Tạm dừng — cất vào kho</SelectItem>
                <SelectItem value="active">Đang chạy — mở lại</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="sengage">Tình trạng tương tác</Label>
            <Select value={engagement} onValueChange={setEngagement}>
              <SelectTrigger id="sengage">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {(Object.keys(ENGAGEMENT_LABEL) as EngagementStatus[]).map((k) => (
                  <SelectItem key={k} value={k}>
                    {ENGAGEMENT_LABEL[k]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="grid gap-2">
            <Label htmlFor="sreason">Lý do</Label>
            <Textarea
              id="sreason"
              rows={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Mô tả chuyện gì đang xảy ra với page…"
            />
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button onClick={() => send.mutate()} disabled={send.isPending}>
            <SendHorizontal className="size-4" />
            {send.isPending ? "Đang gửi…" : "Gửi yêu cầu"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function exportCsv(rows: Fanpage[]) {
  const header = [
    "Page ID",
    "Tên",
    "Chủ đề",
    "Trạng thái",
    "Token",
    "Claim BM",
    "Phụ trách",
    "Team",
    "Followers",
    "Bài tháng",
    "Chỉ tiêu",
    "Lượt xem tháng",
    "Website",
  ]
  const body = rows.map((r) => [
    r.page_id,
    r.name,
    r.category ?? "",
    PAGE_STATUS_LABEL[r.status],
    TOKEN_LABEL[r.token_health],
    r.claim_status,
    r.assignee_name ?? "",
    r.team_name ?? "",
    r.followers,
    r.posts_this_month,
    r.target_this_month,
    r.views_this_month,
    r.website_domain ?? "",
  ])
  const csv = [header, ...body]
    .map((line) => line.map((c) => `"${String(c).replaceAll('"', '""')}"`).join(","))
    .join("\n")
  // BOM de Excel tren Windows khong hien tieng Viet thanh ky tu la.
  const blob = new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" })
  const url = URL.createObjectURL(blob)
  const a = document.createElement("a")
  a.href = url
  a.download = `fanpages-${new Date().toISOString().slice(0, 10)}.csv`
  a.click()
  URL.revokeObjectURL(url)
}

function FacetSelect({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: string
  options: string[]
  onChange: (v: string) => void
}) {
  if (options.length === 0) return null
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger className="w-[9.5rem]" aria-label={label}>
        <SelectValue placeholder={label} />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value="all">Mọi {label.toLowerCase()}</SelectItem>
        {options.map((o) => (
          <SelectItem key={o} value={o}>
            {o}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

export default /**
 * O loc dung chung cho ba chieu phan loai.
 *
 * Khong co gia tri nao thi KHONG hien o loc: mot o chi co moi muc "Tat ca" la
 * mot cai bay — nguoi dung mo ra, thay rong, va tuong he thong hong.
 */
function FanpagesPage() {
  const [params, setParams] = useSearchParams()
  const status = params.get("status") ?? "all"
  const token = params.get("token") ?? "all"
  const thieu = params.get("thieu") === "1"
  // F-05-02 — ba chieu con lai. Giu trong URL nhu hai cai kia, de gui duong dan
  // da loc cho dong nghiep thay vi mo ta bang loi "bam cai nay roi chon cai kia".
  const engagement = params.get("engagement") ?? "all"
  const niche = params.get("niche") ?? "all"
  const country = params.get("country") ?? "all"
  const language = params.get("language") ?? "all"

  const me = useAuth((s) => s.user)
  const canManage = atLeast(me, "manager")
  /* Ba man con lai deu goi endpoint RequireLeader. Khong an di thi nhan vien
     mo tab ra va an 403 — man mo duoc khong co nghia la goi duoc moi thu
     trong no. */
  const canSeeDeep = atLeast(me, "leader")
  const isAdmin = atLeast(me, "admin")
  const [limitOpen, setLimitOpen] = useState(false)

  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<Fanpage | null>(null)
  const [requesting, setRequesting] = useState<Fanpage | null>(null)
  const [viewing, setViewing] = useState<Fanpage | null>(null)
  const [bulkAssign, setBulkAssign] = useState<Fanpage[] | null>(null)

  const { data, isLoading } = useQuery({ queryKey: qk.fanpages(), queryFn: () => ds.fanpages() })

  const lock = useAction({
    run: (id: number) => ds.lockPage(id),
    success: "Đã khóa page cho bạn biên tập.",
    invalidate: [qk.fanpages(), qk.lockStatuses],
  })
  const unlock = useAction({
    run: (id: number) => ds.unlockPage(id),
    success: "Đã mở khóa.",
    invalidate: [qk.fanpages(), qk.lockStatuses],
  })
  const checkToken = useAction({
    run: (id: number) => ds.checkPageToken(id),
    success: (r) => `Kiểm ${r.checked ?? 0} token · tình trạng: ${r.health ?? "?"}`,
    invalidate: [qk.fanpages(), qk.tokens(), qk.queues],
  })
  const remove = useAction({
    run: (id: number) => ds.deleteFanpage(id),
    success: "Đã gỡ page khỏi hệ thống (dữ liệu vẫn giữ để đối chiếu lương).",
    invalidate: [qk.fanpages(), qk.queues],
  })
  /* Mot cuoc goi cho CA LO, khong phai N cuoc goi tu FE: backend bat loi tung
     page nen mot page hong khong lam hong nhung page con lai, va bao cao lai
     dung so da kiem. */
  const bulkCheck = useAction({
    run: (ids: number[]) => ds.bulkCheckToken(ids),
    success: (r) =>
      r.failed ? `Kiểm ${r.ok}/${r.total} page — ${r.failed} page lỗi.` : `Đã kiểm ${r.ok} page.`,
    invalidate: [qk.fanpages(), qk.tokens(), qk.queues],
  })
  const bulkSync = useAction({
    run: (ids: number[]) => ds.bulkSyncStatus(ids),
    success: (r) =>
      r.changed
        ? `Hỏi ${r.ok}/${r.total} page — ${r.changed} page đổi trạng thái.`
        : `Hỏi ${r.ok}/${r.total} page, không page nào đổi trạng thái.`,
    invalidate: [qk.fanpages(), qk.queues],
  })

  const syncStatus = useAction({
    run: (id: number) => ds.syncPageStatus(id),
    success: (r) => `Facebook báo: ${r.raw || "OK"} → ${r.status ?? "?"}`,
    invalidate: [qk.fanpages()],
  })

  const columns: DtColumn<Fanpage>[] = useMemo(
    () => [
      {
        id: "name",
        /* O tim loc theo GIA TRI accessor, khong theo chu da render. De
           accessorKey "name" thi o tim bo qua page_id — trong khi placeholder
           van moi nguoi go page ID vao, va go vao thi ra 0 dong. Ghep ca hai
           vao mot gia tri la o tim dung dung nhu no hua. */
        accessorFn: (r) => `${r.name} ${r.page_id}`,
        header: "Fanpage",
        sortFn: "text",
        meta: { label: "Fanpage", pin: "left" },
        enableHiding: false,
        cell: ({ row }) => (
          <div className="flex min-w-0 items-center gap-2">
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <span className="truncate font-medium">{row.original.name}</span>
                {row.original.locked_by ? (
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Lock className="text-warning size-3.5 shrink-0" />
                    </TooltipTrigger>
                    <TooltipContent>
                      {row.original.locked_by} đang biên tập · hết khoá{" "}
                      {relative(row.original.locked_until)}
                    </TooltipContent>
                  </Tooltip>
                ) : null}
              </div>
              <span className="text-muted-foreground num truncate text-xs">
                {row.original.page_id}
                {row.original.category ? ` · ${row.original.category}` : ""}
              </span>
            </div>
          </div>
        ),
      },
      {
        accessorKey: "status",
        header: "Trạng thái",
        meta: { label: "Trạng thái" },
        filterFn: "arrIncludesSome",
        cell: ({ row }) => <PageStatusBadge value={row.original.status} />,
      },
      {
        accessorKey: "token_health",
        header: "Token",
        meta: { label: "Token" },
        filterFn: "arrIncludesSome",
        cell: ({ row }) => <TokenBadge value={row.original.token_health} />,
      },
      {
        accessorKey: "claim_status",
        header: "Claim BM",
        meta: { label: "Claim BM" },
        cell: ({ row }) => <ClaimBadge value={row.original.claim_status} />,
      },
      {
        accessorKey: "assignee_name",
        header: "Phụ trách",
        meta: { label: "Phụ trách" },
        cell: ({ row }) => (
          <div className="min-w-0">
            <p className="truncate text-sm">{row.original.assignee_name ?? "—"}</p>
            <p className="text-muted-foreground truncate text-xs">
              {row.original.team_name ?? "—"}
              {row.original.daily_post_limit
                ? ` · ${row.original.daily_post_limit} bài/ngày`
                : ""}
            </p>
          </div>
        ),
      },
      {
        accessorKey: "followers",
        header: "Follow",
        meta: { label: "Follow", align: "right" },
        cell: ({ row }) => nc(row.original.followers),
      },
      {
        id: "posts",
        accessorFn: (r) => r.posts_this_month - r.target_this_month,
        header: "Bài / chỉ tiêu",
        meta: { label: "Bài / chỉ tiêu", align: "right" },
        sortFn: "basic",
        cell: ({ row }) => <PostProgress row={row.original} />,
      },
      {
        accessorKey: "views_this_month",
        header: "Lượt xem",
        meta: { label: "Lượt xem", align: "right" },
        cell: ({ row }) => {
          const d = delta(row.original.views_this_month, row.original.views_last_month)
          return (
            <div className="leading-tight">
              <p className="num text-sm">{nc(row.original.views_this_month)}</p>
              {d != null ? (
                <p
                  className={cn(
                    "num text-xs",
                    d > 0
                      ? "text-good-fg dark:text-good"
                      : d < 0
                        ? "text-critical"
                        : "text-muted-foreground",
                  )}
                >
                  {d > 0 ? "+" : ""}
                  {(d * 100).toFixed(0)}%
                </p>
              ) : null}
            </div>
          )
        },
      },
      {
        accessorKey: "website_domain",
        header: "Website",
        meta: { label: "Website" },
        cell: ({ row }) =>
          row.original.website_domain ? (
            <a
              href={`https://${row.original.website_domain}`}
              target="_blank"
              rel="noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="inline-flex items-center gap-1 text-sm hover:underline"
            >
              {row.original.website_domain}
              <ExternalLink className="size-3" />
            </a>
          ) : (
            <span className="text-muted-foreground text-sm">chưa gắn</span>
          ),
      },
      {
        id: "actions",
        header: "",
        meta: { label: "Thao tác", align: "right", pin: "right" },
        enableSorting: false,
        enableHiding: false,
        cell: ({ row }) => {
          const page = row.original
          const lockedByOther = Boolean(page.locked_by) && page.locked_by !== me?.full_name
          return (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  className="size-7"
                  onClick={(e) => e.stopPropagation()}
                  aria-label={`Thao tác với ${page.name}`}
                >
                  <MoreHorizontal className="size-4" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                {canSeeDeep ? (
                  <>
                    <DropdownMenuItem onClick={() => setViewing(page)}>
                      <BarChart3 className="size-4" /> Thống kê page
                    </DropdownMenuItem>
                    <DropdownMenuSeparator />
                  </>
                ) : null}
                {/* Backend chi cho chu khoa hoac admin mo khoa (F-05-09) — an nut
                    voi nguoi khac thay vi de ho bam roi an 403. */}
                {page.locked_by ? (
                  !lockedByOther || isAdmin ? (
                    <DropdownMenuItem onClick={() => unlock.mutate(page.id)}>
                      <LockOpen className="size-4" />
                      {lockedByOther ? `Mở khóa của ${page.locked_by}` : "Mở khóa"}
                    </DropdownMenuItem>
                  ) : null
                ) : (
                  <DropdownMenuItem onClick={() => lock.mutate(page.id)}>
                    <Lock className="size-4" /> Khóa để biên tập
                  </DropdownMenuItem>
                )}
                {canSeeDeep ? (
                  <DropdownMenuItem onClick={() => checkToken.mutate(page.id)}>
                    <KeyRound className="size-4" /> Kiểm token
                  </DropdownMenuItem>
                ) : null}
                <DropdownMenuItem onClick={() => setRequesting(page)}>
                  <SendHorizontal className="size-4" /> Xin đổi trạng thái
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => setLimitOpen(true)}>
                  <SendHorizontal className="size-4" /> Cập nhật số bài
                </DropdownMenuItem>
                {canManage ? (
                  <>
                    <DropdownMenuSeparator />
                    <DropdownMenuItem onClick={() => setEditing(page)}>Sửa fanpage</DropdownMenuItem>
                    <DropdownMenuItem onClick={() => syncStatus.mutate(page.id)}>
                      Đồng bộ trạng thái từ Facebook
                    </DropdownMenuItem>
                    <DropdownMenuSeparator />
                    <DropdownMenuItem
                      variant="destructive"
                      onClick={() => {
                        if (
                          window.confirm(
                            `Gỡ "${page.name}" khỏi hệ thống? Dữ liệu vẫn giữ để đối chiếu lương.`,
                          )
                        ) {
                          remove.mutate(page.id)
                        }
                      }}
                    >
                      Gỡ khỏi hệ thống
                    </DropdownMenuItem>
                  </>
                ) : null}
              </DropdownMenuContent>
            </DropdownMenu>
          )
        },
      },
    ],
    [canManage, canSeeDeep, checkToken, isAdmin, lock, me?.full_name, remove, syncStatus, unlock],
  )

  const rows = useMemo(() => {
    let out = data ?? []
    if (status !== "all") out = out.filter((p) => p.status === status)
    if (token !== "all") {
      out =
        token === "dead"
          ? out.filter((p) => p.token_health === "dead" || p.token_health === "missing")
          : out.filter((p) => p.token_health === token)
    }
    if (thieu) out = out.filter((p) => p.posts_this_month < p.target_this_month)
    if (engagement !== "all") out = out.filter((p) => p.engagement_status === engagement)
    if (niche !== "all") out = out.filter((p) => (p.niche ?? "") === niche)
    if (country !== "all") out = out.filter((p) => (p.country ?? "") === country)
    if (language !== "all") out = out.filter((p) => (p.language ?? "") === language)
    return out
  }, [data, status, token, thieu, engagement, niche, country, language])

  /* Danh muc lay TU DU LIEU DANG CO, khong goi them /catalog: o loc chi nen
     hien gia tri that su co page — chon mot muc ra bang rong la mot cu bam
     phi cong. */
  const facets = useMemo(() => {
    const pick = (key: "niche" | "country" | "language") =>
      [...new Set((data ?? []).map((p) => p[key]).filter((v): v is string => Boolean(v)))].sort(
        (a, b) => a.localeCompare(b, "vi"),
      )
    return { niche: pick("niche"), country: pick("country"), language: pick("language") }
  }, [data])

  const kpis = useMemo(() => {
    const all = data ?? []
    return {
      total: all.length,
      bad: all.filter((p) => p.token_health === "dead" || p.token_health === "missing").length,
      restricted: all.filter((p) => p.status === "restricted").length,
      views: all.reduce((a, p) => a + p.views_this_month, 0),
      viewsPrev: all.reduce((a, p) => a + p.views_last_month, 0),
    }
  }, [data])

  const hasFilter =
    status !== "all" ||
    token !== "all" ||
    thieu ||
    engagement !== "all" ||
    niche !== "all" ||
    country !== "all" ||
    language !== "all"

  const tab = params.get("tab") ?? "list"
  const setParam = (key: string, value: string) => {
    const next = new URLSearchParams(params)
    if (value === "all" || value === "") next.delete(key)
    else next.set(key, value)
    setParams(next, { replace: true })
  }

  return (
    <>
      <PageHeader
        title="Quản lý Fanpages"
        description="Mỗi page gắn 1 người phụ trách, 1 website và 1 chỉ tiêu bài/tháng. Token chết là mất số liệu — xử lý trước."
        feature="F-05"
        actions={
          <>
            <Button variant="outline" onClick={() => exportCsv(rows)}>
              <Download className="size-4" /> Xuất CSV
            </Button>
            {canManage ? (
              <Button onClick={() => setAdding(true)}>
                <Plus className="size-4" /> Thêm fanpage
              </Button>
            ) : null}
          </>
        }
      />

      <StatGrid>
        <StatCard label="Tổng fanpage" value={n(kpis.total)} hint="đang theo dõi" />
        <StatCard
          label="Token chết / chưa có"
          value={n(kpis.bad)}
          higherIsBetter={false}
          hint="không thu được số liệu"
        />
        <StatCard
          label="Bị hạn chế"
          value={n(kpis.restricted)}
          higherIsBetter={false}
          hint="Meta đang chặn"
        />
        <StatCard
          label="Lượt xem tháng này"
          value={nc(kpis.views)}
          delta={delta(kpis.views, kpis.viewsPrev)}
        />
      </StatGrid>

      {/* Bon tab, khong phai bon man rieng: deu tra loi ve CUNG mot tap page,
          chi khac goc nhin. Tach ra thanh bon muc nav thi nguoi dung phai nho
          page minh quan tam ten gi roi di tim lai o tung cho. */}
      {/* Tab dieu khien bang ?tab= de link tu hang doi (/fanpages?tab=requests)
          mo dung tab. */}
      <Tabs value={tab} onValueChange={(v) => setParam("tab", v === "list" ? "" : v)}>
        <TabsList>
          <TabsTrigger value="list">Danh sách</TabsTrigger>
          <TabsTrigger value="traffic">Traffic theo page</TabsTrigger>
          <TabsTrigger value="requests">Yêu cầu</TabsTrigger>
          {canSeeDeep ? (
            <>
              <TabsTrigger value="history">Lịch sử cầm page</TabsTrigger>
              <TabsTrigger value="suspended">Bị đình chỉ</TabsTrigger>
            </>
          ) : null}
        </TabsList>

        <TabsContent value="list" className="mt-4">
      <DataTable
        data={rows}
        columns={columns}
        loading={isLoading}
        rowId={(p) => String(p.id)}
        selection={
          canSeeDeep
            ? (picked, clear) => (
                <>
                  <Button
                    variant="outline"
                    onClick={() => bulkCheck.mutate(picked.map((p) => p.id), { onSuccess: clear })}
                    disabled={bulkCheck.isPending}
                  >
                    <KeyRound className="size-4" />
                    {bulkCheck.isPending ? "Đang kiểm…" : "Kiểm token"}
                  </Button>
                  {canManage ? (
                    <Button
                      variant="outline"
                      onClick={() => bulkSync.mutate(picked.map((p) => p.id), { onSuccess: clear })}
                      disabled={bulkSync.isPending}
                    >
                      <RefreshCw className="size-4" />
                      {bulkSync.isPending ? "Đang hỏi FB…" : "Đồng bộ trạng thái"}
                    </Button>
                  ) : null}
                  <Button onClick={() => setBulkAssign(picked)}>
                    <UserPlus className="size-4" /> Giao cho…
                  </Button>
                </>
              )
            : undefined
        }
        searchPlaceholder="Tìm tên page hoặc page ID…"
        pageSize={25}
        emptyTitle={
          hasFilter
            ? "Không có fanpage nào khớp bộ lọc"
            : "Chưa có fanpage nào"
        }
        emptyDescription={
          hasFilter
            ? undefined
            : "Bấm Thêm fanpage, hoặc kéo về từ Business Manager ở màn Graph API & Token."
        }
        toolbar={
          <>
            <Select value={status} onValueChange={(v) => setParam("status", v)}>
              <SelectTrigger className="w-[9.5rem]">
                <SelectValue placeholder="Trạng thái" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Mọi trạng thái</SelectItem>
                {(Object.keys(PAGE_STATUS_LABEL) as PageStatus[]).map((k) => (
                  <SelectItem key={k} value={k}>
                    {PAGE_STATUS_LABEL[k]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select value={token} onValueChange={(v) => setParam("token", v)}>
              <SelectTrigger className="w-[9.5rem]">
                <SelectValue placeholder="Token" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Mọi token</SelectItem>
                {(Object.keys(TOKEN_LABEL) as TokenHealth[]).map((k) => (
                  <SelectItem key={k} value={k}>
                    {TOKEN_LABEL[k]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select value={engagement} onValueChange={(v) => setParam("engagement", v)}>
              <SelectTrigger className="w-[9.5rem]" aria-label="Tình trạng tương tác">
                <SelectValue placeholder="Tương tác" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">Mọi tương tác</SelectItem>
                {(Object.keys(ENGAGEMENT_LABEL) as EngagementStatus[]).map((k) => (
                  <SelectItem key={k} value={k}>
                    {ENGAGEMENT_LABEL[k]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <FacetSelect
              label="Chủ đề"
              value={niche}
              options={facets.niche}
              onChange={(v) => setParam("niche", v)}
            />
            <FacetSelect
              label="Quốc gia"
              value={country}
              options={facets.country}
              onChange={(v) => setParam("country", v)}
            />
            <FacetSelect
              label="Ngôn ngữ"
              value={language}
              options={facets.language}
              onChange={(v) => setParam("language", v)}
            />

            <Button
              variant={thieu ? "default" : "outline"}
              onClick={() => setParam("thieu", thieu ? "all" : "1")}
            >
              Chưa đạt chỉ tiêu
            </Button>
          </>
        }
      />
        </TabsContent>

        <TabsContent value="traffic" className="mt-4">
          <PageTrafficTab />
        </TabsContent>

        <TabsContent value="requests" className="mt-4">
          <RequestsTab />
        </TabsContent>

        {canSeeDeep ? (
          <>
            <TabsContent value="history" className="mt-4">
              <HoldingHistoryTab />
            </TabsContent>
            <TabsContent value="suspended" className="mt-4">
              <SuspendedTab />
            </TabsContent>
          </>
        ) : null}
      </Tabs>

      {adding ? (
        <FanpageFormDialog open onOpenChange={(o) => !o && setAdding(false)} />
      ) : null}
      {editing ? (
        <FanpageFormDialog
          key={editing.id}
          page={editing}
          open
          onOpenChange={(o) => !o && setEditing(null)}
        />
      ) : null}
      {/* key: thao han dialog khi doi page, neu khong thi lua chon cua page truoc
          con dinh lai — va prefill cua F-05-17 thanh vo nghia. */}
      <PageStatsDialog page={viewing} onClose={() => setViewing(null)} />

      {bulkAssign ? (
        <BulkAssignDialog
          pages={bulkAssign}
          onClose={() => setBulkAssign(null)}
          onDone={() => setBulkAssign(null)}
        />
      ) : null}
      <LimitRequestDialog open={limitOpen} onClose={() => setLimitOpen(false)} />

      {requesting ? (
        <StatusRequestDialog
          key={requesting.id}
          page={requesting}
          onClose={() => setRequesting(null)}
        />
      ) : null}
    </>
  )
}
