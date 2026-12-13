import { describe, expect, it } from 'vitest'

import {
  barLanding,
  currentSectionPosition,
  heldPositionValid,
  jumpScrollTop,
} from './draftPosition'

/*
 * Als aktuell gilt der Abschnitt, dessen Oberkante zuletzt unter die Kopfleiste gelaufen ist (ihre
 * Unterkante liegt hier bei 100). Abschnitte stehen in Dokumentreihenfolge; ein zugeklappter Tag
 * ist EIN Abschnitt mit der Position seines ersten Events.
 */
const EDGE = 100

describe('currentSectionPosition', () => {
  it.each([
    {
      name: 'vor dem ersten Abschnitt gilt Event 1',
      sections: [
        { position: 1, top: 300 },
        { position: 2, top: 900 },
      ],
      expected: 1,
    },
    {
      name: 'an der Kante gilt der Abschnitt schon',
      sections: [
        { position: 1, top: -400 },
        { position: 2, top: EDGE },
      ],
      expected: 2,
    },
    {
      name: 'einen Pixel darunter noch der vorige',
      sections: [
        { position: 1, top: -400 },
        { position: 2, top: EDGE + 1 },
      ],
      expected: 1,
    },
    {
      name: 'weit gescrollt: der letzte, der darunter lief',
      sections: [
        { position: 1, top: -2000 },
        { position: 2, top: -900 },
        { position: 3, top: 40 },
        { position: 4, top: 600 },
      ],
      expected: 3,
    },
    {
      name: 'zurueckgescrollt: dieselbe Regel, keine Erinnerung an den Weg',
      sections: [
        { position: 1, top: -50 },
        { position: 2, top: 700 },
        { position: 3, top: 1500 },
      ],
      expected: 1,
    },
    {
      name: 'zugeklappter Tag zaehlt mit der Position seines ersten Events',
      sections: [
        { position: 1, top: -300 },
        { position: 2, top: -200 },
        { position: 5, top: 20 },
        { position: 6, top: 80 },
      ],
      expected: 6,
    },
    {
      name: 'ein leeres Event ist ein Abschnitt wie jeder andere',
      sections: [
        { position: 1, top: -600 },
        { position: 2, top: 60 },
        { position: 3, top: 140 },
      ],
      expected: 2,
    },
    {
      name: 'ein vom Filter geleertes Event steht weiter und zaehlt mit',
      sections: [
        { position: 1, top: -80 },
        { position: 2, top: 10 },
        { position: 3, top: 400 },
      ],
      expected: 2,
    },
    {
      // Ein Sprung (Fokus-Scroll, `scrollIntoView`) setzt den Abschnitt an seinen `scroll-margin`,
      // und der kann einige Pixel unter der Leiste enden. Dort gilt der Abschnitt als aktuell.
      name: 'ein angesprungener Abschnitt mit Bruchteilen neben seinem Landeplatz gilt',
      sections: [
        { position: 1, top: -400, landing: EDGE + 5 },
        { position: 2, top: EDGE + 5.4, landing: EDGE + 5 },
      ],
      expected: 2,
    },
    {
      name: 'zwei Pixel unter seinem Landeplatz noch der vorige',
      sections: [
        { position: 1, top: -400, landing: EDGE + 5 },
        { position: 2, top: EDGE + 7, landing: EDGE + 5 },
      ],
      expected: 1,
    },
    {
      name: 'ein Landeplatz ueber der Leiste verschiebt die Kante nicht nach oben',
      sections: [
        { position: 1, top: -400, landing: 40 },
        { position: 2, top: EDGE, landing: 40 },
      ],
      expected: 2,
    },
    {
      name: 'ein Tageskopf an der Kante, sein erstes Event darunter: die Position des ersten Events',
      sections: [
        { position: 1, top: -400 },
        { position: 2, top: EDGE },
        { position: 2, top: EDGE + 60 },
        { position: 3, top: EDGE + 600 },
      ],
      expected: 2,
    },
  ])('$name', ({ sections, expected }) => {
    expect(currentSectionPosition(sections, EDGE)).toBe(expected)
  })

  it('falls back to event 1 without any section', () => {
    expect(currentSectionPosition([], EDGE)).toBe(1)
  })
})

describe('barLanding', () => {
  it.each([
    { top: '0px', height: 96.5, expected: 96.5 },
    { top: '57px', height: 132.25, expected: 189.25 },
  ])('top $top + Höhe $height = $expected', ({ top, height, expected }) => {
    expect(barLanding(top, height)).toBe(expected)
  })
})

describe('jumpScrollTop', () => {
  it.each([
    {
      name: 'Bruchteil wird aufgerundet, nicht gerundet',
      scrollY: 0,
      top: 500.4,
      landing: 100,
      expected: 401,
    },
    { name: 'ganzzahlig unverändert', scrollY: 200, top: 700, landing: 150, expected: 750 },
    {
      name: 'Sprung nach oben: negatives Delta',
      scrollY: 3000,
      top: -1200,
      landing: 150,
      expected: 1650,
    },
  ])('$name', ({ scrollY, top, landing, expected }) => {
    expect(jumpScrollTop(scrollY, top, landing)).toBe(expected)
  })

  it.each([
    { scrollY: 0, targetTop: 812.7 },
    { scrollY: 1234.5, targetTop: -640.3 },
    { scrollY: 80, targetTop: 300 },
  ])(
    'die neue Oberkante erkennt currentSectionPosition ohne neue Toleranz (scrollY $scrollY, top $targetTop)',
    ({ scrollY, targetTop }) => {
      const landing = 132.25
      const delta = jumpScrollTop(scrollY, targetTop, landing) - scrollY
      const sections = [
        { position: 1, top: targetTop - 900 },
        { position: 4, top: targetTop },
        { position: 5, top: targetTop + 400 },
      ].map((section) => ({ ...section, top: section.top - delta }))

      expect(sections[1].top).toBeLessThanOrEqual(landing)
      expect(sections[1].top).toBeGreaterThan(landing - 1)
      expect(currentSectionPosition(sections, landing)).toBe(4)
    },
  )
})

describe('heldPositionValid', () => {
  const held = { scrollY: 500, layoutKey: 'a|b' }

  it.each([
    { name: 'gleiches scrollY gilt', scrollY: 500, layoutKey: 'a|b', expected: true },
    { name: 'ein Pixel mehr gilt', scrollY: 501, layoutKey: 'a|b', expected: true },
    { name: 'ein Pixel weniger gilt', scrollY: 499, layoutKey: 'a|b', expected: true },
    {
      name: 'mehr als ein Pixel nach unten fällt',
      scrollY: 501.5,
      layoutKey: 'a|b',
      expected: false,
    },
    { name: 'mehr als ein Pixel nach oben fällt', scrollY: 498, layoutKey: 'a|b', expected: false },
    { name: 'anderer layoutKey fällt', scrollY: 500, layoutKey: 'a|b,c', expected: false },
  ])('$name', ({ scrollY, layoutKey, expected }) => {
    expect(heldPositionValid(held, scrollY, layoutKey)).toBe(expected)
  })
})
