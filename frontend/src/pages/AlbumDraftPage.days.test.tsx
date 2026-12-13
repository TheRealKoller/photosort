/*
 * Entwurfsseite - Teil: Tagesstand (zugeklappte und erledigte Tage) -
 * gemeinsamer Unterbau: src/test/albumDraftPage.tsx.
 */
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { makeQueryClient } from '../test/render'
import * as albumDraftDaysApi from '../api/albumDraftDays'
import type { EventOut } from '../api/types'
import { DRAFT_EMPTY_TEXT } from '../utils/albumDraftTexts'
import { noObserver, photo, renderPage, resetAlbumDraftMocks } from '../test/albumDraftPage'

vi.mock('../api/photos')
vi.mock('../api/projects')
vi.mock('../api/ratings')
vi.mock('../api/motifs')
vi.mock('../api/persons')
vi.mock('../api/albumDraftDays')

beforeEach(() => {
  resetAlbumDraftMocks()
})

const DAY_20 = '2026-07-20'
const DAY_21 = '2026-07-21'
const DAY_22 = '2026-07-22'

const EVENT_C: EventOut = {
  id: 3,
  position: 3,
  started_at: '2026-07-22T10:00:00',
  ended_at: '2026-07-22T11:00:00',
  place: null,
  place_name: 'Nizza',
}

function draft() {
  return {
    events: [EVENT_A(), EVENT_B(), EVENT_C],
    items: [photo(1), photo(2, { event: EVENT_B() }), photo(3, { event: EVENT_C })],
  }
}

function EVENT_A(): EventOut {
  return {
    id: 1,
    position: 1,
    started_at: '2026-07-20T10:00:00',
    ended_at: '2026-07-20T11:00:00',
    place: null,
    place_name: 'Paris',
  }
}

function EVENT_B(): EventOut {
  return { ...EVENT_A(), id: 2, position: 2, place_name: 'Lyon', started_at: '2026-07-21T10:00:00' }
}

function mockDays(state: { collapsed: string[]; done: string[] }) {
  vi.mocked(albumDraftDaysApi.getAlbumDraftDays).mockResolvedValue(state)
}

function checkbox(day: string) {
  return screen.getByRole('checkbox', { name: `Tag erledigt: ${day}` })
}

function collapseButton(heading: string) {
  // Name-Matcher statt RegExp aus der Überschrift: siehe `toggle` in AlbumDraftPage.complete.
  return screen.getByRole('button', { name: (name) => name.startsWith(heading) })
}

async function page(state: { collapsed: string[]; done: string[] }) {
  mockDays(state)
  renderPage(draft(), noObserver)
  await screen.findByText(/Tage erledigt/)
}

describe('AlbumDraftPage: Tagesstand', () => {
  it('erster Besuch: alles aufgeklappt, 0 / 3, kein Haken', async () => {
    await page({ collapsed: [], done: [] })

    expect(screen.getByText('0 / 3 · Tage erledigt')).toBeInTheDocument()
    expect(screen.getAllByRole('checkbox')).toHaveLength(3)
    for (const box of screen.getAllByRole('checkbox')) {
      expect(box).not.toBeChecked()
    }
    expect(document.getElementById(`day-panel-${DAY_21}`)).not.toBeNull()
  })

  it('gemerkter Stand: genau Tag 21 zu, Tag 20 erledigt, Kopf 1 / 3', async () => {
    await page({ collapsed: [DAY_21], done: [DAY_20] })

    expect(screen.getByText('1 / 3 · Tage erledigt')).toBeInTheDocument()
    expect(collapseButton('Dienstag 21.07.2026')).toHaveAttribute('aria-expanded', 'false')
    expect(document.getElementById(`day-panel-${DAY_21}`)).toBeNull()
    expect(checkbox('Montag 20.07.2026')).toBeChecked()
    expect(collapseButton('Montag 20.07.2026')).toHaveTextContent(' · erledigt')
    expect(document.getElementById(`day-panel-${DAY_22}`)).not.toBeNull()
  })

  it('behält den gesetzten Stand beim Verlassen und Zurückkehren', async () => {
    const user = userEvent.setup()
    mockDays({ collapsed: [], done: [] })
    vi.mocked(albumDraftDaysApi.markDayDone).mockResolvedValue(undefined)
    vi.mocked(albumDraftDaysApi.setCollapsedDays).mockResolvedValue(undefined)
    const queryClient = makeQueryClient()
    const first = renderPage(draft(), noObserver, '/projects/1/album', queryClient)
    await screen.findByText('0 / 3 · Tage erledigt')

    await user.click(checkbox('Montag 20.07.2026'))
    await user.click(collapseButton('Montag 20.07.2026'))
    first.unmount()

    renderPage(draft(), noObserver, '/projects/1/album', queryClient)

    expect(await screen.findByText('1 / 3 · Tage erledigt')).toBeInTheDocument()
    expect(checkbox('Montag 20.07.2026')).toBeChecked()
    expect(collapseButton('Montag 20.07.2026')).toHaveAttribute('aria-expanded', 'false')
    expect(albumDraftDaysApi.getAlbumDraftDays).toHaveBeenCalledTimes(1)
  })

  it('zeigt während des Ladens keine Tage und danach sofort den gemerkten Zustand', async () => {
    let resolveDays: (value: { collapsed: string[]; done: string[] }) => void = () => {}
    const pending = new Promise<{ collapsed: string[]; done: string[] }>((resolve) => {
      resolveDays = resolve
    })
    vi.mocked(albumDraftDaysApi.getAlbumDraftDays).mockReturnValue(pending)
    renderPage(draft(), noObserver)

    expect(screen.queryAllByRole('checkbox')).toHaveLength(0)
    resolveDays({ collapsed: [DAY_21], done: [DAY_20] })

    await screen.findByText('1 / 3 · Tage erledigt')
    expect(collapseButton('Dienstag 21.07.2026')).toHaveAttribute('aria-expanded', 'false')
    expect(checkbox('Montag 20.07.2026')).toBeChecked()
  })

  it('Zuklappen schickt die volle Menge, lässt den Haken stehen und behält die Position', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [DAY_20] })
    vi.mocked(albumDraftDaysApi.setCollapsedDays).mockResolvedValue(undefined)

    await user.click(collapseButton('Montag 20.07.2026'))

    expect(albumDraftDaysApi.setCollapsedDays).toHaveBeenCalledWith(1, [DAY_20])
    expect(albumDraftDaysApi.markDayDone).not.toHaveBeenCalled()
    expect(albumDraftDaysApi.unmarkDayDone).not.toHaveBeenCalled()
    expect(checkbox('Montag 20.07.2026')).toBeChecked()
  })

  it('Erledigt setzen und entfernen schreibt genau den Tag und klappt nichts auf oder zu', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] })
    vi.mocked(albumDraftDaysApi.markDayDone).mockResolvedValue(undefined)
    vi.mocked(albumDraftDaysApi.unmarkDayDone).mockResolvedValue(undefined)
    const toggle = collapseButton('Montag 20.07.2026')
    expect(toggle).toHaveAttribute('aria-expanded', 'true')

    await user.click(checkbox('Montag 20.07.2026'))

    expect(albumDraftDaysApi.markDayDone).toHaveBeenCalledWith(1, DAY_20)
    expect(albumDraftDaysApi.setCollapsedDays).not.toHaveBeenCalled()
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(checkbox('Montag 20.07.2026')).toBeChecked()

    await user.click(checkbox('Montag 20.07.2026'))

    expect(albumDraftDaysApi.unmarkDayDone).toHaveBeenCalledWith(1, DAY_20)
    expect(checkbox('Montag 20.07.2026')).not.toBeChecked()
  })

  it('ist optimistisch: Haken sofort, Bedienelement bleibt bedienbar', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] })
    vi.mocked(albumDraftDaysApi.markDayDone).mockReturnValue(new Promise<void>(() => {}))

    await user.click(checkbox('Montag 20.07.2026'))

    expect(checkbox('Montag 20.07.2026')).toBeChecked()
    expect(checkbox('Montag 20.07.2026')).toBeEnabled()
  })

  it('die Sammelknöpfe senden alle dargestellten Schlüssel bzw. die leere Menge', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [DAY_20, '2026-07-30'] })
    vi.mocked(albumDraftDaysApi.setCollapsedDays).mockResolvedValue(undefined)

    await user.click(screen.getByRole('button', { name: 'Alle Tage zuklappen' }))

    expect(albumDraftDaysApi.setCollapsedDays).toHaveBeenLastCalledWith(1, [DAY_20, DAY_21, DAY_22])
    expect(screen.getByText('1 / 3 · Tage erledigt')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Alle Tage aufklappen' }))

    expect(albumDraftDaysApi.setCollapsedDays).toHaveBeenLastCalledWith(1, [])
    expect(screen.getByText('1 / 3 · Tage erledigt')).toBeInTheDocument()
  })

  it('genau ein Kästchen je Tag, außerhalb des Klapp-Knopfs, Kästchen vor Knopf, Leertaste schaltet', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] })
    vi.mocked(albumDraftDaysApi.markDayDone).mockResolvedValue(undefined)

    expect(screen.getAllByRole('checkbox')).toHaveLength(3)
    const box = checkbox('Montag 20.07.2026')
    expect(box.closest('button')).toBeNull()
    expect(within(box.closest('section')!).getAllByRole('checkbox')).toHaveLength(1)

    box.focus()
    await user.tab()
    expect(collapseButton('Montag 20.07.2026')).toHaveFocus()

    box.focus()
    await user.keyboard(' ')
    expect(albumDraftDaysApi.markDayDone).toHaveBeenCalledWith(1, DAY_20)
  })

  it('zugeklappt erledigt nennt das Wort und die Fotoanzahl', async () => {
    await page({ collapsed: [DAY_20], done: [DAY_20] })

    const toggle = collapseButton('Montag 20.07.2026')
    expect(toggle).toHaveTextContent('erledigt')
    expect(toggle).toHaveTextContent('(1 Bild)')
  })

  it('derselbe Tag mit einem Foto mehr bleibt erledigt und zeigt die neue Anzahl', async () => {
    mockDays({ collapsed: [DAY_20], done: [DAY_20] })
    renderPage(
      {
        events: [EVENT_A(), EVENT_B(), EVENT_C],
        items: [photo(1), photo(4), photo(2, { event: EVENT_B() }), photo(3, { event: EVENT_C })],
      },
      noObserver,
    )

    await screen.findByText('1 / 3 · Tage erledigt')
    expect(checkbox('Montag 20.07.2026')).toBeChecked()
    expect(collapseButton('Montag 20.07.2026')).toHaveTextContent('(2 Bilder)')
    expect(albumDraftDaysApi.getAlbumDraftDays).toHaveBeenCalledTimes(1)
  })

  it('ein Tag, den der Entwurf nicht zeigt, zählt weder als Kästchen noch im Kopf', async () => {
    await page({ collapsed: [], done: ['2026-07-30'] })

    expect(screen.queryByRole('checkbox', { name: /30\.07\.2026/ })).toBeNull()
    expect(screen.getByText('0 / 3 · Tage erledigt')).toBeInTheDocument()
  })

  it('Lesefehler: Hinweis sofort, alle Tage offen, Seite voll bedienbar', async () => {
    const user = userEvent.setup()
    vi.mocked(albumDraftDaysApi.getAlbumDraftDays).mockRejectedValue(new Error('kaputt'))
    vi.mocked(albumDraftDaysApi.markDayDone).mockResolvedValue(undefined)
    renderPage(draft(), noObserver)

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveAttribute('data-alert-variant', 'warning')
    expect(within(alert).getByText('Nicht dauerhaft gemerkt')).toBeInTheDocument()
    expect(
      within(alert).getByText('Der Tagesstand wird in dieser Sitzung nicht dauerhaft gemerkt.'),
    ).toBeInTheDocument()
    expect(screen.getByText('0 / 3 · Tage erledigt')).toBeInTheDocument()
    expect(checkbox('Montag 20.07.2026')).not.toBeChecked()
    expect(document.getElementById(`day-panel-${DAY_21}`)).not.toBeNull()

    await user.click(checkbox('Montag 20.07.2026'))

    expect(albumDraftDaysApi.markDayDone).toHaveBeenCalledWith(1, DAY_20)
    expect(checkbox('Montag 20.07.2026')).toBeChecked()
  })

  it('Schreibfehler: Haken bleibt, kein zweiter Leseaufruf, Hinweis bleibt', async () => {
    const user = userEvent.setup()
    await page({ collapsed: [], done: [] })
    vi.mocked(albumDraftDaysApi.markDayDone).mockRejectedValue(new Error('kaputt'))
    vi.mocked(albumDraftDaysApi.setCollapsedDays).mockResolvedValue(undefined)

    await user.click(checkbox('Montag 20.07.2026'))

    await screen.findByRole('alert')
    expect(checkbox('Montag 20.07.2026')).toBeChecked()
    expect(albumDraftDaysApi.getAlbumDraftDays).toHaveBeenCalledTimes(1)

    await user.click(screen.getByRole('button', { name: 'Alle Tage aufklappen' }))

    expect(screen.getByText('Nicht dauerhaft gemerkt')).toBeInTheDocument()
    expect(albumDraftDaysApi.getAlbumDraftDays).toHaveBeenCalledTimes(1)
  })

  it('alle Tage erledigt: m / m, Endauswahl bleibt offen, keine zweite Zahl in der Leiste', async () => {
    await page({ collapsed: [], done: [DAY_20, DAY_21, DAY_22] })

    expect(screen.getByText('3 / 3 · Tage erledigt')).toBeInTheDocument()
    for (const link of screen.getAllByRole('link', { name: 'Zur Endauswahl' })) {
      expect(link).toBeEnabled()
    }
    expect(document.querySelector('[data-draft-bar]')?.textContent).not.toContain('Tage erledigt')
  })

  it('ohne Tage: keine Kennzahl und kein Kästchen', async () => {
    mockDays({ collapsed: [], done: [] })
    renderPage({ events: [], items: [] }, noObserver)

    await screen.findByText(DRAFT_EMPTY_TEXT)
    expect(screen.queryByText(/Tage erledigt/)).toBeNull()
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0)
  })
})

describe('AlbumDraftPage: Markierungen bleiben bei Eingriffen stehen', () => {
  it('der Personenfilter ändert weder Haken noch Kennzahl', async () => {
    const user = userEvent.setup()
    mockDays({ collapsed: [], done: [DAY_20] })
    renderPage(draft(), noObserver)
    await screen.findByText('1 / 3 · Tage erledigt')

    const filter = screen.queryByRole('button', { name: /Personen/ })
    if (filter) {
      await user.click(filter)
    }

    expect(checkbox('Montag 20.07.2026')).toBeChecked()
    await waitFor(() => expect(screen.getByText('1 / 3 · Tage erledigt')).toBeInTheDocument())
  })
})
