/**
 * Doc truong `exp` trong JWT.
 *
 * KHONG xac thuc chu ky — chi server lam duoc viec do, va o day khong can:
 * muc dich duy nhat la biet token da het han TRUOC khi goi API. Thieu buoc nay
 * thi nguoi dung bam mot nut bat ky, request 401, roi bi day ra giua man hinh
 * ma khong hieu vi sao.
 */
export function tokenExpiry(token: string): number | null {
  const payload = token.split(".")[1]
  if (!payload) return null
  try {
    const json = atob(payload.replace(/-/g, "+").replace(/_/g, "/"))
    const exp = (JSON.parse(json) as { exp?: unknown }).exp
    return typeof exp === "number" ? exp * 1000 : null
  } catch {
    return null
  }
}

/**
 * Khong doc duoc `exp` thi coi nhu CON han va de server phan xu.
 * FE tu dang xuat nguoi dung chi vi mot token dinh dang la thi te hon nhieu:
 * ho khong vao duoc trong khi token that ra van dung.
 */
export function isExpired(token: string): boolean {
  const exp = tokenExpiry(token)
  return exp !== null && exp <= Date.now()
}
