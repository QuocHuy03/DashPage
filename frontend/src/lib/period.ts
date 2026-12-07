/**
 * Moc thang dang YYYY-MM — dung chung cho moi man co bo chon thang.
 *
 * Ham nam ngoai component de khong goi `new Date()` trong than render: goi
 * trong render khien ket qua doi theo tung lan ve lai, va linter bat dung.
 */

export function periodOf(d: Date = new Date()): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`
}

export function currentPeriod(): string {
  return periodOf()
}

/** N thang gan nhat, moi nhat truoc. */
export function recentMonths(count = 12): string[] {
  const now = new Date()
  const out: string[] = []
  for (let i = 0; i < count; i++) {
    out.push(periodOf(new Date(now.getFullYear(), now.getMonth() - i, 1)))
  }
  return out
}

/** Ngay hom nay dang YYYY-MM-DD, de dien vao input type="date". */
export function todayInput(): string {
  const d = new Date()
  const m = String(d.getMonth() + 1).padStart(2, "0")
  const day = String(d.getDate()).padStart(2, "0")
  return `${d.getFullYear()}-${m}-${day}`
}

/** Ngay dau thang hien tai, dang YYYY-MM-DD. */
export function firstDayInput(): string {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-01`
}

/** Date -> YYYY-MM-DD theo gio may. */
export function dateInput(d: Date): string {
  const m = String(d.getMonth() + 1).padStart(2, "0")
  const day = String(d.getDate()).padStart(2, "0")
  return `${d.getFullYear()}-${m}-${day}`
}

/** 6 moc nhanh + tuy chon (F-10-02). "all" va "custom" khong tu ra ngay. */
export const DATE_PRESETS = [
  { value: "all", label: "Tất cả" },
  { value: "today", label: "Hôm nay" },
  { value: "yesterday", label: "Hôm qua" },
  { value: "7d", label: "7 ngày" },
  { value: "30d", label: "30 ngày" },
  { value: "month", label: "Tháng này" },
  { value: "prev_month", label: "Tháng trước" },
  { value: "custom", label: "Tùy chọn" },
] as const
export type DatePreset = (typeof DATE_PRESETS)[number]["value"]

export function presetRange(preset: DatePreset): { from?: string; to?: string } {
  const now = new Date()
  const y = now.getFullYear()
  const m = now.getMonth()
  const day = now.getDate()
  switch (preset) {
    case "today":
      return { from: dateInput(now), to: dateInput(now) }
    case "yesterday": {
      const d = new Date(y, m, day - 1)
      return { from: dateInput(d), to: dateInput(d) }
    }
    case "7d":
      return { from: dateInput(new Date(y, m, day - 6)), to: dateInput(now) }
    case "30d":
      return { from: dateInput(new Date(y, m, day - 29)), to: dateInput(now) }
    case "month":
      return { from: dateInput(new Date(y, m, 1)), to: dateInput(now) }
    case "prev_month":
      return { from: dateInput(new Date(y, m - 1, 1)), to: dateInput(new Date(y, m, 0)) }
    default:
      return {}
  }
}
