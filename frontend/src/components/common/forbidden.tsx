import { Link } from "react-router"
import { ShieldAlert } from "lucide-react"
import { Button } from "@/components/ui/button"
import { EmptyState } from "@/components/common/empty-state"
import { ROLE_LABEL } from "@/lib/labels"
import type { Role } from "@/types"

interface Props {
  /** Nhung role duoc vao man nay — noi thang ra de nguoi dung biet xin ai. */
  allowedRoles: Role[]
}

/**
 * Man 403 trong UI.
 *
 * Truoc day khong co man nay: sidebar chi AN link, nen go tay duong dan la van
 * vao duoc man. Man mount, tung request 403 roi lan luot, nguoi dung nhan mot
 * mo toast do va mot bang trong — khong ai doan duoc la do quyen.
 *
 * Giu nguyen sidebar va header o ngoai (chi thay phan noi dung) de nguoi dung
 * di cho khac duoc ngay, khoi phai bam Back.
 */
export function Forbidden({ allowedRoles }: Props) {
  const names = allowedRoles.map((r) => ROLE_LABEL[r]).join(", ")
  return (
    // Can giua khoang trong thay vi dinh len dau: man nay chiem nguyen vung noi
    // dung, de EmptyState nam sat tren trong nhu trang bi tai do dang.
    <div className="flex min-h-[60vh] items-center justify-center">
      <EmptyState
        icon={ShieldAlert}
        title="Bạn không có quyền vào màn này"
        description={`Chỉ ${names} mở được. Cần dùng thì nhờ admin đổi quyền cho tài khoản của bạn.`}
        action={
          <Button variant="outline" asChild>
            <Link to="/">Về Dashboard</Link>
          </Button>
        }
      />
    </div>
  )
}
