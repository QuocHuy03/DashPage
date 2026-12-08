import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import {
  ExternalLink,
  Flame,
  Lightbulb,
  MessageCircle,
  Plus,
  Search,
  Share2,
  Tag,
  ThumbsUp,
  Trash2,
} from "lucide-react"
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
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PageHeader } from "@/components/common/page-header"
import { StatCard } from "@/components/common/stat-card"
import { StatGrid } from "@/components/common/stat-grid"
import { EmptyState } from "@/components/common/empty-state"
import { useAction } from "@/hooks/use-action"
import { ds, type SpyIdea } from "@/lib/data-source"
import { qk } from "@/lib/query"
import { atLeast, useAuth } from "@/stores/auth"
import { nc, relative } from "@/lib/format"

function NewIdeaDialog() {
  const [open, setOpen] = useState(false)
  const [url, setUrl] = useState("")
  const [branch, setBranch] = useState<"pioneer" | "deep_diver" | null>(null)
  const [parent, setParent] = useState<Record<string, unknown> | null>(null)
  const [pageName, setPageName] = useState("")
  const [title, setTitle] = useState("")
  const [angle, setAngle] = useState("")
  const [reactions, setReactions] = useState("0")
  const [comments, setComments] = useState("0")
  const [shares, setShares] = useState("0")

  const check = useAction({
    run: () => ds.checkSpyLink(url),
    onDone: (r) => {
      setBranch(r.branch as "pioneer" | "deep_diver")
      setParent((r.parent as Record<string, unknown>) ?? null)
    },
  })

  const create = useAction({
    run: () =>
      ds.createSpyIdea({
        source_url: url,
        source_page_name: pageName || "—",
        title: title || null,
        parent_id: parent ? Number(parent.id) : null,
        new_angle: angle || null,
        reactions: Number(reactions) || 0,
        comments: Number(comments) || 0,
        shares: Number(shares) || 0,
        manual_entry: true,
      }),
    success: "Đã lưu ý tưởng.",
    invalidate: [qk.spyIdeas(), qk.spyStats],
    onDone: () => {
      setOpen(false)
      setUrl("")
      setBranch(null)
      setParent(null)
      setAngle("")
    },
  })

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button>
          <Plus className="size-4" /> Lưu ý tưởng
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Lưu ý tưởng từ bài đối thủ</DialogTitle>
          <DialogDescription>
            Dán link rồi bấm kiểm tra. Link chưa ai lấy thì bạn là người tiên phong; link đã có thì
            phải nêu được góc khai thác MỚI, không lưu trùng.
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="surl">Link bài Facebook</Label>
            <div className="flex gap-2">
              <Input
                id="surl"
                value={url}
                onChange={(e) => {
                  setUrl(e.target.value)
                  setBranch(null)
                }}
                placeholder="https://facebook.com/…/posts/…"
              />
              <Button
                variant="outline"
                onClick={() => check.mutate()}
                disabled={url.length < 10 || check.isPending}
              >
                <Search className="size-4" /> Kiểm
              </Button>
            </div>
          </div>

          {branch === "pioneer" ? (
            <Alert>
              <Flame className="size-4" />
              <AlertTitle>Bạn là người tiên phong</AlertTitle>
              <AlertDescription>
                Link này chưa ai trong team lấy về. Điền thông tin bài rồi lưu.
              </AlertDescription>
            </Alert>
          ) : null}

          {branch === "deep_diver" && parent ? (
            <Alert>
              <Lightbulb className="size-4" />
              <AlertTitle>Trùng với bài gốc #{String(parent.id)}</AlertTitle>
              <AlertDescription>
                {String(parent.title ?? parent.source_page_name)} — đã có{" "}
                {String(parent.children_count ?? 0)} hướng khai thác. Bạn phải nêu góc nhìn mới.
              </AlertDescription>
            </Alert>
          ) : null}

          {branch ? (
            <>
              <div className="grid gap-2">
                <Label htmlFor="spage">Tên page đối thủ</Label>
                <Input id="spage" value={pageName} onChange={(e) => setPageName(e.target.value)} />
              </div>
              <div className="grid gap-2">
                <Label htmlFor="stitle">Tiêu đề bài</Label>
                <Input id="stitle" value={title} onChange={(e) => setTitle(e.target.value)} />
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div className="grid gap-2">
                  <Label htmlFor="sreact">Reactions</Label>
                  <Input
                    id="sreact"
                    type="number"
                    value={reactions}
                    onChange={(e) => setReactions(e.target.value)}
                  />
                </div>
                <div className="grid gap-2">
                  <Label htmlFor="scom">Comments</Label>
                  <Input
                    id="scom"
                    type="number"
                    value={comments}
                    onChange={(e) => setComments(e.target.value)}
                  />
                </div>
                <div className="grid gap-2">
                  <Label htmlFor="sshare">Shares</Label>
                  <Input
                    id="sshare"
                    type="number"
                    value={shares}
                    onChange={(e) => setShares(e.target.value)}
                  />
                </div>
              </div>
              {branch === "deep_diver" ? (
                <div className="grid gap-2">
                  <Label htmlFor="sangle">Góc khai thác MỚI (bắt buộc)</Label>
                  <Textarea
                    id="sangle"
                    rows={3}
                    value={angle}
                    onChange={(e) => setAngle(e.target.value)}
                    placeholder="Khác bài gốc ở chỗ nào: đổi đối tượng, đổi cảm xúc, thêm số liệu…"
                  />
                </div>
              ) : null}
            </>
          ) : null}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)}>
            Hủy
          </Button>
          <Button
            onClick={() => create.mutate()}
            disabled={
              !branch ||
              create.isPending ||
              (branch === "deep_diver" && angle.trim().length < 5)
            }
          >
            {create.isPending ? "Đang lưu…" : "Lưu ý tưởng"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/* F-14-08 — gan tag cam xuc / cu click / chu de. Backend chi cho leader tro len
   (RequireLeader), nen nut chi hien voi leader+. */
function TagDialog({ idea, onClose }: { idea: SpyIdea; onClose: () => void }) {
  const [form, setForm] = useState({
    topic: idea.topic ?? "",
    core_emotion: idea.core_emotion ?? "",
    click_trigger: idea.click_trigger ?? "",
  })
  const save = useAction({
    run: () =>
      ds.tagSpyIdea(idea.id, {
        topic: form.topic.trim() || null,
        core_emotion: form.core_emotion.trim() || null,
        click_trigger: form.click_trigger.trim() || null,
      }),
    success: "Đã lưu tag.",
    invalidate: [["spy"]],
    onDone: onClose,
  })
  const fields = [
    ["topic", "Chủ đề", "VD: sức khỏe, tình cảm"],
    ["core_emotion", "Cảm xúc cốt lõi", "VD: tò mò, phẫn nộ, cảm động"],
    ["click_trigger", "Cú click", "VD: bí mật, so sánh, cảnh báo"],
  ] as const

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Gắn tag ý tưởng</DialogTitle>
          <DialogDescription className="line-clamp-2">
            {idea.title ?? idea.source_page_name}
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-3">
          {fields.map(([key, label, ph]) => (
            <div key={key} className="space-y-1.5">
              <Label htmlFor={`tag-${key}`}>{label}</Label>
              <Input
                id={`tag-${key}`}
                value={form[key]}
                maxLength={60}
                placeholder={ph}
                onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.value }))}
              />
            </div>
          ))}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button disabled={save.isPending} onClick={() => save.mutate()}>
            {save.isPending ? "Đang lưu…" : "Lưu tag"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function IdeaCard({ idea }: { idea: SpyIdea }) {
  const me = useAuth((s) => s.user)
  const canTag = atLeast(me, "leader")
  const [tagging, setTagging] = useState(false)
  // F-G-11 — người mang ý tưởng về, hoặc quản lý. Backend kiểm lại.
  const canDelete = !!me && (idea.captured_by_id === me.id || atLeast(me, "manager"))
  const remove = useAction({
    run: () => ds.deleteSpyIdea(idea.id),
    success: "Đã xóa ý tưởng.",
    invalidate: [["spy"]],
  })

  return (
    <Card className="overflow-hidden">
      {idea.thumbnail_url ? (
        <div className="bg-muted aspect-video overflow-hidden">
          <img
            src={idea.thumbnail_url}
            alt=""
            loading="lazy"
            className="size-full object-cover"
            onError={(e) => {
              e.currentTarget.style.display = "none"
            }}
          />
        </div>
      ) : null}
      <CardHeader className="pb-2">
        <CardTitle className="line-clamp-2 text-sm leading-snug">
          {idea.title ?? "(không có tiêu đề)"}
        </CardTitle>
        <CardDescription className="flex flex-wrap items-center gap-1.5 text-xs">
          {idea.source_page_name}
          {idea.parent_id ? (
            <Badge variant="outline" className="text-[10px]">
              hướng khai thác của #{idea.parent_id}
            </Badge>
          ) : idea.children_count > 0 ? (
            <Badge variant="secondary" className="text-[10px]">
              +{idea.children_count} hướng khai thác
            </Badge>
          ) : null}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-2 text-xs">
        {idea.new_angle ? (
          <p className="text-muted-foreground line-clamp-2 italic">“{idea.new_angle}”</p>
        ) : null}
        <div className="text-muted-foreground flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1">
            <ThumbsUp className="size-3.5" /> {nc(idea.reactions)}
          </span>
          <span className="inline-flex items-center gap-1">
            <MessageCircle className="size-3.5" /> {nc(idea.comments)}
          </span>
          <span className="inline-flex items-center gap-1">
            <Share2 className="size-3.5" /> {nc(idea.shares)}
          </span>
        </div>
        <div className="flex flex-wrap gap-1">
          {[idea.topic, idea.core_emotion, idea.click_trigger, idea.country_code]
            .filter(Boolean)
            .map((t) => (
              <Badge key={String(t)} variant="outline" className="text-[10px]">
                {String(t)}
              </Badge>
            ))}
        </div>
        <div className="text-muted-foreground flex items-center justify-between gap-2 pt-1">
          <span>{idea.captured_at ? relative(idea.captured_at) : ""}</span>
          <span className="inline-flex items-center gap-2">
            {idea.source_url ? (
              <a
                href={idea.source_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 hover:underline"
              >
                Mở bài <ExternalLink className="size-3" />
              </a>
            ) : null}
            {canTag ? (
              <Button
                size="icon"
                variant="ghost"
                className="size-6"
                title="Gắn tag"
                onClick={() => setTagging(true)}
              >
                <Tag className="size-3.5" />
                <span className="sr-only">Gắn tag</span>
              </Button>
            ) : null}
            {canDelete ? (
              <Button
                size="icon"
                variant="ghost"
                className="text-critical hover:text-critical size-6"
                title={
                  idea.children_count > 0
                    ? "Đã có hướng khai thác con, không xóa được"
                    : "Xóa ý tưởng"
                }
                disabled={idea.children_count > 0 || remove.isPending}
                onClick={() => {
                  if (window.confirm(`Xóa ý tưởng "${idea.title ?? idea.source_page_name}"?`)) {
                    remove.mutate()
                  }
                }}
              >
                <Trash2 className="size-3.5" />
                <span className="sr-only">Xóa</span>
              </Button>
            ) : null}
          </span>
        </div>
      </CardContent>
      {tagging ? <TagDialog idea={idea} onClose={() => setTagging(false)} /> : null}
    </Card>
  )
}

export default function SpyIdeasPage() {
  const ideas = useQuery({ queryKey: qk.spyIdeas(), queryFn: () => ds.spyIdeas() })
  const stats = useQuery({ queryKey: qk.spyStats, queryFn: ds.spyStats })
  const trending = useQuery({ queryKey: qk.spyTrending, queryFn: ds.spyTrending })

  const rows = ideas.data ?? []

  return (
    <>
      <PageHeader
        title="Spy Ideas"
        description="Chỉ lưu metadata công khai của bài đối thủ để tham khảo cách dẫn. Xếp hạng trend đọc theo TỐC ĐỘ tăng tương tác, không phải tổng — bài cũ luôn thắng nếu xếp theo tổng."
        feature="F-14"
        actions={<NewIdeaDialog />}
      />

      <StatGrid cols={3}>
        <StatCard label="Tổng ý tưởng" value={nc(stats.data?.total ?? 0)} />
        <StatCard
          label="Kẻ tiên phong"
          value={nc(stats.data?.pioneers ?? 0)}
          hint="người đầu tiên mang link về"
        />
        <StatCard
          label="Người đào sâu"
          value={nc(stats.data?.deep_divers ?? 0)}
          hint="khai thác lại link đã có, góc nhìn mới"
        />
      </StatGrid>

      <Tabs defaultValue="grid">
        <TabsList>
          <TabsTrigger value="grid">Tất cả ({rows.length})</TabsTrigger>
          <TabsTrigger value="trending">
            <Flame className="size-4" /> Đang tăng nhanh
          </TabsTrigger>
        </TabsList>

        <TabsContent value="grid" className="mt-4">
          {ideas.isLoading ? (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
              {Array.from({ length: 8 }, (_, i) => (
                <Card key={i} className="h-64 animate-pulse" />
              ))}
            </div>
          ) : rows.length === 0 ? (
            <EmptyState
              icon={Lightbulb}
              title="Chưa có ý tưởng nào"
              description='Dán link một bài đang chạy tốt của đối thủ vào "Lưu ý tưởng". Hệ thống tự kiểm xem link đã có ai lấy chưa.'
            />
          ) : (
            <div className="grid gap-4 *:min-w-0 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
              {rows.map((idea) => (
                <IdeaCard key={idea.id} idea={idea} />
              ))}
            </div>
          )}
        </TabsContent>

        <TabsContent value="trending" className="mt-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Tốc độ tăng tương tác 48h</CardTitle>
              <CardDescription>
                Cần ít nhất hai lần chụp của cùng một bài mới tính được tốc độ. Chụp thêm bằng
                endpoint <code className="text-xs">POST /api/spy-ideas/&#123;id&#125;/snapshot</code>.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-0">
              {(trending.data ?? []).length === 0 ? (
                <p className="text-muted-foreground px-6 pb-6 text-sm">
                  Chưa đủ dữ liệu để xếp hạng theo tốc độ.
                </p>
              ) : (
                <ul className="divide-border divide-y text-sm">
                  {(trending.data ?? []).map((t, i) => (
                    <li key={i} className="flex items-center justify-between gap-3 px-4 py-3">
                      <span className="min-w-0">
                        <span className="truncate font-medium">{String(t.title ?? "—")}</span>
                        <span className="text-muted-foreground block text-xs">
                          {String(t.source_page_name)}
                        </span>
                      </span>
                      <span className="num shrink-0 font-medium">
                        +{Number(t.velocity).toFixed(1)}/giờ
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </>
  )
}
