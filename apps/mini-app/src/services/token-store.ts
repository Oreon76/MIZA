let accessToken: string | null = null
let refreshToken: string | null = null

export const tokenStore = {
  getAccess(): string | null {
    return accessToken
  },
  getRefresh(): string | null {
    return refreshToken
  },
  set(tokens: { access_token: string; refresh_token: string }): void {
    accessToken = tokens.access_token
    refreshToken = tokens.refresh_token
  },
  clear(): void {
    accessToken = null
    refreshToken = null
  },
}
