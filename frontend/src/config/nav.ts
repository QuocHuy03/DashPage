import {
  BarChart3,
  Bot,
  CalendarCheck,
  FileText,
  Gauge,
  Globe,
  KeyRound,
  LayoutDashboard,
  Lightbulb,
  ListTree,
  ScrollText,
  Settings,
  Sparkles,
  Table2,
  Trophy,
  Users,
  Video,
  Wallet,
} from "lucide-react"
import type { Role } from "@/types"
import type { LucideIcon } from "lucide-react"

export interface NavItem {
  title: string
  url: string
  icon?: LucideIcon
  /** Role nao thay. Bo trong = ai cung thay. */
  roles?: Role[]
  /** Ma chuc nang trong docs/FEATURES.md — tien tra nguoc khi debug. */
  feature?: string
  items?: NavItem[]
}

export interface NavGroup {
  label: string
  items: NavItem[]
}

/**
 * Nav gom theo CONG VIEC, khong gom theo so module.
 * Nguoi dung nghi "toi di viet bai", khong nghi "toi vao module 7".
 */
export const NAV: NavGroup[] = [
  {
    label: "Tổng quan",
    items: [
      { title: "Dashboard", url: "/", icon: LayoutDashboard, feature: "F-02" },
      { title: "Báo cáo & BXH", url: "/bao-cao", icon: Trophy, feature: "F-11" },
    ],
  },
  {
    label: "Nội dung",
    items: [
      { title: "Bài viết", url: "/bai-viet", icon: FileText, feature: "F-07" },
      { title: "AI Writer", url: "/ai-writer", icon: Sparkles, feature: "F-08" },
      { title: "Auto Video", url: "/auto-video", icon: Video, feature: "F-09" },
      { title: "Spy Ideas", url: "/spy-ideas", icon: Lightbulb, roles: ["admin", "manager", "leader"], feature: "F-14" },
    ],
  },
  {
    label: "Tài sản",
    items: [
      { title: "Fanpages", url: "/fanpages", icon: Table2, feature: "F-05" },
      { title: "Websites", url: "/websites", icon: Globe, roles: ["admin", "manager", "leader"], feature: "F-06" },
      { title: "Graph API & Token", url: "/graph-api", icon: KeyRound, roles: ["admin"], feature: "F-5B" },
    ],
  },
  {
    label: "Đo lường",
    items: [
      { title: "Traffic & GA4", url: "/traffic", icon: BarChart3, feature: "F-10" },
      { title: "KPI Traffic", url: "/kpi", icon: Gauge, feature: "F-12" },
    ],
  },
  {
    label: "Nhân sự",
    items: [
      { title: "Nhân viên & Teams", url: "/nhan-su", icon: Users, roles: ["admin", "manager", "leader"], feature: "F-03" },
      { title: "Chấm công", url: "/cham-cong", icon: CalendarCheck, feature: "F-13" },
      { title: "Lương", url: "/luong", icon: Wallet, roles: ["admin", "manager"], feature: "F-13" },
    ],
  },
  {
    label: "Hệ thống",
    items: [
      { title: "Danh mục", url: "/danh-muc", icon: ListTree, roles: ["admin", "manager"], feature: "F-04" },
      { title: "Cấu hình", url: "/cau-hinh", icon: Settings, roles: ["admin"], feature: "F-04" },
      { title: "Telegram & Cron", url: "/tu-dong", icon: Bot, roles: ["admin"], feature: "F-X1" },
      { title: "Log hệ thống", url: "/log", icon: ScrollText, roles: ["admin"], feature: "F-X3" },
    ],
  },
]

export function visibleNav(role: Role | null): NavGroup[] {
  if (!role) return []
  return NAV.map((g) => ({
    ...g,
    items: g.items.filter((i) => !i.roles || i.roles.includes(role)),
  })).filter((g) => g.items.length > 0)
}

/** Phang NAV mot lan de khong quet lai cay moi render. */
const FLAT: Record<string, { group: string; item: NavItem }> = Object.fromEntries(
  NAV.flatMap((g) => g.items.map((i) => [i.url, { group: g.label, item: i }] as const)),
)

function matchNav(pathname: string) {
  if (FLAT[pathname]) return FLAT[pathname]
  // khop prefix cho route con: /fanpages/12 -> /fanpages
  const hit = Object.keys(FLAT)
    .filter((u) => u !== "/" && pathname.startsWith(u))
    .sort((a, b) => b.length - a.length)[0]
  return hit ? FLAT[hit] : null
}

/** Breadcrumb tra theo url. */
export function lookupNav(pathname: string) {
  const m = matchNav(pathname)
  return m ? { group: m.group, title: m.item.title } : null
}

/** Role nao duoc vao url nay. null = khong gioi han role. */
export function navRoles(pathname: string): Role[] | null {
  return matchNav(pathname)?.item.roles ?? null
}

/**
 * Nguoi mang role nay co duoc vao duong dan nay khong.
 *
 * Doc TU CHINH bang NAV dung de ve sidebar — khong khai bao quyen lan thu hai
 * o router. An link di khong phai la chan: go tay /luong vao thanh dia chi la
 * vao duoc man Luong. Ma neu guard giu mot ban danh sach rieng thi den man thu
 * ba la hai noi lech nhau, va cai lech do khong ai thay cho den khi co nguoi
 * thay duoc thu khong duoc phep thay.
 */
export function allowedIn(pathname: string, role: Role | null): boolean {
  if (!role) return false
  const roles = navRoles(pathname)
  return !roles || roles.includes(role)
}
