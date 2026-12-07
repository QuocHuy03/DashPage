const nf = new Intl.NumberFormat("vi-VN")
const nfCompact = new Intl.NumberFormat("vi-VN", { notation: "compact", maximumFractionDigits: 1 })
const nfMoney = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND", maximumFractionDigits: 0 })
const dtDate = new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" })
const dtDateTime = new Intl.DateTimeFormat("vi-VN", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
})
const dtDay = new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit" })

export const n = (v: number | null | undefined) => (v == null ? "—" : nf.format(v))
export const nc = (v: number | null | undefined) => (v == null ? "—" : nfCompact.format(v))
export const money = (v: number | null | undefined) => (v == null ? "—" : nfMoney.format(v))
export const pct = (v: number | null | undefined, digits = 0) =>
  v == null ? "—" : `${(v * 100).toFixed(digits)}%`

export const date = (v: string | Date | null | undefined) => (v ? dtDate.format(new Date(v)) : "—")
export const dateTime = (v: string | Date | null | undefined) =>
  v ? dtDateTime.format(new Date(v)) : "—"
export const dayMonth = (v: string | Date) => dtDay.format(new Date(v))

/** delta tuong doi; tra null khi khong co goc so sanh */
export function delta(cur: number, prev: number): number | null {
  if (!prev) return null
  return (cur - prev) / prev
}

/**
 * Khoang cach thoi gian doc duoc. PHAI phan biet qua khu va tuong lai:
 * han token, gio hen dang, han mo khoa deu la moc TUONG LAI — hien
 * "-8 ngày trước" cho mot moc chua toi la sai nghia va nguoi doc hieu nguoc.
 */
export function relative(v: string | Date | null | undefined): string {
  if (!v) return "—"
  const diff = Date.now() - new Date(v).getTime()
  const past = diff >= 0
  const suffix = (unit: string, value: number) =>
    past ? `${value} ${unit} trước` : `còn ${value} ${unit}`

  const min = Math.round(Math.abs(diff) / 60000)
  if (min < 1) return past ? "vừa xong" : "ngay bây giờ"
  if (min < 60) return suffix("phút", min)
  const hour = Math.round(min / 60)
  if (hour < 24) return suffix("giờ", hour)
  const day = Math.round(hour / 24)
  if (day < 30) return suffix("ngày", day)
  return date(v)
}

export function initials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .slice(-2)
    .map((w) => w[0] ?? "")
    .join("")
    .toUpperCase()
}
