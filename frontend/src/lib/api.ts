import axios, { type AxiosError } from "axios"
import { toast } from "sonner"

/** Cung origin voi FE khi deploy; dev thi vite proxy /api sang backend. */
export const API_BASE = import.meta.env.VITE_API_BASE ?? "/api"

const TOKEN_KEY = "dashpage.token"

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 30_000,
})

api.interceptors.request.use((config) => {
  const t = tokenStore.get()
  if (t) config.headers.Authorization = `Bearer ${t}`
  return config
})

/**
 * MOT cho duy nhat quyet dinh phai lam gi khi server noi 401. Store auth dang ky
 * vao day (api.ts khong import store — nguoc lai la vong tron import).
 *
 * Truoc day cho nay goi location.assign("/login"): reload ca trang, mat duong dan
 * dang xem, va mat luon ly do bi day ra. Gio di qua store nen router giu duoc `from`
 * va man Login noi duoc "phien het han" thay vi hien form trong im lang.
 */
let unauthorized: (() => void) | null = null
export function setUnauthorizedHandler(fn: () => void) {
  unauthorized = fn
}

api.interceptors.response.use(
  (r) => r,
  (error: AxiosError<{ detail?: string }>) => {
    const status = error.response?.status
    // 401 cua CHINH request dang nhap la "sai mat khau", khong phai "mat phien".
    // Khong loc ra thi man Login vua bao sai mat khau vua bao phien het han.
    const isLoginCall = error.config?.url?.includes("/auth/login") ?? false
    if (status === 401 && !isLoginCall) {
      tokenStore.clear()
      unauthorized?.()
    } else if (status && status >= 500) {
      toast.error("Lỗi máy chủ", { description: error.response?.data?.detail ?? error.message })
    }
    return Promise.reject(error)
  },
)

export function errMessage(e: unknown): string {
  if (axios.isAxiosError(e)) return e.response?.data?.detail ?? e.message
  if (e instanceof Error) return e.message
  return "Lỗi không xác định"
}
