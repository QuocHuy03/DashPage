import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  HeartPulse,
  KeyRound,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { PageHeader } from "@/components/common/page-header"
import { StatCard } from "@/components/common/stat-card"
import { StatGrid } from "@/components/common/stat-grid"
import { DataTable } from "@/components/common/data-table"
import { TokenBadge } from "@/components/common/status-badge"
import { useAction } from "@/hooks/use-action"
import { ds, type ClaimJob, type TokenSource } from "@/lib/data-source"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { dateTime, n, relative } from "@/lib/format"

const KIND_LABEL: Record<string, string> = {
  page: "Page token",
  user: "User token",
  system_user: "System User",
  partner_bm: "Partner BM",
  app: "App token",
}

const CLAIM_TONE: Record<string, string> = {
  confirmed: "border-good/35 text-good-fg bg-good/10 dark:text-good",
  pending: "border-warning/40 text-foreground bg-warning/15",
  queued: "border-border text-muted-foreground bg-muted",
  failed: "border-critical/40 text-critical bg-critical/10",
}

const CLAIM_LABEL: Record<string, string> = {
  queued: "Trong hàng đợi",
  pending: "Chờ Facebook xác nhận",
  confirmed: "Đã vào BM",
  failed: "Thất bại",
}

function AddTokenDialog() {
  const [open, setOpen] = useState(false)
  const [kind, setKind] = useState("page")
  const [label, setLabel] = useState("")
  const [token, setToken] = useState("")
  const [businessId, setBusinessId] = useState("")
  const [rotate, setRotate] = useState("never_expires")

  const pages = useQuery({ queryKey: qk.fanpages(), queryFn: () => ds.fanpages() })
  const [fanpageId, setFanpageId] = useState<string>("")

  const add = useAction({
    run: () =>
      ds.addToken({
        label: label || KIND_LABEL[kind],
        kind,
        token,
        fanpage_id: kind === "page" && fanpageId ? Number(fanpageId) : null,
        business_id: businessId || null,
        rotate_mode: kind === "system_user" ? rotate : null,
      }),
    success: "Đã thêm token. Hệ thống đã mã hóa trước khi lưu.",
    invalidate: [qk.tokens(), qk.fanpages(), qk.queues],
    onDone: () => {
      setOpen(false)
      setToken("")
      setLabel("")
    },
  })

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button>
          <Plus className="size-4" /> Thêm token
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Thêm Access Token</DialogTitle>
          <DialogDescription>
            Token được mã hóa ngay khi lưu. Sau khi lưu, hệ thống chỉ hiển thị bản che — không có
            cách xem lại bản gốc.
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="kind">Loại nguồn</Label>
            <Select value={kind} onValueChange={setKind}>
              <SelectTrigger id="kind">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {Object.entries(KIND_LABEL).map(([k, v]) => (
                  <SelectItem key={k} value={k}>
                    {v}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {kind === "page" ? (
            <div className="grid gap-2">
              <Label htmlFor="page">Fanpage</Label>
              <Select value={fanpageId} onValueChange={setFanpageId}>
                <SelectTrigger id="page">
                  <SelectValue placeholder="Chọn fanpage…" />
                </SelectTrigger>
                <SelectContent className="max-h-72">
                  {(pages.data ?? []).slice(0, 300).map((p) => (
                    <SelectItem key={p.id} value={String(p.id)}>
                      {p.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          ) : null}

          <div className="grid gap-2">
            <Label htmlFor="label">Nhãn</Label>
            <Input
              id="label"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="Ví dụ: System User — BM chính"
            />
          </div>

          <div className="grid gap-2">
            <Label htmlFor="token">Access token</Label>
            <Input
              id="token"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="EAAG…"
              autoComplete="off"
              spellCheck={false}
            />
          </div>

          {kind !== "page" ? (
            <div className="grid gap-2">
              <Label htmlFor="bm">Business Manager ID</Label>
              <Input
                id="bm"
                value={businessId}
                onChange={(e) => setBusinessId(e.target.value)}
                placeholder="20000000…"
              />
            </div>
          ) : null}

          {kind === "system_user" ? (
            <div className="grid gap-2">
              <Label htmlFor="rotate">Chế độ rotate</Label>
              <Select value={rotate} onValueChange={setRotate}>
                <SelectTrigger id="rotate">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="never_expires">Không hết hạn</SelectItem>
                  <SelectItem value="rotate_60d">Rotate 60 ngày</SelectItem>
                </SelectContent>
              </Select>
              <p className="text-muted-foreground text-xs">
                Chọn rotate 60 ngày thì hệ thống nhắc ở ngày thứ 50, trước khi token hết hiệu lực.
              </p>
            </div>
          ) : null}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)}>
            Hủy
          </Button>
          <Button onClick={() => add.mutate()} disabled={token.length < 10 || add.isPending}>
            {add.isPending ? "Đang lưu…" : "Lưu token"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function HarvestDialog() {
  const [open, setOpen] = useState(false)
  const [token, setToken] = useState("")
  const [createPages, setCreatePages] = useState(false)

  const harvest = useAction({
    run: () => ds.harvestTokens({ user_token: token, create_pages: createPages }),
    success: (r) =>
      `Lấy được ${r.added ?? 0} page token (${r.created_pages ?? 0} fanpage mới).`,
    invalidate: [qk.tokens(), qk.fanpages()],
    onDone: () => {
      setOpen(false)
      setToken("")
    },
  })

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="outline">
          <Download className="size-4" /> Harvest từ user token
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Lấy page token từ một user token</DialogTitle>
          <DialogDescription>
            Hệ thống gọi <code className="text-xs">/me/accounts</code> và lưu page token của từng
            page mà token này quản lý.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="utoken">User access token</Label>
            <Input
              id="utoken"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="EAAG…"
              autoComplete="off"
              spellCheck={false}
            />
          </div>
          <label className="flex items-start gap-2 text-sm">
            <input
              type="checkbox"
              checked={createPages}
              onChange={(e) => setCreatePages(e.target.checked)}
              className="mt-1"
            />
            <span>
              Tạo luôn fanpage chưa có trong hệ thống
              <span className="text-muted-foreground block text-xs">
                Tắt mặc định để không nhồi vài trăm page lạ vào danh sách.
              </span>
            </span>
          </label>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)}>
            Hủy
          </Button>
          <Button onClick={() => harvest.mutate()} disabled={token.length < 20 || harvest.isPending}>
            {harvest.isPending ? "Đang lấy…" : "Harvest"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function ClaimDialog() {
  const [open, setOpen] = useState(false)
  const [businessId, setBusinessId] = useState("")
  const [selected, setSelected] = useState<string>("")
  const pages = useQuery({ queryKey: qk.fanpages(), queryFn: () => ds.fanpages() })

  const notClaimed = useMemo(
    () => (pages.data ?? []).filter((p) => p.claim_status !== "confirmed"),
    [pages.data],
  )

  const claim = useAction({
    run: () =>
      ds.requestClaim({ fanpage_ids: [Number(selected)], business_id: businessId }),
    success: (r) =>
      `Đã xếp ${(r.queued as number[])?.length ?? 0} page vào hàng đợi claim.`,
    invalidate: [qk.claims(), qk.fanpages()],
    onDone: () => setOpen(false),
  })

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button>
          <ShieldCheck className="size-4" /> Claim page vào BM
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Xin quyền quản lý page vào Business Manager</DialogTitle>
          <DialogDescription>
            Page được xếp vào hàng đợi, không gọi Facebook ngay. Claim ồ ạt có thể bị khóa cả BM,
            nên hệ thống giới hạn số lần mỗi page mỗi ngày.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="cbm">Business Manager ID</Label>
            <Input
              id="cbm"
              value={businessId}
              onChange={(e) => setBusinessId(e.target.value)}
              placeholder="20000000…"
            />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="cpage">Fanpage</Label>
            <Select value={selected} onValueChange={setSelected}>
              <SelectTrigger id="cpage">
                <SelectValue placeholder="Chọn page chưa claim…" />
              </SelectTrigger>
              <SelectContent className="max-h-72">
                {notClaimed.slice(0, 300).map((p) => (
                  <SelectItem key={p.id} value={String(p.id)}>
                    {p.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)}>
            Hủy
          </Button>
          <Button
            onClick={() => claim.mutate()}
            disabled={!businessId || !selected || claim.isPending}
          >
            {claim.isPending ? "Đang xếp hàng…" : "Xếp vào hàng đợi"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export default function GraphApiPage() {
  const tokens = useQuery({ queryKey: qk.tokens(), queryFn: () => ds.tokens() })
  const claims = useQuery({ queryKey: qk.claims(), queryFn: () => ds.claims() })
  const rotation = useQuery({ queryKey: qk.rotationDue, queryFn: ds.rotationDue })
  const heartbeats = useQuery({ queryKey: qk.heartbeats, queryFn: ds.heartbeats })

  const rows = useMemo(() => tokens.data ?? [], [tokens.data])
  const counts = useMemo(() => {
    const by = { ok: 0, expiring: 0, dead: 0, missing: 0 }
    for (const t of rows) by[t.health] = (by[t.health] ?? 0) + 1
    return by
  }, [rows])

  const checkAll = useAction({
    run: ds.checkAllTokens,
    success: (r) => `Đã kiểm ${r.checked ?? 0} token, ${r.dead_or_error ?? 0} token có vấn đề.`,
    invalidate: [qk.tokens(), qk.fanpages(), qk.queues],
  })
  const checkOne = useAction({
    run: (id: number) => ds.checkToken(id),
    success: (r) => String(r.message ?? "Đã kiểm token."),
    invalidate: [qk.tokens()],
  })
  const revoke = useAction({
    run: (id: number) => ds.revokeToken(id),
    success: "Đã thu hồi token.",
    invalidate: [qk.tokens(), qk.fanpages()],
  })
  const processClaims = useAction({
    run: ds.processClaims,
    success: (r) =>
      `Xử lý ${r.processed ?? 0} job: ${r.accepted ?? 0} được nhận, ${r.failed ?? 0} lỗi.`,
    invalidate: [qk.claims(), qk.fanpages()],
  })
  const confirmClaim = useAction({
    run: (id: number) => ds.confirmClaim(id),
    success: "Đã xác nhận claim.",
    invalidate: [qk.claims(), qk.fanpages()],
  })
  const runHeartbeat = useAction({
    run: ds.runHeartbeat,
    success: (r) => `Đã chạm ${r.touched ?? 0} permission.`,
    invalidate: [qk.heartbeats],
  })

  const tokenColumns: DtColumn<TokenSource>[] = [
    {
      accessorKey: "label",
      header: "Nhãn",
      meta: { label: "Nhãn" },
      enableHiding: false,
      cell: ({ row }) => (
        <div className="min-w-0">
          <div className="truncate font-medium">{row.original.label}</div>
          <div className="text-muted-foreground text-xs">
            {KIND_LABEL[row.original.kind] ?? row.original.kind}
            {row.original.fanpage_name ? ` · ${row.original.fanpage_name}` : ""}
          </div>
        </div>
      ),
    },
    {
      accessorKey: "health",
      header: "Tình trạng",
      meta: { label: "Tình trạng" },
      cell: ({ row }) => <TokenBadge value={row.original.health} />,
    },
    {
      accessorKey: "token_masked",
      header: "Token",
      meta: { label: "Token" },
      cell: ({ row }) => (
        <span className="text-muted-foreground font-mono text-xs">
          {row.original.token_masked ?? "—"}
        </span>
      ),
    },
    {
      accessorKey: "expires_at",
      header: "Hết hạn",
      meta: { label: "Hết hạn" },
      cell: ({ row }) =>
        row.original.expires_at ? (
          <span className="text-sm">{relative(row.original.expires_at)}</span>
        ) : (
          <span className="text-muted-foreground text-sm">không hạn</span>
        ),
    },
    {
      accessorKey: "last_checked_at",
      header: "Kiểm lần cuối",
      meta: { label: "Kiểm lần cuối" },
      cell: ({ row }) =>
        row.original.last_checked_at ? (
          <span className="text-muted-foreground text-sm">
            {relative(row.original.last_checked_at)}
          </span>
        ) : (
          <span className="text-muted-foreground text-sm">chưa kiểm</span>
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
            onClick={() => checkOne.mutate(row.original.id)}
            disabled={checkOne.isPending}
          >
            <RefreshCw className="size-3.5" />
            <span className="sr-only sm:not-sr-only">Kiểm</span>
          </Button>
          <Button
            size="sm"
            variant="ghost"
            className="text-critical hover:text-critical"
            onClick={() => revoke.mutate(row.original.id)}
          >
            <Trash2 className="size-3.5" />
            <span className="sr-only">Thu hồi</span>
          </Button>
        </div>
      ),
    },
  ]

  const claimColumns: DtColumn<ClaimJob>[] = [
    {
      accessorKey: "fanpage_name",
      header: "Fanpage",
      meta: { label: "Fanpage" },
      enableHiding: false,
      cell: ({ row }) => (
        <span className="font-medium">{row.original.fanpage_name ?? `#${row.original.fanpage_id}`}</span>
      ),
    },
    {
      accessorKey: "business_id",
      header: "BM",
      meta: { label: "BM" },
      cell: ({ row }) => <span className="num text-xs">{row.original.business_id}</span>,
    },
    {
      accessorKey: "status",
      header: "Trạng thái",
      meta: { label: "Trạng thái" },
      cell: ({ row }) => (
        <Badge variant="outline" className={CLAIM_TONE[row.original.status] ?? ""}>
          {CLAIM_LABEL[row.original.status] ?? row.original.status}
        </Badge>
      ),
    },
    {
      accessorKey: "attempt",
      header: "Lần",
      meta: { label: "Lần", align: "right" },
      cell: ({ row }) => n(row.original.attempt),
    },
    {
      accessorKey: "error_message",
      header: "Lỗi",
      meta: { label: "Lỗi" },
      cell: ({ row }) =>
        row.original.error_message ? (
          <span className="text-critical text-xs">{row.original.error_message}</span>
        ) : (
          <span className="text-muted-foreground text-xs">—</span>
        ),
    },
    {
      accessorKey: "created_at",
      header: "Lúc",
      meta: { label: "Lúc" },
      cell: ({ row }) => (
        <span className="text-muted-foreground text-xs">{dateTime(row.original.created_at)}</span>
      ),
    },
    {
      id: "actions",
      header: "",
      meta: { label: "Thao tác", align: "right" },
      enableSorting: false,
      cell: ({ row }) =>
        row.original.status === "pending" ? (
          <Button size="sm" variant="ghost" onClick={() => confirmClaim.mutate(row.original.id)}>
            <CheckCircle2 className="size-3.5" /> Đã vào BM
          </Button>
        ) : null,
    },
  ]

  return (
    <>
      <PageHeader
        title="Graph API & Token"
        description="Token là thứ quyết định hệ thống còn đăng được bài hay không. Mất token là mất page trên thực tế, dù page vẫn còn."
        feature="F-5B"
        actions={
          <>
            <HarvestDialog />
            <AddTokenDialog />
          </>
        }
      />

      <StatGrid>
        <StatCard label="Token tốt" value={n(counts.ok)} hint="còn hiệu lực trên 7 ngày" />
        <StatCard
          label="Sắp hết hạn"
          value={n(counts.expiring)}
          higherIsBetter={false}
          hint="còn dưới 7 ngày"
        />
        <StatCard
          label="Token chết"
          value={n(counts.dead)}
          higherIsBetter={false}
          hint="Facebook đã từ chối"
        />
        <StatCard
          label="Claim thất bại"
          value={n((claims.data ?? []).filter((c) => c.status === "failed").length)}
          higherIsBetter={false}
          hint="cần xử lý tay"
        />
      </StatGrid>

      {(rotation.data ?? []).length > 0 ? (
        <Alert className="mb-4">
          <AlertTriangle className="size-4" />
          <AlertTitle>
            {(rotation.data ?? []).length} System User token đến hạn rotate (ngày thứ 50)
          </AlertTitle>
          <AlertDescription>
            {(rotation.data ?? []).map((t) => t.label).join(" · ")} — rotate trước khi hết hạn, vì
            token System User chết là mất quyền trên toàn bộ page trong BM đó.
          </AlertDescription>
        </Alert>
      ) : null}

      <Tabs defaultValue="tokens">
        <TabsList>
          <TabsTrigger value="tokens">
            <KeyRound className="size-4" /> Token ({rows.length})
          </TabsTrigger>
          <TabsTrigger value="claims">
            <ShieldCheck className="size-4" /> Claim BM ({(claims.data ?? []).length})
          </TabsTrigger>
          <TabsTrigger value="heartbeat">
            <HeartPulse className="size-4" /> Giữ quyền
          </TabsTrigger>
        </TabsList>

        <TabsContent value="tokens" className="mt-4">
          <DataTable
            data={rows}
            columns={tokenColumns}
            loading={tokens.isLoading}
            searchPlaceholder="Tìm nhãn token, fanpage…"
            pageSize={25}
            actions={
              <Button
                variant="outline"
                onClick={() => checkAll.mutate()}
                disabled={checkAll.isPending}
              >
                <RefreshCw className="size-4" />
                {checkAll.isPending ? "Đang kiểm…" : "Kiểm tất cả"}
              </Button>
            }
            emptyTitle="Chưa có token nào"
            emptyDescription="Thêm token thủ công, hoặc harvest từ một user token để lấy hàng loạt page token."
          />
        </TabsContent>

        <TabsContent value="claims" className="mt-4 space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Hàng đợi claim</CardTitle>
              <CardDescription>
                Claim được xử lý theo lô có giới hạn. Đây là chỗ cố ý làm chậm: claim ồ ạt là hành
                vi Facebook đánh dấu bất thường và có thể khóa cả Business Manager.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              <ClaimDialog />
              <Button
                size="sm"
                variant="outline"
                onClick={() => processClaims.mutate()}
                disabled={processClaims.isPending}
              >
                <RefreshCw className="size-4" />
                {processClaims.isPending ? "Đang xử lý…" : "Xử lý hàng đợi"}
              </Button>
            </CardContent>
          </Card>
          <DataTable
            data={claims.data ?? []}
            columns={claimColumns}
            loading={claims.isLoading}
            searchPlaceholder="Tìm fanpage…"
            pageSize={25}
            emptyTitle="Chưa có yêu cầu claim"
            emptyDescription='Bấm "Claim page vào BM" để xếp page vào hàng đợi.'
          />
        </TabsContent>

        <TabsContent value="heartbeat" className="mt-4 space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Giữ quyền khỏi rụng</CardTitle>
              <CardDescription>
                Permission không được dùng trong 90 ngày sẽ bị Facebook thu hồi. Job này chạm nhẹ
                vào từng permission mỗi tháng để giữ lại — mất permission nghĩa là một ngày nào đó
                đăng bài báo lỗi mà không ai đổi gì cả.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button
                size="sm"
                variant="outline"
                onClick={() => runHeartbeat.mutate()}
                disabled={runHeartbeat.isPending}
              >
                <HeartPulse className="size-4" />
                {runHeartbeat.isPending ? "Đang chạm…" : "Chạy heartbeat ngay"}
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-0">
              {(heartbeats.data ?? []).length === 0 ? (
                <p className="text-muted-foreground p-6 text-sm">
                  Chưa có lần chạm nào được ghi lại.
                </p>
              ) : (
                <ul className="divide-border divide-y text-sm">
                  {(heartbeats.data ?? []).map((h, i) => (
                    <li key={i} className="flex items-center justify-between gap-3 px-4 py-3">
                      <span className="min-w-0">
                        <span className="font-medium">{String(h.scope)}</span>
                        <span className="text-muted-foreground"> · {String(h.scope_id)}</span>
                      </span>
                      <span className="flex items-center gap-3">
                        <span className="text-muted-foreground text-xs">
                          {h.last_touched_at ? relative(String(h.last_touched_at)) : "chưa chạm"}
                        </span>
                        {h.ok ? (
                          <CheckCircle2 className="text-good size-4" />
                        ) : (
                          <AlertTriangle className="text-critical size-4" />
                        )}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </>
  )
}
