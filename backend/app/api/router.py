"""Gom moi router duoi tien to /api — khop voi proxy cua Vite (/api -> backend)."""

from fastapi import APIRouter

from app.api.routers import (
    auth,
    cron,
    dashboard,
    fanpages,
    graph_api,
    hrm,
    kpi,
    media,
    people,
    posts,
    reports,
    studio,
    system,
    traffic,
    websites,
)

# Moi router con tu dung CommitRouter; dat o day khong du vi include_router
# giu nguyen lop cua route goc. Xem app/api/route.py.
api_router = APIRouter(prefix="/api")

for module in (
    auth,
    dashboard,
    fanpages,
    posts,
    media,
    websites,
    people,
    traffic,
    kpi,
    hrm,
    system,
    graph_api,
    studio,
    reports,
    cron,
):
    api_router.include_router(module.router)
