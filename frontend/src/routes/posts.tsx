import { lazy, Suspense, useMemo, useRef, useState } from "react"
import { useSearchParams } from "react-router"
import { keepPreviousData, useQuery } from "@tanstack/react-query"
import {
  CheckCircle2,
  Copy,
  Film,
  History,
  Image,
  ImagePlus,
  Link2,
  MoreHorizontal,
  Plus,
  Send,
  ShieldAlert,
  Trash2,
  Upload,
  XCircle,
} from "lucide-react"
import { toast } from "sonner"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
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
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { PageHeader } from "@/components/common/page-header"
import { DataTable } from "@/components/common/data-table"
import { PostStatusBadge } from "@/components/common/status-badge"
import { useAction } from "@/hooks/use-action"
import { POST_STATUS_LABEL } from "@/lib/labels"
import { errMessage } from "@/lib/api"
import { ds } from "@/lib/data-source"
import { qk } from "@/lib/query"
import type { DtColumn } from "@/lib/table"
import { date, dateTime, n, nc, relative } from "@/lib/format"
import { atLeast, useAuth } from "@/stores/auth"
import type { Post, PostStatus } from "@/types"

const FB_WRAP = "https://l.facebook.com/l.php?u="

/** TinyMCE ~1MB: chi tai khi mo form soan bai. */
const RichEditor = lazy(() => import("@/components/editor/rich-editor"))

function htmlText(html: string): string {
  return (new DOMParser().parseFromString(html, "text/html").body.textContent ?? "").trim()
}

/** Dem tu tren chu that cua HTML, khong dem the. */
function wordCount(html: string): number {
  const t = htmlText(html)
  return t ? t.split(/\s+/).length : 0
}

/* F-07-02 — loc thoi gian; "custom" dung o Tu/Den. */
const RANGES = [
  { value: "all", label: "Tất cả" },
  { value: "today", label: "Hôm nay" },
  { value: "yesterday", label: "Hôm qua" },
  { value: "week", label: "Tuần này" },
  { value: "month", label: "Tháng này" },
  { value: "custom", label: "Tùy chọn" },
]

const PREVIEW_CHARS = 280

/**
 * F-07-04 — xem nhanh noi dung ngay trong bang. Danh sach khong kem than bai
 * (bai dai, ca trang se nang), nen chi tai bai khi bam mo.
 */
function ContentPreview({ id }: { id: number }) {
  const [open, setOpen] = useState(false)
  const [full, setFull] = useState(false)
  const detail = useQuery({
    queryKey: qk.post(id),
    queryFn: () => ds.post(id),
    enabled: open,
  })
  const text = useMemo(() => htmlText(String(detail.data?.body ?? "")), [detail.data])
  if (!open) {
    return (
      <button
        type="button"
        className="text-muted-foreground hover:text-foreground text-xs underline-offset-2 hover:underline"
        onClick={() => setOpen(true)}
      >
        Xem nội dung
      </button>
    )
  }
  if (detail.isLoading) return <p className="text-muted-foreground text-xs">Đang tải…</p>
  const long = text.length > PREVIEW_CHARS
  return (
    <div className="mt-1 max-w-[26rem] text-xs leading-relaxed whitespace-pre-line">
      {text ? (full || !long ? text : `${text.slice(0, PREVIEW_CHARS).trimEnd()}…`) : (
        <span className="text-muted-foreground italic">Bài chưa có nội dung.</span>
      )}{" "}
      {long ? (
        <button
          type="button"
          className="text-primary font-medium hover:underline"
          onClick={() => setFull((v) => !v)}
        >
          {full ? "Thu gọn" : "Xem thêm"}
        </button>
      ) : null}
      {!long || !full ? (
        <button
          type="button"
          className="text-muted-foreground ml-2 hover:underline"
          onClick={() => {
            setOpen(false)
            setFull(false)
          }}
        >
          Ẩn
        </button>
      ) : null}
    </div>
  )
}

/**
 * Menu / hop thoai cua TinyMCE (chen link, chon kieu chu…) gan vao <body>, nam
 * NGOAI dialog. Bam vao do khong duoc tinh la "bam ra ngoai" de dong form.
 */
function insideEditorUi(target: EventTarget | null): boolean {
  return target instanceof Element && Boolean(target.closest(".tox, .tox-tinymce-aux"))
}

interface EditorInitial {
  title: string
  fanpageTitle: string
  body: string
  thumb: string
  fanpageId: string
  websiteId: string
  cloakedId: string
  publishType: string
  scheduledAt: string
  fcText: string
  fcLink: string
}

const EMPTY_INITIAL: EditorInitial = {
  title: "",
  fanpageTitle: "",
  body: "",
  thumb: "",
  fanpageId: "",
  websiteId: "",
  cloakedId: "",
  publishType: "auto",
  scheduledAt: "",
  fcText: "",
  fcLink: "",
}

function toInitial(d: Record<string, unknown>): EditorInitial {
  return {
    title: String(d.title ?? ""),
    fanpageTitle: String(d.fanpage_title ?? ""),
    body: String(d.body ?? ""),
    thumb: String(d.thumbnail_url ?? ""),
    fanpageId: d.fanpage_id ? String(d.fanpage_id) : "",
    websiteId: d.website_id ? String(d.website_id) : "",
    cloakedId: d.cloaked_domain_id ? String(d.cloaked_domain_id) : "",
    publishType: String(d.publish_type ?? "auto"),
    scheduledAt: d.scheduled_at ? String(d.scheduled_at).slice(0, 16) : "",
    fcText: String(d.first_comment_text ?? ""),
    fcLink: String(d.first_comment_link ?? ""),
  }
}

/**
 * Form that su. State khoi tao MOT LAN tu props initial — khong co effect bom
 * state, nen khong co nhip nao hien form rong roi nhay sang form co du lieu.
 */
function PostForm({
  postId,
  initial,
  onClose,
}: {
  postId: number | null
  initial: EditorInitial
  onClose: () => void
}) {
  const editing = postId !== null
  const [title, setTitle] = useState(initial.title)
  const [fanpageTitle, setFanpageTitle] = useState(initial.fanpageTitle)
  const [body, setBody] = useState(initial.body)
  const [thumb, setThumb] = useState(initial.thumb)
  const [fanpageId, setFanpageId] = useState(initial.fanpageId)
  const [cloakedId, setCloakedId] = useState(initial.cloakedId)
  const [websiteId, setWebsiteId] = useState(initial.websiteId)
  const [publishType, setPublishType] = useState(initial.publishType)
  const [scheduledAt, setScheduledAt] = useState(initial.scheduledAt)
  const [fcText, setFcText] = useState(initial.fcText)
  const [fcLink, setFcLink] = useState(initial.fcLink)

  const pages = useQuery({ queryKey: qk.fanpages(), queryFn: () => ds.fanpages() })
  const cloaked = useQuery({ queryKey: qk.cloaked, queryFn: ds.cloakedDomains })
  const sites = useQuery({ queryKey: qk.websites, queryFn: ds.websites })
  /* F-07-16/21 — doi fanpage thi website mac dinh theo website lien ket cua page
     (backend cung tu dien neu de trong). */
  const pickFanpage = (id: string) => {
    setFanpageId(id)
    const linked = pages.data?.find((p) => String(p.id) === id)?.website_id
    if (linked) setWebsiteId(String(linked))
  }
  const recentFc = useQuery({
    queryKey: qk.recentFirstComments(Number(fanpageId) || 0),
    queryFn: () => ds.recentFirstComments(Number(fanpageId) || undefined),
  })

  const thumbInput = useRef<HTMLInputElement>(null)
  const [thumbUploading, setThumbUploading] = useState(false)
  const uploadThumb = async (file: File | undefined) => {
    if (!file) return
    setThumbUploading(true)
    try {
      const res = await ds.upload(file, file.name)
      setThumb(res.url)
      toast.success("Đã tải ảnh thumbnail.")
    } catch (e) {
      // Interceptor chi bao loi 5xx; 413 (qua lon) / 415 (khong phai anh) bao o day.
      toast.error("Không tải được ảnh", { description: errMessage(e) })
    } finally {
      setThumbUploading(false)
      if (thumbInput.current) thumbInput.current.value = ""
    }
  }

  const payload = () => ({
    title,
    fanpage_title: fanpageTitle || null,
    body,
    fanpage_id: fanpageId ? Number(fanpageId) : null,
    website_id: websiteId ? Number(websiteId) : null,
    cloaked_domain_id: cloakedId ? Number(cloakedId) : null,
    thumbnail_url: thumb || null,
    publish_type: publishType,
    scheduled_at: scheduledAt ? new Date(scheduledAt).toISOString() : null,
    first_comment_text: fcText || null,
    first_comment_link: fcLink || null,
  })

  const save = useAction({
    run: () =>
      postId !== null ? ds.updatePost(postId, payload()) : ds.createPost(payload()),
    success: editing ? "Đã lưu bài." : "Đã tạo bài nháp.",
    invalidate: [qk.posts(), qk.queues],
    onDone: onClose,
  })

  return (
    // modal={false}: dialog modal cua Radix khoa focus trong dialog, nen o nhap cua
    // hop thoai TinyMCE (gan vao body) khong go duoc. Nen mo tu ve ben duoi.
    <Dialog open modal={false} onOpenChange={(o) => !o && onClose()}>
      <div className="fixed inset-0 z-50 bg-black/10 supports-backdrop-filter:backdrop-blur-xs" />
      <DialogContent
        className="max-h-[92vh] overflow-y-auto sm:max-w-4xl"
        // Khong dong form khi bam ra ngoai: mat ca bai dang viet. Dong bang nut Huy / X.
        onInteractOutside={(e) => e.preventDefault()}
        onEscapeKeyDown={(e) => {
          if (insideEditorUi(e.target) || insideEditorUi(document.activeElement)) {
            e.preventDefault()
          }
        }}
      >
        <DialogHeader>
          <DialogTitle>{editing ? "Biên tập bài" : "Viết bài mới"}</DialogTitle>
          <DialogDescription>
            Tiêu đề web và tiêu đề fanpage tách riêng: tiêu đề web cần đủ từ khóa, tiêu đề fanpage
            cần câu kéo người đọc. Để trống tiêu đề fanpage thì dùng tiêu đề web.
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="ptitle">Tiêu đề web</Label>
            <Input id="ptitle" value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="pfbtitle">Tiêu đề khi đăng fanpage (tùy chọn)</Label>
            <Input
              id="pfbtitle"
              value={fanpageTitle}
              onChange={(e) => setFanpageTitle(e.target.value)}
            />
          </div>
          <div className="grid gap-2">
            <Label>
              Nội dung{" "}
              <span className="text-muted-foreground num text-xs">{wordCount(body)} từ</span>
            </Label>
            <Suspense
              fallback={<div className="bg-muted h-105 animate-pulse rounded-md" />}
            >
              <RichEditor value={body} onChange={setBody} />
            </Suspense>
            <p className="text-muted-foreground text-xs">
              Dán hoặc kéo ảnh vào là tự tải lên. Nút <ImagePlus className="inline size-3" />{" "}
              “Chèn nhiều ảnh” trên thanh công cụ chọn được nhiều ảnh một lúc.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="ppage">Fanpage mục tiêu (bắt buộc khi đăng)</Label>
              <Select value={fanpageId} onValueChange={pickFanpage}>
                <SelectTrigger id="ppage">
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
              <Label htmlFor="psite">Website (đẩy WordPress)</Label>
              <Select value={websiteId} onValueChange={setWebsiteId}>
                <SelectTrigger id="psite">
                  <SelectValue placeholder="Theo website của fanpage" />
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
              <Label htmlFor="pcloak">Domain bọc</Label>
              <Select value={cloakedId} onValueChange={setCloakedId}>
                <SelectTrigger id="pcloak">
                  <SelectValue placeholder="Không dùng" />
                </SelectTrigger>
                <SelectContent className="max-h-72">
                  {(cloaked.data ?? []).map((c) => (
                    <SelectItem key={c.id} value={String(c.id)}>
                      {c.domain}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="grid gap-2">
            <Label htmlFor="pthumb">Ảnh thumbnail</Label>
            <div className="flex gap-2">
              <Input
                id="pthumb"
                value={thumb}
                onChange={(e) => setThumb(e.target.value)}
                placeholder="Dán URL hoặc bấm Tải ảnh"
              />
              <input
                ref={thumbInput}
                type="file"
                accept="image/jpeg,image/png,image/gif,image/webp"
                className="hidden"
                onChange={(e) => uploadThumb(e.target.files?.[0])}
              />
              <Button
                type="button"
                variant="outline"
                onClick={() => thumbInput.current?.click()}
                disabled={thumbUploading}
              >
                <Upload className="size-4" /> {thumbUploading ? "Đang tải…" : "Tải ảnh"}
              </Button>
            </div>
            {thumb ? (
              <img
                src={thumb}
                alt="Thumbnail"
                className="h-24 w-auto self-start rounded-md border object-cover"
              />
            ) : null}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-2">
              <Label htmlFor="pptype">Cách đăng</Label>
              <Select value={publishType} onValueChange={setPublishType}>
                <SelectTrigger id="pptype">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="auto">Tự động qua Graph API</SelectItem>
                  <SelectItem value="manual">Đăng tay rồi dán Live Link</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-2">
              <Label htmlFor="psched">Hẹn giờ đăng</Label>
              <Input
                id="psched"
                type="datetime-local"
                value={scheduledAt}
                onChange={(e) => setScheduledAt(e.target.value)}
              />
            </div>
          </div>

          <div className="grid gap-2">
            <Label htmlFor="pfc">First comment</Label>
            <div className="flex gap-2">
              <Input
                id="pfc"
                value={fcText}
                onChange={(e) => setFcText(e.target.value)}
                placeholder="Link bài đầy đủ ở đây"
              />
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button
                    type="button"
                    variant="outline"
                    disabled={!(recentFc.data ?? []).length}
                    title="Dùng lại first comment gần đây (cùng ngôn ngữ với fanpage)"
                  >
                    <History className="size-4" /> Gần đây
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="max-h-72 w-80 overflow-y-auto">
                  {(recentFc.data ?? []).map((c, i) => (
                    <DropdownMenuItem
                      key={i}
                      className="flex-col items-start gap-0.5"
                      onSelect={() => {
                        setFcText(c.text)
                        if (c.link) setFcLink(c.link)
                      }}
                    >
                      <span className="line-clamp-2 text-sm">{c.text}</span>
                      {c.link ? (
                        <span className="text-muted-foreground w-full truncate text-xs">
                          {c.link}
                        </span>
                      ) : null}
                    </DropdownMenuItem>
                  ))}
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
            <div className="flex gap-2">
              <Input
                value={fcLink}
                onChange={(e) => setFcLink(e.target.value)}
                placeholder="Link (để trống thì tự lấy link bài WordPress)"
              />
              <Button
                type="button"
                variant="outline"
                onClick={() =>
                  setFcLink((l) => (l.startsWith(FB_WRAP) ? l : FB_WRAP + encodeURIComponent(l)))
                }
                disabled={!fcLink}
              >
                <Link2 className="size-4" /> l.facebook.com
              </Button>
            </div>
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button onClick={() => save.mutate()} disabled={!title || save.isPending}>
            {save.isPending ? "Đang lưu…" : editing ? "Lưu bài" : "Tạo bài nháp"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}


/**
 * Vo: cho fetch chi tiet bai xong moi mount form, de state khoi tao dung mot lan.
 */
function PostEditor({
  post,
  open,
  onClose,
}: {
  post: Post | null
  open: boolean
  onClose: () => void
}) {
  const editing = Boolean(post)
  const detail = useQuery({
    queryKey: qk.post(post?.id ?? 0),
    queryFn: () => ds.post(post!.id),
    enabled: editing && open,
  })

  if (!open) return null

  if (editing && !detail.data) {
    return (
      <Dialog open onOpenChange={(o) => !o && onClose()}>
        <DialogContent className="sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>Đang mở bài…</DialogTitle>
            <DialogDescription>Đang tải nội dung bài viết.</DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            {Array.from({ length: 6 }, (_, i) => (
              <div key={i} className="bg-muted h-9 animate-pulse rounded" />
            ))}
          </div>
        </DialogContent>
      </Dialog>
    )
  }

  return (
    <PostForm
      postId={post?.id ?? null}
      initial={
        editing ? toInitial((detail.data ?? {}) as Record<string, unknown>) : EMPTY_INITIAL
      }
      onClose={onClose}
    />
  )
}

/* Lich su chuyen trang thai cua bai (post_revisions): ai doi, tu dau sang dau, ghi chu. */
function RevisionsDialog({ post, onClose }: { post: Post | null; onClose: () => void }) {
  const revs = useQuery({
    queryKey: ["posts", "revisions", post?.id ?? 0],
    queryFn: () => ds.postRevisions(post!.id),
    enabled: post !== null,
  })
  const label = (v: unknown) =>
    v ? (POST_STATUS_LABEL[v as PostStatus] ?? String(v)) : "—"
  return (
    <Dialog open={post !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Lịch sử bài viết</DialogTitle>
          <DialogDescription className="line-clamp-2">{post?.title}</DialogDescription>
        </DialogHeader>
        <ol className="max-h-[60vh] space-y-3 overflow-y-auto text-sm">
          {(revs.data ?? []).map((r) => (
            <li key={String(r.id)} className="border-l-2 pl-3">
              <div className="font-medium">
                {label(r.from_status)} → {label(r.to_status)}
              </div>
              <div className="text-muted-foreground text-xs">
                {String(r.actor_name ?? "Hệ thống")} · {dateTime(String(r.created_at))}
              </div>
              {r.note ? <p className="mt-1 text-xs italic">“{String(r.note)}”</p> : null}
            </li>
          ))}
          {!revs.isLoading && !revs.data?.length ? (
            <li className="text-muted-foreground">Chưa có thay đổi nào.</li>
          ) : null}
        </ol>
      </DialogContent>
    </Dialog>
  )
}

const POST_ACTION_LABEL: Record<string, string> = {
  "post.create": "Tạo bài",
  "post.update": "Sửa bài",
  "post.delete": "Xóa bài",
  "post.pending": "Gửi duyệt",
  "post.approved": "Duyệt bài",
  "post.rejected": "Từ chối",
  "post.published": "Đăng bài",
  "post.draft": "Về nháp",
}

/* F-X3-03 — log phan phoi bai, leader tro len. */
function DistributionLogDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const logs = useQuery({
    queryKey: qk.postLogs(200),
    queryFn: () => ds.postLogs(200),
    enabled: open,
  })
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Log phân phối bài</DialogTitle>
          <DialogDescription>200 thao tác gần nhất trên bài viết.</DialogDescription>
        </DialogHeader>
        <div className="max-h-[65vh] overflow-y-auto rounded-md border">
          <table className="w-full text-sm">
            <thead className="text-muted-foreground bg-muted/40 sticky top-0 text-xs">
              <tr>
                <th className="px-3 py-2 text-left font-medium">Thời gian</th>
                <th className="px-3 py-2 text-left font-medium">Người làm</th>
                <th className="px-3 py-2 text-left font-medium">Thao tác</th>
                <th className="px-3 py-2 text-left font-medium">Chi tiết</th>
              </tr>
            </thead>
            <tbody>
              {(logs.data ?? []).map((l) => (
                <tr key={l.id} className="border-t align-top">
                  <td className="px-3 py-2 whitespace-nowrap">{dateTime(l.created_at)}</td>
                  <td className="px-3 py-2">{l.actor_name ?? "Hệ thống"}</td>
                  <td className="px-3 py-2 whitespace-nowrap">
                    {POST_ACTION_LABEL[l.action] ?? l.action}
                  </td>
                  <td className="text-muted-foreground px-3 py-2">
                    {l.summary}
                    {l.post_id ? <span className="ml-1 text-xs">(#{l.post_id})</span> : null}
                  </td>
                </tr>
              ))}
              {!logs.isLoading && !logs.data?.length ? (
                <tr>
                  <td colSpan={4} className="text-muted-foreground px-3 py-6 text-center">
                    Chưa có thao tác nào.
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </DialogContent>
    </Dialog>
  )
}

function ManualLinkDialog({ post, onClose }: { post: Post | null; onClose: () => void }) {
  const [link, setLink] = useState("")
  const confirm = useAction({
    run: () => ds.confirmManual(post!.id, link),
    success: "Đã xác nhận đăng tay thành công.",
    invalidate: [qk.posts(), qk.queues],
    onDone: onClose,
  })
  return (
    <Dialog open={post !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Xác nhận đã đăng tay</DialogTitle>
          <DialogDescription>
            Dán link bài thật trên Facebook. Hệ thống không tự đăng với bài đặt chế độ đăng tay.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-2">
          <Label htmlFor="livelink">Live Link</Label>
          <Input
            id="livelink"
            value={link}
            onChange={(e) => setLink(e.target.value)}
            placeholder="https://facebook.com/…/posts/…"
          />
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button onClick={() => confirm.mutate()} disabled={link.length < 10 || confirm.isPending}>
            {confirm.isPending ? "Đang xác nhận…" : "Xác nhận"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

const TABS: { value: string; label: string }[] = [
  { value: "all", label: "Tất cả" },
  ...(Object.keys(POST_STATUS_LABEL) as PostStatus[]).map((k) => ({
    value: k,
    label: POST_STATUS_LABEL[k],
  })),
]

export default function PostsPage() {
  const [params, setParams] = useSearchParams()
  const status = params.get("status") ?? "all"
  const user = useAuth((s) => s.user)
  const canApprove = atLeast(user, "leader")

  const [editorOpen, setEditorOpen] = useState(false)
  const [editing, setEditing] = useState<Post | null>(null)
  const [manual, setManual] = useState<Post | null>(null)
  const [history, setHistory] = useState<Post | null>(null)
  const logOpen = canApprove && params.get("log") === "1"
  const setLogOpen = (o: boolean) => {
    const next = new URLSearchParams(params)
    if (o) next.set("log", "1")
    else next.delete("log")
    setParams(next, { replace: true })
  }
  const remove = useAction({
    run: (id: number) => ds.deletePost(id),
    success: "Đã xóa bài.",
    invalidate: [qk.posts(), qk.queues],
  })

  const range = params.get("range") ?? "all"
  const from = params.get("from") ?? ""
  const to = params.get("to") ?? ""
  const query = useMemo(
    () =>
      range === "custom"
        ? { date_from: from || undefined, date_to: to || undefined }
        : { preset: range === "all" ? undefined : range },
    [range, from, to],
  )
  const setParam = (key: string, value: string, empty = "") => {
    const next = new URLSearchParams(params)
    if (value === empty) next.delete(key)
    else next.set(key, value)
    setParams(next, { replace: true })
  }

  const { data, isLoading } = useQuery({
    queryKey: qk.posts(query),
    queryFn: () => ds.posts(query),
    placeholderData: keepPreviousData,
  })

  const transition = useAction({
    run: (args: { id: number; to: string; note?: string }) =>
      ds.transitionPost(args.id, { to: args.to, note: args.note }),
    success: (_r, args) =>
      ({
        pending: "Đã gửi duyệt.",
        approved: "Đã duyệt bài.",
        rejected: "Đã từ chối và trả lại người viết.",
        draft: "Đã trả bài về nháp.",
      })[args.to] ?? "Đã đổi trạng thái.",
    invalidate: [qk.posts(), qk.reviewQueue, qk.queues],
  })

  const publish = useAction({
    run: (id: number) => ds.publishPost(id),
    success: (r) =>
      r.manual
        ? "Bài đã sẵn sàng. Đăng tay rồi dán Live Link để xác nhận."
        : r.ok
          ? "Đã đăng lên fanpage."
          : `Không đăng được: ${(r.facebook as { message?: string })?.message ?? "lỗi không rõ"}`,
    invalidate: [qk.posts(), qk.queues],
  })

  const counts = useMemo(() => {
    const out: Record<string, number> = { all: data?.length ?? 0 }
    for (const p of data ?? []) out[p.status] = (out[p.status] ?? 0) + 1
    return out
  }, [data])

  const rows = useMemo(
    () => (status === "all" ? (data ?? []) : (data ?? []).filter((p) => p.status === status)),
    [data, status],
  )

  const columns: DtColumn<Post>[] = useMemo(
    () => [
      {
        accessorKey: "title",
        header: "Tiêu đề",
        meta: { label: "Tiêu đề" },
        enableHiding: false,
        cell: ({ row }) => (
          <div className="min-w-0 max-w-[26rem]">
            <div className="flex items-center gap-1.5">
              <span className="truncate font-medium">{row.original.title}</span>
              {row.original.has_video ? (
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Film className="text-muted-foreground size-3.5 shrink-0" />
                  </TooltipTrigger>
                  <TooltipContent>Đã có video MP4</TooltipContent>
                </Tooltip>
              ) : null}
              {!row.original.has_thumbnail ? (
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Image className="text-warning size-3.5 shrink-0" />
                  </TooltipTrigger>
                  <TooltipContent>Thiếu ảnh thumbnail</TooltipContent>
                </Tooltip>
              ) : null}
              {row.original.publish_type === "manual" ? (
                <Badge variant="outline" className="shrink-0 text-[10px] font-normal">
                  đăng tay
                </Badge>
              ) : null}
            </div>
            <span className="text-muted-foreground truncate text-xs">
              {row.original.fanpage_name ?? "Chưa gắn fanpage"}
            </span>
            {row.original.reject_reason ? (
              <p className="text-critical truncate text-xs">
                Lý do: {row.original.reject_reason}
              </p>
            ) : null}
            <ContentPreview id={row.original.id} />
          </div>
        ),
      },
      {
        accessorKey: "status",
        header: "Trạng thái",
        meta: { label: "Trạng thái" },
        cell: ({ row }) => <PostStatusBadge value={row.original.status} />,
      },
      {
        accessorKey: "author_name",
        header: "Người viết",
        meta: { label: "Người viết" },
      },
      {
        accessorKey: "word_count",
        header: "Số từ",
        meta: { label: "Số từ", align: "right" },
        cell: ({ row }) => (
          <span className={row.original.word_count < 600 ? "text-warning" : undefined}>
            {n(row.original.word_count)}
          </span>
        ),
      },
      {
        accessorKey: "views",
        header: "Lượt xem",
        meta: { label: "Lượt xem", align: "right" },
        cell: ({ row }) => (row.original.views ? nc(row.original.views) : "—"),
      },
      {
        accessorKey: "scheduled_at",
        header: "Hẹn giờ",
        meta: { label: "Hẹn giờ" },
        cell: ({ row }) =>
          row.original.scheduled_at ? (
            <Badge variant="outline" className="font-normal">
              {relative(row.original.scheduled_at)}
            </Badge>
          ) : (
            <span className="text-muted-foreground">—</span>
          ),
      },
      {
        accessorKey: "updated_at",
        header: "Cập nhật",
        meta: { label: "Cập nhật" },
        sortFn: "datetime",
        cell: ({ row }) => date(row.original.updated_at),
      },
      {
        id: "actions",
        header: "",
        meta: { label: "Thao tác", align: "right" },
        enableSorting: false,
        enableHiding: false,
        cell: ({ row }) => {
          const post = row.original
          const mine = post.author_id === user?.id
          return (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  className="size-7"
                  aria-label={`Thao tác với bài ${post.title}`}
                >
                  <MoreHorizontal className="size-4" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                {post.status !== "published" && (mine || canApprove) ? (
                  <DropdownMenuItem
                    onClick={() => {
                      setEditing(post)
                      setEditorOpen(true)
                    }}
                  >
                    Mở biên tập
                  </DropdownMenuItem>
                ) : null}

                {post.status === "draft" || post.status === "rejected" ? (
                  <DropdownMenuItem
                    onClick={() => transition.mutate({ id: post.id, to: "pending" })}
                  >
                    <Send className="size-4" /> Gửi duyệt
                  </DropdownMenuItem>
                ) : null}

                {canApprove && post.status === "pending" ? (
                  <>
                    <DropdownMenuItem
                      onClick={() => transition.mutate({ id: post.id, to: "approved" })}
                    >
                      <CheckCircle2 className="size-4" /> Duyệt bài
                    </DropdownMenuItem>
                    <DropdownMenuItem
                      variant="destructive"
                      onClick={() => {
                        const note = window.prompt("Lý do từ chối (bắt buộc):")
                        if (note && note.trim()) {
                          transition.mutate({ id: post.id, to: "rejected", note })
                        }
                      }}
                    >
                      <XCircle className="size-4" /> Từ chối
                    </DropdownMenuItem>
                  </>
                ) : null}

                {post.status === "approved" ? (
                  post.publish_type === "manual" ? (
                    <DropdownMenuItem onClick={() => setManual(post)}>
                      <Link2 className="size-4" /> Xác nhận đăng tay
                    </DropdownMenuItem>
                  ) : (
                    <DropdownMenuItem onClick={() => publish.mutate(post.id)}>
                      <Upload className="size-4" /> Đăng lên fanpage
                    </DropdownMenuItem>
                  )
                ) : null}

                <DropdownMenuSeparator />
                <DropdownMenuItem
                  onClick={async () => {
                    const detail = (await ds.post(post.id)) as Record<string, unknown>
                    const text = [detail.first_comment_text, detail.first_comment_link]
                      .filter(Boolean)
                      .join("\n")
                    if (!text) {
                      toast.info("Bài này chưa có first comment.")
                      return
                    }
                    await navigator.clipboard.writeText(text)
                    toast.success("Đã copy first comment.")
                  }}
                >
                  <Copy className="size-4" /> Copy First Comment
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => setHistory(post)}>
                  <History className="size-4" /> Lịch sử
                </DropdownMenuItem>
                {/* Backend: tac gia hoac leader tro len (soft-delete). */}
                {mine || canApprove ? (
                  <DropdownMenuItem
                    variant="destructive"
                    onClick={() => {
                      if (window.confirm(`Xóa bài "${post.title}"?`)) remove.mutate(post.id)
                    }}
                  >
                    <Trash2 className="size-4" /> Xóa bài
                  </DropdownMenuItem>
                ) : null}
              </DropdownMenuContent>
            </DropdownMenu>
          )
        },
      },
    ],
    [canApprove, publish, remove, transition, user?.id],
  )

  return (
    <>
      <PageHeader
        title="Bài viết"
        description="Luồng: nháp → chờ duyệt → đã duyệt → đã đăng. Writer không tự duyệt bài mình, và cổng chặn được kiểm lại ở backend."
        feature="F-07"
        actions={
          <>
            {canApprove ? (
              <Button variant="outline" onClick={() => setLogOpen(true)}>
                <History className="size-4" /> Log phân phối
              </Button>
            ) : null}
            <Button
              onClick={() => {
                setEditing(null)
                setEditorOpen(true)
              }}
            >
              <Plus className="size-4" /> Viết bài mới
            </Button>
          </>
        }
      >
        <Tabs
          value={status}
          onValueChange={(v) => {
            const next = new URLSearchParams(params)
            if (v === "all") next.delete("status")
            else next.set("status", v)
            setParams(next, { replace: true })
          }}
        >
          <TabsList>
            {TABS.map((t) => (
              <TabsTrigger key={t.value} value={t.value} className="gap-1.5">
                {t.label}
                {counts[t.value] ? (
                  <span className="text-muted-foreground num text-xs">{counts[t.value]}</span>
                ) : null}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
      </PageHeader>

      {!canApprove ? (
        <Alert className="mb-4">
          <ShieldAlert className="size-4" />
          <AlertTitle>Bạn không có quyền duyệt bài</AlertTitle>
          <AlertDescription>
            Gửi bài sang <strong>Chờ duyệt</strong>; leader hoặc quản lý sẽ duyệt. Cổng chặn được
            kiểm tra lại ở backend nên không thể bỏ qua từ trình duyệt.
          </AlertDescription>
        </Alert>
      ) : null}

      <DataTable
        data={rows}
        columns={columns}
        loading={isLoading}
        searchPlaceholder="Tìm tiêu đề bài viết…"
        emptyTitle={
          range === "all" ? "Chưa có bài nào ở trạng thái này" : "Không có bài nào trong khoảng này"
        }
        toolbar={
          <>
            <Select value={range} onValueChange={(v) => setParam("range", v, "all")}>
              <SelectTrigger className="w-36" aria-label="Lọc theo thời gian">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {RANGES.map((r) => (
                  <SelectItem key={r.value} value={r.value}>
                    {r.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {range === "custom" ? (
              <>
                <Input
                  type="date"
                  className="w-40"
                  aria-label="Từ ngày"
                  value={from}
                  max={to || undefined}
                  onChange={(e) => setParam("from", e.target.value)}
                />
                <Input
                  type="date"
                  className="w-40"
                  aria-label="Đến ngày"
                  value={to}
                  min={from || undefined}
                  onChange={(e) => setParam("to", e.target.value)}
                />
              </>
            ) : null}
          </>
        }
      />

      <PostEditor
        key={editing?.id ?? "new"}
        post={editing}
        open={editorOpen}
        onClose={() => {
          setEditorOpen(false)
          setEditing(null)
        }}
      />
      <ManualLinkDialog post={manual} onClose={() => setManual(null)} />
      <RevisionsDialog post={history} onClose={() => setHistory(null)} />
      <DistributionLogDialog open={logOpen} onClose={() => setLogOpen(false)} />
    </>
  )
}
