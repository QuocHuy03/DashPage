import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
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
import { useAction } from "@/hooks/use-action"
import { ds } from "@/lib/data-source"
import { qk } from "@/lib/query"
import type { Fanpage } from "@/types"

interface Props {
  pages: Fanpage[]
  onClose: () => void
  onDone: () => void
}

/**
 * Gan NHIEU page dang chon cho MOT nguoi.
 *
 * Gui `replace: false` — day la THEM page vao danh sach cua ho, khong phai
 * thay the. Mac dinh cua endpoint la `replace: true` (thay ca danh sach), dung
 * nham o day thi mot cu bam se go sach moi page khac ma nguoi do dang cam.
 */
export function BulkAssignDialog({ pages, onClose, onDone }: Props) {
  const [userId, setUserId] = useState("")
  const [limit, setLimit] = useState("4")

  const employees = useQuery({ queryKey: qk.employees(), queryFn: () => ds.employees() })

  const assign = useAction({
    run: () =>
      ds.assignPages({
        user_id: Number(userId),
        fanpages: pages.map((p) => ({
          fanpage_id: p.id,
          daily_post_limit: Number(limit) || 0,
        })),
        role_on_page: "owner",
        replace: false,
      }),
    success: `Đã gán ${pages.length} page.`,
    invalidate: [qk.fanpages(), qk.employees(), qk.queues],
    onDone: () => {
      onDone()
      onClose()
    },
  })

  const people = (employees.data ?? []).filter((e) => e.is_active)

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Gán {pages.length} page cho một người</DialogTitle>
          <DialogDescription>
            Thêm vào danh sách page người đó đang cầm, không thay thế. Page nào họ đã cầm thì
            chỉ cập nhật chỉ tiêu bài/ngày.
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-4">
          <div className="grid gap-2">
            <Label htmlFor="bulk-user">Giao cho</Label>
            <Select value={userId} onValueChange={setUserId}>
              <SelectTrigger id="bulk-user" className="w-full">
                <SelectValue placeholder="Chọn người…" />
              </SelectTrigger>
              <SelectContent>
                {people.map((e) => (
                  <SelectItem key={e.id} value={String(e.id)}>
                    {e.full_name}
                    {e.team_name ? ` · ${e.team_name}` : ""}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="grid gap-2">
            <Label htmlFor="bulk-limit">Chỉ tiêu bài/ngày cho mỗi page</Label>
            <Input
              id="bulk-limit"
              type="number"
              min={0}
              value={limit}
              onChange={(e) => setLimit(e.target.value)}
            />
          </div>

          <div className="bg-muted/50 max-h-32 overflow-auto rounded-md px-3 py-2">
            <p className="text-muted-foreground mb-1 text-xs">Page sẽ gán</p>
            <ul className="space-y-0.5 text-sm">
              {pages.map((p) => (
                <li key={p.id} className="truncate">
                  {p.name}
                </li>
              ))}
            </ul>
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button onClick={() => assign.mutate()} disabled={!userId || assign.isPending}>
            {assign.isPending ? "Đang gán…" : `Gán ${pages.length} page`}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
