import { memo } from "react"
import { NavLink, useLocation } from "react-router"
import { LayoutPanelLeft } from "lucide-react"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuBadge,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/components/ui/sidebar"
import { Badge } from "@/components/ui/badge"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { visibleNav } from "@/config/nav"
import { ROLE_LABEL } from "@/lib/labels"
import { effectiveRole, isPromoted, useAuth } from "@/stores/auth"
import { NavUser } from "@/components/layout/nav-user"
import { useQueues } from "@/hooks/use-queues"
import type { User } from "@/types"

/**
 * Badge = viec GAP cua muc nav do, chi dem muc critical.
 * Cong het moi muc do nghiem trong lai se ra con so to hon ca tong fanpage —
 * nhin vao tuong la so luong, khong phai so viec.
 */
function useBadges(): Record<string, number> {
  const { data } = useQueues()
  if (!data) return {}
  const byHref: Record<string, number> = {}
  for (const q of data) {
    if (q.severity !== "critical" && q.severity !== "serious") continue
    const base = q.href.split("?")[0]
    byHref[base] = (byHref[base] ?? 0) + q.count
  }
  return byHref
}

/**
 * Quyen hien thuong truc o goc tren, khong chi nam trong dropdown duoi chan.
 *
 * Cung mot man hinh chay khac nhau theo role — writer thay bai cua minh, leader
 * thay ca team — va `effectiveRole` con NANG employee len leader theo chuc danh.
 * Khong hien ra thi nguoi dung khong hieu vi sao minh thieu mot muc nav ma
 * dong nghiep ngoi canh lai co.
 */
function RoleChip({ user }: { user: User }) {
  const role = effectiveRole(user)
  if (!role) return null

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Badge
          variant="outline"
          tabIndex={0}
          className="shrink-0 px-1.5 group-data-[collapsible=icon]:hidden"
        >
          {ROLE_LABEL[role]}
        </Badge>
      </TooltipTrigger>
      <TooltipContent side="bottom" align="end">
        {isPromoted(user)
          ? `Quyền ${ROLE_LABEL[role]} theo chức danh ${user.position} — tài khoản gốc là ${ROLE_LABEL[user.role]}.`
          : `Đang đăng nhập với quyền ${ROLE_LABEL[role]}.`}
      </TooltipContent>
    </Tooltip>
  )
}

export const AppSidebar = memo(function AppSidebar() {
  const user = useAuth((s) => s.user)
  const role = effectiveRole(user)
  const groups = visibleNav(role)
  const badges = useBadges()
  const { pathname } = useLocation()

  return (
    <Sidebar collapsible="icon">
      {/* h-14 = dung chieu cao AppHeader, nen hai duong ke duoi noi lien thanh
          mot vach ngang. Truoc day khoi nay cao 64px (nut size="lg" hai dong)
          nen vach bi lech 8px, va dong phu "Quan tri fanpage & traffic" lap lai
          y nguyen o moi man ma khong noi them gi.
          Khong boc trong NavLink nua: muc "Dashboard" ngay duoi cung di ve "/",
          hai control canh nhau cung dich den chi lam roi mat va them mot diem
          tab khong lam gi moi. */}
      <SidebarHeader className="border-sidebar-border h-14 justify-center border-b px-2 py-0">
        <div className="flex items-center gap-2 overflow-hidden group-data-[collapsible=icon]:justify-center">
          <div className="bg-primary text-primary-foreground flex size-8 shrink-0 items-center justify-center rounded-md">
            <LayoutPanelLeft className="size-4" aria-hidden />
          </div>
          <span className="flex-1 truncate text-sm font-semibold tracking-tight group-data-[collapsible=icon]:hidden">
            DashPage
          </span>
          {user ? <RoleChip user={user} /> : null}
        </div>
      </SidebarHeader>

      {/* gap-1 / py-0 / h-7: 18 muc nav + 6 tieu de nhom can 864px, man 1440x900
          chi cho 779px — nen hai muc cuoi ("Telegram & Cron", "Log he thong")
          nam duoi vung cuon va khong ai biet chung ton tai. Bop KHOANG CACH
          giua cac nhom, khong bop chieu cao tung muc: muc van cao 32px, chi
          phan khong khi thua bi cat. */}
      <SidebarContent className="scroll-thin gap-1">
        {groups.map((group) => (
          <SidebarGroup key={group.label} className="px-2 py-0">
            <SidebarGroupLabel className="h-7">{group.label}</SidebarGroupLabel>
            <SidebarMenu>
              {group.items.map((item) => {
                const active =
                  item.url === "/" ? pathname === "/" : pathname.startsWith(item.url)
                const badge = badges[item.url]
                return (
                  <SidebarMenuItem key={item.url}>
                    <SidebarMenuButton asChild isActive={active} tooltip={item.title}>
                      <NavLink to={item.url}>
                        {item.icon ? <item.icon className="size-4" /> : null}
                        <span>{item.title}</span>
                      </NavLink>
                    </SidebarMenuButton>
                    {badge ? (
                      <SidebarMenuBadge>{badge > 99 ? "99+" : badge}</SidebarMenuBadge>
                    ) : null}
                  </SidebarMenuItem>
                )
              })}
            </SidebarMenu>
          </SidebarGroup>
        ))}
      </SidebarContent>

      <SidebarFooter className="border-sidebar-border border-t">
        <NavUser />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
})
