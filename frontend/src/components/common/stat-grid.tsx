import type { ReactNode } from "react"
import { cn } from "@/lib/utils"

/**
 * Hang the so lieu dau man. Tach ra vi 12 man dang chep lai cung mot chuoi
 * class — chep tay thi som muon cung co man quen `*:min-w-0`, va thieu no thi
 * mot con so dai keo gian ca luoi, sinh scroll ngang toan trang.
 */
const COLS = {
  3: "sm:grid-cols-3",
  4: "sm:grid-cols-2 xl:grid-cols-4",
  5: "sm:grid-cols-2 xl:grid-cols-5",
} as const

interface Props {
  /** So the tren mot hang o man rong. */
  cols?: keyof typeof COLS
  className?: string
  children: ReactNode
}

export function StatGrid({ cols = 4, className, children }: Props) {
  return (
    <div className={cn("mb-4 grid gap-4 *:min-w-0", COLS[cols], className)}>{children}</div>
  )
}
