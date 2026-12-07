import type {
  ClaimStatus,
  EngagementStatus,
  PageStatus,
  PostStatus,
  Role,
  TokenHealth,
} from "@/types"

/**
 * Nhan tieng Viet tach rieng khoi component de HMR khong reload ca cay khi sua chu.
 * Day la nguon duy nhat — khong go lai chu trong tung man.
 */
export const ROLE_LABEL: Record<Role, string> = {
  admin: "Admin",
  manager: "Quản lý",
  leader: "Leader",
  employee: "Nhân viên",
  writer: "Writer",
}

export const PAGE_STATUS_LABEL: Record<PageStatus, string> = {
  active: "Đang chạy",
  paused: "Tạm dừng",
  restricted: "Bị hạn chế",
  removed: "Đã gỡ",
}

export const TOKEN_LABEL: Record<TokenHealth, string> = {
  ok: "Token tốt",
  expiring: "Sắp hết hạn",
  dead: "Token chết",
  missing: "Chưa có token",
}

export const CLAIM_LABEL: Record<ClaimStatus, string> = {
  not_claimed: "Chưa claim",
  queued: "Trong hàng đợi",
  pending: "Chờ xác nhận",
  confirmed: "Đã vào BM",
  failed: "Claim lỗi",
}

export const POST_STATUS_LABEL: Record<PostStatus, string> = {
  draft: "Nháp",
  pending: "Chờ duyệt",
  approved: "Đã duyệt",
  published: "Đã đăng",
  rejected: "Bị từ chối",
}

export const ENGAGEMENT_LABEL: Record<EngagementStatus, string> = {
  good: "Tương tác tốt",
  low: "Tương tác thấp",
  dead: "Không ai xem",
  unknown: "Chưa đo",
}

/** 4 trang thai KPI hien tren card tien do (F-12-04). */
export const KPI_STATUS_LABEL: Record<string, string> = {
  not_registered: "Chưa đăng ký",
  waiting_approval: "Chờ duyệt",
  rejected: "Chưa duyệt",
  in_progress: "Đang tiến hành",
  completed: "Đã hoàn thành",
}
