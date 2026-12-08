import { QueryClient } from "@tanstack/react-query"

/**
 * Mac dinh huong toi dashboard noi bo: data khong doi theo giay,
 * nen staleTime dai de khong refetch moi lan doi tab.
 */
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      gcTime: 5 * 60_000,
      refetchOnWindowFocus: false,
      retry: (count, error) => {
        const status = (error as { response?: { status?: number } })?.response?.status
        if (status && status >= 400 && status < 500) return false
        return count < 2
      },
    },
    mutations: { retry: 0 },
  },
})

/**
 * Khoa cache tap trung — doi 1 cho, invalidate dung cho.
 * Moi khoa la mang co tien to on dinh, nen invalidate theo tien to duoc:
 * queryClient.invalidateQueries({ queryKey: ["fanpages"] }) don sach ca danh sach.
 */
export const qk = {
  me: ["me"] as const,
  myPages: ["my-pages"] as const,
  dashboard: (scope: string) => ["dashboard", scope] as const,
  overview: ["overview"] as const,
  queues: ["queues"] as const,

  fanpages: (params?: unknown) => ["fanpages", params ?? {}] as const,
  fanpage: (id: number) => ["fanpages", id] as const,
  fanpageStats: (id: number) => ["fanpages", id, "stats"] as const,
  lockStatuses: ["lock-statuses"] as const,
  holdings: (userId: number) => ["holdings", userId] as const,
  holdingHistory: ["holdings", "history"] as const,
  pageHolders: (id: number) => ["fanpages", id, "holders"] as const,
  suspended: ["fanpages", "suspended"] as const,
  statusRequests: (params?: unknown) => ["status-requests", params ?? {}] as const,
  limitRequests: (params?: unknown) => ["limit-requests", params ?? {}] as const,

  posts: (params?: unknown) => ["posts", params ?? {}] as const,
  post: (id: number) => ["posts", id] as const,
  reviewQueue: ["posts", "review-queue"] as const,
  postRevisions: (id: number) => ["posts", id, "revisions"] as const,

  websites: ["websites"] as const,
  cloaked: ["cloaked"] as const,
  uptimeLogs: (params?: unknown) => ["uptime-logs", params ?? {}] as const,

  employees: (params?: unknown) => ["employees", params ?? {}] as const,
  employee: (id: number) => ["employees", id] as const,
  teams: ["teams"] as const,
  apiKeys: ["api-keys"] as const,
  integrationDocs: ["api-keys", "docs"] as const,

  traffic: (range: number) => ["traffic", range] as const,
  trafficByWebsite: (params: unknown) => ["traffic", "by-website", params] as const,
  trafficRecords: (params?: unknown) => ["traffic", "records", params ?? {}] as const,
  trafficUnattributed: (days: number) => ["traffic", "unattributed", days] as const,
  recentFirstComments: (fanpageId: number) => ["posts", "recent-fc", fanpageId] as const,
  revenue: (params?: unknown) => ["revenue", params ?? {}] as const,
  revenueSummary: (days: number) => ["revenue", "summary", days] as const,
  revenueByCountry: (params: unknown) => ["revenue", "by-country", params] as const,

  kpi: (params?: unknown) => ["kpi", params ?? {}] as const,
  kpiRegistrations: (params?: unknown) => ["kpi", "registrations", params ?? {}] as const,
  kpiStats: (period?: string) => ["kpi", "stats", period ?? "now"] as const,

  leaderboard: (params?: unknown) => ["reports", "leaderboard", params ?? {}] as const,
  postsLeaderboard: (params?: unknown) => ["reports", "posts", params ?? {}] as const,
  pagesLeaderboard: (params?: unknown) => ["reports", "pages", params ?? {}] as const,
  teamReport: (params?: unknown) => ["reports", "teams", params ?? {}] as const,
  userMonths: (id: number) => ["reports", "user", id, "months"] as const,
  quickRange: (mode: string) => ["reports", "quick-range", mode] as const,
  hrReport: (period?: string) => ["reports", "hr", period ?? "now"] as const,

  attendance: (params?: unknown) => ["attendance", params ?? {}] as const,
  attendanceSummary: (period?: string) => ["attendance", "summary", period ?? "now"] as const,
  attendanceLogs: (params?: unknown) => ["attendance", "logs", params ?? {}] as const,
  explanations: (params?: unknown) => ["explanations", params ?? {}] as const,
  explanationQuota: ["explanations", "quota"] as const,
  payrollRuns: ["payroll", "runs"] as const,
  payroll: (period: string) => ["payroll", period] as const,
  standardHours: (period: string) => ["payroll", "standard-hours", period] as const,
  salaryRules: ["salary-rules"] as const,

  tokens: (params?: unknown) => ["tokens", params ?? {}] as const,
  rotationDue: ["tokens", "rotation-due"] as const,
  claims: (params?: unknown) => ["claims", params ?? {}] as const,
  heartbeats: ["heartbeats"] as const,

  catalog: (params?: unknown) => ["catalog", params ?? {}] as const,
  catalogKinds: ["catalog", "kinds"] as const,
  settings: (group?: string) => ["settings", group ?? "all"] as const,
  companyTarget: ["settings", "company-target"] as const,
  aiConfig: ["settings", "ai"] as const,
  logs: (params?: unknown) => ["logs", params ?? {}] as const,
  postLogs: (limit: number) => ["posts", "logs", limit] as const,
  loginHistory: (params?: unknown) => ["logs", "logins", params ?? {}] as const,
  notifications: ["notifications"] as const,
  cronJobs: ["cron", "jobs"] as const,

  aiJobs: ["ai", "jobs"] as const,
  videoJobs: ["videos", "jobs"] as const,
  videoAudios: ["videos", "audios"] as const,
  spyIdeas: (params?: unknown) => ["spy", params ?? {}] as const,
  spyStats: ["spy", "stats"] as const,
  spyTrending: ["spy", "trending"] as const,
}
