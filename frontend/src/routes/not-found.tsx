import { Link } from "react-router"
import { Button } from "@/components/ui/button"
import { EmptyState } from "@/components/common/empty-state"
import { FileQuestion } from "lucide-react"

export default function NotFoundPage() {
  return (
    <EmptyState
      icon={FileQuestion}
      title="Không có màn hình này"
      description="Đường dẫn sai, hoặc chức năng chưa được bật cho quyền của bạn."
      action={
        <Button asChild variant="outline" size="sm">
          <Link to="/">Về Dashboard</Link>
        </Button>
      }
    />
  )
}
