import { describe, expect, it } from 'vitest'

import type { PhotoOut } from '../api/types'
import { carriesPersons, filterByPersons, parsePersonIds, withPersonIds } from './personFilter'
import { makePhoto } from '../test/fixtures'

function params(...values: string[]): URLSearchParams {
  const result = new URLSearchParams()
  for (const value of values) {
    result.append('person', value)
  }
  return result
}

function photo(id: number, persons: number[]): PhotoOut {
  return makePhoto({
    id,
    persons: persons.map((personId) => ({
      person_id: personId,
      origin: 'recognized' as const,
      face: null,
    })),
  })
}

describe('parsePersonIds', () => {
  it('liest einmal, zweimal und dedupliziert', () => {
    expect(parsePersonIds(params('3'))).toEqual([3])
    expect(parsePersonIds(params('3', '5'))).toEqual([3, 5])
    expect(parsePersonIds(params('3', '3'))).toEqual([3])
  })

  it('verwirft nicht Numerisches und 0, liest beliebig viele Werte', () => {
    expect(parsePersonIds(params('anna', '0', '-1', '1.5'))).toEqual([])
    expect(parsePersonIds(params('1', '2', '3'))).toEqual([1, 2, 3])
  })

  it('deckelt nach Deduplizierung bei 100 Werten und verwirft zu große Ids', () => {
    const many = Array.from({ length: 101 }, (_, index) => String(index + 1))
    expect(parsePersonIds(params(...many))).toEqual(many.slice(0, 100).map(Number))
    expect(parsePersonIds(params('5', '5', ...many)).length).toBe(100)
    expect(parsePersonIds(params('1000000001', '4'))).toEqual([4])
    for (const count of [150, 500]) {
      const link = Array.from({ length: count }, (_, index) => String(count - index))
      expect(parsePersonIds(params(...link))).toEqual(link.slice(0, 100).map(Number))
    }
  })

  it('schreibt die Auswahl zurück und entfernt sie bei leerer Auswahl', () => {
    const base = new URLSearchParams('rating=album_worthy&person=9')
    expect(withPersonIds(base, [1, 2]).toString()).toBe('rating=album_worthy&person=1&person=2')
    expect(withPersonIds(base, []).toString()).toBe('rating=album_worthy')
  })
})

describe('filterByPersons', () => {
  const photos = [photo(1, [7]), photo(2, [7, 8]), photo(3, [8]), photo(4, [])]

  it('filtert einzeln und bei beiden als UND', () => {
    expect(filterByPersons(photos, [7]).map((entry) => entry.id)).toEqual([1, 2])
    expect(filterByPersons(photos, [7, 8]).map((entry) => entry.id)).toEqual([2])
  })

  it('ein von Hand entfernter Name fehlt in persons und zählt nicht', () => {
    expect(carriesPersons(photo(5, []), [7])).toBe(false)
  })

  it('ein -> aus stellt alle Fotos wieder her', () => {
    expect(filterByPersons(filterByPersons(photos, [7]), [])).toHaveLength(2)
    expect(filterByPersons(photos, [])).toEqual(photos)
  })
})
