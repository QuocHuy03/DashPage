import { Square } from "lucide-react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { PageHeader } from "@/components/common/page-header"

export interface OutlineItem {
  /** Ma trong docs/FEATURES.md */
  id: string
  label: string
}

interface Props {
  title: string
  description: string
  feature: string
  phase: string
  items: OutlineItem[]
}

/**
 * Man chua code: hien DANH SACH CHUC NANG se nam o day thay vi "coming soon".
 * Doc la biet con thieu gi, khong phai mo FEATURES.md ra doi chieu.
 */
export function ModuleOutline({ title, description, feature, phase, items }: Props) {
  return (
    <>
      <PageHeader title={title} description={description} feature={feature} />
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            Chức năng của màn này
            <Badge variant="secondary">{phase}</Badge>
          </CardTitle>
          <CardDescription>
            {items.length} chức năng · chi tiết nghiệp vụ trong{" "}
            <code className="font-mono text-xs">docs/FEATURES.md</code>
          </CardDescription>
        </CardHeader>
        <CardContent className="px-0 pb-0">
          <ul className="divide-y border-t">
            {items.map((it) => (
              <li key={it.id} className="flex items-start gap-3 px-6 py-2.5">
                <Square className="text-muted-foreground mt-0.5 size-4 shrink-0" aria-hidden />
                <code className="text-muted-foreground shrink-0 font-mono text-xs">{it.id}</code>
                <span className="text-sm">{it.label}</span>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </>
  )
}
