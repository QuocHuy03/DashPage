#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
probe_meta.py — xác nhận kiến trúc token/page TRƯỚC khi code Module 5 + 5B.

Chạy:
    pip install requests
    python -I scripts/probe_meta.py

Đọc config từ .env cùng cấp (hoặc biến môi trường). Không ghi gì lên Meta
ngoài 2 thao tác CÓ GHI được bật tường minh bằng cờ (xem ALLOW_WRITE).

Trả lời 5 câu quyết định kiến trúc:
    P5  SU token không-hết-hạn có tạo được ở BM CHƯA verify?
    P6  expires_at == 0 ? scopes về đủ?
    P7  owned_pages -> CONFIRMED ?            (cần ALLOW_WRITE=1)
    P9  /insights có trả số với SU token?
    P11 metric nào CÒN SỐNG — doc Meta tự mâu thuẫn nên phải đo
"""

import hashlib
import hmac
import json
import os
import sys
import time

import requests

GRAPH = "https://graph.facebook.com"
VER = os.environ.get("FB_API_VERSION", "v27.0")
TIMEOUT = 30

# ---------------------------------------------------------------- config

def load_env():
    """Đọc .env đơn giản (KEY=VALUE, bỏ qua # và dòng trống)."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(here, ".env")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()

APP_ID = os.environ.get("FB_APP_ID", "")
APP_SECRET = os.environ.get("FB_APP_SECRET", "")
CALLER_TOKEN = os.environ.get("FB_CALLER_TOKEN", "")      # token BM admin
BUSINESS_ID = os.environ.get("FB_BUSINESS_ID", "")
SYSTEM_USER_ID = os.environ.get("FB_SYSTEM_USER_ID", "")
SU_TOKEN = os.environ.get("FB_SU_TOKEN", "")              # nếu đã có sẵn, P5 sẽ skip
PAGE_ID = os.environ.get("FB_PAGE_ID", "")                # page acc đã admin > 7 ngày
PAGE_ID_NEW = os.environ.get("FB_PAGE_ID_NEW", "")        # page mới nhận quyền < 7 ngày
ALLOW_WRITE = os.environ.get("ALLOW_WRITE", "0") == "1"

SCOPES = os.environ.get(
    "FB_SU_SCOPES",
    "pages_show_list,pages_read_engagement,read_insights,pages_manage_posts",
)

# Metric cần đo — doc deprecated-metrics và doc insights reference nói khác nhau,
# nên liệt kê cả nhóm "đã bị khai tử" lẫn nhóm "được cho là còn sống".
METRICS = [
    # nhóm doc bảo đã chết 15/11/2025
    "page_impressions",
    "page_impressions_unique",
    "page_fans",
    "page_engaged_users",
    # nhóm được cho là còn sống
    "page_views_total",
    "page_fan_adds",
    "page_fan_removes",
    "page_post_engagements",
    "page_daily_follows",
    "page_daily_unfollows",
    "page_follows",
]

results = []


def record(step, name, ok, detail):
    results.append((step, name, ok, detail))
    mark = {True: "PASS", False: "FAIL", None: "SKIP"}[ok]
    print("  [%s] %s — %s" % (mark, step, detail))


def appsecret_proof(token):
    return hmac.new(
        APP_SECRET.encode("utf-8"), token.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def call(method, path, params=None, token=None, proof=False):
    """Gọi Graph API, trả (ok, payload_hoặc_lỗi)."""
    params = dict(params or {})
    if token:
        params["access_token"] = token
        if proof and APP_SECRET:
            params["appsecret_proof"] = appsecret_proof(token)
    url = "%s/%s/%s" % (GRAPH, VER, path.lstrip("/"))
    try:
        if method == "GET":
            r = requests.get(url, params=params, timeout=TIMEOUT)
        else:
            r = requests.post(url, data=params, timeout=TIMEOUT)
    except requests.RequestException as e:
        return False, {"_transport": str(e)}
    try:
        body = r.json()
    except ValueError:
        return False, {"_raw": r.text[:300]}
    if r.status_code >= 400 or "error" in body:
        return False, body
    return True, body


def err_text(payload):
    e = payload.get("error") or {}
    if e:
        return "code=%s sub=%s %s" % (
            e.get("code"), e.get("error_subcode"), (e.get("message") or "")[:160]
        )
    return json.dumps(payload)[:200]


# ---------------------------------------------------------------- probes

def p0_config():
    missing = [
        k for k, v in [
            ("FB_APP_ID", APP_ID),
            ("FB_APP_SECRET", APP_SECRET),
            ("FB_CALLER_TOKEN", CALLER_TOKEN),
            ("FB_BUSINESS_ID", BUSINESS_ID),
        ] if not v
    ]
    if missing:
        record("P0", "config", False, "thiếu: " + ", ".join(missing))
        return False
    record("P0", "config", True, "app=%s business=%s ver=%s" % (APP_ID, BUSINESS_ID, VER))
    return True


def p1_business_verification_status():
    """BM này đã verify chưa — để biết kết quả P5/P9 có ý nghĩa gì."""
    ok, body = call(
        "GET", BUSINESS_ID,
        {"fields": "id,name,verification_status,is_hidden,created_time"},
        CALLER_TOKEN,
    )
    if not ok:
        record("P1", "business info", False, err_text(body))
        return None
    vs = body.get("verification_status", "(không trả về)")
    record("P1", "business info", True, "name=%r verification_status=%s"
           % (body.get("name"), vs))
    return vs


def p2_app_access_level():
    """App có nằm trong BM không."""
    ok, body = call("GET", "%s/owned_apps" % BUSINESS_ID, {"limit": 200}, CALLER_TOKEN)
    if not ok:
        record("P2", "app trong BM", False, err_text(body))
        return False
    ids = [str(a.get("id")) for a in body.get("data", [])]
    inside = APP_ID in ids
    record("P2", "app trong BM", inside,
           "app %s %s owned_apps (%d app)" % (APP_ID, "CÓ trong" if inside else "KHÔNG trong", len(ids)))
    return inside


def p4_install_app():
    if not SYSTEM_USER_ID:
        record("P4", "install app cho SU", None, "thiếu FB_SYSTEM_USER_ID")
        return False
    if not ALLOW_WRITE:
        record("P4", "install app cho SU", None, "ALLOW_WRITE=0 — bỏ qua (thao tác GHI)")
        return False
    ok, body = call(
        "POST", "%s/applications" % SYSTEM_USER_ID,
        {"business_app": APP_ID}, CALLER_TOKEN, proof=True,
    )
    record("P4", "install app cho SU", ok, "ok" if ok else err_text(body))
    return ok


def p5_generate_su_token():
    """CÂU HỎI LỚN #1: BM chưa verify có tạo được SU token KHÔNG HẾT HẠN?"""
    global SU_TOKEN
    if SU_TOKEN:
        record("P5", "tạo SU token", None, "đã có FB_SU_TOKEN sẵn — bỏ qua bước tạo")
        return SU_TOKEN
    if not SYSTEM_USER_ID:
        record("P5", "tạo SU token", None, "thiếu FB_SYSTEM_USER_ID")
        return None
    if not ALLOW_WRITE:
        record("P5", "tạo SU token", None, "ALLOW_WRITE=0 — bỏ qua (thao tác GHI)")
        return None
    # KHÔNG gửi set_token_expires_in_60_days => xin token vĩnh viễn
    ok, body = call(
        "POST", "%s/access_tokens" % SYSTEM_USER_ID,
        {"business_app": APP_ID, "scope": SCOPES},
        CALLER_TOKEN, proof=True,
    )
    if not ok:
        record("P5", "tạo SU token (vĩnh viễn)", False, err_text(body))
        print("        -> nếu lỗi nói 'requires expiring tokens' thì BM bắt token 60 ngày")
        print("        -> gửi lại kèm set_token_expires_in_60_days=true và BẬT cron rotate")
        return None
    SU_TOKEN = body.get("access_token")
    record("P5", "tạo SU token (vĩnh viễn)", True, "nhận được token dài %d ký tự" % len(SU_TOKEN or ""))
    print("        -> LƯU token này vào FB_SU_TOKEN, nó không hiện lại lần 2")
    return SU_TOKEN


def p6_debug_token(token):
    """CÂU HỎI LỚN #2: token vĩnh viễn thật chưa, scope đủ chưa."""
    if not token:
        record("P6", "debug_token", None, "chưa có SU token")
        return
    app_token = "%s|%s" % (APP_ID, APP_SECRET)
    ok, body = call("GET", "debug_token", {"input_token": token}, app_token)
    if not ok:
        record("P6", "debug_token", False, err_text(body))
        return
    d = body.get("data", {})
    exp = d.get("expires_at")
    dexp = d.get("data_access_expires_at")
    scopes = d.get("scopes") or []
    forever = exp == 0
    record("P6", "token vĩnh viễn", forever,
           "expires_at=%s (%s) · data_access_expires_at=%s · type=%s"
           % (exp, "VĨNH VIỄN" if forever else "CÓ HẠN", dexp, d.get("type")))
    want = [s.strip() for s in SCOPES.split(",") if s.strip()]
    lack = [s for s in want if s not in scopes]
    record("P6b", "scope đủ", not lack,
           ("đủ %d scope" % len(want)) if not lack else ("THIẾU: " + ", ".join(lack)))
    if dexp not in (0, None):
        print("        -> data_access_expires_at != 0: SU token VẪN bị luật 90 ngày")
        print("           => cần permission_heartbeats cron, xem §5B.14 B")


def p7_claim_page(token):
    """CÂU HỎI LỚN #3: claim page vào BM có auto CONFIRMED?"""
    if not PAGE_ID:
        record("P7", "claim owned_pages", None, "thiếu FB_PAGE_ID")
        return
    if not ALLOW_WRITE:
        record("P7", "claim owned_pages", None,
               "ALLOW_WRITE=0 — bỏ qua (GHI: claim page vào BM, khó hoàn tác)")
        return
    ok, body = call(
        "POST", "%s/owned_pages" % BUSINESS_ID,
        {"page_id": PAGE_ID}, token or CALLER_TOKEN, proof=True,
    )
    if not ok:
        record("P7", "claim owned_pages", False, err_text(body))
        return
    st = body.get("access_status")
    record("P7", "claim owned_pages", st == "CONFIRMED",
           "access_status=%s" % st)


def p8_page_node(token):
    """Node field — PPMA/PPCA không cần vì page đã trong BM."""
    if not (PAGE_ID and token):
        record("P8", "page node field", None, "thiếu FB_PAGE_ID hoặc SU token")
        return
    ok, body = call(
        "GET", PAGE_ID,
        {"fields": "id,name,fan_count,followers_count,is_published,verification_status"},
        token,
    )
    if not ok:
        record("P8", "page node field", False, err_text(body))
        return
    record("P8", "page node field", True,
           "name=%r fan_count=%s followers_count=%s"
           % (body.get("name"), body.get("fan_count"), body.get("followers_count")))


def p9_insights(token):
    """CÂU HỎI LỚN #4 — quyết định kiến trúc. Chạy = Module 5+5B chạy."""
    if not (PAGE_ID and token):
        record("P9", "insights", None, "thiếu FB_PAGE_ID hoặc SU token")
        return
    ok, body = call(
        "GET", "%s/insights" % PAGE_ID,
        {"metric": "page_views_total", "period": "day",
         "since": int(time.time()) - 7 * 86400, "until": int(time.time())},
        token,
    )
    if not ok:
        record("P9", "insights (page_views_total)", False, err_text(body))
        return
    data = body.get("data") or []
    pts = (data[0].get("values") if data else []) or []
    nonzero = [v for v in pts if v.get("value")]
    record("P9", "insights (page_views_total)", bool(data),
           "%d metric, %d điểm dữ liệu, %d điểm khác 0" % (len(data), len(pts), len(nonzero)))
    if data and not nonzero:
        print("        -> gọi được nhưng toàn 0: có thể metric đã khai tử, xem P11")


def p10_claim_page_too_new(token):
    """Xác nhận luật 7 ngày — bước này KỲ VỌNG FAIL."""
    if not PAGE_ID_NEW:
        record("P10", "luật 7 ngày", None, "thiếu FB_PAGE_ID_NEW (không bắt buộc)")
        return
    if not ALLOW_WRITE:
        record("P10", "luật 7 ngày", None, "ALLOW_WRITE=0 — bỏ qua (thao tác GHI)")
        return
    ok, body = call(
        "POST", "%s/owned_pages" % BUSINESS_ID,
        {"page_id": PAGE_ID_NEW}, token or CALLER_TOKEN, proof=True,
    )
    st = body.get("access_status") if ok else None
    confirmed = st == "CONFIRMED"
    # kỳ vọng: KHÔNG confirmed
    record("P10", "luật 7 ngày (kỳ vọng KHÔNG confirmed)", not confirmed,
           ("access_status=%s" % st) if ok else err_text(body))


def p11_metric_survey(token):
    """Doc Meta tự mâu thuẫn -> đo từng metric, đây là nguồn sự thật duy nhất."""
    if not (PAGE_ID and token):
        record("P11", "khảo sát metric", None, "thiếu FB_PAGE_ID hoặc SU token")
        return
    alive, dead, zero = [], [], []
    since = int(time.time()) - 14 * 86400
    until = int(time.time())
    for m in METRICS:
        ok, body = call(
            "GET", "%s/insights" % PAGE_ID,
            {"metric": m, "period": "day", "since": since, "until": until},
            token,
        )
        if not ok:
            dead.append((m, err_text(body)[:70]))
        else:
            data = body.get("data") or []
            vals = (data[0].get("values") if data else []) or []
            if any(v.get("value") for v in vals):
                alive.append(m)
            else:
                zero.append(m)
        time.sleep(0.4)   # tử tế với rate limit
    record("P11", "metric CÒN SỐ", True, "%d/%d: %s" % (len(alive), len(METRICS), ", ".join(alive) or "không có"))
    if zero:
        record("P11b", "metric gọi được nhưng toàn 0", None, ", ".join(zero))
    if dead:
        record("P11c", "metric LỖI", None, "; ".join("%s(%s)" % (m, e) for m, e in dead))


# ---------------------------------------------------------------- main

def main():
    print("\n=== probe_meta.py — %s ===\n" % VER)
    if not p0_config():
        print("\nĐiền .env rồi chạy lại. Mẫu:\n")
        print("FB_APP_ID=\nFB_APP_SECRET=\nFB_CALLER_TOKEN=\nFB_BUSINESS_ID=")
        print("FB_SYSTEM_USER_ID=\nFB_SU_TOKEN=\nFB_PAGE_ID=\nFB_PAGE_ID_NEW=")
        print("ALLOW_WRITE=0        # 1 = cho phép install app / tạo token / claim page")
        return 1

    if not ALLOW_WRITE:
        print("  (ALLOW_WRITE=0 — chỉ chạy bước ĐỌC. Bật =1 khi muốn chạy P4/P5/P7/P10)\n")

    p1_business_verification_status()
    p2_app_access_level()
    p4_install_app()
    token = p5_generate_su_token() or SU_TOKEN
    p6_debug_token(token)
    p7_claim_page(token)
    p8_page_node(token)
    p9_insights(token)
    p10_claim_page_too_new(token)
    p11_metric_survey(token)

    print("\n" + "=" * 78)
    print("%-6s %-42s %s" % ("BƯỚC", "KIỂM TRA", "KẾT QUẢ"))
    print("=" * 78)
    for step, name, ok, _ in results:
        print("%-6s %-42s %s" % (step, name, {True: "PASS", False: "FAIL", None: "SKIP"}[ok]))
    print("=" * 78)

    crit = {s: ok for s, _, ok, _ in results if s in ("P5", "P6", "P9")}
    if crit.get("P9") is True and crit.get("P6") is True:
        print("\n=> Cách 4 XÁC NHẬN. Module 5 + 5B đi đường System User, không cần giấy tờ.")
    elif crit.get("P9") is False:
        print("\n=> P9 FAIL: insights không chạy với SU token ở BM này.")
        print("   Đọc code lỗi ở trên rồi đối chiếu §5B.13 — có thể phải Business Verification.")
    else:
        print("\n=> Chưa đủ dữ liệu. Bật ALLOW_WRITE=1 và điền FB_PAGE_ID để chạy P5/P7/P9.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
