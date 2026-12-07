import { Link } from "react-router"
import { AlertTriangle, ChevronRight, CircleCheck, CircleAlert, Clock } from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { EmptyState } from "@/components/common/empty-state"
import { cn } from "@/lib/utils"
import { n } from "@/lib/format"
import type { QueueItem } from "@/types"

/** Mau + ICON + chu. Khong bao gio chi mau. */
const TONE: Record<QueueItem["severity"], { bar: string; text: string; icon: LucideIcon }> = {
  critical: { bar: "bg-critical", text: "text-critical", icon: AlertTriangle },
  serious: { bar: "bg-serious", text: "text-foreground", icon: CircleAlert },
  warning: { bar: "bg-warning", text: "text-foreground", icon: Clock },
  good: { bar: "bg-good", text: "text-good-fg dark:text-good", icon: CircleCheck },
}

const ORDER: QueueItem["severity"][] = ["critical", "serious", "warning", "good"]

/**
 * Hang doi "can xu ly" dat NGAY DUOI KPI, truoc moi bieu do.
 * Dashboard van hanh phai tra loi "co gi dang chay sai khong", khong phai "thang nay dep khong".
 */
export function QueuePanel({ items, loading }: { items?: QueueItem[]; loading?: boolean }) {
  const rows = (items ?? [])
    .filter((i) => i.count > 0)
    .sort((a, b) => ORDER.indexOf(a.severity) - ORDER.indexOf(b.severity) || b.count - a.count)

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Cần xử lý</CardTitle>
        <CardDescription>Việc đang chặn số liệu hoặc chặn bài. Xử lý trước mọi thứ khác.</CardDescription>
      </CardHeader>
      <CardContent className="px-0 pb-0">
        {loading ? (
          <div className="space-y-2 px-6 pb-6">
            {Array.from({ length: 4 }, (_, i) => (
              <Skeleton key={i} className="h-11 w-full" />
            ))}
          </div>
        ) : rows.length === 0 ? (
          <EmptyState
            icon={CircleCheck}
            title="Không có việc nào đang chặn"
            description="Token còn sống, page không bị hạn chế, không có bài tồn chờ duyệt."
          />
        ) : (
          <ul className="divide-y border-t">
            {rows.map((item) => {
              const tone = TONE[item.severity]
              const Icon = tone.icon
              return (
                <li key={item.id}>
                  <Link
                    to={item.href}
                    className="hover:bg-muted/50 flex items-center gap-3 px-6 py-3 transition-colors"
                  >
                    <span className={cn("h-7 w-1 shrink-0 rounded-full", tone.bar)} aria-hidden />
                    <Icon className={cn("size-4 shrink-0", tone.text)} aria-hidden />
                    <span className="min-w-0 flex-1 truncate text-sm">{item.label}</span>
                    <span className={cn("num text-sm font-semibold", tone.text)}>
                      {n(item.count)}
                    </span>
                    <ChevronRight className="text-muted-foreground size-4 shrink-0" />
                  </Link>
                </li>
              )
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
