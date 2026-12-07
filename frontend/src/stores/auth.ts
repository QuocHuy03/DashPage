import { create } from "zustand"
import type { Role, User } from "@/types"
import { setUnauthorizedHandler, tokenStore } from "@/lib/api"
import { ds } from "@/lib/data-source"
import { isExpired } from "@/lib/jwt"
import { queryClient } from "@/lib/query"

/** Vi sao phien ket thuc — de man Login noi ro ly do thay vi hien form im lang. */
export type AuthReason = "expired" | "revoked" | null

/**
 * `booting` = da co token nhung CHUA biet server con chap nhan khong.
 *
 * Phai co trang thai thu ba nay. Truoc day app chi biet "co user / khong co user",
 * va user duoc luu thang vao localStorage — nghia la:
 *   - mo lai tab sau khi token chet: van vao thang man admin, roi tung request
 *     401 lan luot, man hien ra nua voi;
 *   - ai mo DevTools sua role thanh "admin" la thay toan bo nav admin. Backend
 *     van chan, nhung UI thi DANG NOI DOI ve quyen cua nguoi dang dung.
 *
 * Gio token la thu duy nhat duoc luu. Danh tinh va QUYEN lay tu /auth/me moi lan
 * mo app, nen server la noi duy nhat quyet dinh role.
 */
type AuthStatus = "booting" | "authed" | "anon"

interface AuthState {
  status: AuthStatus
  user: User | null
  reason: AuthReason
  /** Doi chieu token voi server. Goi mot lan khi app mo. */
  bootstrap: () => Promise<void>
  login: (token: string, user: User) => void
  logout: (reason?: AuthReason) => void
}

// Khoa ngoai store: StrictMode goi effect hai lan, khong co co nay thi
// /auth/me bi goi doi moi lan mo app.
let booted = false

export const useAuth = create<AuthState>((set) => ({
  status: "booting",
  user: null,
  reason: null,

  bootstrap: async () => {
    if (booted) return
    booted = true

    const token = tokenStore.get()
    if (!token) {
      set({ status: "anon", user: null, reason: null })
      return
    }
    if (isExpired(token)) {
      // Doc duoc exp thi khoi gui mot request chac chan 401.
      tokenStore.clear()
      set({ status: "anon", user: null, reason: "expired" })
      return
    }
    try {
      const user = await ds.me()
      set({ status: "authed", user, reason: null })
    } catch {
      // Token con han theo exp nhung server tu choi: bi vo hieu hoa, secret doi,
      // hoac tai khoan da bi khoa. Interceptor da xoa token.
      tokenStore.clear()
      set({ status: "anon", user: null, reason: "revoked" })
    }
  },

  login: (token, user) => {
    tokenStore.set(token)
    // Xoa cache cua NGUOI TRUOC. Thieu dong nay thi tren may dung chung, nguoi
    // vua dang nhap thay so lieu cu cua nguoi truoc trong khoang khac dau tien —
    // du la so ho khong co quyen xem.
    queryClient.clear()
    booted = true
    set({ status: "authed", user, reason: null })
  },

  logout: (reason = null) => {
    tokenStore.clear()
    queryClient.clear()
    set({ status: "anon", user: null, reason })
  },
}))

/* Ban truoc luu ca doi tuong user (ke ca `role`) vao localStorage. Xoa khoa cu di:
   de lai thi lan debug sau se co nguoi tuong role van doc tu do. */
localStorage.removeItem("dashpage.auth")

/* Server noi 401 o bat ky request nao -> coi nhu het phien, ve dung mot cho. */
setUnauthorizedHandler(() => {
  if (useAuth.getState().status === "anon") return
  useAuth.getState().logout("revoked")
})

/**
 * Quyen hieu dung: `position` nang employee len leader (PLAN.md F-01-06).
 * Dung o MOT cho duy nhat de FE va BE khong lech logic.
 */
export function effectiveRole(user: User | null): Role | null {
  if (!user) return null
  const promoted: string[] = ["Leader", "Phó Lead", "Phó Leader"]
  if (user.role === "employee" && user.position && promoted.includes(user.position)) return "leader"
  return user.role
}

/** Role goc khac role hieu dung = nguoi nay duoc nang quyen theo chuc danh. */
export function isPromoted(user: User | null): boolean {
  return user !== null && effectiveRole(user) !== user.role
}

const RANK: Record<Role, number> = { writer: 0, employee: 1, leader: 2, manager: 3, admin: 4 }

/** `atLeast("leader")` — ai tu leader tro len. */
export function atLeast(user: User | null, role: Role): boolean {
  const eff = effectiveRole(user)
  return eff ? RANK[eff] >= RANK[role] : false
}

export function hasRole(user: User | null, roles: Role[]): boolean {
  const eff = effectiveRole(user)
  return eff ? roles.includes(eff) : false
}
