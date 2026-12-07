import { Medal } from "lucide-react"
import { cn } from "@/lib/utils"

/** Vang - bac - dong. Dung bien mau cua theme nen dark mode khong bi chim. */
const TONE = ["text-chart-4", "text-muted-foreground", "text-chart-2"] as const

interface Props {
  rank: number
  /** true: hien o cot bang (gon). false: hien trong danh sach BXH (to hon). */
  compact?: boolean
  className?: string
}

/**
 * Hang 1/2/3 duoc danh dau bang icon + SO, khong chi bang mau va khong dung
 * emoji huy chuong: emoji doi hinh theo tung he dieu hanh, khong nhan duoc
 * mau theo theme, va screen reader doc thanh "medal thu nhat" rat kho hieu.
 */
export function RankBadge({ rank, compact = true, className }: Props) {
  if (rank > 3 || rank < 1) {
    return <span className={cn("text-muted-foreground num text-sm", className)}>{rank}</span>
  }

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 font-medium",
        compact ? "text-sm" : "text-base",
        TONE[rank - 1],
        className,
      )}
    >
      <Medal className={compact ? "size-4" : "size-5"} aria-hidden />
      {rank}
    </span>
  )
}
