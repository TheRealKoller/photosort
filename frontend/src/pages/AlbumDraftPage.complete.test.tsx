/*
 * Entwurfsseite - Teil: Tag abschließen (Haken, Zuklappen, Sprung zum nächsten offenen Tag) -
 * gemeinsamer Unterbau: src/test/albumDraftPage.tsx.
 */
import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Mock } from 'vitest'

import * as albumDraftDaysApi from '../api/albumDraftDays'
import * as personsApi from '../api/persons'
import * as projectsApi from '../api/projects'
import * as ratingsApi from '../api/ratings'
import type { EventOut, PersonOut } from '../api/types'
import type { ObserverFactory } from '../hooks/useDraftPosition'
import type { DraftInput } from '../test/albumDraftPage'
import { noObserver, photo, renderPage, resetAlbumDraftMocks } from '../test/albumDraftPage'
import { makeQueryClient } from '../test/render'

vi.mock('../api/photos')
vi.mock('../api/projects')
vi.mock('../api/ratings')
vi.mock('../api/motifs')
vi.mock('../api/persons')
vi.mock('../api/albumDraftDays')

const DAY_20 = '2026-07-20'
const DAY_21 = '2026-07-21'
const DAY_22 = '2026-07-22'
const HEAD_20 = 'Montag 20.07.2026'
const HEAD_21 = 'Dienstag 21.07.2026'
const HEAD_22 = 'Mittwoch 22.07.2026'

function event(id: number, day: string, place: string): EventOut {
  return {
    id,
    position: id,
    started_at: `${day}T10:00:00`,
    ended_at: `${day}T11:00:00`,
    place: null,
    place_name: place,
  }
}

const EVENT_A = event(1, DAY_20, 'Paris')
const EVENT_B = event(2, DAY_21, 'Lyon')
const EVENT_C = event(3, DAY_22, 'Nizza')

function threeDays(): DraftInput {
  return {
    events: [EVENT_A, EVENT_B, EVENT_C],
    items: [
      photo(1, { event: EVENT_A }),
      photo(2, { event: EVENT_B, taken_at: '2026-07-21T10:02:00' }),
      photo(3, { event: EVENT_C, taken_at: '2026-07-22T10:03:00' }),
    ],
  }
}

/*
 * Lage ohne Layout-Engine: Die Leiste haftet bei `top: 57px` und ist 100,5 px hoch (Kante 157,5).
 * Tage stehen ab 300 untereinander; ein aufgeklappter Tag ist 1000 px hoch, ein zugeklappter 60.
 * Die Oberkanten werden beim MESSEN aus dem aktuellen DOM berechnet - eine Messung vor dem Render,
 * in dem der abgeschlossene Tag zugeklappt ist, ergäbe eine andere Zahl.
 */
const BAR_TOP = 57
const BAR_HEIGHT = 100.5
const LANDING = BAR_TOP + BAR_HEIGHT
const FIRST_DAY_TOP = 300
const OPEN_DAY = 1000
const CLOSED_DAY = 60

let scrollY = 0

function setScrollY(value: number) {
  scrollY = value
  Object.defineProperty(window, 'scrollY', { value, configurable: true, writable: true })
}

function documentTop(element: Element): number {
  let top = FIRST_DAY_TOP
  for (const day of document.querySelectorAll('[data-draft-day]')) {
    if (day === element) {
      return top
    }
    top += day.querySelector('[id^="day-panel-"]') === null ? CLOSED_DAY : OPEN_DAY
  }
  return top
}

function rect(top: number, height: number): DOMRect {
  return { top, height, bottom: top + height, left: 0, right: 0, width: 0, x: 0, y: top } as DOMRect
}

function stubLayout() {
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (
    this: HTMLElement,
  ) {
    if (this.hasAttribute('data-draft-bar')) {
      return rect(BAR_TOP, BAR_HEIGHT)
    }
    if (this.hasAttribute('data-draft-day') || this.hasAttribute('data-draft-closing')) {
      return rect(documentTop(this) - scrollY, 60)
    }
    const day = this.closest('[data-draft-day]')
    if (day !== null) {
      return rect(documentTop(day) - scrollY + 60, 400)
    }
    return rect(0, 0)
  })
  const original = window.getComputedStyle.bind(window)
  vi.spyOn(window, 'getComputedStyle').mockImplementation((element, pseudo) => {
    const style = original(element, pseudo)
    if (element instanceof HTMLElement && element.hasAttribute('data-draft-bar')) {
      return { ...style, top: `${BAR_TOP}px` } as CSSStyleDeclaration
    }
    return style
  })
}

let scrollTo: Mock

beforeEach(() => {
  resetAlbumDraftMocks()
  setScrollY(0)
  stubLayout()
  scrollTo = vi.fn()
  window.scrollTo = scrollTo as unknown as typeof window.scrollTo
  vi.mocked(albumDraftDaysApi.markDayDone).mockResolvedValue(undefined)
  vi.mocked(albumDraftDaysApi.unmarkDayDone).mockResolvedValue(undefined)
  vi.mocked(albumDraftDaysApi.setCollapsedDays).mockResolvedValue(undefined)
})

afterEach(() => {
  vi.restoreAllMocks()
  setScrollY(0)
})

function mockDays(state: { collapsed: string[]; done: string[] }) {
  vi.mocked(albumDraftDaysApi.getAlbumDraftDays).mockResolvedValue(state)
}

async function page(
  state: { collapsed: string[]; done: string[] },
  draft: DraftInput = threeDays(),
  observer: ObserverFactory = noObserver,
) {
  mockDays(state)
  const view = renderPage(draft, observer)
  await screen.findByText(/Tage erledigt/)
  return view
}

function bar(): HTMLElement {
  return document.querySelector<HTMLElement>('[data-draft-bar]')!
}

function daySection(dayKey: string): HTMLElement {
  return document.querySelector<HTMLElement>(`[data-draft-day="${dayKey}"]`)!
}

const COMPLETE_NAME = /^(Tag abschließen|Erledigt zurücknehmen): /

function barButton(): HTMLElement {
  return within(bar()).getByRole('button', { name: COMPLETE_NAME })
}

function tailButton(dayKey: string): HTMLElement {
  return within(daySection(dayKey)).getByRole('button', { name: COMPLETE_NAME })
}

function toggle(heading: string): HTMLElement {
  // Name-Matcher statt RegExp aus der Überschrift: Eingabetext mit Regex-Metazeichen bliebe sonst
  // entweder falsch maskiert oder träfe etwas anderes als gemeint.
  return screen.getByRole('button', { name: (name) => name.startsWith(heading) })
}

function checkbox(heading: string): HTMLElement {
  return screen.getByRole('checkbox', { name: `Tag erledigt: ${heading}` })
}

function drivableObserver(): { factory: ObserverFactory; report: () => void } {
  let callback: () => void = () => {}
  return {
    factory: (cb) => {
      callback = cb
      return { observe: () => {}, disconnect: () => {} }
    },
    report: () => act(() => callback()),
  }
}

describe('AlbumDraftPage: Tag abschließen - Stellen und Bezug', () => {
  it('steht genau einmal in der Leiste und einmal am Ende jedes aufgeklappten Tages', async () => {
    await page({ collapsed: [DAY_21], done: [] })

    expect(within(bar()).getAllByRole('button', { name: COMPLETE_NAME })).toHaveLength(1)
    expect(barButton()).toHaveAccessibleName(`Tag abschließen: ${HEAD_20}`)
    expect(barButton()).toHaveTextContent(`Tag abschließen: ${HEAD_20}`)
    expect(tailButton(DAY_20)).toHaveAccessibleName(`Tag abschließen: ${HEAD_20}`)
    expect(tailButton(DAY_22)).toHaveAccessibleName(`Tag abschließen: ${HEAD_22}`)
    expect(within(daySection(DAY_21)).queryByRole('button', { name: COMPLETE_NAME })).toBeNull()
    // Am Tagesende: nach dem letzten Eventabschnitt, im Panel.
    const panel = document.getElementById(`day-panel-${DAY_20}`)!
    expect(panel.lastElementChild).toContainElement(tailButton(DAY_20))
    expect(barButton().tagName).toBe('BUTTON')
    expect(barButton()).toHaveAttribute('type', 'button')
  })

  it('in der Leiste bezieht es sich auf den Tag, den „Tag d von T" nennt', async () => {
    const observer = drivableObserver()
    await page({ collapsed: [], done: [] }, threeDays(), observer.factory)

    setScrollY(1200)
    observer.report()

    expect(within(bar()).getByText('Tag 2 von 3')).toBeInTheDocument()
    expect(barButton()).toHaveAccessibleName(`Tag abschließen: ${HEAD_21}`)
  })

  it('ein erledigter Tag nennt das Zurücknehmen an beiden Stellen', async () => {
    await page({ collapsed: [], done: [DAY_20] })

    expect(barButton()).toHaveAccessibleName(`Erledigt zurücknehmen: ${HEAD_20}`)
    expect(tailButton(DAY_20)).toHaveAccessibleName(`Erledigt zurücknehmen: ${HEAD_20}`)
  })

  it('die Leiste trägt Tag und Event in eigenen Zeilen, Tab geht von „Zur Endauswahl" zum Element', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] })

    expect(within(bar()).getByText('Tag 1 von 3')).toBeInTheDocument()
    expect(within(bar()).getByText('Event 1 von 3')).toBeInTheDocument()
    within(bar()).getByRole('link', { name: 'Zur Endauswahl' }).focus()
    await user.tab()
    expect(barButton()).toHaveFocus()
  })
})

describe('AlbumDraftPage: Tag abschließen - ein Handgriff', () => {
  it('setzt Haken und Zuklappen im selben Bild, noch bevor eine Schreibanfrage antwortet', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] })
    vi.mocked(albumDraftDaysApi.markDayDone).mockReturnValue(new Promise<void>(() => {}))
    vi.mocked(albumDraftDaysApi.setCollapsedDays).mockReturnValue(new Promise<void>(() => {}))

    await user.click(tailButton(DAY_20))

    expect(checkbox(HEAD_20)).toBeChecked()
    expect(toggle(HEAD_20)).toHaveTextContent('· erledigt')
    expect(screen.getByText('1 / 3 · Tage erledigt')).toBeInTheDocument()
    expect(toggle(HEAD_20)).toHaveAttribute('aria-expanded', 'false')
    // Der Klapp-Zustand der anderen Tage bleibt.
    expect(toggle(HEAD_21)).toHaveAttribute('aria-expanded', 'true')
    expect(toggle(HEAD_22)).toHaveAttribute('aria-expanded', 'true')
  })

  it('schreibt zuerst die Markierung, danach die ganze Zuklappmenge (alt ∪ Tag)', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [DAY_22], done: [] })

    await user.click(barButton())

    await waitFor(() => expect(albumDraftDaysApi.setCollapsedDays).toHaveBeenCalledTimes(1))
    expect(albumDraftDaysApi.markDayDone).toHaveBeenCalledWith(1, DAY_20)
    expect(albumDraftDaysApi.setCollapsedDays).toHaveBeenCalledWith(1, [DAY_22, DAY_20])
    expect(vi.mocked(albumDraftDaysApi.markDayDone).mock.invocationCallOrder[0]).toBeLessThan(
      vi.mocked(albumDraftDaysApi.setCollapsedDays).mock.invocationCallOrder[0],
    )
    expect(albumDraftDaysApi.unmarkDayDone).not.toHaveBeenCalled()
  })

  it('ein schon zugeklappter Bezugstag bekommt keinen Zuklapp-Schreibvorgang', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [DAY_20], done: [] })

    await user.click(barButton())

    await waitFor(() => expect(albumDraftDaysApi.markDayDone).toHaveBeenCalledWith(1, DAY_20))
    expect(albumDraftDaysApi.setCollapsedDays).not.toHaveBeenCalled()
    expect(checkbox(HEAD_20)).toBeChecked()
    expect(toggle(HEAD_20)).toHaveAttribute('aria-expanded', 'false')
  })

  it('ein Doppelklick wirkt als ein Handgriff', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] })

    await user.dblClick(barButton())

    await waitFor(() => expect(albumDraftDaysApi.setCollapsedDays).toHaveBeenCalledTimes(1))
    expect(albumDraftDaysApi.markDayDone).toHaveBeenCalledTimes(1)
    expect(albumDraftDaysApi.markDayDone).toHaveBeenCalledWith(1, DAY_20)
    expect(checkbox(HEAD_21)).not.toBeChecked()
  })
})

describe('AlbumDraftPage: Tag abschließen - Sprung und Fokus', () => {
  it('vorwärts: Kopf des nächsten Tages unter die Leiste, Fokus auf seinen Klapp-Knopf', async () => {
    const user = userEvent.setup()
    const focus = vi.spyOn(HTMLElement.prototype, 'focus')
    await page({ collapsed: [], done: [] })

    await user.click(tailButton(DAY_20))

    // Tag 20 ist zugeklappt (60 px): Tag 21 steht bei 300 + 60.
    expect(scrollTo).toHaveBeenCalledTimes(1)
    expect(scrollTo).toHaveBeenCalledWith({
      top: Math.ceil(0 + FIRST_DAY_TOP + CLOSED_DAY - LANDING),
      left: window.scrollX,
    })
    expect(toggle(HEAD_21)).toHaveFocus()
    expect(document.activeElement).not.toBe(document.body)
    expect(focus).toHaveBeenLastCalledWith({ preventScroll: true })
    expect(within(bar()).getByText('Tag 2 von 3')).toBeInTheDocument()
    expect(within(bar()).getByText('Event 2 von 3')).toBeInTheDocument()
    expect(barButton()).toHaveAccessibleName(`Tag abschließen: ${HEAD_21}`)
  })

  it('überspringt erledigte Tage; ein zugeklappter offener Tag ist Ziel und bleibt zugeklappt', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [DAY_22], done: [DAY_21] })

    await user.click(tailButton(DAY_20))

    expect(scrollTo).toHaveBeenCalledWith({
      top: Math.ceil(FIRST_DAY_TOP + CLOSED_DAY + OPEN_DAY - LANDING),
      left: window.scrollX,
    })
    expect(toggle(HEAD_22)).toHaveFocus()
    expect(toggle(HEAD_22)).toHaveAttribute('aria-expanded', 'false')
    expect(within(bar()).getByText('Tag 3 von 3')).toBeInTheDocument()
  })

  it('unten nichts offen: Sprung nach oben zum ersten offenen Tag (negatives Delta)', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [DAY_20] })
    setScrollY(2000)

    await user.click(tailButton(DAY_22))

    // Tag 20 (erledigt) übersprungen: erster offener von oben ist Tag 21 bei 300 + 1000.
    const target = Math.ceil(2000 + (FIRST_DAY_TOP + OPEN_DAY - 2000) - LANDING)
    expect(target).toBeLessThan(2000)
    expect(scrollTo).toHaveBeenCalledWith({ top: target, left: window.scrollX })
    expect(toggle(HEAD_21)).toHaveFocus()
    expect(within(bar()).getByText('Tag 2 von 3')).toBeInTheDocument()
  })

  it('kein Tag mehr offen: Sprung zum Abschlussbereich, Fokus auf seine Überschrift', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [DAY_20, DAY_21] })

    await user.click(tailButton(DAY_22))

    expect(screen.getByText('3 / 3 · Tage erledigt')).toBeInTheDocument()
    expect(scrollTo).toHaveBeenCalledWith({
      top: Math.ceil(FIRST_DAY_TOP + 2 * OPEN_DAY + CLOSED_DAY - LANDING),
      left: window.scrollX,
    })
    const heading = screen.getByRole('heading', { name: 'Stand des Entwurfs' })
    expect(heading).toHaveFocus()
    // Die Seite bleibt: kein Bewertungs- oder Projekt-Schreibvorgang, beide Wege weiter da.
    for (const write of [
      ratingsApi.setRating,
      ratingsApi.deleteRating,
      ratingsApi.setFavorite,
      projectsApi.setSelectionTarget,
      projectsApi.confirmAusschussGate,
      projectsApi.putModelChoice,
    ]) {
      expect(write).not.toHaveBeenCalled()
    }
    const links = screen.getAllByRole('link', { name: 'Zur Endauswahl' })
    expect(links).toHaveLength(2)
    for (const link of links) {
      expect(link).toHaveAttribute('href', '/projects/1/selection')
    }
    expect(screen.queryByText('Endauswahl-Seite')).toBeNull()
  })

  it('ein Entwurf mit nur einem Tag springt immer zum Abschlussbereich', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] }, { events: [EVENT_A], items: [photo(1)] })

    await user.click(barButton())

    expect(scrollTo).toHaveBeenCalledWith({
      top: Math.ceil(FIRST_DAY_TOP + CLOSED_DAY - LANDING),
      left: window.scrollX,
    })
    expect(screen.getByRole('heading', { name: 'Stand des Entwurfs' })).toHaveFocus()
  })

  it('mit der Tastatur: Enter und Leertaste lösen aus, ein zweites Enter schließt nichts ab', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] })

    barButton().focus()
    await user.keyboard('{Enter}')

    expect(toggle(HEAD_21)).toHaveFocus()
    await waitFor(() => expect(albumDraftDaysApi.setCollapsedDays).toHaveBeenCalledTimes(1))

    await user.keyboard('{Enter}')

    expect(toggle(HEAD_21)).toHaveAttribute('aria-expanded', 'false')
    expect(albumDraftDaysApi.markDayDone).toHaveBeenCalledTimes(1)
    expect(checkbox(HEAD_21)).not.toBeChecked()

    // Das Zuklappen hat das Layout gewechselt: Die Leiste folgt wieder der Lage (Tag 1, erledigt).
    expect(barButton()).toHaveAccessibleName(`Erledigt zurücknehmen: ${HEAD_20}`)
    barButton().focus()
    await user.keyboard(' ')

    await waitFor(() => expect(albumDraftDaysApi.unmarkDayDone).toHaveBeenCalledWith(1, DAY_20))
  })
})

describe('AlbumDraftPage: Tag abschließen - gehaltene Position', () => {
  it('die Leiste nennt den Zieltag, bis gescrollt wird oder das Layout wechselt', async () => {
    const user = userEvent.setup()
    const observer = drivableObserver()
    await page({ collapsed: [], done: [] }, threeDays(), observer.factory)

    await user.click(barButton())
    // jsdom scrollt nicht: Die Lage ergäbe weiter Tag 1.
    observer.report()

    expect(within(bar()).getByText('Tag 2 von 3')).toBeInTheDocument()
    expect(barButton()).toHaveAccessibleName(`Tag abschließen: ${HEAD_21}`)

    setScrollY(2)
    fireEvent.scroll(window)

    expect(within(bar()).getByText('Tag 1 von 3')).toBeInTheDocument()
  })

  it('ein Layoutwechsel verwirft die gehaltene Position', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] })

    await user.click(barButton())
    expect(within(bar()).getByText('Tag 2 von 3')).toBeInTheDocument()

    await user.click(toggle(HEAD_22))

    expect(within(bar()).getByText('Tag 1 von 3')).toBeInTheDocument()
  })
})

describe('AlbumDraftPage: Tag abschließen - Zurücknehmen', () => {
  it.each([
    { where: 'Leiste', button: () => barButton() },
    { where: 'Tagesende', button: () => tailButton(DAY_20) },
  ])('an der Stelle $where nimmt es nur die Markierung zurück', async ({ button }) => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [DAY_20] })
    const control = button()

    await user.click(control)

    await waitFor(() => expect(albumDraftDaysApi.unmarkDayDone).toHaveBeenCalledWith(1, DAY_20))
    expect(albumDraftDaysApi.markDayDone).not.toHaveBeenCalled()
    expect(albumDraftDaysApi.setCollapsedDays).not.toHaveBeenCalled()
    expect(scrollTo).not.toHaveBeenCalled()
    expect(control).toHaveFocus()
    expect(control).toHaveAccessibleName(`Tag abschließen: ${HEAD_20}`)
    expect(toggle(HEAD_20)).toHaveAttribute('aria-expanded', 'true')
    expect(checkbox(HEAD_20)).not.toBeChecked()
  })
})

describe('AlbumDraftPage: Tag abschließen - Fehlerfälle', () => {
  it('Lesefehler: wirkt in der Sitzung, Hinweis steht, kein zweites Lesen', async () => {
    const user = userEvent.setup()
    vi.mocked(albumDraftDaysApi.getAlbumDraftDays).mockRejectedValue(new Error('kaputt'))
    renderPage(threeDays(), noObserver)
    await screen.findByText('Nicht dauerhaft gemerkt')

    await user.click(tailButton(DAY_20))

    expect(checkbox(HEAD_20)).toBeChecked()
    expect(toggle(HEAD_20)).toHaveAttribute('aria-expanded', 'false')
    expect(scrollTo).toHaveBeenCalledTimes(1)
    expect(screen.getByText('Nicht dauerhaft gemerkt')).toBeInTheDocument()
    expect(albumDraftDaysApi.getAlbumDraftDays).toHaveBeenCalledTimes(1)
  })

  it.each([
    { name: 'Markierung', fail: () => vi.mocked(albumDraftDaysApi.markDayDone) },
    { name: 'Zuklappmenge', fail: () => vi.mocked(albumDraftDaysApi.setCollapsedDays) },
  ])('Schreibfehler der $name: Hinweis, nichts zurückgesetzt, Sprung', async ({ fail }) => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] })
    fail().mockRejectedValue(new Error('kaputt'))

    await user.click(tailButton(DAY_20))

    expect(await screen.findByText('Nicht dauerhaft gemerkt')).toBeInTheDocument()
    expect(checkbox(HEAD_20)).toBeChecked()
    expect(toggle(HEAD_20)).toHaveAttribute('aria-expanded', 'false')
    expect(scrollTo).toHaveBeenCalledTimes(1)
    expect(toggle(HEAD_21)).toHaveFocus()
    expect(albumDraftDaysApi.getAlbumDraftDays).toHaveBeenCalledTimes(1)
  })
})

describe('AlbumDraftPage: Tag abschließen - gemerkt und Entkopplung', () => {
  it('ist nach erneutem Öffnen zugeklappt und markiert; „Alle aufklappen" lässt den Haken', async () => {
    const user = userEvent.setup()
    mockDays({ collapsed: [], done: [] })
    const queryClient = makeQueryClient()
    const first = renderPage(threeDays(), noObserver, '/projects/1/album', queryClient)
    await screen.findByText('0 / 3 · Tage erledigt')

    await user.click(tailButton(DAY_20))
    await waitFor(() => expect(albumDraftDaysApi.setCollapsedDays).toHaveBeenCalledTimes(1))
    first.unmount()

    renderPage(threeDays(), noObserver, '/projects/1/album', queryClient)

    expect(await screen.findByText('1 / 3 · Tage erledigt')).toBeInTheDocument()
    expect(checkbox(HEAD_20)).toBeChecked()
    expect(toggle(HEAD_20)).toHaveAttribute('aria-expanded', 'false')

    await user.click(screen.getByRole('button', { name: 'Alle Tage aufklappen' }))

    expect(document.getElementById(`day-panel-${DAY_20}`)).not.toBeNull()
    expect(checkbox(HEAD_20)).toBeChecked()
    expect(screen.getByText('1 / 3 · Tage erledigt')).toBeInTheDocument()
    await waitFor(() => expect(albumDraftDaysApi.setCollapsedDays).toHaveBeenLastCalledWith(1, []))
    expect(albumDraftDaysApi.unmarkDayDone).not.toHaveBeenCalled()
  })

  it('schreibt nur über die Tagesstand-Wege des Projekts, nichts in den Browserspeicher', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] })
    const setItem = vi.spyOn(Storage.prototype, 'setItem')

    await user.click(barButton())

    await waitFor(() =>
      expect(albumDraftDaysApi.setCollapsedDays).toHaveBeenCalledWith(1, [DAY_20]),
    )
    expect(albumDraftDaysApi.markDayDone).toHaveBeenCalledWith(1, DAY_20)
    expect(setItem).not.toHaveBeenCalled()
  })

  it('zeigt keinen Rückgängig-Hinweis und keine neue Live-Region', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] })
    const statusBefore = screen.queryAllByRole('status').length

    await user.click(barButton())

    expect(screen.queryByRole('button', { name: 'Rückgängig' })).toBeNull()
    expect(screen.queryAllByRole('status')).toHaveLength(statusBefore)
  })
})

describe('AlbumDraftPage: Tag abschließen - unabhängig von sichtbaren Fotos', () => {
  it('wirkt an einem Tag ohne Album-Foto', async () => {
    const user = userEvent.setup()
    await page(
      { collapsed: [], done: [] },
      {
        events: [EVENT_A, EVENT_B, EVENT_C],
        items: [photo(1, { event: EVENT_A }), photo(3, { event: EVENT_C })],
      },
    )

    await user.click(tailButton(DAY_21))

    expect(checkbox(HEAD_21)).toBeChecked()
    expect(toggle(HEAD_21)).toHaveAttribute('aria-expanded', 'false')
    expect(toggle(HEAD_22)).toHaveFocus()
  })

  it('wirkt an einem Tag, dessen Fotos der Personenfilter alle ausblendet', async () => {
    const user = userEvent.setup()
    const anna: PersonOut = { id: 1, name: 'Anna', reference_count: 2, consider_in_album: false }
    vi.mocked(personsApi.listPersons).mockResolvedValue([anna])
    mockDays({ collapsed: [], done: [] })
    renderPage(
      {
        events: [EVENT_A, EVENT_B, EVENT_C],
        items: [
          photo(1, {
            event: EVENT_A,
            persons: [{ person_id: 1, origin: 'recognized', face: null }],
          }),
          photo(2, { event: EVENT_B, taken_at: '2026-07-21T10:02:00' }),
          photo(3, { event: EVENT_C, taken_at: '2026-07-22T10:03:00' }),
        ],
      },
      noObserver,
      '/projects/1/album?person=1',
    )
    await screen.findByText('1 von 3 Fotos des Entwurfs sichtbar.')
    expect(within(daySection(DAY_21)).queryByRole('button', { name: /^Streichen: / })).toBeNull()

    await user.click(tailButton(DAY_21))

    expect(checkbox(HEAD_21)).toBeChecked()
    expect(toggle(HEAD_21)).toHaveAttribute('aria-expanded', 'false')
    expect(toggle(HEAD_22)).toHaveFocus()
  })
})
