import { ArrowDownRight, ArrowRight, ArrowUpRight } from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { cn } from "@/lib/utils"
import { pct } from "@/lib/format"

interface Props {
  label: string
  value: string
  /** Delta tuong doi so voi ky truoc. null = khong co goc so sanh, KHONG hien 0%. */
  delta?: number | null
  /** Voi chi so "cang thap cang tot" (vd: page mat token) dat false. */
  higherIsBetter?: boolean
  hint?: string
  icon?: LucideIcon
  className?: string
}

export function StatCard({
  label,
  value,
  delta,
  higherIsBetter = true,
  hint,
  icon: Icon,
  className,
}: Props) {
  const up = delta != null && delta > 0.0005
  const down = delta != null && delta < -0.0005
  const good = up ? higherIsBetter : down ? !higherIsBetter : null
  const DeltaIcon = up ? ArrowUpRight : down ? ArrowDownRight : ArrowRight

  return (
    <Card className={cn("gap-0", className)}>
      <CardHeader className="pb-2">
        <CardDescription className="flex items-center gap-1.5 text-xs font-medium">
          {Icon ? <Icon className="size-3.5" aria-hidden /> : null}
          {label}
        </CardDescription>
        <CardTitle className="text-2xl font-semibold tracking-tight">{value}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="text-muted-foreground flex items-center gap-1.5 text-xs">
          {delta != null ? (
            <span
              className={cn(
                "inline-flex items-center gap-0.5 font-medium",
                good === true && "text-good-fg dark:text-good",
                good === false && "text-critical",
              )}
            >
              <DeltaIcon className="size-3.5" aria-hidden />
              {pct(Math.abs(delta), 1)}
              <span className="sr-only">{up ? "tăng" : down ? "giảm" : "không đổi"}</span>
            </span>
          ) : null}
          {/* Chi noi "so voi ky truoc" khi THAT SU co so so sanh. Khong co delta
              ma van ghi cau do la nhan noi doi — nguoi doc tuong con so ben
              canh la muc thay doi. */}
          <span className="truncate">{hint ?? (delta != null ? "so với kỳ trước" : "")}</span>
        </div>
      </CardContent>
    </Card>
  )
}
