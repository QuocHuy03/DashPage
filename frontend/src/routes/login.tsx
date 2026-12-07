import { useState } from "react"
import { Navigate, useLocation, useNavigate } from "react-router"
import { useMutation } from "@tanstack/react-query"
import { LayoutPanelLeft, Loader2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ModeToggle } from "@/components/layout/mode-toggle"
import { AuthSplash } from "@/components/common/auth-splash"
import { ds } from "@/lib/data-source"
import { errMessage } from "@/lib/api"
import { useAuth } from "@/stores/auth"

/** F-01-09 — khong co dang ky, khong co quen mat khau. Admin tao tai khoan. */
export default function LoginPage() {
  const status = useAuth((s) => s.status)
  const user = useAuth((s) => s.user)
  const reason = useAuth((s) => s.reason)
  const login = useAuth((s) => s.login)
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? "/"

  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")

  const mutation = useMutation({
    mutationFn: () => ds.login(email, password),
    onSuccess: (res) => {
      login(res.token, res.user)
      navigate(from, { replace: true })
    },
  })

  // Vao thang /login khi token con hop le: doi /auth/me tra loi roi quay lai man
  // dang xem, khong bat nhap lai mat khau.
  if (status === "booting") return <AuthSplash />
  if (user) return <Navigate to={from} replace />

  return (
    <div className="bg-background flex min-h-svh flex-col items-center justify-center gap-6 p-6">
      <div className="absolute top-4 right-4">
        <ModeToggle />
      </div>

      <div className="flex items-center gap-2.5">
        <div className="bg-primary text-primary-foreground flex size-9 items-center justify-center rounded-md">
          <LayoutPanelLeft className="size-5" />
        </div>
        <div className="leading-tight">
          <p className="font-semibold">DashPage</p>
          <p className="text-muted-foreground text-xs">Quản trị fanpage &amp; traffic</p>
        </div>
      </div>

      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>Đăng nhập</CardTitle>
          <CardDescription>Tài khoản do admin cấp.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4">
          {/* Bi day ra giua viec thi phai noi ra vi sao. Khong co dong nay thi
              nguoi dung chi thay form dang nhap hien lai va tuong app loi. */}
          {reason ? (
            <p className="bg-muted text-muted-foreground rounded-md px-3 py-2 text-sm">
              {reason === "expired"
                ? "Phiên làm việc đã hết hạn. Đăng nhập lại để tiếp tục."
                : "Máy chủ không còn chấp nhận phiên cũ (token bị thu hồi hoặc tài khoản đã bị khóa). Đăng nhập lại để tiếp tục."}
            </p>
          ) : null}
          <form
            className="grid gap-4"
            onSubmit={(e) => {
              e.preventDefault()
              mutation.mutate()
            }}
          >
            <div className="grid gap-2">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                autoComplete="username"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="password">Mật khẩu</Label>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>

            {mutation.isError ? (
              <p className="text-critical text-sm" role="alert">
                {errMessage(mutation.error)}
              </p>
            ) : null}

            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? <Loader2 className="size-4 animate-spin" /> : null}
              Đăng nhập
            </Button>
          </form>
        </CardContent>
      </Card>

    </div>
  )
}
