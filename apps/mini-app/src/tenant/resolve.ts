const START_PARAM_RE = /^b_([a-z0-9][a-z0-9-]{0,63})(?:__[A-Za-z0-9_-]{1,64})?$/

export const DEFAULT_BUSINESS_SLUG = (import.meta.env.VITE_DEFAULT_BUSINESS_SLUG || 'miza')
  .trim()
  .toLowerCase()

export interface TenantHint {
  slug: string | null
  action: string | null
}

export function parseTenantHint(startParam: string | null): TenantHint {
  if (!startParam) return { slug: null, action: null }
  const match = START_PARAM_RE.exec(startParam)
  if (!match) {
    if (startParam === 'book' || startParam === 'appointments' || startParam === 'owner') {
      return { slug: null, action: startParam }
    }
    return { slug: null, action: null }
  }
  const action = startParam.includes('__') ? startParam.split('__').slice(1).join('__') : null
  return { slug: match[1], action }
}

export function tenantCandidates(requested: string | null): string[] {
  const result: string[] = []
  for (const value of [requested, DEFAULT_BUSINESS_SLUG]) {
    const slug = value?.trim().toLowerCase()
    if (slug && !result.includes(slug)) result.push(slug)
  }
  return result
}
