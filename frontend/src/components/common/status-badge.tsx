import {
  AlertTriangle,
  Ban,
  CircleAlert,
  CalendarClock,
  CheckCircle2,
  CircleDashed,
  CircleSlash,
  Clock,
  FileEdit,
  KeyRound,
  Loader2,
  PauseCircle,
  ShieldAlert,
  Trash2,
  XCircle,
} from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import {
  CLAIM_LABEL,
  ENGAGEMENT_LABEL,
  PAGE_STATUS_LABEL,
  POST_STATUS_LABEL,
  TOKEN_LABEL,
} from "@/lib/labels"
import type {
  ClaimStatus,
  EngagementStatus,
  PageStatus,
  PostStatus,
  TokenHealth,
} from "@/types"

type Severity = "good" | "warning" | "serious" | "critical" | "neutral"

/**
 * Mau trang thai LUON di kem icon + chu.
 * Nguoi mu mau, anh chup den trang, hay che do forced-colors van doc duoc —
 * mau chi la lop phu, khong phai thong tin duy nhat.
 */
const TONE: Record<Severity, string> = {
  good: "border-good/35 text-good-fg bg-good/10 dark:text-good",
  warning: "border-warning/40 text-foreground bg-warning/15",
  serious: "border-serious/45 text-foreground bg-serious/15",
  critical: "border-critical/40 text-critical bg-critical/10",
  neutral: "border-border text-muted-foreground bg-muted",
}

const PAGE_ICON: Record<PageStatus, [LucideIcon, Severity]> = {
  active: [CheckCircle2, "good"],
  paused: [PauseCircle, "neutral"],
  restricted: [ShieldAlert, "critical"],
  removed: [Trash2, "neutral"],
}

const TOKEN_ICON: Record<TokenHealth, [LucideIcon, Severity]> = {
  ok: [KeyRound, "good"],
  expiring: [Clock, "warning"],
  dead: [XCircle, "critical"],
  missing: [CircleSlash, "serious"],
}

const CLAIM_ICON: Record<ClaimStatus, [LucideIcon, Severity]> = {
  not_claimed: [CircleDashed, "neutral"],
  queued: [Loader2, "neutral"],
  pending: [Clock, "warning"],
  confirmed: [CheckCircle2, "good"],
  failed: [AlertTriangle, "critical"],
}

const POST_ICON: Record<PostStatus, [LucideIcon, Severity]> = {
  draft: [FileEdit, "neutral"],
  pending: [Clock, "warning"],
  approved: [CalendarClock, "good"],
  published: [CheckCircle2, "good"],
  rejected: [Ban, "critical"],
}

const ENGAGEMENT_ICON: Record<EngagementStatus, [LucideIcon, Severity]> = {
  good: [CheckCircle2, "good"],
  low: [CircleAlert, "warning"],
  dead: [CircleSlash, "serious"],
  unknown: [CircleDashed, "neutral"],
}

function Chip({
  label,
  spec,
  className,
}: {
  label: string
  spec: [LucideIcon, Severity]
  className?: string
}) {
  const [Icon, tone] = spec
  return (
    <Badge variant="outline" className={cn("gap-1 font-normal", TONE[tone], className)}>
      <Icon className="size-3.5 shrink-0" aria-hidden />
      {label}
    </Badge>
  )
}

export function PageStatusBadge({ value }: { value: PageStatus }) {
  return <Chip label={PAGE_STATUS_LABEL[value]} spec={PAGE_ICON[value]} />
}

export function TokenBadge({ value }: { value: TokenHealth }) {
  return <Chip label={TOKEN_LABEL[value]} spec={TOKEN_ICON[value]} />
}

export function ClaimBadge({ value }: { value: ClaimStatus }) {
  return <Chip label={CLAIM_LABEL[value]} spec={CLAIM_ICON[value]} />
}

export function PostStatusBadge({ value }: { value: PostStatus }) {
  return <Chip label={POST_STATUS_LABEL[value]} spec={POST_ICON[value]} />
}

export function EngagementBadge({ value }: { value: EngagementStatus }) {
  return <Chip label={ENGAGEMENT_LABEL[value]} spec={ENGAGEMENT_ICON[value]} />
}
