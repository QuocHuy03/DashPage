import { api } from "@/lib/api"
import type {
  Employee,
  Fanpage,
  KpiRow,
  Post,
  QueueItem,
  Team,
  TrafficPoint,
  TrafficUnattributed,
  User,
  Website,
} from "@/types"

/**
 * MOT cho duy nhat goi API. Moi man hinh di qua day, khong man nao tu goi axios.
 * Khong con nhanh du lieu gia: con so nao hien tren man cung la con so trong DB.
 */
async function get<T>(path: string): Promise<T> {
  const res = await api.get<T>(path)
  return res.data
}

/** POST/PATCH/DELETE: boc .data mot cho, khoi lap lai o 74 cho goi. */
async function write<T>(fn: () => Promise<{ data: T }>): Promise<T> {
  return (await fn()).data
}

const qs = (params: Record<string, unknown>) => {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") sp.set(k, String(v))
  }
  const s = sp.toString()
  return s ? `?${s}` : ""
}

/* ---------------------------------------------------------------- kieu phu */

/** Ket qua mot thao tac hang loat. Mot page hong khong lam hong ca lo. */
export interface BulkResult {
  total: number
  ok: number
  failed?: number
  changed?: number
  results: {
    fanpage_id: number
    name: string | null
    health?: string
    status?: string
    changed?: boolean
    error?: string
  }[]
}

/** F-05-27 — mot luot cam page da ket thuc. */
export interface HoldingHistoryRow {
  fanpage_id: number
  fanpage_name: string | null
  user_id: number
  user_name: string | null
  daily_post_limit: number
  assigned_at: string
  removed_at: string | null
  /** vi sao go: archived / suspended / reassigned / unassigned / manual… */
  removed_reason: string | null
  /** luot xem CHOT tai thoi diem go (F-05-28) — khong phai so hien tai. */
  views_at_removal: number | null
  traffic_at_removal: number | null
}

/** Mot nguoi dang cam page, dung chung cho modal thong ke va 2 endpoint gan/go. */
export interface PageHolder {
  user_id: number
  user_name: string | null
  daily_post_limit: number
  role_on_page: string
}

/** F-05-33 — du lieu cho modal thong ke page. */
export interface FanpageStats {
  fanpage: Fanpage | null
  holders: PageHolder[]
  tokens: TokenSource[]
  series: { date: string; views: number; followers: number }[]
  posts_total: number
  wrap_domain: string | null
}

export interface LockStatus {
  fanpage_id: number
  state: "free" | "mine" | "other"
  locked_by: string | null
  locked_until: string | null
}

export interface Holding {
  holding_id: number
  fanpage_id: number
  fanpage_name: string
  page_id: string
  page_status: string
  daily_post_limit: number
  posted_today: number
  missing_today: number
  posted_week: number
  posted_month: number
  role_on_page: string
  assigned_at: string
}

export interface TokenSource {
  id: number
  label: string
  kind: string
  fanpage_id: number | null
  fanpage_name: string | null
  business_id: string | null
  token_masked: string | null
  scopes: string[] | null
  rotate_mode: string | null
  expires_at: string | null
  last_checked_at: string | null
  last_error: string | null
  is_dead: boolean
  is_active: boolean
  health: "ok" | "expiring" | "dead" | "missing"
}

export interface ClaimJob {
  id: number
  fanpage_id: number
  fanpage_name: string | null
  business_id: string
  status: string
  requested_by_id: number | null
  error_code: string | null
  error_message: string | null
  attempt: number
  created_at: string
  finished_at: string | null
}

export interface LeaderboardRow {
  rank: number
  user_id: number
  user_name: string
  team_name: string | null
  ga4_sessions: number
  posts_count: number
  pages_count: number
  target: number
  achieved_pct: number
}

export interface TeamReportRow {
  team_id: number
  team_name: string
  members_count: number
  pages_count: number
  posts_count: number
  ga4_sessions: number
  fb_clicks: number
}

export interface AttendanceRow {
  id: number
  user_id: number
  user_name: string | null
  employee_code: string | null
  date: string
  check_in: string | null
  check_out: string | null
  status: string
  work_hours: number
  work_days: number
  late_minutes: number
  early_leave_minutes: number
  note: string | null
  source: string
}

export interface AttendanceSummaryRow {
  user_id: number
  user_name: string | null
  employee_code: string | null
  work_days: number
  work_hours: number
  late_minutes: number
  days_recorded: number
  period: string
}

export interface Explanation {
  id: number
  user_id: number
  user_name: string | null
  kind: "late" | "forgot_checkin" | "forgot_checkout" | "leave"
  target_date: string
  period: string
  proposed_time: string | null
  leave_portion: number | null
  leave_slot: string | null
  reason: string
  status: "pending" | "approved" | "rejected"
  reviewed_by_id: number | null
  reviewed_at: string | null
  review_note: string | null
  consumed_quota: boolean
  created_at: string
}

export interface ExplanationQuota {
  period: string
  explanation_quota: number
  explanation_used: number
  explanation_left: number
  annual_leave_quota: number
  annual_leave_used: number
  monthly_leave_cap: number
  monthly_leave_used: number
  pending_count: number
}

export interface PayrollItem {
  id: number
  user_id: number
  user_name: string | null
  employee_code: string | null
  team_name: string | null
  contract_salary: number
  base_salary: number
  position_allowance: number
  traffic_sessions: number
  traffic_amount: number
  posts_count: number
  posts_amount: number
  bonus: number
  penalty: number
  advance: number
  support: number
  total: number
  work_days: number
  late_times: number
  late_minutes: number
  breakdown: Record<string, unknown> | null
}

export interface PayrollRun {
  id: number
  period: string
  status: "draft" | "approved" | "paid"
  total_amount: number
  headcount: number
  run_by_id: number | null
  locked_at: string | null
  created_at: string
  items: PayrollItem[]
}

/** F-G-04 — một lần đăng nhập (thành công hoặc thất bại). */
export interface LoginEvent {
  id: number
  created_at: string
  ok: boolean
  user_id: number | null
  user_name: string | null
  login: string | null
  reason: "unknown_user" | "bad_password" | "disabled" | null
  summary: string | null
  ip: string | null
}

export interface LoginHistory {
  total: number
  items: LoginEvent[]
}

/** F-G-07 — giờ công chuẩn của tháng. source "month" = đặt riêng cho tháng đó. */
export interface StandardHours {
  period: string
  work_days: number
  hours_per_day: number
  note: string | null
  source: "month" | "rule" | "config"
}

export interface CatalogItem {
  id: number
  kind: string
  slug: string
  name: string
  parent_id: number | null
  sort_order: number
  is_active: boolean
}

export interface SettingRow {
  key: string
  value: string | null
  group: string
  label: string | null
  is_secret: boolean
  updated_at: string
}

export interface ActivityLogRow {
  id: number
  actor_id: number | null
  actor_name: string | null
  action: string
  entity: string
  entity_id: string | null
  summary: string | null
  level: string
  ip: string | null
  created_at: string
}

export interface CronJob {
  name: string
  doc: string
  schedule: Record<string, unknown> | null
}

export interface AiJob {
  id: number
  kind: string
  status: string
  prompt: string | null
  source_url: string | null
  provider: string | null
  model: string | null
  target_words: number | null
  result_title: string | null
  tokens_in: number
  tokens_out: number
  cost_usd: number
  error: string | null
  post_id: number | null
  created_at: string
  finished_at: string | null
}

export interface VideoJob {
  id: number
  post_id: number | null
  post_title: string | null
  status: string
  title: string | null
  thumbnail_url: string | null
  audio_id: string | null
  ratio: string
  duration_sec: number | null
  zoom: number
  font: string | null
  show_title: boolean
  output_url: string | null
  progress: number
  error: string | null
  created_at: string
  finished_at: string | null
}

export interface SpyIdea {
  id: number
  source_page_name: string
  source_url: string | null
  title: string | null
  snippet: string | null
  thumbnail_url: string | null
  parent_id: number | null
  new_angle: string | null
  children_count: number
  reactions: number
  comments: number
  shares: number
  score: number
  topic: string | null
  country_code: string | null
  language_code: string | null
  core_emotion: string | null
  click_trigger: string | null
  captured_by_id: number | null
  captured_by_name: string | null
  posted_at: string | null
  captured_at: string | null
  used_post_id: number | null
  manual_entry: boolean
}

export interface CloakedDomain {
  id: number
  domain: string
  website_id: number
  website_domain: string | null
  niche_id: number | null
  niche_name: string | null
  country_id: number | null
  country_name: string | null
  language_id: number | null
  language_name: string | null
  is_active: boolean
  note: string | null
  created_at: string
}

export interface UptimeLog {
  id: number
  website_id: number
  website_domain: string | null
  is_up: boolean
  status_code: number | null
  response_ms: number | null
  error: string | null
  checked_at: string
}

export interface Overview {
  pages_total: number
  pages_active: number
  pages_restricted: number
  posts_this_month: number
  posts_pending: number
  ga4_sessions_this_month: number
  ga4_sessions_last_month: number
  fb_clicks_this_month: number
  employees_active: number
  websites_total: number
  websites_down: number
  tokens_bad: number
}

export interface MyDashboard {
  pages_count: number
  daily_target: number
  posted_today: number
  missing_today: number
  views_3d: number
  views_10d: number
  views_month: number
  kpi_target: number
  kpi_traffic: number
  kpi_pct: number
  kpi_status: string
  kpi_salary: number
  pages: Holding[]
}

export interface KpiRegistration {
  id: number
  user_id: number
  user_name: string | null
  team_name: string | null
  period: string
  target_traffic: number
  desired_base_salary: number
  commitment: string | null
  approved_target_traffic: number | null
  approved_base_salary: number | null
  coefficient: number | null
  apply_to_user_profile: boolean
  status: "pending" | "approved" | "rejected"
  approved_by_id: number | null
  approved_at: string | null
  admin_feedback: string | null
  note: string | null
  created_at: string
}

export interface StatusRequest {
  id: number
  fanpage_id: number
  fanpage_name: string | null
  requested_by_id: number
  requested_by_name: string | null
  from_status: string | null
  requested_status: string
  requested_engagement: string | null
  reason: string | null
  status: "pending" | "approved" | "rejected"
  reviewed_by_id: number | null
  reviewed_at: string | null
  rejection_note: string | null
  created_at: string
}

/* ---------------------------------------------------------------- API */

export const ds = {
  /* --- auth --- */
  me: () => get<User>("/auth/me"),
  myPages: () => get<Holding[]>("/auth/my-pages"),
  login: async (email: string, password: string): Promise<{ token: string; user: User }> => {
    const res = await api.post<{ access_token: string; user: User }>("/auth/login-json", {
      email,
      password,
    })
    return { token: res.data.access_token, user: res.data.user }
  },
  changePassword: (current_password: string, new_password: string) =>
    write(() => api.post("/auth/change-password", { current_password, new_password })),

  /* --- dashboard --- */
  queues: () => get<QueueItem[]>("/dashboard/queues"),
  overview: () => get<Overview>("/dashboard/overview"),
  myDashboard: () => get<MyDashboard>("/dashboard/me"),

  /* --- fanpages --- */
  fanpages: (params: Record<string, unknown> = {}) =>
    get<Fanpage[]>(`/fanpages${qs(params)}`),
  fanpage: (id: number) => get<Fanpage>(`/fanpages/${id}`),
  fanpageStats: (id: number, days = 30) =>
    get<FanpageStats>(`/fanpages/${id}/stats?days=${days}`),
  lockStatuses: () => get<LockStatus[]>("/fanpages/lock-statuses"),
  lockPage: (id: number) => write(() => api.post<LockStatus>(`/fanpages/${id}/lock`)),
  unlockPage: (id: number) => write(() => api.post<LockStatus>(`/fanpages/${id}/unlock`)),
  createFanpage: (body: Record<string, unknown>) =>
    write(() => api.post<Fanpage>("/fanpages", body)),
  updateFanpage: (id: number, body: Record<string, unknown>) =>
    write(() => api.patch<Fanpage>(`/fanpages/${id}`, body)),
  deleteFanpage: (id: number) => write(() => api.delete(`/fanpages/${id}`)),
  checkPageToken: (id: number) =>
    write(() => api.post<Record<string, unknown>>(`/fanpages/${id}/check-token`)),
  bulkCheckToken: (fanpage_ids: number[]) =>
    write(() => api.post<BulkResult>("/fanpages/bulk/check-token", { fanpage_ids })),
  bulkSyncStatus: (fanpage_ids: number[]) =>
    write(() => api.post<BulkResult>("/fanpages/bulk/sync-status", { fanpage_ids })),
  assignPages: (body: Record<string, unknown>) =>
    write(() => api.post<Holding[]>("/fanpages/assign", body)),
  holdingsOf: (userId: number) =>
    get<Holding[]>(`/fanpages/holdings/of/${userId}`),
  holdingHistory: () => get<HoldingHistoryRow[]>("/fanpages/holdings/history"),
  pageHolders: (id: number) => get<PageHolder[]>(`/fanpages/${id}/holders`),
  addPageHolder: (id: number, body: { user_id: number; daily_post_limit: number }) =>
    write(() => api.post<PageHolder[]>(`/fanpages/${id}/holders`, body)),
  removePageHolder: (id: number, userId: number) =>
    write(() => api.delete<PageHolder[]>(`/fanpages/${id}/holders/${userId}`)),
  suspendedOverview: () =>
    get<Record<string, { name: string; count: number }[]>>("/fanpages/suspended-overview"),
  statusRequests: (params: Record<string, unknown> = {}) =>
    get<StatusRequest[]>(`/fanpages/requests/status${qs(params)}`),
  createStatusRequest: (body: Record<string, unknown>) =>
    write(() => api.post<StatusRequest>("/fanpages/requests/status", body)),
  reviewStatusRequest: (id: number, approve: boolean, note?: string) =>
    write(() => api.post(`/fanpages/requests/status/${id}/review`, { approve, note })),
  limitRequests: (params: Record<string, unknown> = {}) =>
    get<Record<string, unknown>[]>(`/fanpages/requests/limit${qs(params)}`),
  createLimitRequest: (body: Record<string, unknown>) =>
    write(() => api.post("/fanpages/requests/limit", body)),
  reviewLimitRequest: (id: number, approve: boolean, note?: string) =>
    write(() => api.post(`/fanpages/requests/limit/${id}/review`, { approve, note })),

  /* --- posts --- */
  posts: (params: Record<string, unknown> = {}) =>
    get<Post[]>(`/posts${qs(params)}`),
  post: (id: number) => get<Record<string, unknown>>(`/posts/${id}`),
  reviewQueue: () => get<Post[]>("/posts/review-queue"),
  createPost: (body: Record<string, unknown>) => write(() => api.post<Post>("/posts", body)),
  updatePost: (id: number, body: Record<string, unknown>) =>
    write(() => api.patch<Post>(`/posts/${id}`, body)),
  deletePost: (id: number) => write(() => api.delete(`/posts/${id}`)),
  transitionPost: (id: number, body: Record<string, unknown>) =>
    write(() => api.post<Post>(`/posts/${id}/transition`, body)),
  publishPost: (id: number) =>
    write(() => api.post<Record<string, unknown>>(`/posts/${id}/publish`)),
  confirmManual: (id: number, live_link: string) =>
    write(() => api.post(`/posts/${id}/confirm-manual`, { live_link })),
  /* F-X3-03 — log phan phoi bai (tao / gui duyet / duyet / dang / xoa). Leader tro len. */
  postLogs: (limit = 200) =>
    get<
      {
        id: number
        actor_name: string | null
        action: string
        post_id: number | null
        summary: string | null
        created_at: string
      }[]
    >(`/posts/logs/audit${qs({ limit })}`),
  postRevisions: (id: number) =>
    get<Record<string, unknown>[]>(`/posts/${id}/revisions`),

  /* --- websites --- */
  websites: () => get<Website[]>("/websites"),
  createWebsite: (body: Record<string, unknown>) =>
    write(() => api.post<Website>("/websites", body)),
  updateWebsite: (id: number, body: Record<string, unknown>) =>
    write(() => api.patch<Website>(`/websites/${id}`, body)),
  deleteWebsite: (id: number) => write(() => api.delete(`/websites/${id}`)),
  pingWebsite: (id: number) =>
    write(() => api.post<Record<string, unknown>>(`/websites/${id}/ping`)),
  checkAllWebsites: () =>
    write(() => api.post<Record<string, unknown>>("/websites/check-all")),
  cloakedDomains: () => get<CloakedDomain[]>("/websites/cloaked"),
  createCloaked: (body: Record<string, unknown>) =>
    write(() => api.post<CloakedDomain>("/websites/cloaked", body)),
  deleteCloaked: (id: number) => write(() => api.delete(`/websites/cloaked/${id}`)),
  uptimeLogs: (params: Record<string, unknown> = {}) =>
    get<UptimeLog[]>(`/websites/uptime-logs${qs(params)}`),

  /* --- nhan su --- */
  employees: (params: Record<string, unknown> = {}) =>
    get<Employee[]>(`/employees${qs(params)}`),
  employee: (id: number) =>
    get<Record<string, unknown>>(`/employees/${id}`),
  createEmployee: (body: Record<string, unknown>) =>
    write(() => api.post<Employee>("/employees", body)),
  updateEmployee: (id: number, body: Record<string, unknown>) =>
    write(() => api.patch<Employee>(`/employees/${id}`, body)),
  deactivateEmployee: (id: number) => write(() => api.delete(`/employees/${id}`)),
  toggleReview: (id: number) => write(() => api.post(`/employees/${id}/toggle-review`)),
  teams: () => get<Team[]>("/teams"),
  createTeam: (body: Record<string, unknown>) => write(() => api.post<Team>("/teams", body)),
  updateTeam: (id: number, body: Record<string, unknown>) =>
    write(() => api.patch<Team>(`/teams/${id}`, body)),
  deleteTeam: (id: number) => write(() => api.delete(`/teams/${id}`)),
  addMember: (teamId: number, userId: number) =>
    write(() => api.post(`/teams/${teamId}/members/${userId}`)),
  apiKeys: () => get<Record<string, unknown>[]>("/api-keys"),
  createApiKey: (body: Record<string, unknown>) =>
    write(() => api.post<Record<string, unknown>>("/api-keys", body)),
  rotateApiKey: (id: number) =>
    write(() => api.post<Record<string, unknown>>(`/api-keys/${id}/rotate`)),
  revokeApiKey: (id: number) => write(() => api.delete(`/api-keys/${id}`)),
  integrationDocs: () => get<Record<string, unknown>>("/api-keys/docs"),

  /* --- traffic --- */
  traffic: (days: number) =>
    get<TrafficPoint[]>(`/traffic?days=${days}`),
  trafficByWebsite: (params: Record<string, unknown> = {}) =>
    get<Record<string, unknown>[]>(`/traffic/by-website${qs(params)}`),
  trafficRecords: (params: Record<string, unknown> = {}) =>
    get<Record<string, unknown>[]>(`/traffic/records${qs(params)}`),
  createTrafficRecord: (body: Record<string, unknown>) =>
    write(() => api.post("/traffic/records", body)),
  deleteTrafficRecord: (id: number) => write(() => api.delete(`/traffic/records/${id}`)),
  updateTrafficRecord: (id: number, body: Record<string, unknown>) =>
    write(() => api.patch(`/traffic/records/${id}`, body)),
  syncGa4: () => write(() => api.post<Record<string, unknown>>("/traffic/sync-ga4")),
  trafficUnattributed: (days = 30) =>
    get<TrafficUnattributed>(`/traffic/unattributed?days=${days}`),

  /* --- upload anh (F-G-02): body la file tho, khong multipart --- */
  upload: (file: Blob, filename: string) =>
    write(() =>
      api.post<{ url: string; location: string; mime: string; size: number }>(
        `/upload?filename=${encodeURIComponent(filename)}`,
        file,
        { headers: { "Content-Type": file.type || "application/octet-stream" }, timeout: 120_000 },
      ),
    ),
  /* F-G-05 — first comment gan day, cung ngon ngu voi fanpage dich */
  recentFirstComments: (fanpageId?: number) =>
    get<{ text: string; link: string | null }[]>(
      `/posts/recent-first-comments${fanpageId ? `?fanpage_id=${fanpageId}` : ""}`,
    ),
  revenue: (params: Record<string, unknown> = {}) =>
    get<Record<string, unknown>[]>(`/traffic/revenue${qs(params)}`),
  revenueByCountry: (params: Record<string, unknown> = {}) =>
    get<Record<string, unknown>[]>(`/traffic/revenue/by-country${qs(params)}`),
  revenueSummary: (days = 30) =>
    get<Record<string, unknown>>(`/traffic/revenue/summary?days=${days}`),
  saveRevenue: (rows: Record<string, unknown>[]) => write(() => api.put("/traffic/revenue", rows)),

  /* --- KPI --- */
  kpi: (params: Record<string, unknown> = {}) =>
    get<KpiRow[]>(`/kpi${qs(params)}`),
  kpiRegistrations: (params: Record<string, unknown> = {}) =>
    get<KpiRegistration[]>(`/kpi/registrations${qs(params)}`),
  kpiStats: (period?: string) =>
    get<Record<string, number | string>>(`/kpi/registrations/stats${qs({ period })}`),
  registerKpi: (body: Record<string, unknown>) =>
    write(() => api.post<KpiRegistration>("/kpi/registrations", body)),
  reviewKpi: (id: number, body: Record<string, unknown>) =>
    write(() => api.post<KpiRegistration>(`/kpi/registrations/${id}/review`, body)),
  updateKpiRegistration: (id: number, body: Record<string, unknown>) =>
    write(() => api.patch<KpiRegistration>(`/kpi/registrations/${id}`, body)),

  /* --- bao cao --- */
  leaderboard: (params: Record<string, unknown> = {}) =>
    get<LeaderboardRow[]>(`/reports/leaderboard${qs(params)}`),
  postsLeaderboard: (params: Record<string, unknown> = {}) =>
    get<Record<string, unknown>[]>(`/reports/posts-leaderboard${qs(params)}`),
  pagesLeaderboard: (params: Record<string, unknown> = {}) =>
    get<Record<string, unknown>[]>(`/reports/pages-leaderboard${qs(params)}`),
  teamReport: (params: Record<string, unknown> = {}) =>
    get<TeamReportRow[]>(`/reports/teams${qs(params)}`),
  userMonths: (userId: number) =>
    get<{ period: string; ga4_sessions: number; is_peak: boolean }[]>(`/reports/user/${userId}/months`),
  quickRange: (mode: string, gap = 2) =>
    get<Record<string, unknown>>(`/reports/quick-range${qs({ mode, gap_days: gap })}`),
  hrReport: (period?: string) =>
    get<Record<string, unknown>[]>(`/reports/hr${qs({ period })}`),
  /* F-11-10 — tai CSV qua axios (kem Bearer token). Link <a href> tran khong
     gui duoc header nen backend tra 401. */
  downloadHrCsv: async (period: string) => {
    const res = await api.get<Blob>(`/reports/hr.csv${qs({ period })}`, { responseType: "blob" })
    const url = URL.createObjectURL(res.data)
    const a = document.createElement("a")
    a.href = url
    a.download = `bao-cao-nhan-su-${period}.csv`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  },

  /* --- cham cong & luong --- */
  attendance: (params: Record<string, unknown> = {}) =>
    get<AttendanceRow[]>(`/attendance${qs(params)}`),
  attendanceSummary: (period?: string) =>
    get<AttendanceSummaryRow[]>(`/attendance/summary${qs({ period })}`),
  attendanceLogs: (params: Record<string, unknown> = {}) =>
    get<Record<string, unknown>[]>(`/attendance/logs${qs(params)}`),
  saveAttendance: (body: Record<string, unknown>) => write(() => api.post("/attendance", body)),
  updateAttendance: (id: number, body: Record<string, unknown>) =>
    write(() => api.patch<AttendanceRow>(`/attendance/${id}`, body)),
  deleteAttendance: (id: number) => write(() => api.delete(`/attendance/${id}`)),
  analyzeAttendance: (params: Record<string, unknown> = {}) =>
    write(() => api.post<Record<string, unknown>>(`/attendance/analyze${qs(params)}`)),
  explanations: (params: Record<string, unknown> = {}) =>
    get<Explanation[]>(`/explanations${qs(params)}`),
  explanationQuota: () =>
    get<ExplanationQuota>("/explanations/quota"),
  createExplanation: (body: Record<string, unknown>) =>
    write(() => api.post<Explanation>("/explanations", body)),
  reviewExplanation: (id: number, approve: boolean, note?: string) =>
    write(() => api.post(`/explanations/${id}/review`, { approve, note })),
  payrollRuns: () => get<PayrollRun[]>("/payroll/runs"),
  payroll: (period: string) => get<PayrollRun>(`/payroll/${period}`),
  computePayroll: (period?: string, userId?: number) =>
    write(() => api.post<PayrollRun>(`/payroll/compute${qs({ period, user_id: userId })}`)),
  adjustPayrollItem: (id: number, body: Record<string, unknown>) =>
    write(() => api.patch<PayrollItem>(`/payroll/items/${id}`, body)),
  deletePayrollItem: (id: number) => write(() => api.delete(`/payroll/items/${id}`)),
  standardHours: (period: string) =>
    get<StandardHours>(`/payroll/standard-hours${qs({ month: period })}`),
  saveStandardHours: (period: string, body: Record<string, unknown>) =>
    write(() => api.put<StandardHours>(`/payroll/standard-hours${qs({ month: period })}`, body)),
  resetStandardHours: (period: string) =>
    write(() => api.delete<StandardHours>(`/payroll/standard-hours${qs({ month: period })}`)),
  setPayrollStatus: (period: string, status: string) =>
    write(() => api.post(`/payroll/${period}/status`, { status })),
  salaryRules: () => get<Record<string, unknown>[]>("/salary-rules"),
  createSalaryRule: (body: Record<string, unknown>) =>
    write(() => api.post("/salary-rules", body)),

  /* --- Graph API --- */
  tokens: (params: Record<string, unknown> = {}) =>
    get<TokenSource[]>(`/graph/tokens${qs(params)}`),
  addToken: (body: Record<string, unknown>) =>
    write(() => api.post<TokenSource>("/graph/tokens", body)),
  checkToken: (id: number) =>
    write(() => api.post<Record<string, unknown>>(`/graph/tokens/${id}/check`)),
  checkAllTokens: () =>
    write(() => api.post<Record<string, unknown>>("/graph/tokens/check-all")),
  revokeToken: (id: number) => write(() => api.delete(`/graph/tokens/${id}`)),
  harvestTokens: (body: Record<string, unknown>) =>
    write(() => api.post<Record<string, unknown>>("/graph/tokens/harvest", body)),
  rotationDue: () => get<TokenSource[]>("/graph/tokens/rotation-due"),
  claims: (params: Record<string, unknown> = {}) =>
    get<ClaimJob[]>(`/graph/claims${qs(params)}`),
  requestClaim: (body: Record<string, unknown>) =>
    write(() => api.post<Record<string, unknown>>("/graph/claims", body)),
  processClaims: () => write(() => api.post<Record<string, unknown>>("/graph/claims/process")),
  confirmClaim: (id: number) => write(() => api.post(`/graph/claims/${id}/confirm`)),
  heartbeats: () => get<Record<string, unknown>[]>("/graph/heartbeat"),
  runHeartbeat: () => write(() => api.post<Record<string, unknown>>("/graph/heartbeat")),
  syncPageStatus: (id: number) =>
    write(() => api.post<Record<string, unknown>>(`/graph/page-status/${id}`)),

  /* --- he thong --- */
  catalog: (params: Record<string, unknown> = {}) =>
    get<CatalogItem[]>(`/catalog${qs(params)}`),
  catalogKinds: () => get<{ kind: string; count: number }[]>("/catalog/kinds"),
  createCatalogItem: (body: Record<string, unknown>) =>
    write(() => api.post<CatalogItem>("/catalog", body)),
  updateCatalogItem: (id: number, body: Record<string, unknown>) =>
    write(() => api.patch<CatalogItem>(`/catalog/${id}`, body)),
  deleteCatalogItem: (id: number) => write(() => api.delete(`/catalog/${id}`)),
  settings: (group?: string) => get<SettingRow[]>(`/settings${qs({ group })}`),
  companyTarget: () =>
    get<{
      target: number
      user_today_posted: number
      user_daily_limit: number
      user_missing_today: number
    }>("/settings/company-daily-post-target"),
  saveSettings: (values: Record<string, string | null>) =>
    write(() => api.put("/settings", { values })),
  aiConfig: () => get<Record<string, unknown>>("/settings/ai/config"),
  testAi: () => write(() => api.post<Record<string, unknown>>("/settings/ai/test")),
  testTelegram: (kind: string, text?: string) =>
    write(() => api.post<Record<string, unknown>>("/settings/telegram/test", { kind, text })),
  logs: (params: Record<string, unknown> = {}) =>
    get<ActivityLogRow[]>(`/logs${qs(params)}`),
  loginHistory: (params: Record<string, unknown> = {}) =>
    get<LoginHistory>(`/logs/logins${qs(params)}`),
  notifications: () => get<Record<string, unknown>[]>("/notifications"),
  readAllNotifications: () => write(() => api.post("/notifications/read-all")),
  cronJobs: () =>
    get<{ scheduler_on: boolean; jobs: CronJob[] }>("/cron/jobs"),
  runCron: (name: string) => write(() => api.post<Record<string, unknown>>(`/cron/run/${name}`)),

  /* --- AI / video / spy --- */
  aiJobs: () => get<AiJob[]>("/ai/jobs"),
  createAiJob: (body: Record<string, unknown>) => write(() => api.post<AiJob>("/ai/jobs", body)),
  videoAudios: () =>
    get<{ id: string; name: string; duration_sec: number }[]>("/videos/audios"),
  videoJobs: () => get<VideoJob[]>("/videos/jobs"),
  createVideoJob: (body: Record<string, unknown>) =>
    write(() => api.post<VideoJob>("/videos/jobs", body)),
  attachVideo: (id: number) => write(() => api.post(`/videos/jobs/${id}/attach`)),
  spyIdeas: (params: Record<string, unknown> = {}) =>
    get<SpyIdea[]>(`/spy-ideas${qs(params)}`),
  spyStats: () =>
    get<{ total: number; pioneers: number; deep_divers: number }>("/spy-ideas/stats"),
  spyTrending: () => get<Record<string, unknown>[]>("/spy-ideas/trending"),
  checkSpyLink: (url: string) =>
    write(() => api.post<Record<string, unknown>>("/spy-ideas/check-link", { url })),
  createSpyIdea: (body: Record<string, unknown>) =>
    write(() => api.post<SpyIdea>("/spy-ideas", body)),
  tagSpyIdea: (id: number, body: Record<string, unknown>) =>
    write(() => api.patch<SpyIdea>(`/spy-ideas/${id}`, body)),
  deleteSpyIdea: (id: number) => write(() => api.delete(`/spy-ideas/${id}`)),
}
