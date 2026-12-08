import { useState } from "react"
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
import { useAction } from "@/hooks/use-action"
import { ds } from "@/lib/data-source"

/** Khop app/core/security.py::MIN_PASSWORD_LENGTH — doi mot ben thi doi ca hai. */
const MIN_PASSWORD = 10

interface Props {
  open: boolean
  onOpenChange: (open: boolean) => void
}

/**
 * Doi mat khau cho chinh minh.
 *
 * Endpoint /auth/change-password da co tu dau nhung KHONG man nao goi — nghia la
 * tai khoan admin phai song mai voi mat khau nguoi khoi tao dat ho. Day la cho
 * duy nhat nguoi dung tu doi duoc, nen no nam trong menu tai khoan, khong nam
 * trong man "Cau hinh" (man do chi admin vao duoc).
 */
export function ChangePasswordDialog({ open, onOpenChange }: Props) {
  const [current, setCurrent] = useState("")
  const [next, setNext] = useState("")
  const [confirm, setConfirm] = useState("")

  const reset = () => {
    setCurrent("")
    setNext("")
    setConfirm("")
  }

  const action = useAction({
    run: () => ds.changePassword(current, next),
    success: "Đã đổi mật khẩu.",
    onDone: () => {
      reset()
      onOpenChange(false)
    },
  })

  // Loi nhap sai hien NGAY duoi o tuong ung, khong doi server tra ve.
  const tooShort = next.length > 0 && next.length < MIN_PASSWORD
  const mismatch = confirm.length > 0 && confirm !== next
  const same = next.length > 0 && next === current
  const ready =
    current.length > 0 && next.length >= MIN_PASSWORD && confirm === next && !same

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) reset()
        onOpenChange(o)
      }}
    >
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Đổi mật khẩu</DialogTitle>
          <DialogDescription>
            Tối thiểu {MIN_PASSWORD} ký tự. Các phiên đang mở ở máy khác vẫn dùng được token cũ
            cho tới khi token hết hạn — hệ thống không thu hồi token từ phía máy chủ.
          </DialogDescription>
        </DialogHeader>

        <form
          className="grid gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (ready) action.mutate()
          }}
        >
          <div className="grid gap-2">
            <Label htmlFor="pw-current">Mật khẩu hiện tại</Label>
            <Input
              id="pw-current"
              type="password"
              autoComplete="current-password"
              value={current}
              onChange={(e) => setCurrent(e.target.value)}
            />
          </div>

          <div className="grid gap-2">
            <Label htmlFor="pw-new">Mật khẩu mới</Label>
            <Input
              id="pw-new"
              type="password"
              autoComplete="new-password"
              value={next}
              onChange={(e) => setNext(e.target.value)}
              aria-invalid={tooShort || same}
            />
            {tooShort ? (
              <p className="text-critical text-xs">Cần ít nhất {MIN_PASSWORD} ký tự.</p>
            ) : null}
            {same ? (
              <p className="text-critical text-xs">Mật khẩu mới trùng mật khẩu hiện tại.</p>
            ) : null}
          </div>

          <div className="grid gap-2">
            <Label htmlFor="pw-confirm">Nhập lại mật khẩu mới</Label>
            <Input
              id="pw-confirm"
              type="password"
              autoComplete="new-password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              aria-invalid={mismatch}
            />
            {mismatch ? <p className="text-critical text-xs">Hai lần nhập chưa giống nhau.</p> : null}
          </div>

          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Hủy
            </Button>
            <Button type="submit" disabled={!ready || action.isPending}>
              {action.isPending ? "Đang lưu…" : "Đổi mật khẩu"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
