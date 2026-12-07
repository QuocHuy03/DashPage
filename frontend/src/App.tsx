import { useEffect } from "react"
import { QueryClientProvider } from "@tanstack/react-query"
import { RouterProvider } from "react-router"
import { TooltipProvider } from "@/components/ui/tooltip"
import { Toaster } from "@/components/ui/sonner"
import { ThemeProvider } from "@/components/theme-provider"
import { queryClient } from "@/lib/query"
import { router } from "@/routes/router"
import { useAuth } from "@/stores/auth"

export default function App() {
  /**
   * Doi chieu token voi server truoc khi bat ky man nao render.
   *
   * Dat o day chu khong trong AppShell: vao thang /login thi AppShell khong
   * mount, va nguoi con phien hop le se bi bat dang nhap lai mot cach vo ly.
   */
  useEffect(() => {
    void useAuth.getState().bootstrap()
  }, [])

  return (
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <TooltipProvider delayDuration={200}>
          <RouterProvider router={router} />
          <Toaster position="top-right" />
        </TooltipProvider>
      </QueryClientProvider>
    </ThemeProvider>
  )
}
