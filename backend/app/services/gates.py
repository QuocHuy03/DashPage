"""CONG CHAN NGHIEP VU. Day la file quan trong nhat ve mat ky luat.

Ban goc chi chan o frontend, nen ai mo DevTools goi API truc tiep la di qua duoc
(F-05-15). Moi cong chan o day duoc goi TU ROUTER, khong phai tu component.

Cong chan cot loi F-05-14 — chan khi DONG THOI ca ba dieu:
    1. nguoi gui la writer
    2. trang thai xin la "paused" (luu kho — ban goc goi la archived)
    3. so bai da dang hom nay < chi tieu bai/ngay cua cong ty

Y nghia: writer khong duoc "cat page vao kho" de khoi phai dang bai. Con xin
"restricted" (dinh chi — su co ngoai y muon) thi KHONG BAO GIO bi chan (F-05-16),
vi chan cai do la bat nhan vien im lang khi page gap van de.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.services import holdings
from app.services.rbac import effective_role

# Trang thai "luu kho" trong he nay. Ban goc: archived.
ARCHIVE_STATUS = "paused"
# Trang thai "dinh chi" — su co, khong bao gio bi chan. Ban goc: suspended.
INCIDENT_STATUS = "restricted"


@dataclass(frozen=True)
class GateResult:
    allowed: bool
    code: str = ""
    message: str = ""
    detail: dict | None = None

    def __bool__(self) -> bool:  # cho phep: if not gate: raise
        return self.allowed


ALLOW = GateResult(True)


async def check_status_request(
    db: AsyncSession,
    *,
    user: User,
    requested_status: str,
    company_daily_target: int,
) -> GateResult:
    """F-05-14 + F-05-15. Goi TRUOC khi tao status_request va TRUOC khi duyet."""
    if requested_status == INCIDENT_STATUS:
        # F-05-16: su co phai bao duoc, khong chan.
        return ALLOW
    if requested_status != ARCHIVE_STATUS:
        return ALLOW
    if effective_role(user) != "writer":
        return ALLOW

    posted = await holdings.posted_today_count(db, user.id)
    if posted >= company_daily_target:
        return ALLOW
    return GateResult(
        False,
        code="daily_target_not_met",
        message=(
            f"Chưa đủ chỉ tiêu bài hôm nay ({posted}/{company_daily_target}) "
            f"nên chưa thể xin lưu kho page. Vẫn báo được sự cố (đình chỉ)."
        ),
        detail={"posted_today": posted, "company_target": company_daily_target},
    )


def check_limit_request(
    items: list[dict], company_daily_target: int
) -> GateResult:
    """F-05-22..25 — BON validation theo DUNG THU TU, fail cai nao dung tai do.

    items: [{fanpage_id, old_limit, new_limit}]
    Thu tu quan trong: neu kiem tong truoc khi kiem tung page thi thong bao loi
    se chung chung, nguoi dung khong biet page nao sai (F-05-23).
    """
    # VL#1 — phai co page de doi.
    if not items:
        return GateResult(
            False, code="no_pages", message="Không có fanpage nào trong yêu cầu."
        )

    # VL#2 — tung page phai >= 1, bao DICH DANH page nao sai.
    bad = [i for i in items if int(i.get("new_limit", 0)) < 1]
    if bad:
        ids = ", ".join(f"#{i['fanpage_id']}" for i in bad)
        return GateResult(
            False,
            code="limit_too_low",
            message=f"Chỉ tiêu phải từ 1 bài/ngày. Sai ở page: {ids}.",
            detail={"fanpage_ids": [i["fanpage_id"] for i in bad]},
        )

    # VL#3 — khong co page nao that su doi -> yeu cau rong.
    changed = [i for i in items if int(i["new_limit"]) != int(i.get("old_limit", 0))]
    if not changed:
        return GateResult(
            False,
            code="nothing_changed",
            message="Không có page nào thay đổi chỉ tiêu, không cần gửi yêu cầu.",
        )

    # VL#4 — so TONG CHI TIEU MOI voi chi tieu cong ty.
    # So voi CAU HINH, khong so voi so bai da dang (F-05-25).
    total = sum(int(i["new_limit"]) for i in items)
    if total > company_daily_target:
        return GateResult(
            False,
            code="over_company_target",
            message=(
                f"Tổng chỉ tiêu mới {total} bài/ngày vượt chỉ tiêu công ty "
                f"{company_daily_target} bài/ngày."
            ),
            detail={"total_new_limit": total, "company_target": company_daily_target},
        )

    return GateResult(True, detail={"total_new_limit": total})


def check_explanation_quota(used: int, quota: int) -> GateResult:
    """F-13-15 — het luot giai trinh trong thang thi khong gui them."""
    if used >= quota:
        return GateResult(
            False,
            code="explanation_quota_exceeded",
            message=f"Hết lượt giải trình tháng này ({used}/{quota}).",
            detail={"used": used, "quota": quota},
        )
    return ALLOW


def check_annual_leave(used_year: float, quota_year: float, used_month: float, cap_month: float, requesting: float) -> GateResult:
    """F-13-17 — han muc phep nam VA tran dung trong mot thang."""
    if used_year + requesting > quota_year:
        return GateResult(
            False,
            code="annual_leave_exceeded",
            message=(
                f"Vượt phép năm: đã dùng {used_year}/{quota_year} ngày, "
                f"xin thêm {requesting} ngày."
            ),
        )
    if used_month + requesting > cap_month:
        return GateResult(
            False,
            code="monthly_leave_cap",
            message=(
                f"Vượt trần phép trong tháng: đã dùng {used_month}/{cap_month} ngày, "
                f"xin thêm {requesting} ngày."
            ),
        )
    return ALLOW
