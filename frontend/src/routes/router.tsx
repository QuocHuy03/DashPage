import { createBrowserRouter } from "react-router"
import { AppShell } from "@/components/layout/app-shell"
import { RouteError } from "@/components/common/route-error"

/**
 * Moi man la mot chunk rieng.
 * Vao Dashboard thi khong tai code cua man Luong — 16 man khong nam trong 1 bundle.
 */
const page = (loader: () => Promise<{ default: React.ComponentType }>) => ({
  lazy: async () => ({ Component: (await loader()).default }),
})

export const router = createBrowserRouter([
  {
    path: "/login",
    ...page(() => import("@/routes/login")),
    errorElement: <RouteError />,
  },
  {
    path: "/",
    element: <AppShell />,
    errorElement: <RouteError />,
    children: [
      { index: true, ...page(() => import("@/routes/dashboard")) },
      { path: "bao-cao", ...page(() => import("@/routes/reports")) },

      { path: "bai-viet", ...page(() => import("@/routes/posts")) },
      { path: "ai-writer", ...page(() => import("@/routes/ai-writer")) },
      { path: "auto-video", ...page(() => import("@/routes/auto-video")) },
      { path: "spy-ideas", ...page(() => import("@/routes/spy-ideas")) },

      { path: "fanpages", ...page(() => import("@/routes/fanpages")) },
      { path: "websites", ...page(() => import("@/routes/websites")) },
      { path: "graph-api", ...page(() => import("@/routes/graph-api")) },

      { path: "traffic", ...page(() => import("@/routes/traffic")) },
      { path: "kpi", ...page(() => import("@/routes/kpi")) },

      { path: "nhan-su", ...page(() => import("@/routes/employees")) },
      { path: "cham-cong", ...page(() => import("@/routes/attendance")) },
      { path: "luong", ...page(() => import("@/routes/payroll")) },

      { path: "danh-muc", ...page(() => import("@/routes/catalog")) },
      { path: "cau-hinh", ...page(() => import("@/routes/settings")) },
      { path: "tu-dong", ...page(() => import("@/routes/automation")) },
      { path: "log", ...page(() => import("@/routes/logs")) },

      { path: "*", ...page(() => import("@/routes/not-found")) },
    ],
  },
])
