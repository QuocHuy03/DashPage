/**
 * Smoke test UI: mo lan luot moi route bang Chrome DevTools Protocol,
 * dem node da render + bat console error. Bat duoc dung loai loi ma tsc khong thay:
 * route cheo nhau, provider thieu, component vo khi chay that.
 *
 * Chay:
 *   1) npm run build && npm run preview
 *   2) chrome --headless=new --remote-debugging-port=9222 --user-data-dir=/tmp/cdp about:blank
 *   3) node scripts/ui-smoke.mjs
 *
 * Bien moi truong: URL (mac dinh http://localhost:4173), CDP (mac dinh http://127.0.0.1:9222)
 */

const URL_BASE = process.env.URL ?? "http://localhost:4173"
const CDP = process.env.CDP ?? "http://127.0.0.1:9222"

const ROUTES = [
  "/",
  "/bao-cao",
  "/bai-viet",
  "/ai-writer",
  "/auto-video",
  "/spy-ideas",
  "/fanpages",
  "/websites",
  "/graph-api",
  "/traffic",
  "/kpi",
  "/nhan-su",
  "/cham-cong",
  "/luong",
  "/danh-muc",
  "/cau-hinh",
  "/tu-dong",
  "/log",
  "/duong-dan-khong-ton-tai",
]

/**
 * Dang nhap THAT vao backend de lay token + user.
 *
 * KHONG co duong lui sang user gia. Khong goi duoc backend thi cai duy nhat
 * smoke test con do duoc la "React co render khong" — no se bao PASS 19/19
 * trong khi ca he thong dang gay, va ket qua do nguy hiem hon la khong chay.
 */
const API = process.env.API ?? "http://127.0.0.1:8000"
const EMAIL = process.env.SMOKE_EMAIL ?? "admin@dashpage.vn"
const PASSWORD = process.env.SMOKE_PASSWORD
if (!PASSWORD) {
  console.error(
    "Thieu SMOKE_PASSWORD. Du an khong con tai khoan mau nen khong co mat khau " +
      "mac dinh: chay lai voi SMOKE_PASSWORD='<mat khau admin cua bro>'.",
  )
  process.exit(2)
}

let token = null
let user = null
try {
  const res = await fetch(`${API}/api/auth/login-json`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: EMAIL, password: PASSWORD }),
  })
  if (!res.ok) {
    console.error(
      `Backend tu choi dang nhap (${res.status}). Kiem tra SMOKE_EMAIL / SMOKE_PASSWORD.`,
    )
    process.exit(2)
  }
  const body = await res.json()
  token = body.access_token
  user = body.user
  console.log(`Dang nhap backend OK: ${user.full_name} (${user.role})`)
} catch {
  console.error(`Khong goi duoc backend tai ${API}. Chay backend roi thu lai.`)
  process.exit(2)
}

const targets = await (await fetch(`${CDP}/json/list`)).json().catch(() => null)
if (!targets) {
  console.error(`Khong ket noi duoc Chrome tai ${CDP}. Xem huong dan o dau file.`)
  process.exit(2)
}
const target = targets.find((t) => t.type === "page")
if (!target) {
  console.error("Khong tim thay page target nao trong Chrome.")
  process.exit(2)
}

const ws = new WebSocket(target.webSocketDebuggerUrl)
await new Promise((res, rej) => {
  ws.onopen = res
  ws.onerror = rej
})

let seq = 0
const pending = new Map()
let events = []
ws.onmessage = (ev) => {
  const msg = JSON.parse(ev.data)
  if (msg.id && pending.has(msg.id)) {
    pending.get(msg.id)(msg)
    pending.delete(msg.id)
  } else if (msg.method) {
    events.push(msg)
  }
}
const send = (method, params = {}) =>
  new Promise((res) => {
    const n = ++seq
    pending.set(n, res)
    ws.send(JSON.stringify({ id: n, method, params }))
  })
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const evalJs = async (expression) =>
  (await send("Runtime.evaluate", { expression, returnByValue: true })).result?.result?.value

await send("Runtime.enable")
await send("Log.enable")
await send("Page.enable")
await send("Emulation.setDeviceMetricsOverride", {
  width: 1440,
  height: 900,
  deviceScaleFactor: 1,
  mobile: false,
})

// Seed tren mot route khong redirect, roi moi di tung route
await send("Page.navigate", { url: `${URL_BASE}/__smoke_seed` })
await sleep(900)
// Chi gieo TOKEN. App khong con luu user vao localStorage: no tu goi /auth/me
// de biet minh la ai va co quyen gi. Nho vay smoke test di dung duong that —
// gieo san mot user gia vao localStorage se bo qua han buoc xac thuc.
await evalJs(
  `localStorage.setItem("dashpage.token", ${JSON.stringify(token)}); "ok"`,
)

const IGNORE = /favicon|Download the React DevTools/i

/**
 * So LINK nav ma role admin thay = tong so muc trong config/nav.ts.
 * Dem theo [href] nen chi tinh link nav that: nut tai khoan duoi chan va
 * khoi thuong hieu dau sidebar khong phai link, khong duoc tinh vao.
 * Them mot man vao nav thi tang so nay len.
 */
const NAV_LINKS_ADMIN = 18
let failed = 0

for (const route of ROUTES) {
  events = []
  const nav = await send("Page.navigate", { url: URL_BASE + route })
  if (nav.error) {
    console.log(`FAIL  ${route.padEnd(26)} navigate loi: ${nav.error.message}`)
    failed++
    continue
  }
  await sleep(2600)

  const info = JSON.parse(
    (await evalJs(`JSON.stringify({
      path: location.pathname,
      nodes: document.querySelectorAll("#root *").length,
      h1: document.querySelector("h1")?.textContent ?? null,
      nav: document.querySelectorAll('[data-sidebar="menu-button"][href]').length,
      rows: document.querySelectorAll("tbody tr").length,
      charts: document.querySelectorAll(".recharts-surface").length,
      overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth
    })`)) ?? "{}",
  )

  const errors = events
    .filter(
      (e) =>
        (e.method === "Runtime.consoleAPICalled" && e.params.type === "error") ||
        e.method === "Runtime.exceptionThrown" ||
        (e.method === "Log.entryAdded" && e.params.entry.level === "error"),
    )
    .map((e) =>
      e.method === "Runtime.exceptionThrown"
        ? (e.params.exceptionDetails.exception?.description ?? e.params.exceptionDetails.text)
        : e.method === "Log.entryAdded"
          ? e.params.entry.text
          : e.params.args.map((a) => a.value ?? a.description).join(" "),
    )
    .filter((t) => t && !IGNORE.test(t))

  const problems = []
  if (info.path !== route) {
    problems.push(
      info.path === "/login"
        ? `bi day ve /login (token sai hoac API 401)`
        : `path=${info.path}`,
    )
  }
  if (!(info.nodes > 30)) problems.push(`chi ${info.nodes} node`)
  if (info.nav !== NAV_LINKS_ADMIN) problems.push(`nav=${info.nav} (cho doi ${NAV_LINKS_ADMIN})`)
  if (info.overflowX > 2) problems.push(`tran ngang ${info.overflowX}px`)

  const ok = problems.length === 0 && errors.length === 0
  if (!ok) failed++
  console.log(
    `${ok ? "PASS" : "FAIL"}  ${route.padEnd(26)} nodes=${String(info.nodes).padStart(4)} rows=${String(info.rows).padStart(3)} chart=${info.charts}  ${info.h1 ?? "(khong co h1)"}`,
  )
  for (const p of problems) console.log(`        ! ${p}`)
  for (const e of errors.slice(0, 3)) console.log(`        ! ${String(e).slice(0, 220)}`)
}

console.log(failed === 0 ? `\n${ROUTES.length}/${ROUTES.length} route PASS` : `\n${failed} route FAIL`)
ws.close()
process.exit(failed === 0 ? 0 : 1)
