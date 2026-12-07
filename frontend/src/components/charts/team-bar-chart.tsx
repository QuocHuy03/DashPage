import { Bar, BarChart, CartesianGrid, LabelList, XAxis, YAxis } from "recharts"
import { Users } from "lucide-react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart"
import { ChartSkeleton } from "@/components/common/loading"
import { EmptyState } from "@/components/common/empty-state"
import { n, nc } from "@/lib/format"

/** Mot series → khong can legend, tieu de da noi ro do la gi. */
const config = {
  value: { label: "Traffic", color: "var(--chart-1)" },
} satisfies ChartConfig

export interface BarRow {
  name: string
  value: number
}

export function TeamBarChart({
  data,
  loading,
  title = "Traffic theo team",
  description = "Tháng này, xếp từ cao xuống thấp.",
}: {
  data: BarRow[]
  loading?: boolean
  title?: string
  description?: string
}) {
  const rows = [...data].sort((a, b) => b.value - a.value)

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Users className="size-4" aria-hidden /> {title}
        </CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>
        {loading ? (
          <ChartSkeleton className="h-[380px] w-full" />
        ) : rows.length === 0 || rows.every((r) => r.value === 0) ? (
          /* Luoi ke san voi cot cao 0 trong y het mot bieu do dang tai do dang.
             Chua co so thi noi thang la chua co so. */
          <EmptyState
            icon={Users}
            title="Chưa có số liệu traffic"
            description="Cần ít nhất một website đã gắn GA4 Property ID và một lần đồng bộ."
          />
        ) : (
          <ChartContainer config={config} className="h-[380px] w-full">
            <BarChart
              data={rows}
              layout="vertical"
              margin={{ left: 0, right: 48, top: 4, bottom: 4 }}
            >
              <CartesianGrid horizontal={false} stroke="var(--grid)" strokeDasharray="3 3" />
              <YAxis
                dataKey="name"
                type="category"
                tickLine={false}
                axisLine={false}
                width={92}
                tick={{ fontSize: 11 }}
              />
              <XAxis type="number" hide />
              <ChartTooltip
                cursor={false}
                content={
                  <ChartTooltipContent
                    formatter={(value) => (
                      <>
                        <span className="text-muted-foreground flex-1">Traffic</span>
                        <span className="num font-medium">{n(value as number)}</span>
                      </>
                    )}
                  />
                }
              />
              <Bar
                dataKey="value"
                fill="var(--color-value)"
                radius={[0, 4, 4, 0]}
                barSize={16}
                isAnimationActive={false}
              >
                {/* Nhan truc tiep — khong phai doi chieu legend hay hover moi doc duoc so */}
                <LabelList
                  dataKey="value"
                  position="right"
                  offset={8}
                  formatter={(v) => (typeof v === "number" ? nc(v) : "")}
                  className="fill-muted-foreground"
                  fontSize={11}
                />
              </Bar>
            </BarChart>
          </ChartContainer>
        )}
      </CardContent>
    </Card>
  )
}
