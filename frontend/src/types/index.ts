/** Domain types — map 1:1 voi schema trong docs/PLAN.md. Doi khi co BE that. */

export type Role = "admin" | "manager" | "leader" | "employee" | "writer"

export type Position = "Leader" | "Phó Lead" | "Phó Leader" | "Nhân viên" | "Writer"

export interface User {
  id: number
  email: string
  full_name: string
  role: Role
  position: Position | null
  team_id: number | null
  team_name: string | null
  avatar_url: string | null
}

/* ---------- Module 5 — Fanpages ---------- */

/** Truc hoat dong cua page. Doc lap voi token_health va engagement_status. */
export type PageStatus = "active" | "paused" | "restricted" | "removed"

/** Truc tuong tac: page con nguoi xem khong. */
export type EngagementStatus = "good" | "low" | "dead" | "unknown"
export type TokenHealth = "ok" | "expiring" | "dead" | "missing"
export type ClaimStatus = "not_claimed" | "queued" | "pending" | "confirmed" | "failed"

export interface Fanpage {
  id: number
  page_id: string
  name: string
  category: string | null
  /** F-05-02 — ba chieu phan loai, dung cho 3 bo loc chu de / quoc gia / ngon ngu. */
  niche_id: number | null
  country_id: number | null
  language_id: number | null
  niche: string | null
  country: string | null
  language: string | null
  status: PageStatus
  engagement_status: EngagementStatus
  followers: number
  /** so bai da dang thang nay */
  posts_this_month: number
  /** chi tieu bai/thang cua cong ty */
  target_this_month: number
  /** chi tieu bai/NGAY rieng cua page nay (page_holdings.daily_post_limit) */
  daily_post_limit: number
  views_this_month: number
  /** luot xem thang truoc — de tinh delta */
  views_last_month: number
  token_health: TokenHealth
  token_expires_at: string | null
  claim_status: ClaimStatus
  owner_business_id: string | null
  website_id: number | null
  website_domain: string | null
  assignee_id: number | null
  assignee_name: string | null
  team_name: string | null
  locked_by: string | null
  locked_until: string | null
  created_at: string
}

/* ---------- Module 7 — CMS bai viet ---------- */

/**
 * Vong doi bai viet — khop voi backend app/models/content.py:
 *   draft -> pending -> approved -> published
 *                    -> rejected (bat buoc co ly do)
 * Hen gio (scheduled_at) KHONG phai trang thai: bai approved co scheduled_at
 * se duoc cron dang dung gio.
 */
export type PostStatus = "draft" | "pending" | "approved" | "published" | "rejected"

export type PublishType = "auto" | "manual"

export interface Post {
  id: number
  title: string
  /** tieu de rieng khi dang len fanpage; trong thi dung title */
  fanpage_title: string | null
  slug: string
  status: PostStatus
  fanpage_id: number | null
  fanpage_name: string | null
  website_id: number | null
  author_id: number
  author_name: string
  has_video: boolean
  has_thumbnail: boolean
  word_count: number
  views: number
  publish_type: PublishType
  /** chi co khi status = "rejected" */
  reject_reason: string | null
  scheduled_at: string | null
  published_at: string | null
  created_at: string
  updated_at: string
}

/* ---------- Module 6 — Websites ---------- */

export interface Website {
  id: number
  domain: string
  /** domain boc (cloak) truoc khi ve site that */
  wrap_domain: string | null
  /** ten mien hien thi cho Ads, de trong duoc */
  ads_domain: string | null
  ga4_property_id: string | null
  /** nha quang cao / mang ads (F-04-16) */
  advertiser: string | null
  country_id: number | null
  country_name: string | null
  status: "live" | "building" | "down"
  pages_count: number
  posts_count: number
  sessions_30d: number
  last_ping_at: string | null
  last_ping_ok: boolean | null
  created_at: string
}

/* ---------- Module 3 / 13 — Nhan su ---------- */

export interface Employee {
  id: number
  full_name: string
  email: string
  username: string | null
  employee_code: string | null
  role: Role
  position: Position | null
  team_id: number | null
  team_name: string | null
  pages_count: number
  posts_this_month: number
  traffic_this_month: number
  is_active: boolean
  /** bai cua nguoi nay co phai qua duyet khong */
  requires_review: boolean
  joined_at: string
}

export interface Team {
  id: number
  name: string
  leader_id: number | null
  leader_name: string | null
  members_count: number
  pages_count: number
  traffic_this_month: number
}

/* ---------- Module 10 / 12 — Traffic + KPI ---------- */

export interface TrafficPoint {
  date: string
  /** GA4 sessions — so dung de tinh luong */
  ga4_sessions: number
  /** FB click — luon cao hon GA4, delta la tin hieu rieng */
  fb_clicks: number
  page_views: number
}

/** F-G-01 — traffic GA4 theo duong dan khong quy duoc ve tac gia nao (khong vao luong). */
export interface TrafficUnattributed {
  days: number
  total_sessions: number
  attributed_sessions: number
  unattributed_sessions: number
  /** post = khop bai · slug_parse = doc tu duoi slug · none = khong quy duoc */
  by_match: Record<string, number>
  top: { domain: string; host: string; page_path: string; ga4_sessions: number }[]
}

export interface KpiRow {
  employee_id: number
  employee_name: string
  team_name: string | null
  traffic: number
  target: number
  /** traffic x he so = luong */
  coefficient: number
  salary: number
  rank: number
  achieved_pct: number
  /** not_registered | waiting_approval | rejected | in_progress | completed */
  kpi_status: string
}

/* ---------- Module 2 — Hang doi can xu ly ---------- */

export type QueueKind =
  | "post_pending"
  | "page_missing_posts"
  | "token_dead"
  | "claim_failed"
  | "page_restricted"
  | "lock_stale"
  | "site_down"
  | "status_request"
  | "limit_request"
  | "explanation"

export interface QueueItem {
  id: string
  kind: QueueKind
  label: string
  count: number
  href: string
  severity: "critical" | "serious" | "warning" | "good"
}

/* ---------- chung ---------- */

export interface Paged<T> {
  items: T[]
  total: number
  page: number
  per_page: number
}
