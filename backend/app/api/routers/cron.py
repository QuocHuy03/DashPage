"""Chay tay cac job cron (nhom X2).

Vi sao co endpoint nay khi da co scheduler: khi mot job sai, nguoi van hanh phai
chay lai duoc NGAY mot job cu the va thay ket qua, khong phai doi den gio sau.
Moi job deu idempotent nen bam nhieu lan khong hong gi.
"""

from __future__ import annotations

from fastapi import HTTPException, status

from app.api.deps import Db, RequireAdmin
from app.api.route import CommitRouter
from app.services import audit, jobs

router = CommitRouter(prefix="/cron", tags=["cron"])


@router.get("/jobs")
async def list_jobs(user: RequireAdmin) -> dict:
    """Danh sach job + scheduler dang bat hay tat.

    Tra ca trang thai scheduler vi khong co no thi UI phai doan: man hinh truoc
    day luon hien bang "Scheduler tat mac dinh", ke ca tren ban da bat — mot
    canh bao noi sai con te hon khong co canh bao.
    """
    from app.core.config import settings

    schedule = {name: spec for name, spec in jobs.SCHEDULE}
    return {
        "scheduler_on": settings.enable_scheduler,
        "jobs": [
            {
                "name": name,
                "doc": jobs.DESCRIPTIONS.get(name, ""),
                "schedule": schedule.get(name),
            }
            for name, fn in jobs.REGISTRY.items()
        ],
    }


@router.post("/run/{name}")
async def run_job(db: Db, user: RequireAdmin, name: str) -> dict:
    if name not in jobs.REGISTRY:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Không có job '{name}'.")
    # Job tu mo session rieng de khong dinh vao transaction cua request.
    result = await jobs.run_named(name)
    await audit.log(
        db, actor=user, action=f"cron.{name}", entity="cron", entity_id=name,
        summary=f"Chạy tay job '{name}'", payload={"result": str(result)[:400]},
    )
    return {"job": name, "result": result}
