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
