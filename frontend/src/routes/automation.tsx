import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Play, Timer } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { PageHeader } from "@/components/common/page-header"
import { useAction } from "@/hooks/use-action"
import { ds } from "@/lib/data-source"
import { qk } from "@/lib/query"

/** Doi spec cron cua APScheduler thanh cau tieng Viet doc duoc. */
function describeSchedule(spec: Record<string, unknown> | null): string {
  if (!spec) return "chạy tay"
  const minute = spec.minute
  const hour = spec.hour
  const day = spec.day
  if (typeof minute === "string" && minute.startsWith("*/")) {
    return `mỗi ${minute.slice(2)} phút`
  }
  if (typeof hour === "string" && hour.startsWith("*/")) {
    return `mỗi ${hour.slice(2)} giờ, phút thứ ${minute ?? 0}`
  }
  const time = `${String(hour ?? 0).padStart(2, "0")}:${String(minute ?? 0).padStart(2, "0")}`
  if (day !== undefined) return `ngày ${day} hằng tháng lúc ${time}`
  return `hằng ngày lúc ${time}`
}

/** Nhom job theo viec, de doc ra hieu he thong tu lam gi. */
const GROUPS: { title: string; hint: string; jobs: string[] }[] = [
  {
    title: "Số liệu",
    hint: "GA4 trễ dữ liệu ~48h nên job đồng bộ luôn ghi lại 3 ngày gần nhất. Chạy lại không nhân đôi số.",
    jobs: ["sync_ga4", "rollup_traffic", "recompute_kpi", "snapshot_pages", "snapshot_spy_pages"],
  },
  {
    title: "Nội dung",
    hint: "Chỉ đăng bài ĐÃ DUYỆT và đã tới giờ. Hẹn giờ không vượt được cổng duyệt.",
    jobs: ["publish_scheduled"],
  },
  {
    title: "Tài sản & quyền",
    hint: "Token chết là mất quyền đăng bài dù page vẫn còn. Permission không dùng 90 ngày sẽ bị thu hồi.",
    jobs: ["check_tokens", "process_claims", "rotate_tokens", "permission_heartbeat", "uptime_check"],
  },
  {
    title: "Nhân sự",
    hint: "Bảng công sinh lại từ log quẹt thẻ thô, nên chạy lại lúc nào cũng được.",
    jobs: ["analyze_attendance"],
  },
  {
    title: "Thông báo Telegram",
    hint: "Tôn trọng công tắc bật/tắt ở màn Cấu hình. Tắt thì job vẫn chạy nhưng không gửi tin.",
    jobs: ["morning_report", "missing_posts_report", "traffic_report"],
  },
]

export default function AutomationPage() {
  const jobs = useQuery({ queryKey: qk.cronJobs, queryFn: ds.cronJobs })
  const [lastRun, setLastRun] = useState<Record<string, string>>({})

  const run = useAction({
    run: (name: string) => ds.runCron(name),
    success: "Đã chạy job.",
    invalidate: [["queues"], ["traffic"], ["fanpages"], ["tokens"], ["attendance"]],
    onDone: (result) => {
      const r = result as { job?: string; result?: unknown }
      if (r.job) {
        setLastRun((s) => ({ ...s, [r.job as string]: JSON.stringify(r.result) }))
      }
    },
  })

  const byName = Object.fromEntries((jobs.data ?? []).map((j) => [j.name, j]))
  const known = new Set(GROUPS.flatMap((g) => g.jobs))
  const others = (jobs.data ?? []).filter((j) => !known.has(j.name))

  return (
    <>
      <PageHeader
        title="Telegram & Cron"
        description="Mọi job ở đây chạy lại được nhiều lần an toàn, nên bấm chạy tay không làm hỏng dữ liệu."
        feature="F-X2"
      />

      <Alert className="mb-4">
        <Timer className="size-4" />
        <AlertTitle>Scheduler tắt mặc định</AlertTitle>
        <AlertDescription>
          Bật bằng <code className="text-xs">ENABLE_SCHEDULER=1</code> trong{" "}
          <code className="text-xs">backend/.env</code>. Để tắt là có ý: khi chạy nhiều bản (dev +
          production cùng DB) thì hai scheduler sẽ cùng gọi Facebook và cùng ghi traffic.
        </AlertDescription>
      </Alert>

      <div className="space-y-4">
        {[...GROUPS, ...(others.length ? [{ title: "Khác", hint: "", jobs: others.map((o) => o.name) }] : [])].map(
          (group) => (
            <Card key={group.title}>
              <CardHeader>
                <CardTitle className="text-base">{group.title}</CardTitle>
                {group.hint ? <CardDescription>{group.hint}</CardDescription> : null}
              </CardHeader>
              <CardContent className="p-0">
                <ul className="divide-border divide-y">
                  {group.jobs.map((name) => {
                    const job = byName[name]
                    if (!job) return null
                    return (
                      <li key={name} className="flex flex-wrap items-center gap-3 px-4 py-3">
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <code className="text-sm font-medium">{name}</code>
                            <Badge variant="outline" className="text-[10px]">
                              {describeSchedule(job.schedule)}
                            </Badge>
                          </div>
                          {job.doc ? (
                            <p className="text-muted-foreground mt-0.5 text-xs">{job.doc}</p>
                          ) : null}
                          {lastRun[name] ? (
                            <p className="text-muted-foreground mt-1 font-mono text-[11px] break-all">
                              {lastRun[name].slice(0, 220)}
                            </p>
                          ) : null}
                        </div>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => run.mutate(name)}
                          disabled={run.isPending}
                        >
                          <Play className="size-3.5" /> Chạy ngay
                        </Button>
                      </li>
                    )
                  })}
                </ul>
              </CardContent>
            </Card>
          ),
        )}
      </div>
    </>
  )
}
