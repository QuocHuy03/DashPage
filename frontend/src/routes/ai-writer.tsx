import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Link } from "react-router"
import { Bot, Loader2, Plus, Sparkles } from "lucide-react"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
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
import { PageHeader } from "@/components/common/page-header"
import { StatCard } from "@/components/common/stat-card"
import { StatGrid } from "@/components/common/stat-grid"
import { DataTable } from "@/components/common/data-table"
import { useAction } from "@/hooks/use-action"
import { ds, type AiJob } from "@/lib/data-source"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { n, relative } from "@/lib/format"

const STATUS_LABEL: Record<string, string> = {
  queued: "Trong hàng đợi",
  running: "Đang viết…",
  done: "Xong",
  failed: "Lỗi",
}

const STATUS_TONE: Record<string, string> = {
  queued: "border-border text-muted-foreground bg-muted",
  running: "border-warning/40 text-foreground bg-warning/15",
  done: "border-good/35 text-good-fg bg-good/10 dark:text-good",
  failed: "border-critical/40 text-critical bg-critical/10",
}

function NewJobDialog() {
  const [open, setOpen] = useState(false)
  const [prompt, setPrompt] = useState("")
  const [words, setWords] = useState("900")
  const [fanpageId, setFanpageId] = useState("")
  const [publishType, setPublishType] = useState("auto")
  const [firstComment, setFirstComment] = useState("")

  const pages = useQuery({ queryKey: qk.fanpages(), queryFn: () => ds.fanpages() })

  const create = useAction({
    run: () =>
      ds.createAiJob({
        kind: "article",
        prompt,
        target_words: Number(words) || undefined,
        fanpage_id: fanpageId ? Number(fanpageId) : null,
        publish_type: publishType,
        first_comment_text: firstComment || null,
      }),
    success: "Đã đặt job. AI viết dưới nền, bài nháp đã xuất hiện ở màn Bài viết.",
    invalidate: [qk.aiJobs, qk.posts()],
    onDone: () => {
      setOpen(false)
      setPrompt("")
    },
  })

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button>
          <Plus className="size-4" /> Viết bài mới
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Nhờ AI viết bài</DialogTitle>
          <DialogDescription>
            Job chạy dưới nền và trả về ngay. Một bài nháp được tạo sẵn để bạn thấy nó trong danh
            sách bài viết, thay vì chờ mà không biết có gì đang xảy ra.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="prompt">Yêu cầu nội dung</Label>
            <Textarea
              id="prompt"
              rows={4}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Ví dụ: Viết bài về 5 dấu hiệu cơ thể thiếu nước, giọng gần gũi, có mục rõ ràng…"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="words">Số từ mục tiêu</Label>
              <Input
                id="words"
                type="number"
                value={words}
                onChange={(e) => setWords(e.target.value)}
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="ptype">Cách đăng</Label>
              <Select value={publishType} onValueChange={setPublishType}>
                <SelectTrigger id="ptype">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="auto">Tự động qua Graph API</SelectItem>
                  <SelectItem value="manual">Đăng tay rồi dán link</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="aipage">Fanpage mục tiêu</Label>
            <Select value={fanpageId} onValueChange={setFanpageId}>
              <SelectTrigger id="aipage">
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
          <div className="grid gap-2">
            <Label htmlFor="fc">First comment (tùy chọn)</Label>
            <Input
              id="fc"
              value={firstComment}
              onChange={(e) => setFirstComment(e.target.value)}
              placeholder="Link bài đầy đủ ở đây"
            />
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)}>
            Hủy
          </Button>
          <Button onClick={() => create.mutate()} disabled={prompt.trim().length < 5 || create.isPending}>
            <Sparkles className="size-4" />
            {create.isPending ? "Đang đặt job…" : "Bắt đầu viết"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export default function AiWriterPage() {
  const config = useQuery({ queryKey: qk.aiConfig, queryFn: ds.aiConfig })
  const jobs = useQuery({
    queryKey: qk.aiJobs,
    queryFn: ds.aiJobs,
    // Co job dang chay thi poll 5s de thay ket qua ngay khi xong (F-08-04).
    refetchInterval: (query) => {
      const rows = (query.state.data ?? []) as AiJob[]
      return rows.some((j) => j.status === "queued" || j.status === "running") ? 5000 : false
    },
  })

  const rows = jobs.data ?? []
  const running = rows.filter((j) => j.status === "queued" || j.status === "running").length
  const totalCost = rows.reduce((a, j) => a + j.cost_usd, 0)
  const hasKey = Boolean(config.data?.api_key_set)

  const columns: DtColumn<AiJob>[] = [
    {
      accessorKey: "prompt",
      header: "Yêu cầu",
      meta: { label: "Yêu cầu" },
      enableHiding: false,
      cell: ({ row }) => (
        <div className="min-w-0 max-w-[420px]">
          <div className="truncate text-sm">{row.original.prompt ?? "—"}</div>
          {row.original.result_title ? (
            <div className="text-muted-foreground truncate text-xs">
              → {row.original.result_title}
            </div>
          ) : null}
          {row.original.error ? (
            <div className="text-critical truncate text-xs">{row.original.error}</div>
          ) : null}
        </div>
      ),
    },
    {
      accessorKey: "status",
      header: "Trạng thái",
      meta: { label: "Trạng thái" },
      cell: ({ row }) => (
        <Badge variant="outline" className={STATUS_TONE[row.original.status] ?? ""}>
          {row.original.status === "running" ? (
            <Loader2 className="size-3 animate-spin" aria-hidden />
          ) : null}
          {STATUS_LABEL[row.original.status] ?? row.original.status}
        </Badge>
      ),
    },
    {
      accessorKey: "model",
      header: "Model",
      meta: { label: "Model" },
      cell: ({ row }) => (
        <span className="text-muted-foreground text-xs">
          {row.original.provider ?? "?"} · {row.original.model ?? "?"}
        </span>
      ),
    },
    {
      id: "tokens",
      accessorFn: (r) => r.tokens_in + r.tokens_out,
      header: "Token",
      meta: { label: "Token", align: "right" },
      sortFn: "basic",
      cell: ({ row }) => n(row.original.tokens_in + row.original.tokens_out),
    },
    {
      accessorKey: "created_at",
      header: "Đặt lúc",
      meta: { label: "Đặt lúc" },
      cell: ({ row }) => (
        <span className="text-muted-foreground text-xs">{relative(row.original.created_at)}</span>
      ),
    },
    {
      id: "actions",
      header: "",
      meta: { label: "Thao tác", align: "right" },
      enableSorting: false,
      cell: ({ row }) =>
        row.original.post_id ? (
          <Button size="sm" variant="ghost" asChild>
            <Link to="/bai-viet">Xem bài</Link>
          </Button>
        ) : null,
    },
  ]

  return (
    <>
      <PageHeader
        title="AI Writer"
        description="AI viết dưới nền. Bài ra luôn ở trạng thái nháp và vẫn phải qua cổng duyệt như bài người viết."
        feature="F-08"
        actions={hasKey ? <NewJobDialog /> : undefined}
      />

      {!hasKey ? (
        <Alert className="mb-4">
          <Bot className="size-4" />
          <AlertTitle>Chưa cấu hình AI</AlertTitle>
          <AlertDescription>
            Vào <Link to="/cau-hinh" className="underline">Cấu hình → AI Writer</Link> điền provider,
            model và API key. Hệ thống gọi được openai / gemini / deepseek / openrouter qua cùng
            một giao diện.
          </AlertDescription>
        </Alert>
      ) : running > 0 ? (
        <Alert className="mb-4">
          <Loader2 className="size-4 animate-spin" />
          <AlertTitle>AI đang viết {running} bài dưới nền…</AlertTitle>
          <AlertDescription>
            Bảng tự làm mới mỗi 5 giây. Không cần ngồi chờ ở màn này.
          </AlertDescription>
        </Alert>
      ) : null}

      <StatGrid>
        <StatCard label="Tổng job" value={n(rows.length)} />
        <StatCard label="Đang chạy" value={n(running)} hint="queued + running" />
        <StatCard
          label="Thất bại"
          value={n(rows.filter((j) => j.status === "failed").length)}
          higherIsBetter={false}
        />
        <StatCard label="Chi phí token" value={`$${totalCost.toFixed(4)}`} higherIsBetter={false} />
      </StatGrid>

      <DataTable
        data={rows}
        columns={columns}
        loading={jobs.isLoading}
        searchPlaceholder="Tìm trong yêu cầu…"
        pageSize={25}
        emptyTitle="Chưa có job nào"
        emptyDescription={
          hasKey
            ? 'Bấm "Viết bài mới" để đặt job đầu tiên.'
            : "Cấu hình AI trước, rồi quay lại đặt job."
        }
      />
    </>
  )
}
