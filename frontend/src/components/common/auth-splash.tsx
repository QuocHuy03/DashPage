import { LayoutPanelLeft, Loader2 } from "lucide-react"

/**
 * Hien trong khoang app doi /auth/me tra loi.
 *
 * Khong de trang trang: khoang nay chinh la luc app CHUA biet nguoi dung la ai
 * va co quyen gi. Ve san sidebar roi sua lai sau khi biet role thi nguoi dung
 * thay nav nhay — tham chi thay thoang mot muc ho khong co quyen.
 */
export function AuthSplash() {
  return (
    <div className="bg-background flex min-h-svh flex-col items-center justify-center gap-4">
      <div className="flex items-center gap-2.5">
        <div className="bg-primary text-primary-foreground flex size-9 items-center justify-center rounded-md">
          <LayoutPanelLeft className="size-5" />
        </div>
        <p className="font-semibold tracking-tight">DashPage</p>
      </div>
      <p className="text-muted-foreground flex items-center gap-2 text-sm">
        <Loader2 className="size-4 animate-spin" aria-hidden />
        Đang xác thực phiên làm việc…
      </p>
    </div>
  )
}
