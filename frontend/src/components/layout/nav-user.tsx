import { useState } from "react"
import { ChevronsUpDown, KeyRound, LogOut, UserCog } from "lucide-react"
import { useNavigate } from "react-router"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { SidebarMenu, SidebarMenuButton, SidebarMenuItem, useSidebar } from "@/components/ui/sidebar"
import { ChangePasswordDialog } from "@/components/layout/change-password-dialog"
import { allowedIn } from "@/config/nav"
import { effectiveRole, useAuth } from "@/stores/auth"
import { initials } from "@/lib/format"

/** F-01-07 — thanh profile: ten, team, doi mat khau, dang xuat. */
export function NavUser() {
  const user = useAuth((s) => s.user)
  const logout = useAuth((s) => s.logout)
  const navigate = useNavigate()
  const { isMobile } = useSidebar()
  const [pwOpen, setPwOpen] = useState(false)

  if (!user) return null
  const role = effectiveRole(user)
  // Man "Cau hinh" chi admin vao duoc. Truoc day menu nay dan MOI NGUOI vao do,
  // nghia la writer bam vao se an mot man 403 — mot cai bay do chinh UI dat ra.
  const canOpenSettings = allowedIn("/cau-hinh", role)

  return (
    <>
      <SidebarMenu>
        <SidebarMenuItem>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <SidebarMenuButton size="lg">
                <Avatar className="size-8 rounded-md">
                  <AvatarFallback className="rounded-md text-xs">
                    {initials(user.full_name)}
                  </AvatarFallback>
                </Avatar>
                <div className="grid flex-1 text-left leading-tight">
                  <span className="truncate text-sm font-medium">{user.full_name}</span>
                  {/* Role da nam o dau sidebar — o day la thong tin KHAC: thuoc team nao,
                      hoac email khi chua vao team nao. */}
                  <span className="text-muted-foreground truncate text-xs">
                    {user.team_name ?? user.email}
                  </span>
                </div>
                <ChevronsUpDown className="ml-auto size-4" />
              </SidebarMenuButton>
            </DropdownMenuTrigger>
            <DropdownMenuContent
              className="w-60"
              side={isMobile ? "bottom" : "right"}
              align="end"
              sideOffset={8}
            >
              <DropdownMenuLabel className="font-normal">
                <div className="grid gap-0.5">
                  <span className="truncate text-sm font-medium">{user.full_name}</span>
                  <span className="text-muted-foreground truncate text-xs">{user.email}</span>
                </div>
              </DropdownMenuLabel>
              <DropdownMenuSeparator />
              <DropdownMenuItem onSelect={() => setPwOpen(true)}>
                <KeyRound className="size-4" /> Đổi mật khẩu
              </DropdownMenuItem>
              {canOpenSettings ? (
                <DropdownMenuItem onSelect={() => navigate("/cau-hinh")}>
                  <UserCog className="size-4" /> Cấu hình hệ thống
                </DropdownMenuItem>
              ) : null}
              <DropdownMenuSeparator />
              <DropdownMenuItem variant="destructive" onSelect={() => logout()}>
                <LogOut className="size-4" /> Đăng xuất
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </SidebarMenuItem>
      </SidebarMenu>

      {/* Ngoai DropdownMenu: menu dong ngay khi chon muc, dialog long trong do
          se bi thao cung luc. */}
      <ChangePasswordDialog open={pwOpen} onOpenChange={setPwOpen} />
    </>
  )
}
