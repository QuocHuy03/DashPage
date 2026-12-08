import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import {
  Activity,
  ExternalLink,
  MoreHorizontal,
  Plus,
  RefreshCw,
  Shuffle,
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PageHeader } from "@/components/common/page-header"
import { StatCard } from "@/components/common/stat-card"
import { StatGrid } from "@/components/common/stat-grid"
import { DataTable } from "@/components/common/data-table"
import { useAction } from "@/hooks/use-action"
import { ds, type CloakedDomain, type UptimeLog } from "@/lib/data-source"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { dateTime, n, nc, relative } from "@/lib/format"
import { atLeast, useAuth } from "@/stores/auth"
import type { Website } from "@/types"

const STATUS: Record<Website["status"], { label: string; className: string }> = {
  live: { label: "Đang chạy", className: "border-good/35 text-good-fg bg-good/10 dark:text-good" },
  building: { label: "Đang dựng", className: "border-warning/40 bg-warning/15" },
  down: { label: "Không vào được", className: "border-critical/40 text-critical bg-critical/10" },
}

function WebsiteFormDialog({
  site,
  open,
  onClose,
}: {
  site: Website | null
  open: boolean
  onClose: () => void
}) {
  const editing = Boolean(site)
  const [domain, setDomain] = useState(site?.domain ?? "")
  const [wrap, setWrap] = useState(site?.wrap_domain ?? "")
  const [ads, setAds] = useState(site?.ads_domain ?? "")
  const [ga4, setGa4] = useState(site?.ga4_property_id ?? "")
  const [status, setStatus] = useState<string>(site?.status ?? "building")
  const [advertiser, setAdvertiser] = useState(site?.advertiser ?? "")
  const [countryId, setCountryId] = useState(site?.country_id ? String(site.country_id) : "all")
  const [wpUser, setWpUser] = useState("")
  const [wpPass, setWpPass] = useState("")

  const save = useAction({
    run: () => {
      const body = {
        domain,
        wrap_domain: wrap || null,
        ads_domain: ads || null,
        ga4_property_id: ga4 || null,
        advertiser: advertiser.trim() || null,
        country_id: countryId === "all" ? null : Number(countryId),
        status,
        wp_user: wpUser || null,
        ...(wpPass ? { wp_app_password: wpPass } : {}),
      }
      return editing ? ds.updateWebsite(site!.id, body) : ds.createWebsite(body)
    },
    success: editing ? "Đã lưu website." : "Đã thêm website.",
    invalidate: [qk.websites, qk.queues],
    onDone: onClose,
  })

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{editing ? `Sửa ${site!.domain}` : "Khai báo website mới"}</DialogTitle>
          <DialogDescription>
            GA4 Property ID là bắt buộc để traffic của site vào được bảng lương. Thiếu nó thì mọi
            số của site này không tính cho ai.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="wdomain">Domain gốc</Label>
            <Input
              id="wdomain"
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              placeholder="vidu.com"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="wwrap">Domain bọc chính</Label>
              <Input id="wwrap" value={wrap} onChange={(e) => setWrap(e.target.value)} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="wads">Domain hiển thị Ads</Label>
              <Input id="wads" value={ads} onChange={(e) => setAds(e.target.value)} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="wadv">Nhà quảng cáo</Label>
              <Input
                id="wadv"
                value={advertiser}
                onChange={(e) => setAdvertiser(e.target.value)}
                placeholder="AdSense, Ezoic…"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="wcountry">Quốc gia</Label>
              <CatalogSelect
                id="wcountry"
                kind="country"
                label="Quốc gia"
                value={countryId}
                onChange={setCountryId}
                emptyLabel="—"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="wga4">GA4 Property ID</Label>
              <Input
                id="wga4"
                value={ga4}
                onChange={(e) => setGa4(e.target.value)}
                placeholder="300000000"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="wstatus">Trạng thái</Label>
              <Select value={status} onValueChange={setStatus}>
                <SelectTrigger id="wstatus">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {Object.entries(STATUS).map(([k, v]) => (
                    <SelectItem key={k} value={k}>
                      {v.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="wpu">WordPress user</Label>
              <Input id="wpu" value={wpUser} onChange={(e) => setWpUser(e.target.value)} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="wpp">Application Password</Label>
              <Input
                id="wpp"
                type="password"
                value={wpPass}
                onChange={(e) => setWpPass(e.target.value)}
                placeholder={editing ? "để trống = giữ nguyên" : ""}
                autoComplete="off"
              />
            </div>
          </div>
          <p className="text-muted-foreground text-xs">
            Application Password được mã hóa khi lưu và không bao giờ trả lại qua API.
          </p>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button onClick={() => save.mutate()} disabled={domain.length < 3 || save.isPending}>
            {save.isPending ? "Đang lưu…" : editing ? "Lưu" : "Thêm website"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/* F-06-09 — 3 truc loc domain boc, lay tu Danh muc. */
const GEO = [
  { kind: "niche", label: "Chủ đề" },
  { kind: "country", label: "Quốc gia" },
  { kind: "language", label: "Ngôn ngữ" },
] as const
type GeoKind = (typeof GEO)[number]["kind"]
const NO_GEO: Record<GeoKind, string> = { niche: "all", country: "all", language: "all" }

function CatalogSelect({
  kind,
  label,
  value,
  onChange,
  emptyLabel,
  id,
}: {
  kind: GeoKind
  label: string
  value: string
  onChange: (v: string) => void
  /** gia tri "all" hien chu nay */
  emptyLabel: string
  id?: string
}) {
  const items = useQuery({ queryKey: qk.catalog({ kind }), queryFn: () => ds.catalog({ kind }) })
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger id={id} className="min-w-36" aria-label={label}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent className="max-h-72">
        <SelectItem value="all">{emptyLabel}</SelectItem>
        {(items.data ?? []).map((c) => (
          <SelectItem key={c.id} value={String(c.id)}>
            {c.name}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

function CloakedDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [domain, setDomain] = useState("")
  const [websiteId, setWebsiteId] = useState("")
  const [geo, setGeo] = useState<Record<GeoKind, string>>(NO_GEO)
  const sites = useQuery({ queryKey: qk.websites, queryFn: ds.websites })

  const create = useAction({
    run: () =>
      ds.createCloaked({
        domain,
        website_id: Number(websiteId),
        ...Object.fromEntries(
          GEO.map((g) => [`${g.kind}_id`, geo[g.kind] === "all" ? null : Number(geo[g.kind])]),
        ),
      }),
    success: "Đã thêm domain bọc.",
    invalidate: [qk.cloaked],
    onDone: onClose,
  })

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Thêm domain bọc</DialogTitle>
          <DialogDescription>
            Domain bọc đặt trước site gốc. Chênh lệch giữa FB clicks và GA4 sessions thường nằm ở
            đây — domain bọc chặn người dùng thì Facebook vẫn đếm click, GA4 thì không.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="cdomain">Domain bọc</Label>
            <Input
              id="cdomain"
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              placeholder="go-01.pages.dev"
            />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="csite">Trỏ về website</Label>
            <Select value={websiteId} onValueChange={setWebsiteId}>
              <SelectTrigger id="csite">
                <SelectValue placeholder="Chọn website gốc…" />
              </SelectTrigger>
              <SelectContent className="max-h-72">
                {(sites.data ?? []).map((w) => (
                  <SelectItem key={w.id} value={String(w.id)}>
                    {w.domain}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="grid grid-cols-3 gap-3">
            {GEO.map((g) => (
              <div key={g.kind} className="grid gap-2">
                <Label htmlFor={`c-${g.kind}`}>{g.label}</Label>
                <CatalogSelect
                  id={`c-${g.kind}`}
                  kind={g.kind}
                  label={g.label}
                  value={geo[g.kind]}
                  onChange={(v) => setGeo((x) => ({ ...x, [g.kind]: v }))}
                  emptyLabel="—"
                />
              </div>
            ))}
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button
            onClick={() => create.mutate()}
            disabled={domain.length < 3 || !websiteId || create.isPending}
          >
            {create.isPending ? "Đang lưu…" : "Thêm"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export default function WebsitesPage() {
  const me = useAuth((s) => s.user)
  const canManage = atLeast(me, "manager")

  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<Website | null>(null)
  const [cloakedOpen, setCloakedOpen] = useState(false)
  const [geoFilter, setGeoFilter] = useState<Record<GeoKind, string>>(NO_GEO)

  const { data, isLoading } = useQuery({ queryKey: qk.websites, queryFn: ds.websites })
  const cloaked = useQuery({ queryKey: qk.cloaked, queryFn: ds.cloakedDomains })
  const logs = useQuery({ queryKey: qk.uptimeLogs(), queryFn: () => ds.uptimeLogs() })

  const ping = useAction({
    run: (id: number) => ds.pingWebsite(id),
    success: (r) =>
      r.ok
        ? `Vào được (${r.status_code}) trong ${r.response_ms}ms.`
        : `Không vào được: ${r.error ?? "không rõ"}`,
    invalidate: [qk.websites, qk.uptimeLogs()],
  })
  const checkAll = useAction({
    run: ds.checkAllWebsites,
    success: (r) => `Kiểm ${r.checked ?? 0} site, ${r.down ?? 0} site DOWN.`,
    invalidate: [qk.websites, qk.uptimeLogs(), qk.queues],
  })
  const remove = useAction({
    run: (id: number) => ds.deleteWebsite(id),
    success: "Đã xóa website.",
    invalidate: [qk.websites],
  })
  // F-04-17 — doi trang thai ngay tren bang, khong can mo form sua.
  const setStatus = useAction({
    run: ({ id, status }: { id: number; status: Website["status"] }) =>
      ds.updateWebsite(id, { status }),
    success: (_r, a) => `Đã chuyển sang "${STATUS[a.status].label}".`,
    invalidate: [qk.websites],
  })
  const removeCloaked = useAction({
    run: (id: number) => ds.deleteCloaked(id),
    success: "Đã xóa domain bọc.",
    invalidate: [qk.cloaked],
  })

  const rows = data ?? []

  const columns: DtColumn<Website>[] = useMemo(
    () => [
      {
        accessorKey: "domain",
        header: "Domain gốc",
        meta: { label: "Domain gốc" },
        enableHiding: false,
        cell: ({ row }) => (
          <a
            href={`https://${row.original.domain}`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 font-medium hover:underline"
          >
            {row.original.domain}
            <ExternalLink className="size-3" />
          </a>
        ),
      },
      {
        accessorKey: "wrap_domain",
        header: "Domain bọc",
        meta: { label: "Domain bọc" },
        cell: ({ row }) =>
          row.original.wrap_domain ? (
            <span className="inline-flex items-center gap-1.5 text-sm">
              <Shuffle className="text-muted-foreground size-3.5" aria-hidden />
              {row.original.wrap_domain}
            </span>
          ) : (
            <span className="text-muted-foreground text-sm">chưa có</span>
          ),
      },
      {
        accessorKey: "status",
        header: "Trạng thái",
        meta: { label: "Trạng thái" },
        cell: ({ row }) => {
          const s = STATUS[row.original.status]
          const badge = (
            <Badge variant="outline" className={`font-normal ${s.className}`}>
              {s.label}
            </Badge>
          )
          return (
            <div className="space-y-0.5">
              {canManage ? (
                <DropdownMenu>
                  <DropdownMenuTrigger
                    className="cursor-pointer rounded-md"
                    aria-label={`Đổi trạng thái ${row.original.domain}`}
                    disabled={setStatus.isPending}
                  >
                    {badge}
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="start">
                    {(Object.keys(STATUS) as Website["status"][]).map((k) => (
                      <DropdownMenuItem
                        key={k}
                        disabled={k === row.original.status}
                        onClick={() => setStatus.mutate({ id: row.original.id, status: k })}
                      >
                        {STATUS[k].label}
                      </DropdownMenuItem>
                    ))}
                  </DropdownMenuContent>
                </DropdownMenu>
              ) : (
                badge
              )}
              {row.original.last_ping_at ? (
                <p className="text-muted-foreground text-xs">
                  ping {relative(row.original.last_ping_at)}
                </p>
              ) : null}
            </div>
          )
        },
      },
      {
        accessorKey: "ga4_property_id",
        header: "GA4",
        meta: { label: "GA4" },
        cell: ({ row }) =>
          row.original.ga4_property_id ? (
            <span className="num text-sm">{row.original.ga4_property_id}</span>
          ) : (
            <Badge variant="outline" className="border-critical/40 text-critical bg-critical/10">
              chưa gắn
            </Badge>
          ),
      },
      {
        accessorKey: "advertiser",
        header: "Nhà QC · Quốc gia",
        meta: { label: "Nhà QC · Quốc gia" },
        cell: ({ row }) =>
          row.original.advertiser || row.original.country_name ? (
            <span className="text-sm">
              {row.original.advertiser ?? "—"}
              <span className="text-muted-foreground"> · {row.original.country_name ?? "—"}</span>
            </span>
          ) : (
            <span className="text-muted-foreground text-sm">—</span>
          ),
      },
      {
        accessorKey: "pages_count",
        header: "Fanpage",
        meta: { label: "Fanpage", align: "right" },
        cell: ({ row }) => n(row.original.pages_count),
      },
      {
        accessorKey: "posts_count",
        header: "Bài",
        meta: { label: "Bài", align: "right" },
        cell: ({ row }) => n(row.original.posts_count),
      },
      {
        accessorKey: "sessions_30d",
        header: "Sessions 30N",
        meta: { label: "Sessions 30N", align: "right" },
        cell: ({ row }) => nc(row.original.sessions_30d),
      },
      {
        id: "actions",
        header: "",
        meta: { label: "Thao tác", align: "right" },
        enableSorting: false,
        enableHiding: false,
        cell: ({ row }) => (
          <div className="flex items-center justify-end gap-1">
            <Button
              variant="ghost"
              size="sm"
              className="h-7"
              onClick={() => ping.mutate(row.original.id)}
              disabled={ping.isPending}
            >
              <Activity className="size-3.5" /> Ping
            </Button>
            {canManage ? (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="size-7"
                    aria-label={`Thao tác với ${row.original.domain}`}
                  >
                    <MoreHorizontal className="size-4" />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem
                    onClick={() => {
                      setEditing(row.original)
                      setFormOpen(true)
                    }}
                  >
                    Sửa website
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem
                    variant="destructive"
                    onClick={() => {
                      if (window.confirm(`Xóa ${row.original.domain}?`)) {
                        remove.mutate(row.original.id)
                      }
                    }}
                  >
                    Xóa
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            ) : null}
          </div>
        ),
      },
    ],
    [canManage, ping, remove, setStatus],
  )

  const cloakedColumns: DtColumn<CloakedDomain>[] = [
    {
      accessorKey: "domain",
      header: "Domain bọc",
      meta: { label: "Domain bọc" },
      enableHiding: false,
      cell: ({ row }) => <span className="font-medium">{row.original.domain}</span>,
    },
    {
      accessorKey: "website_domain",
      header: "Trỏ về",
      meta: { label: "Trỏ về" },
      cell: ({ row }) => row.original.website_domain ?? `#${row.original.website_id}`,
    },
    ...GEO.map(
      (g): DtColumn<CloakedDomain> => ({
        id: g.kind,
        accessorFn: (r) => r[`${g.kind}_name`] ?? "",
        header: g.label,
        meta: { label: g.label },
        cell: ({ row }) =>
          row.original[`${g.kind}_name`] ?? <span className="text-muted-foreground">—</span>,
      }),
    ),
    {
      accessorKey: "is_active",
      header: "Đang dùng",
      meta: { label: "Đang dùng" },
      cell: ({ row }) => (
        <Badge variant="outline" className="font-normal">
          {row.original.is_active ? "có" : "không"}
        </Badge>
      ),
    },
    {
      id: "actions",
      header: "",
      meta: { label: "Thao tác", align: "right" },
      enableSorting: false,
      cell: ({ row }) =>
        canManage ? (
          <Button
            size="sm"
            variant="ghost"
            className="text-critical hover:text-critical"
            onClick={() => removeCloaked.mutate(row.original.id)}
          >
            <Trash2 className="size-3.5" />
            <span className="sr-only">Xóa</span>
          </Button>
        ) : null,
    },
  ]

  const logColumns: DtColumn<UptimeLog>[] = [
    {
      accessorKey: "checked_at",
      header: "Lúc",
      meta: { label: "Lúc" },
      enableHiding: false,
      cell: ({ row }) => <span className="num text-sm">{dateTime(row.original.checked_at)}</span>,
    },
    {
      accessorKey: "website_domain",
      header: "Website",
      meta: { label: "Website" },
      cell: ({ row }) => row.original.website_domain ?? `#${row.original.website_id}`,
    },
    {
      accessorKey: "is_up",
      header: "Kết quả",
      meta: { label: "Kết quả" },
      cell: ({ row }) => (
        <Badge
          variant="outline"
          className={
            row.original.is_up
              ? "border-good/35 text-good-fg bg-good/10 dark:text-good"
              : "border-critical/40 text-critical bg-critical/10"
          }
        >
          {row.original.is_up ? "vào được" : "DOWN"}
        </Badge>
      ),
    },
    {
      accessorKey: "status_code",
      header: "HTTP",
      meta: { label: "HTTP", align: "right" },
      cell: ({ row }) => row.original.status_code ?? "—",
    },
    {
      accessorKey: "response_ms",
      header: "Phản hồi",
      meta: { label: "Phản hồi", align: "right" },
      cell: ({ row }) => (row.original.response_ms ? `${row.original.response_ms}ms` : "—"),
    },
    {
      accessorKey: "error",
      header: "Lỗi",
      meta: { label: "Lỗi" },
      cell: ({ row }) =>
        row.original.error ? (
          <span className="text-critical text-xs">{row.original.error}</span>
        ) : (
          "—"
        ),
    },
  ]

  return (
    <>
      <PageHeader
        title="Websites & Domain bọc"
        description="Mỗi site cần GA4 Property ID, nếu không traffic của nó không vào được bảng lương."
        feature="F-06"
        actions={
          canManage ? (
            <>
              <Button
                variant="outline"
                onClick={() => checkAll.mutate()}
                disabled={checkAll.isPending}
              >
                <RefreshCw className="size-4" />
                {checkAll.isPending ? "Đang kiểm…" : "Ping tất cả"}
              </Button>
              <Button
                onClick={() => {
                  setEditing(null)
                  setFormOpen(true)
                }}
              >
                <Plus className="size-4" /> Thêm website
              </Button>
            </>
          ) : null
        }
      />

      <StatGrid>
        <StatCard label="Tổng website" value={n(rows.length)} hint="vệ tinh đang quản" />
        <StatCard
          label="Không vào được"
          value={n(rows.filter((w) => w.status === "down").length)}
          higherIsBetter={false}
          hint="cron uptime báo DOWN"
        />
        <StatCard
          label="Chưa gắn GA4"
          value={n(rows.filter((w) => !w.ga4_property_id).length)}
          higherIsBetter={false}
          hint="traffic không tính được"
        />
        <StatCard label="Sessions 30 ngày" value={nc(rows.reduce((a, w) => a + w.sessions_30d, 0))} />
      </StatGrid>

      <Tabs defaultValue="sites">
        <TabsList>
          <TabsTrigger value="sites">Website ({rows.length})</TabsTrigger>
          <TabsTrigger value="cloaked">Domain bọc ({(cloaked.data ?? []).length})</TabsTrigger>
          <TabsTrigger value="uptime">Log uptime</TabsTrigger>
        </TabsList>

        <TabsContent value="sites" className="mt-4">
          <DataTable
            data={rows}
            columns={columns}
            loading={isLoading}
            searchPlaceholder="Tìm domain gốc hoặc domain bọc…"
            pageSize={25}
          />
        </TabsContent>

        <TabsContent value="cloaked" className="mt-4">
          <DataTable
            data={(cloaked.data ?? []).filter((c) =>
              GEO.every(
                (g) => geoFilter[g.kind] === "all" || String(c[`${g.kind}_id`]) === geoFilter[g.kind],
              ),
            )}
            columns={cloakedColumns}
            toolbar={
              <>
                {GEO.map((g) => (
                  <CatalogSelect
                    key={g.kind}
                    kind={g.kind}
                    label={`Lọc theo ${g.label.toLowerCase()}`}
                    value={geoFilter[g.kind]}
                    onChange={(v) => setGeoFilter((x) => ({ ...x, [g.kind]: v }))}
                    emptyLabel={`Mọi ${g.label.toLowerCase()}`}
                  />
                ))}
              </>
            }
            loading={cloaked.isLoading}
            searchPlaceholder="Tìm domain bọc…"
            pageSize={25}
            actions={
              canManage ? (
                <Button onClick={() => setCloakedOpen(true)}>
                  <Plus className="size-4" /> Thêm domain bọc
                </Button>
              ) : null
            }
            emptyTitle="Chưa khai domain bọc nào"
          />
        </TabsContent>

        <TabsContent value="uptime" className="mt-4 space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Cách hệ thống kết luận site DOWN</CardTitle>
              <CardDescription>
                Ping thất bại được thử lại một lần trước khi kết luận, và Telegram chỉ bắn khi
                trạng thái VỪA đổi từ chạy sang DOWN — không bắn mỗi lần cron chạy, vì cứ 15 phút
                một tin thì không ai đọc nữa.
              </CardDescription>
            </CardHeader>
          </Card>
          <DataTable
            data={logs.data ?? []}
            columns={logColumns}
            loading={logs.isLoading}
            searchPlaceholder="Tìm website…"
            pageSize={25}
            emptyTitle="Chưa có log uptime"
            emptyDescription='Bấm "Ping tất cả" hoặc bật scheduler để cron tự kiểm.'
          />
        </TabsContent>
      </Tabs>

      <WebsiteFormDialog
        key={editing?.id ?? "new"}
        site={editing}
        open={formOpen}
        onClose={() => {
          setFormOpen(false)
          setEditing(null)
        }}
      />
      <CloakedDialog open={cloakedOpen} onClose={() => setCloakedOpen(false)} />
    </>
  )
}
