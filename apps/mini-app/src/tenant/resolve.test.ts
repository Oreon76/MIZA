import { describe, expect, it } from 'vitest'

import { parseTenantHint, tenantCandidates } from './resolve'

describe('tenant resolution', () => {
  it.each([
    ['b_miza', 'miza', null],
    ['b_miza__book', 'miza', 'book'],
    ['b_barber-1__appointments', 'barber-1', 'appointments'],
    ['book', null, 'book'],
    ['appointments', null, 'appointments'],
    ['owner', null, 'owner'],
    ['promo_summer', null, null],
    ['bad value', null, null],
    ['', null, null],
    [null, null, null],
  ])('parses %s as slug=%s action=%s', (raw, slug, action) => {
    expect(parseTenantHint(raw)).toEqual({ slug, action })
  })

  it('deduplicates requested and default tenants', () => {
    expect(tenantCandidates('miza')).toEqual(['miza'])
    expect(tenantCandidates('barber')).toEqual(['barber', 'miza'])
    expect(tenantCandidates(null)).toEqual(['miza'])
  })
})
