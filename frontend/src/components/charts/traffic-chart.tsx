import { useMemo, useState } from "react"
import type * as React from "react"
import { Area, AreaChart, CartesianGrid, XAxis, YAxis } from "recharts"
import { Table2, TrendingUp } from "lucide-react"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart"
import { Button } from "@/components/ui/button"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { ChartSkeleton } from "@/components/common/loading"
import { EmptyState } from "@/components/common/empty-state"
import { dayMonth, n, nc, pct } from "@/lib/format"
import type { TrafficPoint } from "@/types"

/**
 * MOT truc duy nhat: ca 2 series deu la "luot vao", cung don vi.
 * Khong bao gio dung 2 truc Y — doc kieu do la so sanh lua.
 */
const config = {
  ga4_sessions: { label: "GA4 sessions", color: "var(--chart-1)" },
  fb_clicks: { label: "FB clicks", color: "var(--chart-2)" },
} satisfies ChartConfig

/**
 * Recharts 3 xep legend theo gia tri series, nen FB (so to hon) nhay len truoc.
 * GA4 moi la so chinh nen phai doc truoc — sap lai theo ORDER, khong de thu vien quyet dinh.
 */
const ORDER = ["ga4_sessions", "fb_clicks"]

function OrderedLegend(props: React.ComponentProps<typeof ChartLegendContent>) {
  const payload = [...(props.payload ?? [])].sort(
    (a, b) => ORDER.indexOf(String(a.dataKey)) - ORDER.indexOf(String(b.dataKey)),
  )
  return <ChartLegendContent {...props} payload={payload} />
}

interface Props {
  data: TrafficPoint[]
  loading?: boolean
  range: 7 | 30 | 90
  onRangeChange: (r: 7 | 30 | 90) => void
}

export function TrafficChart({ data, loading, range, onRangeChange }: Props) {
  const [view, setView] = useState<"chart" | "table">("chart")

  const total = useMemo(
    () =>
      data.reduce(
        (acc, d) => ({
          ga4: acc.ga4 + d.ga4_sessions,
          fb: acc.fb + d.fb_clicks,
        }),
        { ga4: 0, fb: 0 },
      ),
    [data],
  )
  // Delta FB vs GA4 la mot chi so RIENG, khong phai sai so do dac
  const gap = total.ga4 ? (total.fb - total.ga4) / total.ga4 : null

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <TrendingUp className="size-4" aria-hidden /> Traffic theo ngày
        </CardTitle>
        <CardDescription>
          GA4 là số dùng để tính lương. FB clicks luôn cao hơn —
          {gap != null ? ` chênh ${pct(gap, 1)} trong kỳ này` : " chưa đủ dữ liệu so sánh"}.
        </CardDescription>
        {/* Man hep: nhom nut xuong hang rieng, khong ep tieu de co lai */}
        <CardAction className="flex items-center gap-2 max-sm:col-span-full max-sm:col-start-1 max-sm:row-span-1 max-sm:row-start-3 max-sm:mt-1 max-sm:justify-self-start">
          <ToggleGroup
            type="single"
            variant="outline"
            value={String(range)}
            onValueChange={(v) => v && onRangeChange(Number(v) as 7 | 30 | 90)}
          >
            <ToggleGroupItem value="7">7N</ToggleGroupItem>
            <ToggleGroupItem value="30">30N</ToggleGroupItem>
            <ToggleGroupItem value="90">90N</ToggleGroupItem>
          </ToggleGroup>
          <Button
            variant="outline"
            size="icon"
            onClick={() => setView((v) => (v === "chart" ? "table" : "chart"))}
            aria-label={view === "chart" ? "Xem dạng bảng" : "Xem dạng biểu đồ"}
          >
            <Table2 className="size-4" />
          </Button>
        </CardAction>
      </CardHeader>

      <CardContent>
        {loading ? (
          <ChartSkeleton className="h-[260px] w-full" />
        ) : total.ga4 === 0 && total.fb === 0 ? (
          /* Duong thang 0 keo ngang 30 ngay trong giong nhu traffic that bang 0.
             Chua dong bo lan nao va dong bo ra 0 la hai chuyen khac han nhau. */
          <EmptyState
            icon={TrendingUp}
            title="Chưa có số liệu traffic"
            description="Gắn GA4 Property ID cho website ở màn Websites, rồi bấm Đồng bộ GA4."
          />
        ) : view === "table" ? (
          <div className="scroll-thin max-h-[260px] overflow-auto rounded-md border">
            <Table>
              <TableHeader className="bg-card sticky top-0">
                <TableRow>
                  <TableHead className="h-8">Ngày</TableHead>
                  <TableHead className="h-8 text-right">GA4 sessions</TableHead>
                  <TableHead className="h-8 text-right">FB clicks</TableHead>
                  <TableHead className="h-8 text-right">Chênh</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {[...data].reverse().map((d) => (
                  <TableRow key={d.date}>
                    <TableCell className="py-1.5">{dayMonth(d.date)}</TableCell>
                    <TableCell className="num py-1.5 text-right">{n(d.ga4_sessions)}</TableCell>
                    <TableCell className="num py-1.5 text-right">{n(d.fb_clicks)}</TableCell>
                    <TableCell className="num text-muted-foreground py-1.5 text-right">
                      {pct((d.fb_clicks - d.ga4_sessions) / d.ga4_sessions, 0)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        ) : (
          <ChartContainer config={config} className="h-[260px] w-full">
            <AreaChart data={data} margin={{ left: 4, right: 8, top: 8 }}>
              <defs>
                <linearGradient id="fill-ga4" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--color-ga4_sessions)" stopOpacity={0.28} />
                  <stop offset="100%" stopColor="var(--color-ga4_sessions)" stopOpacity={0.02} />
                </linearGradient>
                <linearGradient id="fill-fb" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--color-fb_clicks)" stopOpacity={0.2} />
                  <stop offset="100%" stopColor="var(--color-fb_clicks)" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid vertical={false} stroke="var(--grid)" strokeDasharray="3 3" />
              <XAxis
                dataKey="date"
                tickFormatter={dayMonth}
                tickLine={false}
                axisLine={false}
                minTickGap={28}
                tick={{ fontSize: 11 }}
              />
              <YAxis
                tickFormatter={(v: number) => nc(v)}
                tickLine={false}
                axisLine={false}
                width={44}
                tick={{ fontSize: 11 }}
              />
              <ChartTooltip
                cursor={{ stroke: "var(--axis)", strokeWidth: 1 }}
                content={
                  <ChartTooltipContent
                    labelFormatter={(v) => dayMonth(v as string)}
                    formatter={(value, name) => (
                      <>
                        <span
                          className="size-2.5 shrink-0 rounded-[2px]"
                          style={{ background: `var(--color-${name})` }}
                        />
                        <span className="text-muted-foreground flex-1">
                          {config[name as keyof typeof config]?.label ?? name}
                        </span>
                        <span className="num font-medium">{n(value as number)}</span>
                      </>
                    )}
                  />
                }
              />
              <ChartLegend content={<OrderedLegend />} />
              {/* FB ve truoc de GA4 nam tren cung */}
              <Area
                dataKey="fb_clicks"
                type="monotone"
                fill="url(#fill-fb)"
                stroke="var(--color-fb_clicks)"
                strokeWidth={2}
                strokeDasharray="4 3"
                activeDot={{ r: 4 }}
                isAnimationActive={false}
              />
              <Area
                dataKey="ga4_sessions"
                type="monotone"
                fill="url(#fill-ga4)"
                stroke="var(--color-ga4_sessions)"
                strokeWidth={2}
                activeDot={{ r: 4 }}
                isAnimationActive={false}
              />
            </AreaChart>
          </ChartContainer>
        )}
      </CardContent>
    </Card>
  )
}
