import { isRouteErrorResponse, useRouteError } from "react-router"
import { TriangleAlert } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"

/** Mot man vo thi chi man do bao loi — khong keo sap ca app. */
export function RouteError() {
  const error = useRouteError()
  const detail = isRouteErrorResponse(error)
    ? `${error.status} ${error.statusText}`
    : error instanceof Error
      ? error.message
      : "Lỗi không xác định"

  return (
    <div className="flex min-h-[60vh] items-center justify-center p-6">
      <Card className="max-w-md">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <TriangleAlert className="text-critical size-4" aria-hidden />
            Màn hình này lỗi
          </CardTitle>
          <CardDescription>Phần còn lại của hệ thống vẫn chạy bình thường.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <pre className="bg-muted scroll-thin max-h-32 overflow-auto rounded-md p-3 text-xs">
            {detail}
          </pre>
          <Button variant="outline" size="sm" onClick={() => location.reload()}>
            Tải lại
          </Button>
        </CardContent>
      </Card>
    </div>
  )
}
