"""Schema ra/vao.

CAC CLASS *Out PHAI KHOP TUNG FIELD voi frontend/src/types/index.ts.
Doi ten field o day = vo UI. Sua thi sua ca hai ben cung luc.
Them field moi thi khong sao (TypeScript bo qua field la), BO field moi la vo.
"""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.core.security import MIN_PASSWORD_LENGTH

Role = Literal["admin", "manager", "leader", "employee", "writer"]
Position = Literal["Leader", "Phó Lead", "Phó Leader", "Nhân viên", "Writer"]
PageStatus = Literal["active", "paused", "restricted", "removed"]
EngagementStatus = Literal["good", "low", "dead", "unknown"]
TokenHealth = Literal["ok", "expiring", "dead", "missing"]
ClaimStatus = Literal["not_claimed", "queued", "pending", "confirmed", "failed"]
PostStatus = Literal["draft", "pending", "approved", "published", "rejected"]
PublishType = Literal["auto", "manual"]
WebsiteStatus = Literal["live", "building", "down"]
RequestStatus = Literal["pending", "approved", "rejected"]
AttStatus = Literal["present", "late", "absent", "leave", "half_day", "holiday"]
ExplainKind = Literal["late", "forgot_checkin", "forgot_checkout", "leave"]
Severity = Literal["critical", "serious", "warning", "good"]

T = TypeVar("T")


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Paged(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    per_page: int


class Ok(BaseModel):
    ok: bool = True
    message: str | None = None
    data: Any | None = None


# ================================================================== auth


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(ApiModel):
    id: int
    email: str
    full_name: str
    role: Role
    position: Position | None = None
    team_id: int | None = None
    team_name: str | None = None
    avatar_url: str | None = None
    requires_review: bool = True
    employee_code: str | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH)


# ================================================================== fanpage


class FanpageOut(ApiModel):
    id: int
    page_id: str
    name: str
    category: str | None
    # F-05-02 — ba chieu phan loai, de UI loc duoc theo chu de / quoc gia / ngon ngu.
    niche_id: int | None = None
    country_id: int | None = None
    language_id: int | None = None
    niche: str | None = None
    country: str | None = None
    language: str | None = None
    status: PageStatus
    engagement_status: EngagementStatus = "unknown"
    followers: int
    posts_this_month: int
    target_this_month: int
    daily_post_limit: int = 0
    views_this_month: int
    views_last_month: int
    token_health: TokenHealth
    token_expires_at: datetime | None
    claim_status: ClaimStatus
    owner_business_id: str | None
    website_id: int | None
    website_domain: str | None
    assignee_id: int | None
    assignee_name: str | None
    team_name: str | None
    locked_by: str | None
    locked_until: datetime | None
    created_at: datetime


class FanpageCreate(BaseModel):
    page_id: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=255)
    category: str | None = None
    status: PageStatus = "active"
    engagement_status: EngagementStatus = "unknown"
    followers: int = 0
    target_this_month: int | None = None
    website_id: int | None = None
    niche_id: int | None = None
    country_id: int | None = None
    language_id: int | None = None
    owner_business_id: str | None = None
    note: str | None = None
    # Tien: gan luon nguoi phu trach + token khi khai bao page (F-05-05).
    assignee_id: int | None = None
    daily_post_limit: int | None = None
    token: str | None = None


class FanpageUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    status: PageStatus | None = None
    engagement_status: EngagementStatus | None = None
    followers: int | None = None
    target_this_month: int | None = None
    website_id: int | None = None
    niche_id: int | None = None
    country_id: int | None = None
    language_id: int | None = None
    owner_business_id: str | None = None
    note: str | None = None


class LockStatusOut(BaseModel):
    fanpage_id: int
    state: Literal["free", "mine", "other"]
    locked_by: str | None = None
    locked_until: datetime | None = None


class HoldingOut(BaseModel):
    holding_id: int
    fanpage_id: int
    fanpage_name: str
    page_id: str
    page_status: str
    daily_post_limit: int
    posted_today: int
    missing_today: int
    posted_week: int = 0
    posted_month: int = 0
    role_on_page: str
    assigned_at: datetime


class AssignPageItem(BaseModel):
    fanpage_id: int
    daily_post_limit: int = Field(default=4, ge=1, le=100)


class BulkPagesIn(BaseModel):
    """Danh sach page de thao tac hang loat.

    Co tran vi moi page la it nhat mot cuoc goi sang Facebook. Chon 240 page
    roi bam mot phat la 240 request dong bo: cham, va dinh rate limit cua Meta
    thi ca lo deu hong chu khong chi vai page cuoi.
    """

    fanpage_ids: list[int] = Field(min_length=1, max_length=50)


class PageHolderIn(BaseModel):
    """F-05-35 — gan MOT nguoi vao MOT page."""

    user_id: int
    daily_post_limit: int = Field(default=4, ge=0)
    role_on_page: str = "owner"


class AssignPagesIn(BaseModel):
    """F-03-11 — payload phan quyen fanpage cho mot nhan su."""

    user_id: int
    fanpages: list[AssignPageItem] = Field(default_factory=list)
    role_on_page: str = "owner"
    # True = thay toan bo danh sach (go cac page khong con trong list).
    replace: bool = True


class HoldingHistoryOut(BaseModel):
    fanpage_id: int
    fanpage_name: str | None
    user_id: int
    user_name: str | None
    daily_post_limit: int
    assigned_at: datetime
    removed_at: datetime | None
    removed_reason: str | None
    views_at_removal: int | None
    traffic_at_removal: int | None


class StatusRequestIn(BaseModel):
    fanpage_id: int
    requested_status: PageStatus
    requested_engagement: EngagementStatus | None = None
    reason: str | None = None


class StatusRequestOut(ApiModel):
    id: int
    fanpage_id: int
    fanpage_name: str | None = None
    requested_by_id: int
    requested_by_name: str | None = None
    from_status: str | None
    requested_status: str
    requested_engagement: str | None
    reason: str | None
    status: RequestStatus
    reviewed_by_id: int | None
    reviewed_at: datetime | None
    rejection_note: str | None
    created_at: datetime


class ReviewIn(BaseModel):
    """Duyet / tu choi. Tu choi BAT BUOC co note (router kiem)."""

    approve: bool
    note: str | None = None


class LimitRequestItemIn(BaseModel):
    fanpage_id: int
    old_limit: int = 0
    new_limit: int = 4


class LimitRequestIn(BaseModel):
    items: list[LimitRequestItemIn]
    reason: str | None = None


class LimitRequestItemOut(ApiModel):
    fanpage_id: int
    fanpage_name: str | None = None
    old_limit: int
    new_limit: int


class LimitRequestOut(ApiModel):
    id: int
    requested_by_id: int
    requested_by_name: str | None = None
    reason: str | None
    status: RequestStatus
    total_new_limit: int
    reviewed_by_id: int | None
    reviewed_at: datetime | None
    rejection_note: str | None
    created_at: datetime
    items: list[LimitRequestItemOut] = []


# ================================================================== post


class PostOut(ApiModel):
    id: int
    title: str
    fanpage_title: str | None = None
    slug: str
    status: PostStatus
    fanpage_id: int | None
    fanpage_name: str | None
    website_id: int | None
    author_id: int
    author_name: str
    has_video: bool
    has_thumbnail: bool
    word_count: int
    views: int
    publish_type: PublishType = "auto"
    reject_reason: str | None = None
    scheduled_at: datetime | None
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PostDetailOut(PostOut):
    body: str | None = None
    excerpt: str | None = None
    thumbnail_url: str | None = None
    video_url: str | None = None
    source_url: str | None = None
    cloaked_domain_id: int | None = None
    category_id: int | None = None
    first_comment_text: str | None = None
    first_comment_link: str | None = None
    first_comment_posted: bool = False
    live_link: str | None = None
    wp_link: str | None = None
    fb_post_id: str | None = None
    ai_generated: bool = False
    last_error: str | None = None


class PostCreate(BaseModel):
    title: str = Field(min_length=1, max_length=400)
    fanpage_title: str | None = None
    body: str | None = None
    excerpt: str | None = None
    slug: str | None = None
    fanpage_id: int | None = None
    website_id: int | None = None
    cloaked_domain_id: int | None = None
    category_id: int | None = None
    thumbnail_url: str | None = None
    video_url: str | None = None
    source_url: str | None = None
    publish_type: PublishType = "auto"
    first_comment_text: str | None = None
    first_comment_link: str | None = None
    scheduled_at: datetime | None = None
    author_id: int | None = None


class PostUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=400)
    fanpage_title: str | None = None
    body: str | None = None
    excerpt: str | None = None
    fanpage_id: int | None = None
    website_id: int | None = None
    cloaked_domain_id: int | None = None
    category_id: int | None = None
    thumbnail_url: str | None = None
    video_url: str | None = None
    source_url: str | None = None
    publish_type: PublishType | None = None
    first_comment_text: str | None = None
    first_comment_link: str | None = None
    scheduled_at: datetime | None = None


class PostTransitionIn(BaseModel):
    to: PostStatus
    note: str | None = None
    scheduled_at: datetime | None = None


class ConfirmManualIn(BaseModel):
    live_link: str = Field(min_length=5, max_length=800)


class PostRevisionOut(ApiModel):
    id: int
    actor_id: int | None
    actor_name: str | None = None
    from_status: str | None
    to_status: str
    note: str | None
    created_at: datetime


# ================================================================== website


class WebsiteOut(ApiModel):
    id: int
    domain: str
    wrap_domain: str | None
    ads_domain: str | None = None
    ga4_property_id: str | None
    advertiser: str | None = None
    country_id: int | None = None
    country_name: str | None = None
    status: WebsiteStatus
    pages_count: int
    posts_count: int
    sessions_30d: int
    last_ping_at: datetime | None = None
    last_ping_ok: bool | None = None
    created_at: datetime


class WebsiteCreate(BaseModel):
    domain: str = Field(min_length=3, max_length=255)
    wrap_domain: str | None = None
    ads_domain: str | None = None
    ga4_property_id: str | None = None
    advertiser: str | None = Field(default=None, max_length=120)
    status: WebsiteStatus = "building"
    platform: str | None = None
    team_id: int | None = None
    niche_id: int | None = None
    country_id: int | None = None
    language_id: int | None = None
    note: str | None = None
    static_pages_count: int = 0
    wp_user: str | None = None
    # Luu da ma hoa, khong bao gio tra ve.
    wp_app_password: str | None = None


class WebsiteUpdate(BaseModel):
    domain: str | None = None
    wrap_domain: str | None = None
    ads_domain: str | None = None
    ga4_property_id: str | None = None
    advertiser: str | None = Field(default=None, max_length=120)
    status: WebsiteStatus | None = None
    platform: str | None = None
    team_id: int | None = None
    niche_id: int | None = None
    country_id: int | None = None
    language_id: int | None = None
    note: str | None = None
    static_pages_count: int | None = None
    wp_user: str | None = None
    wp_app_password: str | None = None


class CloakedDomainOut(ApiModel):
    id: int
    domain: str
    website_id: int
    website_domain: str | None = None
    niche_id: int | None = None
    niche_name: str | None = None
    country_id: int | None = None
    country_name: str | None = None
    language_id: int | None = None
    language_name: str | None = None
    is_active: bool
    note: str | None
    created_at: datetime


class CloakedDomainIn(BaseModel):
    domain: str = Field(min_length=3, max_length=255)
    website_id: int
    niche_id: int | None = None
    country_id: int | None = None
    language_id: int | None = None
    is_active: bool = True
    note: str | None = None


class UptimeLogOut(ApiModel):
    id: int
    website_id: int
    website_domain: str | None = None
    is_up: bool
    status_code: int | None
    response_ms: int | None
    error: str | None
    checked_at: datetime


# ================================================================== nhan su


class EmployeeOut(ApiModel):
    id: int
    full_name: str
    email: str
    username: str | None = None
    employee_code: str | None = None
    role: Role
    position: Position | None
    team_id: int | None
    team_name: str | None
    pages_count: int
    posts_this_month: int
    traffic_this_month: int
    is_active: bool
    requires_review: bool = True
    joined_at: date


class EmployeeDetailOut(EmployeeOut):
    phone: str | None = None
    birth_date: date | None = None
    hometown: str | None = None
    school: str | None = None
    major: str | None = None
    telegram: str | None = None
    note: str | None = None
    contract_base_salary: float = 0
    position_allowance: float = 0
    traffic_coefficient: float | None = None
    monthly_traffic_target: int = 0
    annual_leave_quota: float | None = None
    explanation_quota: int | None = None
    last_login_at: datetime | None = None


class EmployeeCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=160)
    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH)
    username: str | None = None
    employee_code: str | None = None
    role: Role = "employee"
    position: Position | None = None
    team_id: int | None = None
    phone: str | None = None
    birth_date: date | None = None
    hometown: str | None = None
    school: str | None = None
    major: str | None = None
    telegram: str | None = None
    note: str | None = None
    requires_review: bool = True
    joined_at: date | None = None
    contract_base_salary: float = 0
    position_allowance: float = 0
    traffic_coefficient: float | None = None
    monthly_traffic_target: int = 0


class EmployeeUpdate(BaseModel):
    full_name: str | None = None
    email: EmailStr | None = None
    username: str | None = None
    employee_code: str | None = None
    role: Role | None = None
    position: Position | None = None
    team_id: int | None = None
    phone: str | None = None
    birth_date: date | None = None
    hometown: str | None = None
    school: str | None = None
    major: str | None = None
    telegram: str | None = None
    note: str | None = None
    requires_review: bool | None = None
    is_active: bool | None = None
    contract_base_salary: float | None = None
    position_allowance: float | None = None
    traffic_coefficient: float | None = None
    monthly_traffic_target: int | None = None
    annual_leave_quota: float | None = None
    explanation_quota: int | None = None
    new_password: str | None = Field(default=None, min_length=MIN_PASSWORD_LENGTH)


class TeamOut(ApiModel):
    id: int
    name: str
    leader_id: int | None
    leader_name: str | None
    members_count: int
    pages_count: int
    traffic_this_month: int


class TeamCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    leader_id: int | None = None
    note: str | None = None


class TeamUpdate(BaseModel):
    name: str | None = None
    leader_id: int | None = None
    note: str | None = None
    is_active: bool | None = None


class ApiKeyOut(ApiModel):
    id: int
    name: str
    prefix: str
    owner_id: int | None
    is_active: bool
    last_used_at: datetime | None
    expires_at: datetime | None
    created_at: datetime


class ApiKeyCreated(ApiKeyOut):
    # Hien dung MOT LAN luc tao. Khong luu ban go nen khong co cach xem lai.
    key: str


class ApiKeyIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    owner_id: int | None = None
    scopes: list[str] | None = None
    expires_at: datetime | None = None


# ================================================================== traffic / kpi


class TrafficPointOut(BaseModel):
    date: date
    ga4_sessions: int
    fb_clicks: int
    page_views: int


class TrafficIngestRow(BaseModel):
    website_id: int
    date: date
    ga4_sessions: int = 0
    ga4_users: int = 0
    page_views: int = 0
    fb_clicks: int = 0
    avg_duration_sec: float = 0
    bounce_rate: float = 0


class TrafficIngestPageRow(BaseModel):
    """Traffic theo duong dan — de quy ve tac gia bai (F-G-01)."""

    website_id: int
    date: date
    page_path: str = Field(min_length=1, max_length=2000)
    host: str = ""
    ga4_sessions: int = 0
    ga4_users: int = 0
    page_views: int = 0


class TrafficIngestIn(BaseModel):
    # Tong website theo ngay (nhu cu). Tool cu chi gui rows van chay.
    rows: list[TrafficIngestRow] = []
    # Theo duong dan. Khong gui thi traffic khong quy duoc ve ai.
    pages: list[TrafficIngestPageRow] = []
    source: str = "ga4"

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.rows and not self.pages:
            raise ValueError("Cần ít nhất một dòng trong rows hoặc pages.")
        return self


class TrafficRecordOut(ApiModel):
    id: int
    website_id: int | None
    website_domain: str | None = None
    fanpage_id: int | None
    fanpage_name: str | None = None
    post_id: int | None
    slug: str | None
    url: str | None
    views: int
    topic: str | None
    country_code: str | None
    language_code: str | None
    recorded_on: date
    recorded_by_id: int | None
    recorded_by_name: str | None = None
    note: str | None
    created_at: datetime


class TrafficRecordPatchIn(BaseModel):
    """F-G-09 — sua ban ghi traffic tay. Chi gui cot can doi."""

    website_id: int | None = None
    fanpage_id: int | None = None
    post_id: int | None = None
    slug: str | None = None
    url: str | None = None
    views: int | None = Field(default=None, ge=0)
    topic: str | None = None
    country_code: str | None = None
    language_code: str | None = None
    recorded_on: date | None = None
    note: str | None = None


class TrafficRecordIn(BaseModel):
    website_id: int | None = None
    fanpage_id: int | None = None
    post_id: int | None = None
    slug: str | None = None
    url: str | None = None
    views: int = Field(default=0, ge=0)
    topic: str | None = None
    country_code: str | None = None
    language_code: str | None = None
    recorded_on: date | None = None
    note: str | None = None

    @model_validator(mode="after")
    def _phai_gan_vao_dau_do(self):
        """Khong co truong nao bat buoc rieng le — ban ghi gan duoc vao website,
        fanpage HOAC bai viet. Nhung phai gan vao MOT trong ba.

        Thieu rang buoc nay thi POST voi body rong van tao ra mot dong traffic
        khong thuoc ve ai, nam trong dung bang ma bao cao va bang luong doc."""
        if self.website_id is None and self.fanpage_id is None and self.post_id is None:
            raise ValueError("Phải chọn website, fanpage hoặc bài viết cho bản ghi traffic.")
        return self


class RevenueRowIn(BaseModel):
    website_id: int
    date: date
    country_code: str = "ALL"
    revenue_usd: float = 0
    impressions: int = 0
    clicks: int = 0
    note: str | None = None


class RevenueRowOut(BaseModel):
    website_id: int
    website_domain: str | None = None
    date: date
    country_code: str
    revenue_usd: float
    impressions: int
    clicks: int
    # eCPM = revenue / impressions * 1000 — TINH RA, khong luu (F-10-12).
    ecpm: float
    note: str | None = None


class KpiRowOut(BaseModel):
    employee_id: int
    employee_name: str
    team_name: str | None
    traffic: int
    target: int
    coefficient: float
    salary: float
    rank: int
    achieved_pct: float = 0
    kpi_status: str = "not_registered"


class KpiRegistrationOut(ApiModel):
    id: int
    user_id: int
    user_name: str | None = None
    team_name: str | None = None
    period: str
    target_traffic: int
    desired_base_salary: float = 0
    commitment: str | None = None
    approved_target_traffic: int | None = None
    approved_base_salary: float | None = None
    coefficient: float | None
    apply_to_user_profile: bool = False
    status: RequestStatus
    approved_by_id: int | None
    approved_at: datetime | None
    admin_feedback: str | None = None
    note: str | None
    created_at: datetime


class KpiRegistrationIn(BaseModel):
    period: str = Field(pattern=r"^\d{4}-\d{2}$")
    target_traffic: int = Field(ge=0)
    desired_base_salary: float = 0
    commitment: str | None = None
    note: str | None = None
    user_id: int | None = None


class KpiRegistrationPatchIn(BaseModel):
    """F-G-10 — nhan vien sua dang ky cua minh khi con cho duyet."""

    target_traffic: int | None = Field(default=None, ge=0)
    desired_base_salary: float | None = Field(default=None, ge=0)
    commitment: str | None = None
    note: str | None = None


class KpiApproveIn(BaseModel):
    approve: bool = True
    approved_target_traffic: int | None = None
    approved_base_salary: float | None = None
    coefficient: float | None = None
    apply_to_user_profile: bool = False
    feedback: str | None = None


# ================================================================== dashboard


class QueueItemOut(BaseModel):
    id: str
    kind: Literal[
        "post_pending",
        "page_missing_posts",
        "token_dead",
        "claim_failed",
        "page_restricted",
        "lock_stale",
        "site_down",
        "status_request",
        "limit_request",
        "explanation",
    ]
    label: str
    count: int
    href: str
    severity: Severity


class OverviewOut(BaseModel):
    pages_total: int
    pages_active: int
    pages_restricted: int
    posts_this_month: int
    posts_pending: int
    ga4_sessions_this_month: int
    ga4_sessions_last_month: int
    fb_clicks_this_month: int
    employees_active: int
    websites_total: int
    websites_down: int
    tokens_bad: int


class MyDashboardOut(BaseModel):
    """Dashboard nhan vien / writer (F-02-01..10)."""

    pages_count: int
    daily_target: int
    posted_today: int
    missing_today: int
    views_3d: int
    views_10d: int
    views_month: int
    kpi_target: int
    kpi_traffic: int
    kpi_pct: float
    kpi_status: str
    kpi_salary: float
    pages: list[HoldingOut] = []


# ================================================================== token / claim


class TokenSourceOut(BaseModel):
    id: int
    label: str
    kind: str
    fanpage_id: int | None
    fanpage_name: str | None = None
    business_id: str | None
    # LUON la ban che. Khong endpoint nao tra token go.
    token_masked: str | None = None
    scopes: list[str] | None = None
    rotate_mode: str | None = None
    expires_at: datetime | None
    last_checked_at: datetime | None
    last_error: str | None
    is_dead: bool
    is_active: bool
    health: TokenHealth


class TokenSourceCreate(BaseModel):
    label: str = Field(min_length=1, max_length=160)
    kind: Literal["page", "user", "system_user", "partner_bm", "app"] = "page"
    token: str = Field(min_length=10)
    fanpage_id: int | None = None
    business_id: str | None = None
    scopes: list[str] | None = None
    rotate_mode: Literal["never_expires", "rotate_60d"] | None = None
    expires_at: datetime | None = None


class HarvestIn(BaseModel):
    user_token: str = Field(min_length=20)
    create_pages: bool = False


class ClaimJobOut(ApiModel):
    id: int
    fanpage_id: int
    fanpage_name: str | None = None
    business_id: str
    status: str
    requested_by_id: int | None
    error_code: str | None
    error_message: str | None
    attempt: int = 1
    created_at: datetime
    finished_at: datetime | None


class ClaimRequestIn(BaseModel):
    fanpage_ids: list[int] = Field(min_length=1)
    business_id: str = Field(min_length=1, max_length=40)


# ================================================================== cham cong / luong


class AttendanceOut(ApiModel):
    id: int
    user_id: int
    user_name: str | None = None
    employee_code: str | None = None
    date: date
    check_in: time | None = None
    check_out: time | None = None
    status: AttStatus
    work_hours: float
    work_days: float
    late_minutes: int
    early_leave_minutes: int
    note: str | None
    source: str


class AttendanceIn(BaseModel):
    user_id: int
    date: date
    check_in: time | None = None
    check_out: time | None = None
    status: AttStatus = "present"
    work_days: float = 1.0
    note: str | None = None


class AttendancePatchIn(BaseModel):
    """F-G-08 — sua mot ban ghi. Chi gui cot can doi; gio vao/ra doi thi tre/som tu tinh lai."""

    check_in: time | None = None
    check_out: time | None = None
    status: AttStatus | None = None
    work_days: float | None = Field(default=None, ge=0, le=1)
    note: str | None = None


class AttendanceSummaryOut(BaseModel):
    user_id: int
    user_name: str | None
    employee_code: str | None
    work_days: float
    work_hours: float
    late_minutes: int
    days_recorded: int
    period: str


class AttendanceLogIn(BaseModel):
    employee_code: str
    punched_at: datetime
    device: str | None = None
    raw: dict | None = None


class AttendanceLogBatchIn(BaseModel):
    logs: list[AttendanceLogIn] = Field(min_length=1)


class AttendanceLogOut(ApiModel):
    id: int
    employee_code: str
    user_id: int | None
    user_name: str | None = None
    punched_at: datetime
    device: str | None
    created_at: datetime


class ExplanationIn(BaseModel):
    kind: ExplainKind
    target_date: date
    to_date: date | None = None
    proposed_time: time | None = None
    leave_portion: float | None = None
    leave_slot: Literal["morning", "afternoon", "full"] | None = None
    # BAT BUOC (F-13-14).
    reason: str = Field(min_length=3)


class ExplanationOut(ApiModel):
    id: int
    user_id: int
    user_name: str | None = None
    kind: ExplainKind
    target_date: date
    to_date: date | None
    period: str
    proposed_time: time | None
    leave_portion: float | None
    leave_slot: str | None
    reason: str
    status: RequestStatus
    reviewed_by_id: int | None
    reviewed_at: datetime | None
    review_note: str | None
    consumed_quota: bool
    created_at: datetime


class ExplanationQuotaOut(BaseModel):
    period: str
    explanation_quota: int
    explanation_used: int
    explanation_left: int
    annual_leave_quota: float
    annual_leave_used: float
    monthly_leave_cap: float
    monthly_leave_used: float
    pending_count: int


class PayrollItemOut(ApiModel):
    id: int
    user_id: int
    user_name: str | None = None
    employee_code: str | None = None
    team_name: str | None = None
    contract_salary: float
    base_salary: float
    position_allowance: float
    traffic_sessions: int
    traffic_amount: float
    posts_count: int
    posts_amount: float
    bonus: float
    penalty: float
    advance: float
    support: float
    total: float
    work_days: float
    late_times: int
    late_minutes: int
    breakdown: dict | None


class PayrollRunOut(ApiModel):
    id: int
    period: str
    status: Literal["draft", "approved", "paid"]
    total_amount: float
    headcount: int
    run_by_id: int | None
    locked_at: datetime | None
    created_at: datetime
    items: list[PayrollItemOut] = []


class PayrollAdjustIn(BaseModel):
    advance: float | None = None
    support: float | None = None
    bonus: float | None = None


class PayrollStatusIn(BaseModel):
    status: Literal["draft", "approved", "paid"]


class StandardHoursIn(BaseModel):
    work_days: float = Field(gt=0, le=31)
    hours_per_day: float = Field(default=8.0, gt=0, le=24)
    note: str | None = None


class StandardHoursOut(BaseModel):
    period: str
    work_days: float
    hours_per_day: float
    note: str | None = None
    # month = dat rieng cho thang; rule / config = dang dung mac dinh.
    source: Literal["month", "rule", "config"]


class SalaryRuleOut(ApiModel):
    id: int
    name: str
    role: str | None
    effective_from: date
    traffic_rate: float
    post_rate: float
    target_bonus: float
    late_penalty_per_time: float
    traffic_cap: float
    standard_work_days: float
    standard_hours_per_day: float
    shift_start: time | None
    shift_end: time | None
    late_grace_minutes: int
    is_active: bool


class SalaryRuleIn(BaseModel):
    name: str
    role: Role | None = None
    effective_from: date
    traffic_rate: float = 30.0
    post_rate: float = 0
    target_bonus: float = 0
    late_penalty_per_time: float = 50000
    traffic_cap: float = 0
    standard_work_days: float = 26
    standard_hours_per_day: float = 8
    shift_start: time | None = None
    shift_end: time | None = None
    late_grace_minutes: int = 5


# ================================================================== he thong


class CatalogItemOut(ApiModel):
    id: int
    kind: str
    slug: str
    name: str
    parent_id: int | None
    sort_order: int
    is_active: bool


class CatalogItemIn(BaseModel):
    kind: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=200)
    slug: str | None = None
    parent_id: int | None = None
    sort_order: int = 0
    is_active: bool = True
    meta: dict | None = None


class SettingOut(BaseModel):
    key: str
    value: str | None
    group: str
    label: str | None
    is_secret: bool
    updated_at: datetime


class SettingIn(BaseModel):
    value: str | None = None
    group: str | None = None
    label: str | None = None
    is_secret: bool | None = None


class SettingBulkIn(BaseModel):
    values: dict[str, str | None]


class ActivityLogOut(ApiModel):
    id: int
    actor_id: int | None
    actor_name: str | None
    action: str
    entity: str
    entity_id: str | None
    summary: str | None
    level: str
    ip: str | None = None
    created_at: datetime


class NotificationOut(ApiModel):
    id: int
    title: str
    body: str | None
    href: str | None
    severity: str
    is_read: bool
    created_at: datetime


class TelegramTestIn(BaseModel):
    kind: Literal["test", "morning", "missing_posts", "traffic"] = "test"
    text: str | None = None


# ================================================================== AI / video / spy


class AiJobOut(ApiModel):
    id: int
    kind: str
    status: str
    prompt: str | None
    source_url: str | None
    provider: str | None = None
    model: str | None
    target_words: int | None = None
    result_title: str | None
    tokens_in: int
    tokens_out: int
    cost_usd: float
    error: str | None
    post_id: int | None
    created_at: datetime
    finished_at: datetime | None


class AiJobIn(BaseModel):
    kind: Literal["article", "title", "rewrite", "outline"] = "article"
    prompt: str = Field(min_length=3)
    source_url: str | None = None
    target_words: int | None = None
    # Tao san bai draft gan voi job de nguoi dung thay ngay trong danh sach.
    fanpage_id: int | None = None
    website_id: int | None = None
    cloaked_domain_id: int | None = None
    publish_type: PublishType = "auto"
    scheduled_at: datetime | None = None
    first_comment_text: str | None = None
    first_comment_link: str | None = None
    thumbnail_url: str | None = None


class VideoJobOut(ApiModel):
    id: int
    post_id: int | None
    post_title: str | None = None
    status: str
    title: str | None = None
    thumbnail_url: str | None = None
    audio_id: str | None = None
    ratio: str
    duration_sec: int | None
    zoom: float = 1.0
    font: str | None = None
    show_title: bool = True
    output_url: str | None
    progress: int
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class VideoJobIn(BaseModel):
    post_id: int
    title: str | None = Field(default=None, max_length=200)
    # BAT BUOC (F-09-03).
    thumbnail_url: str = Field(min_length=5, max_length=600)
    audio_id: str | None = None
    ratio: Literal["9:16", "1:1", "16:9"] = "9:16"
    duration_sec: int | None = Field(default=None, ge=5, le=600)
    zoom: float = Field(default=1.0, ge=1.0, le=2.0)
    font: str | None = None
    show_title: bool = True


class SpyIdeaOut(ApiModel):
    id: int
    source_page_name: str
    source_url: str | None
    title: str | None
    snippet: str | None
    thumbnail_url: str | None = None
    parent_id: int | None = None
    new_angle: str | None = None
    children_count: int = 0
    reactions: int
    comments: int
    shares: int
    score: float
    topic: str | None
    country_code: str | None = None
    language_code: str | None = None
    core_emotion: str | None = None
    click_trigger: str | None = None
    captured_by_id: int | None = None
    captured_by_name: str | None = None
    posted_at: datetime | None = None
    captured_at: datetime | None
    used_post_id: int | None
    manual_entry: bool = False


class SpyIdeaIn(BaseModel):
    source_page_name: str = "—"
    source_url: str | None = None
    title: str | None = None
    snippet: str | None = None
    thumbnail_url: str | None = None
    parent_id: int | None = None
    new_angle: str | None = None
    reactions: int = 0
    comments: int = 0
    shares: int = 0
    topic: str | None = None
    country_code: str | None = None
    language_code: str | None = None
    core_emotion: str | None = None
    click_trigger: str | None = None
    posted_at: datetime | None = None
    manual_entry: bool = False

    @model_validator(mode="after")
    def _phai_co_link_hoac_tieu_de(self):
        """Y tuong khong co link lan tieu de thi khong phai y tuong."""
        if not (self.source_url or "").strip() and not (self.title or "").strip():
            raise ValueError("Ý tưởng cần ít nhất link nguồn hoặc tiêu đề.")
        return self


class SpyTagIn(BaseModel):
    core_emotion: str | None = None
    click_trigger: str | None = None
    topic: str | None = None


class CheckLinkIn(BaseModel):
    url: str


class SpySnapshotIn(BaseModel):
    reactions: int = 0
    comments: int = 0
    shares: int = 0


# ================================================================== bao cao


class LeaderboardRow(BaseModel):
    rank: int
    user_id: int
    user_name: str
    team_name: str | None
    ga4_sessions: int
    posts_count: int
    pages_count: int
    target: int
    achieved_pct: float


class TeamReportRow(BaseModel):
    team_id: int
    team_name: str
    members_count: int
    pages_count: int
    posts_count: int
    ga4_sessions: int
    fb_clicks: int


class MonthlyPoint(BaseModel):
    period: str
    ga4_sessions: int
    is_peak: bool = False
