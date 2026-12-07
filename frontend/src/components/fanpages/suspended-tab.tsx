import { useQuery } from "@tanstack/react-query"
import { ShieldCheck } from "lucide-react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { EmptyState } from "@/components/common/empty-state"
import { ChartSkeleton } from "@/components/common/loading"
import { ds } from "@/lib/data-source"
import { n } from "@/lib/format"
import { qk } from "@/lib/query"

const DIMENSIONS = [
  { key: "country", title: "Theo quốc gia", hint: "Một nước đứng đầu thường là do chính sách Meta ở nước đó, không phải do nội dung." },
  { key: "language", title: "Theo ngôn ngữ", hint: "Ngôn ngữ dồn cao mà quốc gia rải đều thì nghi nội dung dịch máy." },
  { key: "niche", title: "Theo chủ đề", hint: "Chủ đề dồn cao là dấu hiệu cả mảng nội dung đó đang bị siết." },
] as const

/**
 * F-05-32 — page bi dinh chi nhin theo ba chieu.
 *
 * Mot con so "12 page bi dinh chi" khong cho biet phai lam gi. Cung 12 page do
 * nhung dong het vao MOT quoc gia, MOT ngon ngu hay MOT chu de thi moi ra
 * nguyen nhan — nen man nay khong hien tong, chi hien ba cach chia.
 */
export function SuspendedTab() {
  const { data, isLoading } = useQuery({
    queryKey: qk.suspended,
    queryFn: ds.suspendedOverview,
  })

  if (isLoading) {
    return (
      <div className="grid gap-4 sm:grid-cols-3">
        {DIMENSIONS.map((d) => (
          <ChartSkeleton key={d.key} className="h-56 w-full" />
        ))}
      </div>
    )
  }

  const total = Object.values(data ?? {}).reduce(
    (a, rows) => Math.max(a, rows.reduce((s, r) => s + r.count, 0)),
    0,
  )

  if (total === 0) {
    return (
      <EmptyState
        icon={ShieldCheck}
        title="Không có page nào đang bị đình chỉ"
        description="Page bị Meta hạn chế sẽ hiện ở đây, tách theo quốc gia / ngôn ngữ / chủ đề để thấy nguyên nhân chung."
      />
    )
  }

  return (
    <div className="grid gap-4 sm:grid-cols-3">
      {DIMENSIONS.map((dim) => {
        const rows = data?.[dim.key] ?? []
        const max = Math.max(1, ...rows.map((r) => r.count))
        return (
          <Card key={dim.key}>
            <CardHeader>
              <CardTitle className="text-base">{dim.title}</CardTitle>
              <CardDescription>{dim.hint}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {rows.length === 0 ? (
                <p className="text-muted-foreground text-sm">Chưa phân loại được.</p>
              ) : (
                rows.map((r) => (
                  <div key={r.name} className="flex items-center gap-3 text-sm">
                    <span className="min-w-0 flex-1 truncate">{r.name}</span>
                    <div className="bg-muted h-2 w-20 shrink-0 overflow-hidden rounded-full">
                      <div
                        className="bg-critical h-full rounded-full"
                        style={{ width: `${(r.count / max) * 100}%` }}
                      />
                    </div>
                    <span className="num w-8 shrink-0 text-right">{n(r.count)}</span>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        )
      })}
    </div>
  )
}
