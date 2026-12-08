"""Module 11 — Bao cao & BXH."""

from __future__ import annotations

import csv
import io
from datetime import timedelta

from fastapi import Query, Response
from sqlalchemy import func, select

from app.api.deps import Db, Me, RequireLeader, RequireManager, ensure_visible, visible_ids
from app.api.route import CommitRouter
from app.core.clock import days_ago, period_of, today_local
from app.models import Attendance, PageHolding, Post, Team, User, UserTrafficDaily
from app.schemas import LeaderboardRow, MonthlyPoint, TeamReportRow
from app.services import attendance as att_svc
from app.services import stats

router = CommitRouter(prefix="/reports", tags=["reports"])


@router.get("/leaderboard", response_model=list[LeaderboardRow])
async def leaderboard(
    db: Db, user: Me, period: str | None = None, team_id: int | None = None
) -> list[LeaderboardRow]:
    """F-11-01, F-11-02 — BXH hieu suat views. Hang 1/2/3 do FE gan badge."""
    rows = await stats.leaderboard(db, period, team_id)
    return [LeaderboardRow(**r) for r in rows]


@router.get("/posts-leaderboard")
async def posts_leaderboard(db: Db, user: RequireLeader, period: str | None = None) -> list[dict]:
    """F-11-03 — BXH chi tieu bai viet: nhan su, so page, so bai, tong views."""
    rows = await stats.list_employees(db, period=period, include_inactive=False)
    rows.sort(key=lambda r: (-r["posts_this_month"], -r["traffic_this_month"]))
    return [
        {
            "rank": i,
            "user_id": r["id"],
            "user_name": r["full_name"],
            "team_name": r["team_name"],
            "pages_count": r["pages_count"],
            "posts_count": r["posts_this_month"],
            "ga4_sessions": r["traffic_this_month"],
        }
        for i, r in enumerate(rows, start=1)
    ]


@router.get("/pages-leaderboard")
async def pages_leaderboard(db: Db, user: RequireLeader, period: str | None = None) -> list[dict]:
    """F-11-04 — ai cam nhieu page nhat, va hieu qua ra sao.

    Cot "views tren moi page" quan trong hon cot "so page": cam 20 page ma moi
    page khong ai xem thi khong bang cam 5 page chay tot.
    """
    rows = await stats.list_employees(db, period=period, include_inactive=False)
    out = []
    for r in rows:
        pages = r["pages_count"]
        out.append(
            {
                "user_id": r["id"],
                "user_name": r["full_name"],
                "team_name": r["team_name"],
                "pages_count": pages,
                "ga4_sessions": r["traffic_this_month"],
                "sessions_per_page": round(r["traffic_this_month"] / pages, 1) if pages else 0.0,
                "posts_per_page": round(r["posts_this_month"] / pages, 1) if pages else 0.0,
            }
        )
    out.sort(key=lambda r: -r["pages_count"])
    return out


@router.get("/teams", response_model=list[TeamReportRow])
async def team_report(db: Db, user: RequireLeader, period: str | None = None) -> list[TeamReportRow]:
    """F-11-08."""
    return [TeamReportRow(**r) for r in await stats.team_report(db, period)]


@router.get("/user/{user_id}/months", response_model=list[MonthlyPoint])
async def user_months(db: Db, user: Me, user_id: int, months: int = 12) -> list[MonthlyPoint]:
    """F-11-05 — bang 12 thang, co co danh dau thang dat dinh."""
    return [MonthlyPoint(**p) for p in await stats.monthly_series(db, user_id, months)]


@router.get("/user/{user_id}/pages")
async def user_pages(db: Db, user: RequireLeader, user_id: int) -> list[dict]:
    """F-11-06 — drill-down tu nhan su xuong tung fanpage."""
    from app.services import holdings

    await ensure_visible(db, user, user_id)
    return await holdings.list_holdings(db, user_id)


@router.get("/quick-range")
async def quick_range(
    db: Db,
    user: RequireLeader,
    mode: str = Query(default="3d", pattern="^(3d|10d|custom)$"),
    gap_days: int = 2,
    days: int | None = None,
) -> dict:
    """F-11-09 — bo loc nhanh dac thu: "3 ngay (cach 2 ngay)", "10 ngay (cach 2 ngay)".

    "Cach 2 ngay" nghia la bo 2 ngay gan nhat roi moi lay N ngay — vi GA4 tre
    du lieu ~48h nen hai ngay cuoi luon thap gia, dua vao se hieu sai xu huong.
    """
    span = days or (3 if mode == "3d" else 10)
    end = today_local() - timedelta(days=gap_days)
    start = end - timedelta(days=span - 1)
    rows = (
        await db.execute(
            select(
                func.coalesce(func.sum(UserTrafficDaily.ga4_sessions), 0),
                func.coalesce(func.sum(UserTrafficDaily.fb_clicks), 0),
            ).where(UserTrafficDaily.date >= start, UserTrafficDaily.date <= end)
        )
    ).one()
    per_user = (
        await db.execute(
            select(
                UserTrafficDaily.user_id,
                User.full_name,
                func.coalesce(func.sum(UserTrafficDaily.ga4_sessions), 0),
            )
            .join(User, User.id == UserTrafficDaily.user_id)
            .where(UserTrafficDaily.date >= start, UserTrafficDaily.date <= end)
            .group_by(UserTrafficDaily.user_id, User.full_name)
            .order_by(func.sum(UserTrafficDaily.ga4_sessions).desc())
        )
    ).all()
    return {
        "from": start,
        "to": end,
        "gap_days": gap_days,
        "note": f"Bỏ {gap_days} ngày gần nhất vì GA4 trễ dữ liệu ~48h.",
        "ga4_sessions": int(rows[0] or 0),
        "fb_clicks": int(rows[1] or 0),
        "rows": [
            {"user_id": uid, "user_name": name, "ga4_sessions": int(s or 0)}
            for uid, name, s in per_user
        ],
    }


@router.get("/hr")
async def hr_report(db: Db, user: RequireManager, period: str | None = None) -> list[dict]:
    """F-11-10 — bao cao nhan su (phan du lieu; xuat file o /hr.csv)."""
    period = period or period_of()
    emps = await stats.list_employees(db, period=period)
    att = {r["user_id"]: r for r in await att_svc.summary(db, period=period)}
    return [
        {
            **e,
            "work_days": att.get(e["id"], {}).get("work_days", 0.0),
            "late_minutes": att.get(e["id"], {}).get("late_minutes", 0),
        }
        for e in emps
    ]


@router.get("/hr.csv")
async def hr_report_csv(db: Db, user: RequireManager, period: str | None = None) -> Response:
    """F-11-10 — xuat CSV (Excel mo duoc truc tiep).

    Dung BOM UTF-8: khong co BOM thi Excel tren Windows hien tieng Viet thanh
    ky tu la, va nguoi dung se tuong du lieu bi loi.
    """
    rows = await hr_report(db, user, period)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Mã NV",
            "Họ tên",
            "Email",
            "Vai trò",
            "Chức danh",
            "Team",
            "Số page",
            "Bài tháng",
            "GA4 sessions",
            "Ngày công",
            "Phút trễ",
            "Đang làm",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r.get("employee_code") or "",
                r["full_name"],
                r["email"],
                r["role"],
                r.get("position") or "",
                r.get("team_name") or "",
                r["pages_count"],
                r["posts_this_month"],
                r["traffic_this_month"],
                r["work_days"],
                r["late_minutes"],
                "có" if r["is_active"] else "không",
            ]
        )
    data = "﻿" + buf.getvalue()
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="bao-cao-nhan-su-{period or period_of()}.csv"'
        },
    )
