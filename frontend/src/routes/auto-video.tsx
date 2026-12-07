import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Film, Plus, Save } from "lucide-react"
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
import { Progress } from "@/components/ui/progress"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { PageHeader } from "@/components/common/page-header"
import { DataTable } from "@/components/common/data-table"
import { useAction } from "@/hooks/use-action"
import { ds, type VideoJob } from "@/lib/data-source"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { n, relative } from "@/lib/format"

const RATIOS = [
  { value: "9:16", label: "9:16 — dọc (Reels)", w: 56, h: 100 },
  { value: "1:1", label: "1:1 — vuông", w: 84, h: 84 },
  { value: "16:9", label: "16:9 — ngang", w: 112, h: 63 },
]

// Trang thai hien cho nguoi Viet doc, khong do thang chuoi cua backend ra
// man hinh: moi man khac trong app deu da dich, rieng man nay thi khong.
const STATUS_LABEL: Record<string, string> = {
  queued: "Trong hàng đợi",
  running: "Đang render",
  done: "Xong",
  failed: "Lỗi",
}

const STATUS_TONE: Record<string, string> = {
  queued: "border-border text-muted-foreground bg-muted",
  running: "border-warning/40 text-foreground bg-warning/15",
  done: "border-good/35 text-good-fg bg-good/10 dark:text-good",
  failed: "border-critical/40 text-critical bg-critical/10",
}

function NewVideoDialog() {
  const [open, setOpen] = useState(false)
  const [postId, setPostId] = useState("")
  const [title, setTitle] = useState("")
  const [thumb, setThumb] = useState("")
  const [audio, setAudio] = useState("")
  const [ratio, setRatio] = useState("9:16")
  const [duration, setDuration] = useState("45")
  const [showTitle, setShowTitle] = useState(true)

  const posts = useQuery({ queryKey: qk.posts(), queryFn: () => ds.posts() })
  const audios = useQuery({ queryKey: qk.videoAudios, queryFn: ds.videoAudios })

  const create = useAction({
    run: () =>
      ds.createVideoJob({
        post_id: Number(postId),
        title: title || null,
        thumbnail_url: thumb,
        audio_id: audio || null,
        ratio,
        duration_sec: Number(duration) || null,
        show_title: showTitle,
      }),
    success: "Đã đặt job render.",
    invalidate: [qk.videoJobs],
    onDone: () => setOpen(false),
  })

  const spec = RATIOS.find((r) => r.value === ratio) ?? RATIOS[0]

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button>
          <Plus className="size-4" /> Tạo video
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Tạo video từ bài viết</DialogTitle>
          <DialogDescription>
            Khung xem trước bên phải mô phỏng tỉ lệ và vị trí chữ bằng CSS, để thấy bố cục trước
            khi tốn một lần render.
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-6 sm:grid-cols-[1fr_auto]">
          <div className="grid gap-4">
            <div className="grid gap-2">
              <Label htmlFor="vpost">Bài viết</Label>
              <Select value={postId} onValueChange={setPostId}>
                <SelectTrigger id="vpost">
                  <SelectValue placeholder="Chọn bài…" />
                </SelectTrigger>
                <SelectContent className="max-h-72">
                  {(posts.data ?? []).slice(0, 200).map((p) => (
                    <SelectItem key={p.id} value={String(p.id)}>
                      {p.title}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="grid gap-2">
              <Label htmlFor="vtitle">
                Tiêu đề video{" "}
                <span className="text-muted-foreground num text-xs">{title.length}/200</span>
              </Label>
              <Input
                id="vtitle"
                maxLength={200}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </div>

            <div className="grid gap-2">
              <Label htmlFor="vthumb">Ảnh thumbnail (bắt buộc)</Label>
              <Input
                id="vthumb"
                value={thumb}
                onChange={(e) => setThumb(e.target.value)}
                placeholder="https://…"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="grid gap-2">
                <Label htmlFor="vratio">Tỉ lệ</Label>
                <Select value={ratio} onValueChange={setRatio}>
                  <SelectTrigger id="vratio">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {RATIOS.map((r) => (
                      <SelectItem key={r.value} value={r.value}>
                        {r.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="grid gap-2">
                <Label htmlFor="vdur">Thời lượng (giây)</Label>
                <Input
                  id="vdur"
                  type="number"
                  value={duration}
                  onChange={(e) => setDuration(e.target.value)}
                />
              </div>
            </div>

            <div className="grid gap-2">
              <Label htmlFor="vaudio">Nhạc nền</Label>
              <Select value={audio} onValueChange={setAudio}>
                <SelectTrigger id="vaudio">
                  <SelectValue placeholder="Không dùng nhạc" />
                </SelectTrigger>
                <SelectContent>
                  {(audios.data ?? []).map((a) => (
                    <SelectItem key={a.id} value={a.id}>
                      {a.name} · {a.duration_sec}s
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="flex items-center justify-between gap-4">
              <Label htmlFor="vshow" className="font-normal">
                Hiện tiêu đề trên video
              </Label>
              <Switch id="vshow" checked={showTitle} onCheckedChange={setShowTitle} />
            </div>
          </div>

          {/* Preview mo phong bang CSS — khong goi engine render */}
          <div className="flex flex-col items-center gap-2">
            <div
              className="bg-muted relative overflow-hidden rounded-lg border"
              style={{ width: spec.w * 1.6, height: spec.h * 1.6 }}
            >
              {thumb ? (
                <img
                  src={thumb}
                  alt=""
                  className="absolute inset-0 size-full object-cover"
                  onError={(e) => {
                    e.currentTarget.style.display = "none"
                  }}
                />
              ) : null}
              {showTitle ? (
                <div className="absolute inset-x-2 bottom-2 rounded bg-black/65 px-2 py-1.5 text-[10px] leading-tight font-semibold text-white">
                  {title || "Tiêu đề video sẽ hiện ở đây"}
                </div>
              ) : null}
            </div>
            <span className="text-muted-foreground text-xs">{ratio}</span>
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)}>
            Hủy
          </Button>
          <Button
            onClick={() => create.mutate()}
            disabled={!postId || thumb.length < 5 || create.isPending}
          >
            {create.isPending ? "Đang đặt job…" : "Đặt render"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

export default function AutoVideoPage() {
  const jobs = useQuery({
    queryKey: qk.videoJobs,
    queryFn: ds.videoJobs,
    refetchInterval: (query) => {
      const rows = (query.state.data ?? []) as VideoJob[]
      return rows.some((j) => j.status === "queued" || j.status === "running") ? 5000 : false
    },
  })

  const attach = useAction({
    run: (id: number) => ds.attachVideo(id),
    success: "Đã lưu video vào bài viết.",
    invalidate: [qk.videoJobs, qk.posts()],
  })

  const rows = jobs.data ?? []

  const columns: DtColumn<VideoJob>[] = [
    {
      accessorKey: "title",
      header: "Video",
      meta: { label: "Video" },
      enableHiding: false,
      cell: ({ row }) => (
        <div className="min-w-0">
          <div className="truncate font-medium">{row.original.title ?? "(chưa đặt tên)"}</div>
          <div className="text-muted-foreground truncate text-xs">
            {row.original.post_title ?? `bài #${row.original.post_id}`}
          </div>
        </div>
      ),
    },
    {
      accessorKey: "ratio",
      header: "Tỉ lệ",
      meta: { label: "Tỉ lệ" },
      cell: ({ row }) => <span className="num text-sm">{row.original.ratio}</span>,
    },
    {
      accessorKey: "duration_sec",
      header: "Giây",
      meta: { label: "Giây", align: "right" },
      cell: ({ row }) => (row.original.duration_sec ? n(row.original.duration_sec) : "—"),
    },
    {
      accessorKey: "status",
      header: "Trạng thái",
      meta: { label: "Trạng thái" },
      cell: ({ row }) => (
        <div className="min-w-[140px] space-y-1">
          <Badge variant="outline" className={STATUS_TONE[row.original.status] ?? ""}>
            {STATUS_LABEL[row.original.status] ?? row.original.status}
          </Badge>
          {row.original.status === "running" ? (
            <Progress value={row.original.progress} className="h-1.5" />
          ) : null}
          {row.original.error ? (
            <p className="text-critical text-xs">{row.original.error}</p>
          ) : null}
        </div>
      ),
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
        row.original.output_url ? (
          <div className="flex justify-end gap-1">
            <Button size="sm" variant="ghost" asChild>
              <a href={row.original.output_url} target="_blank" rel="noreferrer">
                Mở
              </a>
            </Button>
            <Button size="sm" variant="ghost" onClick={() => attach.mutate(row.original.id)}>
              <Save className="size-3.5" /> Lưu vào bài
            </Button>
          </div>
        ) : null,
    },
  ]

  return (
    <>
      <PageHeader
        title="Auto Video"
        description="Đặt job render video từ bài viết. Preview mô phỏng bố cục trước khi render."
        feature="F-09"
        actions={<NewVideoDialog />}
      />

      <Alert className="mb-4">
        <Film className="size-4" />
        <AlertTitle>Engine render chưa nối vào</AlertTitle>
        <AlertDescription>
          Job được tạo và chờ ở trạng thái <code className="text-xs">queued</code>. Khi nối engine
          thì chỉ cần một worker đọc bảng này. Hệ thống KHÔNG giả lập tiến độ — báo "xong" trong khi
          không có file nào là thứ tệ hơn cả việc chưa có engine.
        </AlertDescription>
      </Alert>

      <DataTable
        data={rows}
        columns={columns}
        loading={jobs.isLoading}
        searchPlaceholder="Tìm video, bài viết…"
        pageSize={25}
        emptyTitle="Chưa có job render nào"
        emptyDescription='Bấm "Tạo video" và chọn một bài viết đã có ảnh bìa.'
      />
    </>
  )
}
