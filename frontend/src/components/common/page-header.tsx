import type { ReactNode } from "react"
import { Badge } from "@/components/ui/badge"

interface Props {
  title: string
  /** Mot cau noi man nay DE LAM GI — khong phai khau hieu. */
  description?: string
  /** Ma chuc nang trong docs/FEATURES.md. Hien de doi chieu khi test. */
  feature?: string
  actions?: ReactNode
  children?: ReactNode
}

export function PageHeader({ title, description, feature, actions, children }: Props) {
  return (
    <div className="mb-6 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <div className="flex items-center gap-2">
            <h1 className="truncate text-xl font-semibold tracking-tight">{title}</h1>
            {feature ? (
              <Badge variant="outline" className="text-muted-foreground font-mono text-[10px]">
                {feature}
              </Badge>
            ) : null}
          </div>
          {description ? (
            <p className="text-muted-foreground max-w-prose text-sm">{description}</p>
          ) : null}
        </div>
        {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
      </div>
      {children}
    </div>
  )
}
