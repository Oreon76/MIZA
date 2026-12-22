import { describe, expect, it } from 'vitest'

import { formatMasterRating, formatPriceMinor, masterReviewsLabel } from './format'

describe('master ratings', () => {
  it('formats rating and Russian review count', () => {
    expect(formatMasterRating(5, 26)).toBe('★ 5.0 · 26 отзывов')
    expect(formatMasterRating(5, 42)).toBe('★ 5.0 · 42 отзыва')
    expect(formatMasterRating(5, 7)).toBe('★ 5.0 · 7 отзывов')
  })

  it('formats minimum service price with a prefix', () => {
    expect(formatPriceMinor(500_000, 'RUB', true)).toBe('от 5000\u00a0₽')
    expect(formatPriceMinor(130_000, 'RUB')).toBe('1300\u00a0₽')
  })

  it('never shows a rating without reviews', () => {
    expect(formatMasterRating(5, 0)).toBeNull()
    expect(formatMasterRating(null, 0)).toBeNull()
    expect(masterReviewsLabel(5, 0)).toBe('Нет отзывов')
    expect(masterReviewsLabel(null, 0)).toBe('Нет отзывов')
  })
})
