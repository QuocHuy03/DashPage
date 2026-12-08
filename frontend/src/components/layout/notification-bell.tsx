import { useQuery } from "@tanstack/react-query"
import { useNavigate } from "react-router"
import { Bell } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { useAction } from "@/hooks/use-action"
import { ds } from "@/lib/data-source"
import { qk } from "@/lib/query"
import { relative } from "@/lib/format"
import { cn } from "@/lib/utils"

interface AppNotification {
  id: number
  title: string
  body: string | null
  href: string | null
  severity: string
  is_read: boolean
  created_at: string
}

const DOT: Record<string, string> = {
  good: "bg-good",
  serious: "bg-critical",
  critical: "bg-critical",
  warning: "bg-warning",
}

/* Ket qua duyet bai / yeu cau / don / KPI ve dung nguoi gui (notify.notify_review).
   Poll 60s: du nhanh de thay ket qua trong buoi lam viec, khong can websocket. */
export function NotificationBell() {
  const navigate = useNavigate()
  const list = useQuery({
    queryKey: qk.notifications,
    queryFn: () => ds.notifications() as Promise<unknown> as Promise<AppNotification[]>,
    refetchInterval: 60_000,
  })
  const readAll = useAction({
    run: () => ds.readAllNotifications(),
    invalidate: [qk.notifications],
  })

  const items = list.data ?? []
  const unread = items.filter((i) => !i.is_read).length

  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="relative"
          aria-label={unread ? `Thông báo (${unread} chưa đọc)` : "Thông báo"}
        >
          <Bell className="size-4" />
          {unread ? (
            <span className="bg-critical num absolute -top-0.5 -right-0.5 min-w-4 rounded-full px-1 text-[10px] leading-4 text-white">
              {unread > 99 ? "99+" : unread}
            </span>
          ) : null}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80 p-0">
        <div className="flex items-center justify-between border-b px-3 py-2">
          <span className="text-sm font-medium">Thông báo</span>
          <Button
            variant="ghost"
            size="sm"
            className="h-7 text-xs"
            disabled={!unread || readAll.isPending}
            onClick={() => readAll.mutate()}
          >
            Đánh dấu đã đọc
          </Button>
        </div>
        <ul className="max-h-96 overflow-y-auto">
          {items.slice(0, 30).map((i) => (
            <li key={i.id}>
              <button
                type="button"
                className={cn(
                  "hover:bg-muted/60 flex w-full gap-2 px-3 py-2 text-left",
                  !i.is_read && "bg-muted/30",
                )}
                onClick={() => i.href && navigate(i.href)}
              >
                <span
                  className={cn(
                    "mt-1.5 size-2 shrink-0 rounded-full",
                    i.is_read ? "bg-transparent" : (DOT[i.severity] ?? "bg-warning"),
                  )}
                />
                <span className="min-w-0 flex-1">
                  <span className="block text-sm leading-snug">{i.title}</span>
                  {i.body ? (
                    <span className="text-muted-foreground line-clamp-2 block text-xs">
                      {i.body}
                    </span>
                  ) : null}
                  <span className="text-muted-foreground block text-[11px]">
                    {relative(i.created_at)}
                  </span>
                </span>
              </button>
            </li>
          ))}
          {!list.isLoading && !items.length ? (
            <li className="text-muted-foreground px-3 py-6 text-center text-sm">
              Chưa có thông báo.
            </li>
          ) : null}
        </ul>
      </PopoverContent>
    </Popover>
  )
}
