import { useMemo, useState } from "react"
import { keepPreviousData, useQuery } from "@tanstack/react-query"
import { ExternalLink, Info, Pencil, Plus, RefreshCw, Save, Trash2 } from "lucide-react"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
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
import { PageHeader } from "@/components/common/page-header"
import { StatCard } from "@/components/common/stat-card"
import { StatGrid } from "@/components/common/stat-grid"
import { DataTable } from "@/components/common/data-table"
import { TrafficChart } from "@/components/charts/traffic-chart"
import { useAction } from "@/hooks/use-action"
import { ds } from "@/lib/data-source"
import { DATE_PRESETS, presetRange, todayInput, type DatePreset } from "@/lib/period"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { date as fmtDate, dayMonth, n, nc, pct } from "@/lib/format"
import { atLeast, useAuth } from "@/stores/auth"
import type { Website } from "@/types"

/** Tạo mới, hoặc sửa khi có `record` (F-G-09). Nơi gọi đặt key theo record.id để form khởi tạo lại. */
function RecordDialog({
  open,
  onClose,
  record,
}: {
  open: boolean
  onClose: () => void
  record?: Record<string, unknown> | null
}) {
  const str = (v: unknown) => (v == null ? "" : String(v))
  const [websiteId, setWebsiteId] = useState(str(record?.website_id))
  const [fanpageId, setFanpageId] = useState(str(record?.fanpage_id))
  const [slug, setSlug] = useState(str(record?.slug))
  const [views, setViews] = useState(record ? str(record.views) : "0")
  const [recordedOn, setRecordedOn] = useState(str(record?.recorded_on))
  const [note, setNote] = useState(str(record?.note))

  const sites = useQuery({ queryKey: qk.websites, queryFn: ds.websites })
  const pages = useQuery({ queryKey: qk.fanpages(), queryFn: () => ds.fanpages() })

  const body = () => ({
    website_id: websiteId ? Number(websiteId) : null,
    fanpage_id: fanpageId ? Number(fanpageId) : null,
    slug: slug || null,
    views: Number(views) || 0,
    note: note || null,
  })
  const create = useAction({
    run: () =>
      record
        ? ds.updateTrafficRecord(Number(record.id), {
            ...body(),
            ...(recordedOn ? { recorded_on: recordedOn } : {}),
          })
        : ds.createTrafficRecord(body()),
    success: record ? "Đã sửa bản ghi traffic." : "Đã ghi nhận traffic.",
    invalidate: [qk.trafficRecords()],
    onDone: onClose,
  })

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            {record ? "Sửa bản ghi traffic" : "Ghi nhận traffic Ads thủ công"}
          </DialogTitle>
          <DialogDescription>
            Số nhập tay được giữ RIÊNG, không trộn vào bảng traffic GA4 — nếu trộn thì những link
            GA4 cũng đếm sẽ bị cộng đôi.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="rsite">Website</Label>
              <Select value={websiteId} onValueChange={setWebsiteId}>
                <SelectTrigger id="rsite">
                  <SelectValue placeholder="Chọn site…" />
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
            <div className="grid gap-2">
              <Label htmlFor="rpage">Fanpage</Label>
              <Select value={fanpageId} onValueChange={setFanpageId}>
                <SelectTrigger id="rpage">
                  <SelectValue placeholder="Không gắn" />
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
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="rslug">Slug / đường dẫn</Label>
              <Input id="rslug" value={slug} onChange={(e) => setSlug(e.target.value)} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="rviews">Lượt xem</Label>
              <Input
                id="rviews"
                type="number"
                value={views}
                onChange={(e) => setViews(e.target.value)}
              />
            </div>
          </div>
          {record ? (
            <div className="grid gap-2">
              <Label htmlFor="rdate">Ngày ghi nhận</Label>
              <Input
                id="rdate"
                type="date"
                value={recordedOn}
                onChange={(e) => setRecordedOn(e.target.value)}
              />
            </div>
          ) : null}
          <div className="grid gap-2">
            <Label htmlFor="rnote">Ghi chú</Label>
            <Input id="rnote" value={note} onChange={(e) => setNote(e.target.value)} />
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          {/* Khong chon website lan fanpage thi ban ghi khong thuoc ve ai —
              backend tu choi, nen chan ngay o nut cho khoi mat mot vong goi. */}
          <Button
            onClick={() => create.mutate()}
            disabled={create.isPending || (!websiteId && !fanpageId)}
          >
            {create.isPending ? "Đang lưu…" : record ? "Lưu" : "Ghi nhận"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

const ALL = "all"

/** Gia tri khac nhau cua mot cot chuoi, bo trong, xep A-Z — dung cho o loc. */
function distinct(rows: Record<string, unknown>[], key: string): string[] {
  const set = new Set<string>()
  for (const r of rows) {
    const v = r[key]
    if (v != null && v !== "") set.add(String(v))
  }
  return [...set].sort((a, b) => a.localeCompare(b, "vi"))
}

function FilterSelect({
  label,
  value,
  onChange,
  options,
  allLabel,
  className = "w-40",
}: {
  label: string
  value: string
  onChange: (v: string) => void
  options: { value: string; label: string }[]
  allLabel: string
  className?: string
}) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger className={className} aria-label={label}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent className="max-h-72">
        <SelectItem value={ALL}>{allLabel}</SelectItem>
        {options.map((o) => (
          <SelectItem key={o.value} value={o.value}>
            {o.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

function DateRangeInputs({
  from,
  to,
  onFrom,
  onTo,
}: {
  from: string
  to: string
  onFrom: (v: string) => void
  onTo: (v: string) => void
}) {
  return (
    <>
      <Input
        type="date"
        className="w-40"
        aria-label="Từ ngày"
        value={from}
        max={to || undefined}
        onChange={(e) => onFrom(e.target.value)}
      />
      <Input
        type="date"
        className="w-40"
        aria-label="Đến ngày"
        value={to}
        min={from || undefined}
        onChange={(e) => onTo(e.target.value)}
      />
    </>
  )
}

/** F-10-02 — tab ghi nhan tay: loc thoi gian (6 moc + tuy chon), fanpage, chu de, quoc gia, ngon ngu. */
function RecordsTab({ columns }: { columns: DtColumn<Record<string, unknown>>[] }) {
  const [preset, setPreset] = useState<DatePreset>("all")
  const [from, setFrom] = useState("")
  const [to, setTo] = useState("")
  const [fanpage, setFanpage] = useState(ALL)
  const [topic, setTopic] = useState(ALL)
  const [country, setCountry] = useState(ALL)
  const [lang, setLang] = useState(ALL)

  const range = preset === "custom" ? { from, to } : presetRange(preset)
  const params = {
    date_from: range.from || undefined,
    date_to: range.to || undefined,
    fanpage_id: fanpage === ALL ? undefined : Number(fanpage),
    limit: 2000,
  }
  const records = useQuery({
    queryKey: qk.trafficRecords(params),
    queryFn: () => ds.trafficRecords(params),
    placeholderData: keepPreviousData,
  })
  const pages = useQuery({ queryKey: qk.fanpages(), queryFn: () => ds.fanpages() })
  const all = useMemo(() => records.data ?? [], [records.data])
  const rows = useMemo(
    () =>
      all.filter(
        (r) =>
          (topic === ALL || r.topic === topic) &&
          (country === ALL || r.country_code === country) &&
          (lang === ALL || r.language_code === lang),
      ),
    [all, topic, country, lang],
  )
  const views = rows.reduce((a, r) => a + Number(r.views ?? 0), 0)
  const asOpts = (xs: string[]) => xs.map((x) => ({ value: x, label: x }))

  return (
    <div className="space-y-4">
      <StatGrid className="mb-0">
        <StatCard label="Tổng views" value={nc(views)} />
        <StatCard label="Số link / bài" value={n(rows.length)} />
        <StatCard label="Views TB / link" value={rows.length ? nc(views / rows.length) : "—"} />
      </StatGrid>
      <DataTable
        data={rows}
        columns={columns}
        loading={records.isLoading}
        searchPlaceholder="Tìm domain, slug…"
        pageSize={25}
        toolbar={
          <>
            <FilterSelect
              label="Khoảng thời gian"
              value={preset}
              onChange={(v) => setPreset(v as DatePreset)}
              options={DATE_PRESETS.filter((p) => p.value !== "all").map((p) => ({
                value: p.value,
                label: p.label,
              }))}
              allLabel="Mọi thời gian"
              className="w-36"
            />
            {preset === "custom" ? (
              <DateRangeInputs from={from} to={to} onFrom={setFrom} onTo={setTo} />
            ) : null}
            <FilterSelect
              label="Fanpage"
              value={fanpage}
              onChange={setFanpage}
              options={(pages.data ?? []).map((p) => ({ value: String(p.id), label: p.name }))}
              allLabel="Mọi fanpage"
            />
            <FilterSelect
              label="Chủ đề"
              value={topic}
              onChange={setTopic}
              options={asOpts(distinct(all, "topic"))}
              allLabel="Mọi chủ đề"
              className="w-36"
            />
            <FilterSelect
              label="Quốc gia"
              value={country}
              onChange={setCountry}
              options={asOpts(distinct(all, "country_code"))}
              allLabel="Mọi quốc gia"
              className="w-32"
            />
            <FilterSelect
              label="Ngôn ngữ"
              value={lang}
              onChange={setLang}
              options={asOpts(distinct(all, "language_code"))}
              allLabel="Mọi ngôn ngữ"
              className="w-32"
            />
          </>
        }
        emptyTitle={all.length ? "Không có bản ghi khớp bộ lọc" : "Chưa có bản ghi traffic tay nào"}
        emptyDescription='Dùng khi site chưa gắn GA4, hoặc cần đo một link riêng. Bấm "Ghi nhận tay".'
      />
    </div>
  )
}

type PivotDay = { ga4_sessions: number; page_views: number; fb_clicks: number }

/** F-10-07/08 — pivot domain x ngay, loc so ngay / Tu-Den / nha quang cao / quoc gia. */
function PivotTab() {
  const [span, setSpan] = useState("14")
  const [from, setFrom] = useState("")
  const [to, setTo] = useState("")
  const [advertiser, setAdvertiser] = useState(ALL)
  const [country, setCountry] = useState(ALL)
  const websites = useQuery({ queryKey: qk.websites, queryFn: ds.websites })

  const advertisers = useMemo(
    () => distinct((websites.data ?? []) as unknown as Record<string, unknown>[], "advertiser"),
    [websites.data],
  )
  const countries = useMemo(() => {
    const m = new Map<number, string>()
    for (const w of websites.data ?? []) {
      if (w.country_id) m.set(w.country_id, w.country_name ?? `#${w.country_id}`)
    }
    return [...m].map(([id, name]) => ({ value: String(id), label: name }))
  }, [websites.data])

  const params = {
    ...(span === "custom"
      ? { date_from: from || undefined, date_to: to || undefined }
      : { days: Number(span) }),
    advertiser: advertiser === ALL ? undefined : advertiser,
    country_id: country === ALL ? undefined : Number(country),
  }
  const pivot = useQuery({
    queryKey: qk.trafficByWebsite(params),
    queryFn: () => ds.trafficByWebsite(params),
    placeholderData: keepPreviousData,
  })
  const data = useMemo(() => pivot.data ?? [], [pivot.data])

  // Cot ngay lay tu du lieu that, moi nhat ben trai. Qua 31 ngay thi bang qua
  // rong de doc — chi giu cot tong.
  const dates = useMemo(() => {
    const set = new Set<string>()
    for (const r of data) for (const d of Object.keys((r.days ?? {}) as object)) set.add(d)
    return [...set].sort().reverse()
  }, [data])
  const showDays = dates.length > 0 && dates.length <= 31

  const columns = useMemo(
    () =>
      [
        {
          accessorKey: "domain",
          header: "Domain",
          meta: { label: "Domain" },
          enableHiding: false,
          cell: ({ row }) => <span className="font-medium">{String(row.original.domain)}</span>,
        },
        {
          accessorKey: "total",
          header: "Tổng GA4",
          meta: { label: "Tổng GA4", align: "right" },
          cell: ({ row }) => <span className="font-medium">{nc(Number(row.original.total))}</span>,
        },
        ...(showDays
          ? dates.map(
              (d): DtColumn<Record<string, unknown>> => ({
                id: d,
                accessorFn: (r) =>
                  ((r.days ?? {}) as Record<string, PivotDay>)[d]?.ga4_sessions ?? 0,
                header: dayMonth(d),
                meta: { label: dayMonth(d), align: "right" },
                cell: ({ row }) => {
                  const v = ((row.original.days ?? {}) as Record<string, PivotDay>)[d]
                  return v ? (
                    n(v.ga4_sessions)
                  ) : (
                    <span className="text-muted-foreground">—</span>
                  )
                },
              }),
            )
          : []),
      ] as DtColumn<Record<string, unknown>>[],
    [dates, showDays],
  )

  return (
    <DataTable
      data={data}
      columns={columns}
      loading={pivot.isLoading}
      searchPlaceholder="Tìm domain…"
      pageSize={25}
      toolbar={
        <>
          <Select value={span} onValueChange={setSpan}>
            <SelectTrigger className="w-32" aria-label="Số ngày">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {["7", "14", "30", "90"].map((d) => (
                <SelectItem key={d} value={d}>
                  {d} ngày
                </SelectItem>
              ))}
              <SelectItem value="custom">Từ / Đến</SelectItem>
            </SelectContent>
          </Select>
          {span === "custom" ? (
            <DateRangeInputs from={from} to={to} onFrom={setFrom} onTo={setTo} />
          ) : null}
          <FilterSelect
            label="Nhà quảng cáo"
            value={advertiser}
            onChange={setAdvertiser}
            options={advertisers.map((a) => ({ value: a, label: a }))}
            allLabel="Mọi nhà QC"
          />
          <FilterSelect
            label="Quốc gia"
            value={country}
            onChange={setCountry}
            options={countries}
            allLabel="Mọi quốc gia"
            className="w-36"
          />
        </>
      }
      emptyTitle="Không có traffic GA4 trong khoảng này"
      emptyDescription="Đổi khoảng ngày / bộ lọc, hoặc bấm Đồng bộ GA4."
    />
  )
}

/** F-10-13 — doanh thu theo quoc gia, bam mot dong domain de xem rieng site do. */
function RevenueByCountry({ days }: { days: number }) {
  const [site, setSite] = useState(ALL)
  const sites = useQuery({ queryKey: qk.websites, queryFn: ds.websites })
  const params = { days, website_id: site === ALL ? undefined : Number(site) }
  const rows = useQuery({
    queryKey: qk.revenueByCountry(params),
    queryFn: () => ds.revenueByCountry(params),
    placeholderData: keepPreviousData,
  })
  const data = rows.data ?? []
  const total = data.reduce((a, r) => a + Number(r.revenue_usd ?? 0), 0)
  return (
    <Card>
      <CardHeader className="flex-row flex-wrap items-start justify-between gap-2">
        <div>
          <CardTitle className="text-base">Theo quốc gia · {days} ngày</CardTitle>
          <CardDescription>
            Dòng nhập không ghi quốc gia được gộp vào "ALL".
          </CardDescription>
        </div>
        <FilterSelect
          label="Website"
          value={site}
          onChange={setSite}
          options={(sites.data ?? []).map((w) => ({ value: String(w.id), label: w.domain }))}
          allLabel="Mọi website"
          className="w-48"
        />
      </CardHeader>
      <CardContent>
        {data.length === 0 ? (
          <p className="text-muted-foreground text-sm">
            {rows.isLoading ? "Đang tải…" : "Chưa có doanh thu trong khoảng này."}
          </p>
        ) : (
          <table className="w-full text-sm">
            <thead className="text-muted-foreground text-xs">
              <tr className="border-b">
                <th className="py-1.5 text-left font-medium">Quốc gia</th>
                <th className="py-1.5 text-right font-medium">Doanh thu</th>
                <th className="py-1.5 text-right font-medium">Tỉ trọng</th>
                <th className="py-1.5 text-right font-medium">Impressions</th>
                <th className="py-1.5 text-right font-medium">eCPM</th>
              </tr>
            </thead>
            <tbody className="num">
              {data.map((r) => (
                <tr key={String(r.country_code)} className="border-b last:border-0">
                  <td className="py-1.5 font-medium">{String(r.country_code)}</td>
                  <td className="py-1.5 text-right">${Number(r.revenue_usd).toFixed(2)}</td>
                  <td className="py-1.5 text-right">
                    {total ? pct(Number(r.revenue_usd) / total, 1) : "—"}
                  </td>
                  <td className="py-1.5 text-right">{nc(Number(r.impressions))}</td>
                  <td className="py-1.5 text-right">${Number(r.ecpm).toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </CardContent>
    </Card>
  )
}

function RevenueTab() {
  const [days, setDays] = useState(30)
  const rows = useQuery({ queryKey: qk.revenue({ days }), queryFn: () => ds.revenue({ days }) })
  const summary = useQuery({
    queryKey: qk.revenueSummary(days),
    queryFn: () => ds.revenueSummary(days),
  })
  const sites = useQuery({ queryKey: qk.websites, queryFn: ds.websites })

  const [draft, setDraft] = useState<Record<string, { revenue: string; impressions: string }>>({})
  const [newSite, setNewSite] = useState("")
  const [newDate, setNewDate] = useState(todayInput)
  const [newRev, setNewRev] = useState("0")
  const [newImp, setNewImp] = useState("0")

  const save = useAction({
    run: () =>
      ds.saveRevenue(
        Object.entries(draft).map(([key, v]) => {
          const [websiteId, d, country] = key.split("|")
          return {
            website_id: Number(websiteId),
            date: d,
            country_code: country || "ALL",
            revenue_usd: Number(v.revenue) || 0,
            impressions: Number(v.impressions) || 0,
          }
        }),
      ),
    success: "Đã lưu doanh thu.",
    invalidate: [qk.revenue({ days }), qk.revenueSummary(days), ["revenue", "by-country"]],
    onDone: () => setDraft({}),
  })

  const addRow = useAction({
    run: () =>
      ds.saveRevenue([
        {
          website_id: Number(newSite),
          date: newDate,
          country_code: "ALL",
          revenue_usd: Number(newRev) || 0,
          impressions: Number(newImp) || 0,
        },
      ]),
    success: "Đã thêm dòng doanh thu.",
    invalidate: [qk.revenue({ days }), qk.revenueSummary(days), ["revenue", "by-country"]],
  })

  const data = (rows.data ?? []) as Record<string, unknown>[]

  return (
    <div className="space-y-4">
      <StatGrid className="mb-0">
        <StatCard
          label={`Doanh thu ${days} ngày`}
          value={`$${Number(summary.data?.revenue_usd ?? 0).toFixed(2)}`}
        />
        <StatCard label="Impressions" value={nc(Number(summary.data?.impressions ?? 0))} />
        <StatCard label="Clicks" value={nc(Number(summary.data?.clicks ?? 0))} />
        <StatCard
          label="eCPM trung bình"
          value={`$${Number(summary.data?.ecpm ?? 0).toFixed(3)}`}
          hint="tổng doanh thu / tổng impressions × 1000"
        />
      </StatGrid>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Thêm dòng doanh thu</CardTitle>
          <CardDescription>
            eCPM không lưu trong DB — luôn tính từ doanh thu / impressions. Lưu sẵn một cột eCPM là
            cách nhanh nhất để hai chỗ hiện hai số khác nhau.
          </CardDescription>
        </CardHeader>
        <CardHeader className="flex-row flex-wrap items-end gap-2 pt-0">
          <div className="grid gap-1.5">
            <Label htmlFor="nsite">Website</Label>
            <Select value={newSite} onValueChange={setNewSite}>
              <SelectTrigger id="nsite" className="w-44">
                <SelectValue placeholder="Chọn site…" />
              </SelectTrigger>
              <SelectContent className="max-h-72">
                {(sites.data ?? []).map((w: Website) => (
                  <SelectItem key={w.id} value={String(w.id)}>
                    {w.domain}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="ndate">Ngày</Label>
            <Input
              id="ndate"
              type="date"
              className="w-40"
              value={newDate}
              onChange={(e) => setNewDate(e.target.value)}
            />
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="nrev">Doanh thu (USD)</Label>
            <Input
              id="nrev"
              type="number"
              step="0.01"
              className="w-32"
              value={newRev}
              onChange={(e) => setNewRev(e.target.value)}
            />
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="nimp">Impressions</Label>
            <Input
              id="nimp"
              type="number"
              className="w-32"
              value={newImp}
              onChange={(e) => setNewImp(e.target.value)}
            />
          </div>
          <Button size="sm" onClick={() => addRow.mutate()} disabled={!newSite || addRow.isPending}>
            <Plus className="size-4" /> Thêm
          </Button>
        </CardHeader>
      </Card>

      <DataTable
        data={data}
        columns={
          [
            {
              accessorKey: "date",
              header: "Ngày",
              meta: { label: "Ngày" },
              cell: ({ row }) => (
                <span className="num text-sm">{fmtDate(String(row.original.date))}</span>
              ),
            },
            {
              accessorKey: "website_domain",
              header: "Domain",
              meta: { label: "Domain" },
              cell: ({ row }) => (
                <span className="font-medium">{String(row.original.website_domain ?? "—")}</span>
              ),
            },
            {
              accessorKey: "country_code",
              header: "Quốc gia",
              meta: { label: "Quốc gia" },
            },
            {
              accessorKey: "revenue_usd",
              header: "Doanh thu",
              meta: { label: "Doanh thu", align: "right" },
              cell: ({ row }) => {
                const key = `${row.original.website_id}|${row.original.date}|${row.original.country_code}`
                return (
                  <Input
                    type="number"
                    step="0.01"
                    className="h-8 w-24 text-right"
                    value={draft[key]?.revenue ?? String(row.original.revenue_usd)}
                    onChange={(e) =>
                      setDraft((d) => ({
                        ...d,
                        [key]: {
                          revenue: e.target.value,
                          impressions:
                            d[key]?.impressions ?? String(row.original.impressions ?? 0),
                        },
                      }))
                    }
                    aria-label="Doanh thu"
                  />
                )
              },
            },
            {
              accessorKey: "impressions",
              header: "Impressions",
              meta: { label: "Impressions", align: "right" },
              cell: ({ row }) => {
                const key = `${row.original.website_id}|${row.original.date}|${row.original.country_code}`
                return (
                  <Input
                    type="number"
                    className="h-8 w-28 text-right"
                    value={draft[key]?.impressions ?? String(row.original.impressions)}
                    onChange={(e) =>
                      setDraft((d) => ({
                        ...d,
                        [key]: {
                          revenue: d[key]?.revenue ?? String(row.original.revenue_usd ?? 0),
                          impressions: e.target.value,
                        },
                      }))
                    }
                    aria-label="Impressions"
                  />
                )
              },
            },
            {
              accessorKey: "ecpm",
              header: "eCPM",
              meta: { label: "eCPM", align: "right" },
              cell: ({ row }) => `$${Number(row.original.ecpm ?? 0).toFixed(3)}`,
            },
          ] as DtColumn<Record<string, unknown>>[]
        }
        loading={rows.isLoading}
        pageSize={25}
        actions={
          <>
            <Select value={String(days)} onValueChange={(v) => setDays(Number(v))}>
              <SelectTrigger className="w-28">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {[7, 30, 90].map((d) => (
                  <SelectItem key={d} value={String(d)}>
                    {d} ngày
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Button
              onClick={() => save.mutate()}
              disabled={Object.keys(draft).length === 0 || save.isPending}
            >
              <Save className="size-4" />
              {Object.keys(draft).length ? `Lưu ${Object.keys(draft).length} dòng` : "Chưa sửa gì"}
            </Button>
          </>
        }
        emptyTitle="Chưa có dòng doanh thu nào"
        emptyDescription="Thêm dòng ở trên, hoặc đẩy số vào qua API."
      />

      <RevenueByCountry days={days} />
    </div>
  )
}

export default function TrafficPage() {
  const me = useAuth((s) => s.user)
  const canManage = atLeast(me, "manager")
  // Ghi nhan tay: tao / sua / xoa + pivot la RequireLeader (F-10-03, F-10-07/09).
  const canLead = atLeast(me, "leader")
  const [range, setRange] = useState<7 | 30 | 90>(30)
  const [recordOpen, setRecordOpen] = useState(false)
  const [editingRecord, setEditingRecord] = useState<Record<string, unknown> | null>(null)

  const traffic = useQuery({ queryKey: qk.traffic(range), queryFn: () => ds.traffic(range) })
  const websites = useQuery({ queryKey: qk.websites, queryFn: ds.websites })
  const records = useQuery({ queryKey: qk.trafficRecords(), queryFn: () => ds.trafficRecords() })

  const unattributed = useQuery({
    queryKey: qk.trafficUnattributed(range),
    queryFn: () => ds.trafficUnattributed(range),
    enabled: canManage,
  })

  const sync = useAction({
    run: ds.syncGa4,
    success: (r) =>
      r.ok
        ? `Đồng bộ ${r.rows ?? 0} dòng, ${r.page_rows ?? 0} đường dẫn từ ${r.sites ?? 0} site.`
        : String(r.message ?? "Không đồng bộ được."),
    invalidate: [
      qk.traffic(range),
      qk.websites,
      qk.kpi(),
      qk.queues,
      qk.trafficUnattributed(range),
    ],
  })
  const removeRecord = useAction({
    run: (id: number) => ds.deleteTrafficRecord(id),
    success: "Đã xóa bản ghi.",
    invalidate: [qk.trafficRecords()],
  })

  const totals = useMemo(() => {
    const d = traffic.data ?? []
    const ga4 = d.reduce((a, x) => a + x.ga4_sessions, 0)
    const fb = d.reduce((a, x) => a + x.fb_clicks, 0)
    const views = d.reduce((a, x) => a + x.page_views, 0)
    return { ga4, fb, views, gap: ga4 ? (fb - ga4) / ga4 : null }
  }, [traffic.data])

  const missingGa4 = (websites.data ?? []).filter((w) => !w.ga4_property_id).length

  const siteColumns: DtColumn<Website>[] = useMemo(
    () => [
      {
        accessorKey: "domain",
        header: "Website",
        meta: { label: "Website" },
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
        accessorKey: "ga4_property_id",
        header: "GA4 Property",
        meta: { label: "GA4 Property" },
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
        accessorKey: "sessions_30d",
        header: "Sessions 30N",
        meta: { label: "Sessions 30N", align: "right" },
        cell: ({ row }) => nc(row.original.sessions_30d),
      },
      {
        accessorKey: "posts_count",
        header: "Bài",
        meta: { label: "Bài", align: "right" },
        cell: ({ row }) => n(row.original.posts_count),
      },
      {
        id: "per_post",
        accessorFn: (r) => (r.posts_count ? r.sessions_30d / r.posts_count : 0),
        header: "Sessions / bài",
        meta: { label: "Sessions / bài", align: "right" },
        sortFn: "basic",
        cell: ({ row }) =>
          row.original.posts_count
            ? Math.round(row.original.sessions_30d / row.original.posts_count).toLocaleString(
                "vi-VN",
              )
            : "—",
      },
    ],
    [],
  )

  const recordColumns: DtColumn<Record<string, unknown>>[] = useMemo(
    () => [
      {
        accessorKey: "recorded_on",
        header: "Ngày",
        meta: { label: "Ngày" },
        enableHiding: false,
        cell: ({ row }) => (
          <span className="num text-sm">{fmtDate(String(row.original.recorded_on))}</span>
        ),
      },
      {
        accessorKey: "website_domain",
        header: "Domain / Slug",
        meta: { label: "Domain / Slug" },
        cell: ({ row }) => (
          <div className="min-w-0">
            <p className="truncate text-sm font-medium">
              {String(row.original.website_domain ?? "—")}
            </p>
            <p className="text-muted-foreground truncate text-xs">
              {String(row.original.slug ?? row.original.url ?? "")}
            </p>
          </div>
        ),
      },
      {
        accessorKey: "fanpage_name",
        header: "Fanpage",
        meta: { label: "Fanpage" },
        cell: ({ row }) => String(row.original.fanpage_name ?? "—"),
      },
      {
        accessorKey: "topic",
        header: "Chủ đề",
        meta: { label: "Chủ đề" },
        cell: ({ row }) => String(row.original.topic ?? "—"),
      },
      {
        id: "geo",
        accessorFn: (r) => `${r.country_code ?? ""}/${r.language_code ?? ""}`,
        header: "Geo / Lang",
        meta: { label: "Geo / Lang" },
        cell: ({ row }) =>
          row.original.country_code || row.original.language_code
            ? `${row.original.country_code ?? "—"} / ${row.original.language_code ?? "—"}`
            : "—",
      },
      {
        accessorKey: "views",
        header: "Lượt xem",
        meta: { label: "Lượt xem", align: "right" },
        cell: ({ row }) => nc(Number(row.original.views)),
      },
      {
        accessorKey: "recorded_by_name",
        header: "Người ghi",
        meta: { label: "Người ghi" },
        cell: ({ row }) => String(row.original.recorded_by_name ?? "—"),
      },
      {
        accessorKey: "note",
        header: "Ghi chú",
        meta: { label: "Ghi chú" },
        cell: ({ row }) => (
          <span className="text-muted-foreground text-xs">{String(row.original.note ?? "")}</span>
        ),
      },
      {
        id: "actions",
        header: "",
        meta: { label: "Thao tác", align: "right" },
        enableSorting: false,
        cell: ({ row }) => (
          <div className="flex justify-end gap-1">
            {canLead ? (
              <>
                <Button size="sm" variant="ghost" onClick={() => setEditingRecord(row.original)}>
                  <Pencil className="size-3.5" />
                  <span className="sr-only">Sửa</span>
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  className="text-critical hover:text-critical"
                  onClick={() => removeRecord.mutate(Number(row.original.id))}
                >
                  <Trash2 className="size-3.5" />
                  <span className="sr-only">Xóa</span>
                </Button>
              </>
            ) : null}
          </div>
        ),
      },
    ],
    [removeRecord, canLead],
  )

  return (
    <>
      <PageHeader
        title="Traffic & GA4"
        description="GA4 là con số dùng để tính lương. Số FB chỉ dùng để chẩn đoán, không dùng để trả tiền."
        feature="F-10"
        actions={
          canLead ? (
            <>
              <Button variant="outline" onClick={() => setRecordOpen(true)}>
                <Plus className="size-4" /> Ghi nhận tay
              </Button>
              {canManage ? (
                <Button onClick={() => sync.mutate()} disabled={sync.isPending}>
                  <RefreshCw className="size-4" />
                  {sync.isPending ? "Đang đồng bộ…" : "Đồng bộ GA4"}
                </Button>
              ) : null}
            </>
          ) : null
        }
      />

      <StatGrid>
        <StatCard label={`GA4 sessions ${range} ngày`} value={nc(totals.ga4)} hint="số tính lương" />
        <StatCard label="FB clicks" value={nc(totals.fb)} hint="số Facebook báo" />
        <StatCard
          label="Chênh FB so với GA4"
          value={totals.gap != null ? pct(totals.gap, 1) : "—"}
          higherIsBetter={false}
          hint="chênh cao bất thường = kiểm tra domain bọc"
        />
        <StatCard label="Page views" value={nc(totals.views)} hint="tổng lượt xem trang" />
      </StatGrid>

      {missingGa4 > 0 ? (
        <Alert className="mb-4">
          <Info className="size-4" />
          <AlertTitle>{missingGa4} website chưa gắn GA4 Property ID</AlertTitle>
          <AlertDescription>
            Traffic của các site này không vào được bảng lương. Gắn Property ID ở màn Websites.
          </AlertDescription>
        </Alert>
      ) : null}

      <div className="mb-4">
        <TrafficChart
          data={traffic.data ?? []}
          loading={traffic.isLoading}
          range={range}
          onRangeChange={setRange}
        />
      </div>

      <Tabs defaultValue="sites">
        <TabsList>
          <TabsTrigger value="sites">Theo website</TabsTrigger>
          {canLead ? <TabsTrigger value="pivot">Pivot theo ngày</TabsTrigger> : null}
          <TabsTrigger value="records">Ghi nhận tay ({(records.data ?? []).length})</TabsTrigger>
          {canManage ? <TabsTrigger value="revenue">Doanh thu</TabsTrigger> : null}
          {canManage ? (
            <TabsTrigger value="unattributed">
              Không quy được
              {unattributed.data?.unattributed_sessions ? (
                <Badge variant="outline" className="border-warning/40 text-warning ml-1.5">
                  {pct(
                    unattributed.data.unattributed_sessions /
                      Math.max(1, unattributed.data.total_sessions),
                    0,
                  )}
                </Badge>
              ) : null}
            </TabsTrigger>
          ) : null}
        </TabsList>

        <TabsContent value="sites" className="mt-4">
          <DataTable
            data={websites.data ?? []}
            columns={siteColumns}
            loading={websites.isLoading}
            searchPlaceholder="Tìm domain…"
            pageSize={10}
          />
        </TabsContent>

        {canLead ? (
          <TabsContent value="pivot" className="mt-4">
            <PivotTab />
          </TabsContent>
        ) : null}

        <TabsContent value="records" className="mt-4">
          <RecordsTab columns={recordColumns} />
        </TabsContent>

        {canManage ? (
          <TabsContent value="revenue" className="mt-4">
            <RevenueTab />
          </TabsContent>
        ) : null}

        {canManage ? (
          <TabsContent value="unattributed" className="mt-4 space-y-4">
            <Alert>
              <Info className="size-4" />
              <AlertTitle>
                {nc(unattributed.data?.unattributed_sessions ?? 0)} /{" "}
                {nc(unattributed.data?.total_sessions ?? 0)} sessions {range} ngày không thuộc
                về ai
              </AlertTitle>
              <AlertDescription>
                Traffic được tính cho tác giả bài, dựa vào đuôi slug (
                <code className="font-mono text-xs">…-mã page-username</code>). Đường dẫn
                không khớp bài nào và không đọc được đuôi slug (trang chủ, chuyên mục, bài đăng
                ngoài hệ thống) thì không vào lương ai.
              </AlertDescription>
            </Alert>
            <DataTable
              data={(unattributed.data?.top ?? []) as Record<string, unknown>[]}
              columns={
                [
                  {
                    accessorKey: "page_path",
                    header: "Đường dẫn",
                    meta: { label: "Đường dẫn" },
                    enableHiding: false,
                    cell: ({ row }) => (
                      <div className="min-w-0">
                        <p className="truncate font-mono text-xs">
                          {String(row.original.page_path)}
                        </p>
                        <p className="text-muted-foreground truncate text-xs">
                          {String(row.original.host || row.original.domain)}
                        </p>
                      </div>
                    ),
                  },
                  {
                    accessorKey: "domain",
                    header: "Website",
                    meta: { label: "Website" },
                    cell: ({ row }) => String(row.original.domain),
                  },
                  {
                    accessorKey: "ga4_sessions",
                    header: "GA4 sessions",
                    meta: { label: "GA4 sessions", align: "right" },
                    cell: ({ row }) => nc(Number(row.original.ga4_sessions)),
                  },
                ] as DtColumn<Record<string, unknown>>[]
              }
              loading={unattributed.isLoading}
              searchPlaceholder="Tìm đường dẫn…"
              pageSize={25}
              emptyTitle="Mọi traffic đều đã quy được về tác giả"
              emptyDescription="Hoặc chưa đồng bộ GA4 theo đường dẫn — bấm “Đồng bộ GA4”."
            />
          </TabsContent>
        ) : null}
      </Tabs>

      <RecordDialog open={recordOpen} onClose={() => setRecordOpen(false)} />
      <RecordDialog
        key={`edit-${String(editingRecord?.id ?? 0)}`}
        open={editingRecord !== null}
        record={editingRecord}
        onClose={() => setEditingRecord(null)}
      />
    </>
  )
}
