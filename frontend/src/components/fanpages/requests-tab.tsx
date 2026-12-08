import { useMemo, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { ArrowRight, Check, SendHorizontal, X } from "lucide-react"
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
import { Textarea } from "@/components/ui/textarea"
import { useAction } from "@/hooks/use-action"
import { ds, type StatusRequest } from "@/lib/data-source"
import { dateTime, n } from "@/lib/format"
import { PAGE_STATUS_LABEL } from "@/lib/labels"
import { qk } from "@/lib/query"
import { atLeast, useAuth } from "@/stores/auth"
import type { PageStatus } from "@/types"

/** F-05-21..26 — mot yeu cau doi chi tieu gom nhieu page. */
export interface LimitRequest {
  id: number
  requested_by_id: number
  requested_by_name: string | null
  reason: string | null
  status: "pending" | "approved" | "rejected"
  total_new_limit: number
  reviewed_at: string | null
  rejection_note: string | null
  created_at: string
  items: { fanpage_id: number; fanpage_name?: string | null; old_limit: number; new_limit: number }[]
}

const REQ_STATUS: Record<StatusRequest["status"], { label: string; className: string }> = {
  pending: { label: "Chờ duyệt", className: "border-warning/40 bg-warning/15" },
  approved: { label: "Đã duyệt", className: "border-good/35 text-good-fg bg-good/10 dark:text-good" },
  rejected: { label: "Từ chối", className: "border-critical/40 text-critical bg-critical/10" },
}

function StatusBadge({ value }: { value: StatusRequest["status"] }) {
  const s = REQ_STATUS[value]
  return (
    <Badge variant="outline" className={`font-normal ${s.className}`}>
      {s.label}
    </Badge>
  )
}

const pageStatusLabel = (v: string | null) =>
  v ? (PAGE_STATUS_LABEL[v as PageStatus] ?? v) : "—"

/** Tu choi bat buoc ghi ly do — backend cung chan, day chi de bao som. */
function RejectDialog({
  title,
  onClose,
  onReject,
  pending,
}: {
  title: string | null
  onClose: () => void
  onReject: (note: string) => void
  pending: boolean
}) {
  const [note, setNote] = useState("")
  return (
    <Dialog open={title !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Từ chối — {title}</DialogTitle>
          <DialogDescription>Người gửi sẽ thấy lý do này.</DialogDescription>
        </DialogHeader>
        <div className="grid gap-2">
          <Label htmlFor="reject-note">Lý do từ chối</Label>
          <Textarea
            id="reject-note"
            rows={3}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Vì sao không duyệt…"
          />
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button
            variant="destructive"
            onClick={() => onReject(note.trim())}
            disabled={note.trim().length < 3 || pending}
          >
            {pending ? "Đang gửi…" : "Từ chối"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/**
 * F-05-21 — xin doi chi tieu bai/ngay cho cac page minh dang cam.
 * 4 validation (F-05-22..25) chay o backend; loi tra ve hien nguyen van.
 */
export function LimitRequestDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const pages = useQuery({ queryKey: qk.myPages, queryFn: ds.myPages, enabled: open })
  const [draft, setDraft] = useState<Record<number, string>>({})
  const [reason, setReason] = useState("")

  const rows = pages.data ?? []
  const items = rows.map((p) => ({
    fanpage_id: p.fanpage_id,
    old_limit: p.daily_post_limit,
    new_limit: Number(draft[p.fanpage_id] ?? p.daily_post_limit),
  }))
  const changed = items.filter((i) => i.new_limit !== i.old_limit).length
  const total = items.reduce((a, i) => a + (Number.isFinite(i.new_limit) ? i.new_limit : 0), 0)

  const send = useAction({
    run: () => ds.createLimitRequest({ items, reason: reason.trim() || null }),
    success: "Đã gửi yêu cầu đổi chỉ tiêu, chờ leader duyệt.",
    invalidate: [qk.limitRequests(), qk.queues],
    onDone: () => {
      setDraft({})
      setReason("")
      onClose()
    },
  })

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Xin đổi chỉ tiêu bài/ngày</DialogTitle>
          <DialogDescription>
            Mỗi page tối thiểu 1 bài/ngày. Tổng chỉ tiêu mới không được vượt chỉ tiêu công ty.
          </DialogDescription>
        </DialogHeader>
        {pages.isLoading ? (
          <p className="text-muted-foreground text-sm">Đang tải…</p>
        ) : rows.length === 0 ? (
          <p className="text-muted-foreground text-sm">
            Bạn chưa được phân fanpage nào nên chưa có chỉ tiêu để đổi.
          </p>
        ) : (
          <div className="grid gap-3">
            <div className="grid grid-cols-[1fr_5rem_6rem] items-center gap-x-3 gap-y-2 text-sm">
              <span className="text-muted-foreground text-xs">Fanpage</span>
              <span className="text-muted-foreground text-right text-xs">Hiện tại</span>
              <span className="text-muted-foreground text-right text-xs">Mới</span>
              {rows.map((p) => (
                <div key={p.fanpage_id} className="contents">
                  <span className="truncate">{p.fanpage_name}</span>
                  <span className="num text-right">{n(p.daily_post_limit)}</span>
                  <Input
                    type="number"
                    min={1}
                    className="h-8 text-right"
                    aria-label={`Chỉ tiêu mới cho ${p.fanpage_name}`}
                    value={draft[p.fanpage_id] ?? String(p.daily_post_limit)}
                    onChange={(e) => setDraft((d) => ({ ...d, [p.fanpage_id]: e.target.value }))}
                  />
                </div>
              ))}
            </div>
            <p className="text-muted-foreground text-xs">
              Đổi {changed} page · tổng mới <strong className="text-foreground num">{n(total)}</strong>{" "}
              bài/ngày
            </p>
            <div className="grid gap-2">
              <Label htmlFor="limit-reason">Lý do</Label>
              <Textarea
                id="limit-reason"
                rows={2}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </div>
          </div>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button onClick={() => send.mutate()} disabled={!changed || send.isPending}>
            <SendHorizontal className="size-4" />
            {send.isPending ? "Đang gửi…" : "Gửi yêu cầu"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

/**
 * F-05-19, F-05-26 — tab "Yeu cau" o man Fanpages.
 * Nhan vien thay yeu cau cua minh; leader thay cua team va duyet duoc;
 * A/M thay het. Khong tu duyet yeu cau cua chinh minh (tru A/M).
 */
export function RequestsTab() {
  const me = useAuth((s) => s.user)
  const canReview = atLeast(me, "leader")
  const isManager = atLeast(me, "manager")
  const [filter, setFilter] = useState<"pending" | "all">(canReview ? "pending" : "all")
  const [limitOpen, setLimitOpen] = useState(false)
  const [rejecting, setRejecting] = useState<
    { kind: "status" | "limit"; id: number; title: string } | null
  >(null)

  const params = filter === "pending" ? { status: "pending" } : {}
  const statusReqs = useQuery({
    queryKey: qk.statusRequests(params),
    queryFn: () => ds.statusRequests(params),
  })
  const limitReqs = useQuery({
    queryKey: qk.limitRequests(params),
    queryFn: () => ds.limitRequests(params) as Promise<unknown> as Promise<LimitRequest[]>,
  })

  const invalidate = [qk.statusRequests(), qk.limitRequests(), qk.queues, qk.fanpages()]
  const reviewStatus = useAction({
    run: (a: { id: number; approve: boolean; note?: string }) =>
      ds.reviewStatusRequest(a.id, a.approve, a.note),
    success: (_r, a) => (a.approve ? "Đã duyệt đổi trạng thái." : "Đã từ chối yêu cầu."),
    invalidate,
    onDone: () => setRejecting(null),
  })
  const reviewLimit = useAction({
    run: (a: { id: number; approve: boolean; note?: string }) =>
      ds.reviewLimitRequest(a.id, a.approve, a.note),
    success: (_r, a) => (a.approve ? "Đã duyệt chỉ tiêu mới." : "Đã từ chối yêu cầu."),
    invalidate: [...invalidate, qk.myPages],
    onDone: () => setRejecting(null),
  })

  const mayReview = (requesterId: number, status: string) =>
    canReview && status === "pending" && (requesterId !== me?.id || isManager)

  const statusRows = statusReqs.data ?? []
  const limitRows = useMemo(() => limitReqs.data ?? [], [limitReqs.data])

  const actions = (kind: "status" | "limit", id: number, title: string) => (
    <div className="flex justify-end gap-1">
      <Button
        size="sm"
        variant="outline"
        disabled={reviewStatus.isPending || reviewLimit.isPending}
        onClick={() =>
          kind === "status"
            ? reviewStatus.mutate({ id, approve: true })
            : reviewLimit.mutate({ id, approve: true })
        }
      >
        <Check className="size-3.5" /> Duyệt
      </Button>
      <Button
        size="sm"
        variant="ghost"
        className="text-critical hover:text-critical"
        onClick={() => setRejecting({ kind, id, title })}
      >
        <X className="size-3.5" /> Từ chối
      </Button>
    </div>
  )

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Select value={filter} onValueChange={(v) => setFilter(v as "pending" | "all")}>
          <SelectTrigger className="w-40" aria-label="Lọc yêu cầu">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="pending">Chờ duyệt</SelectItem>
            <SelectItem value="all">Tất cả</SelectItem>
          </SelectContent>
        </Select>
        <Button variant="outline" onClick={() => setLimitOpen(true)}>
          <SendHorizontal className="size-4" /> Xin đổi chỉ tiêu
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Đổi trạng thái fanpage</CardTitle>
          <CardDescription>
            Duyệt "Tạm dừng" / "Bị hạn chế" sẽ gỡ người đang cầm page và chốt lượt xem vào lịch sử.
          </CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto px-0 pb-0">
          {statusRows.length === 0 ? (
            <p className="text-muted-foreground px-6 pb-6 text-sm">
              {statusReqs.isLoading ? "Đang tải…" : "Không có yêu cầu nào."}
            </p>
          ) : (
            <table className="w-full text-sm">
              <thead className="text-muted-foreground border-t text-xs">
                <tr>
                  <th className="px-6 py-2 text-left font-medium">Fanpage</th>
                  <th className="px-3 py-2 text-left font-medium">Đổi</th>
                  <th className="px-3 py-2 text-left font-medium">Người gửi · lý do</th>
                  <th className="px-3 py-2 text-left font-medium">Trạng thái</th>
                  <th className="px-6 py-2 text-right font-medium">
                    <span className="sr-only">Thao tác</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y border-t">
                {statusRows.map((r) => (
                  <tr key={r.id} className="align-top">
                    <td className="px-6 py-2.5 font-medium">{r.fanpage_name ?? `#${r.fanpage_id}`}</td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      {pageStatusLabel(r.from_status)}
                      <ArrowRight className="text-muted-foreground mx-1 inline size-3" />
                      <strong>{pageStatusLabel(r.requested_status)}</strong>
                    </td>
                    <td className="max-w-xs px-3 py-2.5">
                      <p>{r.requested_by_name ?? `#${r.requested_by_id}`}</p>
                      {r.reason ? <p className="text-muted-foreground text-xs">{r.reason}</p> : null}
                      <p className="text-muted-foreground text-xs">{dateTime(r.created_at)}</p>
                    </td>
                    <td className="px-3 py-2.5">
                      <StatusBadge value={r.status} />
                      {r.rejection_note ? (
                        <p className="text-critical mt-1 text-xs">Lý do: {r.rejection_note}</p>
                      ) : null}
                    </td>
                    <td className="px-6 py-2.5">
                      {mayReview(r.requested_by_id, r.status)
                        ? actions("status", r.id, r.fanpage_name ?? `#${r.fanpage_id}`)
                        : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Đổi chỉ tiêu bài/ngày</CardTitle>
          <CardDescription>Duyệt thì chỉ tiêu từng page được cập nhật ngay.</CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto px-0 pb-0">
          {limitRows.length === 0 ? (
            <p className="text-muted-foreground px-6 pb-6 text-sm">
              {limitReqs.isLoading ? "Đang tải…" : "Không có yêu cầu nào."}
            </p>
          ) : (
            <table className="w-full text-sm">
              <thead className="text-muted-foreground border-t text-xs">
                <tr>
                  <th className="px-6 py-2 text-left font-medium">Người gửi · lý do</th>
                  <th className="px-3 py-2 text-left font-medium">Thay đổi</th>
                  <th className="px-3 py-2 text-right font-medium">Tổng mới</th>
                  <th className="px-3 py-2 text-left font-medium">Trạng thái</th>
                  <th className="px-6 py-2 text-right font-medium">
                    <span className="sr-only">Thao tác</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y border-t">
                {limitRows.map((r) => (
                  <tr key={r.id} className="align-top">
                    <td className="max-w-xs px-6 py-2.5">
                      <p className="font-medium">{r.requested_by_name ?? `#${r.requested_by_id}`}</p>
                      {r.reason ? <p className="text-muted-foreground text-xs">{r.reason}</p> : null}
                      <p className="text-muted-foreground text-xs">{dateTime(r.created_at)}</p>
                    </td>
                    <td className="px-3 py-2.5">
                      <ul className="space-y-0.5 text-xs">
                        {r.items.map((i) => (
                          <li key={i.fanpage_id}>
                            {i.fanpage_name ?? `#${i.fanpage_id}`}:{" "}
                            <span className="num">
                              {i.old_limit} → <strong>{i.new_limit}</strong>
                            </span>
                          </li>
                        ))}
                      </ul>
                    </td>
                    <td className="num px-3 py-2.5 text-right">{n(r.total_new_limit)}</td>
                    <td className="px-3 py-2.5">
                      <StatusBadge value={r.status} />
                      {r.rejection_note ? (
                        <p className="text-critical mt-1 text-xs">Lý do: {r.rejection_note}</p>
                      ) : null}
                    </td>
                    <td className="px-6 py-2.5">
                      {mayReview(r.requested_by_id, r.status)
                        ? actions("limit", r.id, r.requested_by_name ?? `#${r.requested_by_id}`)
                        : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      <LimitRequestDialog open={limitOpen} onClose={() => setLimitOpen(false)} />
      <RejectDialog
        key={rejecting ? `${rejecting.kind}-${rejecting.id}` : "none"}
        title={rejecting?.title ?? null}
        onClose={() => setRejecting(null)}
        pending={reviewStatus.isPending || reviewLimit.isPending}
        onReject={(note) =>
          rejecting?.kind === "status"
            ? reviewStatus.mutate({ id: rejecting.id, approve: false, note })
            : rejecting && reviewLimit.mutate({ id: rejecting.id, approve: false, note })
        }
      />
    </div>
  )
}
