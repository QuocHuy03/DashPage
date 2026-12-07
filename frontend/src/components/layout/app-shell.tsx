import { Suspense } from "react"
import { Navigate, Outlet, useLocation } from "react-router"
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar"
import { AppSidebar } from "@/components/layout/app-sidebar"
import { AppHeader } from "@/components/layout/app-header"
import { AuthSplash } from "@/components/common/auth-splash"
import { Forbidden } from "@/components/common/forbidden"
import { RouteFallback } from "@/components/common/loading"
import { allowedIn, navRoles } from "@/config/nav"
import { effectiveRole, useAuth } from "@/stores/auth"

export function AppShell() {
  const status = useAuth((s) => s.status)
  const user = useAuth((s) => s.user)
  const { pathname } = useLocation()

  // Dang doi /auth/me: chua biet nguoi dung la ai thi chua ve man nao.
  if (status === "booting") return <AuthSplash />
  if (status === "anon" || !user) {
    return <Navigate to="/login" replace state={{ from: pathname }} />
  }

  // Chan theo role NGAY O DAY. Sidebar an link la de do mat; cho nay moi la cho chan.
  const allowed = allowedIn(pathname, effectiveRole(user))

  return (
    <SidebarProvider>
      <AppSidebar />
      {/* min-w-0: thieu no thi bang rong keo ca layout rong ra, sinh scroll ngang toan trang */}
      <SidebarInset className="min-w-0">
        <AppHeader />
        {/* SidebarInset da la <main>, nen o day dung <div> — khong long 2 the main.
            max-w: tren man 2K/4K ma de bang trai rong het co thi mat phai quet
            ngang ca gang tay moi doc xong mot dong — gioi han roi can giua. */}
        <div className="mx-auto min-w-0 w-full max-w-[120rem] flex-1 p-4 md:p-6">
          {allowed ? (
            <Suspense fallback={<RouteFallback />}>
              <Outlet />
            </Suspense>
          ) : (
            <Forbidden allowedRoles={navRoles(pathname) ?? []} />
          )}
        </div>
      </SidebarInset>
    </SidebarProvider>
  )
}
