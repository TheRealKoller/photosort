import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes, useLocation, useNavigate } from 'react-router'
import type { Location, NavigateFunction } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../api/client'
import * as motifsApi from '../api/motifs'
import * as personsApi from '../api/persons'
import * as photosApi from '../api/photos'
import type { PersonOut, PhotoListOut, PhotoOut, UnnamedFacesPageOut } from '../api/types'
import { PERSONS_QUERY_KEY } from '../hooks/usePersons'
import { MOTIF_SET } from '../test/motifSetFixture'
import { ProjectPersonsPage } from './ProjectPersonsPage'
import { makeQueryClient, withProviders } from '../test/render'
import { makePhoto } from '../test/fixtures'
import { installIntersectionObserver } from '../test/observers'

vi.mock('../api/persons')
vi.mock('../api/photos')
vi.mock('../api/motifs')

const ANNA: PersonOut = { id: 7, name: 'Anna', reference_count: 1, consider_in_album: false }
const BEN: PersonOut = { id: 8, name: 'Ben', reference_count: 1, consider_in_album: false }
const CROP = btoa('\xff\xd8\xff\xe0einfarbig')

function photo(id: number, personIds: number[]): PhotoOut {
  return makePhoto({
    id,
    relative_path: `reise/p${id}.jpg`,
    taken_at: '2024-07-20T10:00:00',
    taken_at_original: '2024-07-20T10:00:00',
    aspect_ratio: 1.5,
    persons: personIds.map((personId) => ({
      person_id: personId,
      origin: 'recognized',
      face: null,
    })),
    event: null,
    motif_assessment: null,
    motifs: [],
    album_suitability: null,
  })
}
/** Je Person die Fotos, die ihren Namen tragen - der Stub filtert wie die Personeneinschränkung. */
function photosFor(byPerson: Record<number, PhotoOut[]>) {
  vi.mocked(photosApi.listPhotos).mockImplementation(async (_projectId, params = {}) => {
    const items = byPerson[params.personIds?.[0] ?? -1] ?? []
    return { items, total: items.length } as unknown as PhotoListOut
  })
}

function unnamedPage(faces: [number, number][]): UnnamedFacesPageOut {
  return {
    faces: faces.map(([photoId, index]) => ({
      photo_id: photoId,
      face_index: index,
      crop_jpeg: CROP,
    })),
    not_ready_photo_ids: [],
    next_after_id: null,
    photos_done: 5,
    photos_total: 5,
  }
}

/** Verlaufssonde: Vor der Seite liegt eine Stub-Route, ein Zurück von der Seite landet dort. */
const probe: { location?: Location; navigate?: NavigateFunction } = {}

function Probe() {
  probe.location = useLocation()
  probe.navigate = useNavigate()
  return null
}

function renderPage() {
  const queryClient = makeQueryClient()
  render(
    withProviders(
      <>
        <Routes>
          <Route path="/stub" element={<p>Stub</p>} />
          <Route path="/projects/:projectId/persons" element={<ProjectPersonsPage />} />
        </Routes>
        <Probe />
      </>,
      { queryClient, initialEntries: ['/stub', '/projects/3/persons'], initialIndex: 1 },
    ),
  )
  return { queryClient }
}

function groupSelect(): HTMLSelectElement {
  return screen.getByRole('combobox', { name: 'Zu Gruppe springen' })
}

function groupHeadings(): string[] {
  return screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent ?? '')
}

beforeEach(() => {
  delete probe.location
  delete probe.navigate
  Object.assign(URL, {
    createObjectURL: vi.fn(() => 'blob:crop'),
    revokeObjectURL: vi.fn(),
  })
  vi.mocked(personsApi.listPersons).mockReset()
  vi.mocked(personsApi.listUnnamedFaces).mockReset()
  vi.mocked(personsApi.listUnnamedFaces).mockResolvedValue(unnamedPage([]))
  vi.mocked(photosApi.listPhotos).mockReset()
  vi.mocked(photosApi.fetchPhotoImageBlobUrl).mockReturnValue(new Promise(() => {}))
  vi.mocked(motifsApi.listMotifs).mockResolvedValue(MOTIF_SET)
})

describe('ProjectPersonsPage - Zustände', () => {
  it('zeigt Platzhalter, solange die Personen laden, und "Ohne Namen" ist schon erreichbar', async () => {
    const user = userEvent.setup()
    vi.mocked(personsApi.listPersons).mockReturnValue(new Promise(() => {}))
    renderPage()

    expect(screen.getByRole('heading', { level: 1, name: 'Personen' })).toBeInTheDocument()
    expect(screen.queryByRole('combobox', { name: 'Zu Gruppe springen' })).toBeNull()
    expect(screen.getByText('Personen werden geladen…')).toHaveAttribute('role', 'status')
    // Nur "Ohne Namen" steht schon, und der Weg dorthin hängt nicht an den Personen.
    expect(groupHeadings()).toEqual(['Ohne Namen'])
    await user.click(screen.getByRole('button', { name: 'Ohne Namen' }))
    expect(screen.getByRole('heading', { level: 2, name: 'Ohne Namen' })).toHaveFocus()
  })

  it('zeigt beim Ladefehler der Personen nur den Alert mit "Erneut versuchen"', async () => {
    const user = userEvent.setup()
    vi.mocked(personsApi.listPersons)
      .mockRejectedValueOnce(new Error('netz'))
      .mockResolvedValueOnce([ANNA])
    photosFor({ [ANNA.id]: [] })
    renderPage()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Die Personen konnten nicht geladen werden.',
    )
    expect(groupHeadings()).toEqual(['Ohne Namen'])

    await user.click(screen.getByRole('button', { name: 'Erneut versuchen' }))
    expect(await screen.findByRole('heading', { level: 2, name: 'Anna' })).toBeInTheDocument()
  })

  it('zeigt ohne festgelegte Person nur "Ohne Namen" und keine Sprungleiste', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([])
    renderPage()

    expect(
      await screen.findByText(
        'Noch keine Person festgelegt. Wähle bei einem Gesicht unter „Ohne Namen“ „Person wählen“ und dann „Neue Person…“, um sie festzulegen.',
      ),
    ).toBeInTheDocument()
    expect(groupHeadings()).toEqual(['Ohne Namen'])
    expect(screen.queryByRole('combobox', { name: 'Zu Gruppe springen' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Ohne Namen' })).not.toBeInTheDocument()
  })

  it('meldet ein unbekanntes Projekt', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    photosFor({})
    vi.mocked(personsApi.listUnnamedFaces).mockRejectedValue(
      new ApiError(404, 'Projekt nicht gefunden.'),
    )
    renderPage()

    expect(await screen.findByText('Projekt nicht gefunden.')).toBeInTheDocument()
    expect(screen.queryByRole('heading', { level: 2 })).not.toBeInTheDocument()
  })
})

describe('ProjectPersonsPage - Gruppen', () => {
  it('stellt die Personen in der Reihenfolge der Liste und "Ohne Namen" zuletzt', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([BEN, ANNA])
    photosFor({ [ANNA.id]: [photo(1, [ANNA.id])], [BEN.id]: [photo(2, [BEN.id])] })
    renderPage()

    await screen.findByText('p1.jpg')
    expect(groupHeadings()).toEqual(['Ben', 'Anna', 'Ohne Namen'])
    const options = within(groupSelect()).getAllByRole('option')
    expect(options.map((option) => option.textContent)).toEqual([
      'Zu Gruppe springen…',
      'Ben',
      'Anna',
      'Ohne Namen',
    ])
    expect(options.map((option) => option.getAttribute('value'))).toEqual([
      '',
      '8',
      '7',
      'ohne-namen',
    ])
    expect(groupSelect()).toHaveValue('')
  })

  it('rendert die Personengruppen, ohne auf die Gesichtssuche zu warten', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    photosFor({ [ANNA.id]: [photo(1, [ANNA.id])] })
    vi.mocked(personsApi.listUnnamedFaces).mockReturnValue(new Promise(() => {}))
    renderPage()

    expect(await screen.findByText('p1.jpg')).toBeInTheDocument()
    expect(screen.getByText('Gesichter werden gesucht…')).toBeInTheDocument()
  })

  it('setzt mit der Sprungleiste den Fokus auf die Überschrift, ohne die Adresse zu ändern', async () => {
    const user = userEvent.setup()
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    photosFor({ [ANNA.id]: [] })
    renderPage()

    await screen.findByRole('heading', { level: 2, name: 'Anna' })
    await user.selectOptions(groupSelect(), 'Ohne Namen')

    expect(screen.getByRole('heading', { level: 2, name: 'Ohne Namen' })).toHaveFocus()
    expect(groupSelect()).toHaveValue('')
    expect(probe.location).toMatchObject({ pathname: '/projects/3/persons', hash: '' })

    await user.selectOptions(groupSelect(), 'Anna')
    expect(screen.getByRole('heading', { level: 2, name: 'Anna' })).toHaveFocus()
    expect(screen.getByRole('heading', { level: 2, name: 'Anna' })).toHaveAttribute(
      'id',
      'person-7',
    )
    expect(groupSelect()).toHaveValue('')

    await user.click(screen.getByRole('button', { name: 'Ohne Namen' }))
    expect(screen.getByRole('heading', { level: 2, name: 'Ohne Namen' })).toHaveFocus()
    expect(probe.location).toMatchObject({ pathname: '/projects/3/persons', hash: '' })
  })

  it('lässt eine entfernte Person nach dem Neuladen überall verschwinden', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA, BEN])
    photosFor({ [ANNA.id]: [], [BEN.id]: [] })
    vi.mocked(personsApi.listUnnamedFaces).mockResolvedValue(unnamedPage([[4, 0]]))
    const { queryClient } = renderPage()
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Person wählen' }))
    await screen.findByRole('button', { name: 'Zuordnen: Ben' })

    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: PERSONS_QUERY_KEY })
    })

    await waitFor(() => expect(groupHeadings()).toEqual(['Anna', 'Ohne Namen']))
    expect(within(groupSelect()).queryByRole('option', { name: 'Ben' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Zuordnen: Ben' })).not.toBeInTheDocument()
  })

  it('rendert einen Namen mit Markup an jeder Stelle als Text', async () => {
    const user = userEvent.setup()
    const tricky: PersonOut = {
      id: 9,
      name: '<b>Eva</b>',
      reference_count: 1,
      consider_in_album: false,
    }
    vi.mocked(personsApi.listPersons).mockResolvedValue([tricky])
    photosFor({ [tricky.id]: [] })
    vi.mocked(personsApi.listUnnamedFaces).mockResolvedValue(
      unnamedPage([
        [4, 0],
        [5, 0],
      ]),
    )
    vi.mocked(personsApi.addReference).mockResolvedValue({
      person: tricky,
      learned: true,
      photo_persons: [],
    } as never)
    renderPage()

    expect(await screen.findByRole('heading', { level: 2, name: '<b>Eva</b>' })).toBeInTheDocument()
    expect(within(groupSelect()).getByRole('option', { name: '<b>Eva</b>' })).toHaveValue('9')
    await user.click(screen.getAllByRole('button', { name: 'Person wählen' })[0])
    await user.click(screen.getByRole('button', { name: 'Zuordnen: <b>Eva</b>' }))

    expect(await screen.findByText('Gesicht als <b>Eva</b> gezeigt.')).toBeInTheDocument()
    expect(document.querySelector('b')).toBeNull()
  })
})

describe('ProjectPersonsPage - Großansicht', () => {
  it('öffnet aus der zweiten Gruppe, gibt den Fokus an den Auslöser dieser Gruppe zurück und lässt keinen Verlaufseintrag stehen', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA, BEN])
    const both = photo(1, [ANNA.id, BEN.id])
    photosFor({ [ANNA.id]: [both], [BEN.id]: [both, photo(2, [BEN.id])] })
    renderPage()
    await waitFor(() =>
      expect(screen.getAllByRole('button', { name: 'Großansicht: reise/p1.jpg' })).toHaveLength(2),
    )

    const second = screen.getAllByRole('button', { name: 'Großansicht: reise/p1.jpg' })[1]
    fireEvent.click(second)

    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getAllByText('p1.jpg').length).toBeGreaterThan(0)
    fireEvent.click(within(dialog).getByRole('button', { name: 'Schließen' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    await waitFor(() => expect(second).toHaveFocus())
    expect(probe.location).toMatchObject({ pathname: '/projects/3/persons', state: null })

    act(() => {
      void probe.navigate!(-1)
    })
    expect(probe.location?.pathname).toBe('/stub')
  })

  it('öffnet auch ein Foto, das nur in der zweiten Gruppe steht', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA, BEN])
    photosFor({ [ANNA.id]: [photo(1, [ANNA.id])], [BEN.id]: [photo(2, [BEN.id])] })
    renderPage()

    fireEvent.click(await screen.findByRole('button', { name: 'Großansicht: reise/p2.jpg' }))

    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getAllByText('p2.jpg').length).toBeGreaterThan(0)
  })
})

describe('ProjectPersonsPage - Gruppen laden erst bei Sichtbarkeit (Spec 0689)', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('fragt beim Öffnen mit 30 Personen keine Fotoliste ab, erst die sichtbare oder angesprungene', async () => {
    const user = userEvent.setup()
    const observer = installIntersectionObserver()
    const many: PersonOut[] = Array.from({ length: 30 }, (_, index) => ({
      id: index + 1,
      name: `Person ${String(index + 1)}`,
      reference_count: 1,
      consider_in_album: false,
    }))
    vi.mocked(personsApi.listPersons).mockResolvedValue(many)
    photosFor({ 12: [photo(1, [12])] })
    renderPage()

    await waitFor(() => expect(screen.getAllByRole('heading', { level: 2 })).toHaveLength(31))
    expect(photosApi.listPhotos).not.toHaveBeenCalled()

    await user.selectOptions(groupSelect(), 'Person 12')
    await waitFor(() => expect(photosApi.listPhotos).toHaveBeenCalledTimes(1))
    expect(photosApi.listPhotos).toHaveBeenCalledWith(
      3,
      expect.objectContaining({ personIds: [12] }),
    )
    expect(await screen.findByText('p1.jpg')).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Person 12' })).toHaveFocus()

    observer.setIntersecting(true)
    await waitFor(() => expect(photosApi.listPhotos).toHaveBeenCalledTimes(30))
  })
})

describe('ProjectPersonsPage - Großansicht nach erneutem Einhängen (Spec 0689)', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('hält eine gespeicherte Großansicht offen, auch wenn ihre Gruppe noch nicht sichtbar war', async () => {
    installIntersectionObserver()
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA, BEN])
    photosFor({ [ANNA.id]: [photo(1, [ANNA.id])], [BEN.id]: [photo(2, [BEN.id])] })
    render(
      withProviders(
        <>
          <Routes>
            <Route path="/projects/:projectId/persons" element={<ProjectPersonsPage />} />
          </Routes>
          <Probe />
        </>,
        {
          queryClient: makeQueryClient(),
          initialEntries: [{ pathname: '/projects/3/persons', state: { grossansicht: 2 } }],
        },
      ),
    )

    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getAllByText('p2.jpg').length).toBeGreaterThan(0)
    expect(probe.location?.state).toEqual({ grossansicht: 2 })
  })
})
