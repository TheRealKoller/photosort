import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { UserEvent } from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../api/client'
import * as personsApi from '../api/persons'
import type { FaceAssignmentOut, PersonOut, PhotoOut, PhotoPersonOut } from '../api/types'
import { PhotoPersonsSection } from './PhotoPersonsSection'
import { makePhoto } from '../test/fixtures'
import { makeQueryClient, withProviders } from '../test/render'

vi.mock('../api/persons')

const ANNA: PersonOut = { id: 7, name: 'Anna', reference_count: 2, consider_in_album: false }
const BEN: PersonOut = { id: 8, name: 'Ben', reference_count: 1, consider_in_album: false }

function assignment(person: PersonOut, learned: boolean): FaceAssignmentOut {
  return {
    person,
    learned,
    photo_persons: [
      { person_id: person.id, origin: 'corrected', face: learned ? 'shown' : 'assigned' },
    ],
  }
}

function photo(persons: PhotoPersonOut[] = [], id = 1): PhotoOut {
  return makePhoto({
    id,
    taken_at: '2026-07-20T10:00:00Z',
    taken_at_original: '2026-07-20T10:00:00Z',
    persons,
  })
}

function renderSection(current: PhotoOut = photo()) {
  const queryClient = makeQueryClient()
  const view = render(
    withProviders(
      <>
        <PhotoPersonsSection projectId={3} photo={current} />
      </>,
      { queryClient },
    ),
  )
  return { ...view, queryClient }
}

function section(): HTMLElement {
  return screen.getByRole('region', { name: 'Personen' })
}

function rows(): HTMLElement[] {
  return within(section()).getAllByRole('listitem')
}

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason: unknown) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

beforeEach(() => {
  vi.mocked(personsApi.listPersons).mockReset()
  vi.mocked(personsApi.setPhotoPerson).mockReset()
  vi.mocked(personsApi.listFaces).mockReset()
})

describe('PhotoPersonsSection: Zeilen', () => {
  it('zeigt nur die getragenen Personen, in der Reihenfolge von GET /persons', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([
      ANNA,
      BEN,
      { id: 9, name: 'Cleo', reference_count: 1, consider_in_album: false },
    ])

    renderSection(
      photo([
        { person_id: 9, origin: 'recognized', face: null },
        { person_id: 7, origin: 'corrected', face: null },
      ]),
    )

    await screen.findByText('Cleo')
    expect(rows().map((row) => within(row).getByText(/^(Anna|Ben|Cleo)$/).textContent)).toEqual([
      'Anna',
      'Cleo',
    ])
    expect(screen.queryByText('Ben')).toBeNull()
  })

  it('nennt die Herkunft je Zeile als ein Wort', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA, BEN])

    renderSection(
      photo([
        { person_id: 7, origin: 'recognized', face: null },
        { person_id: 8, origin: 'corrected', face: null },
      ]),
    )

    await screen.findByText('Ben')
    const [anna, ben] = rows()
    expect(anna).toHaveAttribute('data-person-state', 'recognized')
    expect(within(anna).getByText('Erkannt')).toBeInTheDocument()
    expect(ben).toHaveAttribute('data-person-state', 'corrected')
    expect(within(ben).getByText('Von Hand zugeordnet')).toBeInTheDocument()
    expect(screen.queryByText('Nicht zugeordnet')).toBeNull()
  })

  it('sendet "Entfernen" als applies=false und "Person ergänzen" als applies=true', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA, BEN])
    vi.mocked(personsApi.setPhotoPerson).mockResolvedValue([])
    const user = userEvent.setup()

    renderSection(photo([{ person_id: 7, origin: 'recognized', face: null }], 5))

    await user.click(await screen.findByRole('button', { name: 'Entfernen: Anna' }))
    await user.click(screen.getByRole('button', { name: 'Person ergänzen' }))
    await user.click(screen.getByRole('button', { name: 'Ergänzen: Ben' }))

    await waitFor(() => expect(personsApi.setPhotoPerson).toHaveBeenCalledTimes(2))
    expect(personsApi.setPhotoPerson).toHaveBeenNthCalledWith(1, 5, 7, false)
    expect(personsApi.setPhotoPerson).toHaveBeenNthCalledWith(2, 5, 8, true)
  })

  it('bietet unter "Person ergänzen" nur die fehlenden Personen an und gibt den Fokus zurück', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA, BEN])
    vi.mocked(personsApi.setPhotoPerson).mockResolvedValue([
      { person_id: 7, origin: 'corrected', face: null },
      { person_id: 8, origin: 'corrected', face: null },
    ])
    const user = userEvent.setup()

    renderSection(photo([{ person_id: 7, origin: 'recognized', face: null }], 5))

    const trigger = await screen.findByRole('button', { name: 'Person ergänzen' })
    await user.click(trigger)
    const picker = screen.getByRole('group', { name: 'Person ergänzen' })
    expect(within(picker).queryByRole('button', { name: 'Ergänzen: Anna' })).toBeNull()
    expect(within(picker).queryByRole('button', { name: 'Neue Person…' })).toBeNull()
    await user.click(within(picker).getByRole('button', { name: 'Ergänzen: Ben' }))

    await waitFor(() => expect(screen.queryByRole('group', { name: 'Person ergänzen' })).toBeNull())
    expect(trigger).toHaveFocus()
  })

  it('sperrt während der Anfrage nur die eigene Zeile', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA, BEN])
    const pending = deferred<PhotoPersonOut[]>()
    vi.mocked(personsApi.setPhotoPerson).mockReturnValue(pending.promise)
    const user = userEvent.setup()

    renderSection(
      photo([
        { person_id: 7, origin: 'recognized', face: null },
        { person_id: 8, origin: 'recognized', face: null },
      ]),
    )

    await user.click(await screen.findByRole('button', { name: 'Entfernen: Anna' }))

    expect(screen.getByRole('button', { name: 'Entfernen: Anna' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Entfernen: Ben' })).toBeEnabled()
    pending.resolve([{ person_id: 8, origin: 'recognized', face: null }])
    await waitFor(() => expect(personsApi.setPhotoPerson).toHaveBeenCalledTimes(1))
  })

  it('zeigt einen Fehler mit dem wörtlichen detail, ohne "Erneut versuchen"', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    vi.mocked(personsApi.setPhotoPerson).mockRejectedValue(
      new ApiError(422, 'Die Zuordnung ist ungültig.'),
    )
    const user = userEvent.setup()

    renderSection(photo([{ person_id: 7, origin: 'recognized', face: null }]))

    await user.click(await screen.findByRole('button', { name: 'Entfernen: Anna' }))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Die Zuordnung ist ungültig.')
    expect(within(alert).queryByRole('button', { name: 'Erneut versuchen' })).toBeNull()
    expect(personsApi.listPersons).toHaveBeenCalledTimes(1)
  })

  it('lädt bei 404 (Person inzwischen entfernt) die Personenliste neu', async () => {
    const reload = deferred<PersonOut[]>()
    vi.mocked(personsApi.listPersons).mockResolvedValueOnce([ANNA]).mockReturnValue(reload.promise)
    vi.mocked(personsApi.setPhotoPerson).mockRejectedValue(
      new ApiError(404, 'Person nicht gefunden.'),
    )
    const user = userEvent.setup()

    renderSection()

    await user.click(await screen.findByRole('button', { name: 'Person ergänzen' }))
    await user.click(screen.getByRole('button', { name: 'Ergänzen: Anna' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Person nicht gefunden.')
    await waitFor(() => expect(personsApi.listPersons).toHaveBeenCalledTimes(2))
    reload.resolve([])
    expect(await screen.findByText('Noch keine Person festgelegt.')).toBeInTheDocument()
  })

  it('rendert einen Namen mit Markup als reinen Text', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([
      { id: 7, name: '<b>Anna</b>', reference_count: 1, consider_in_album: false },
    ])

    renderSection(photo([{ person_id: 7, origin: 'recognized', face: null }]))

    expect(await screen.findByText('<b>Anna</b>')).toBeInTheDocument()
    expect(section().querySelector('b')).toBeNull()
  })

  it('nennt ein Foto ohne Person ruhig und lässt "Person ergänzen" weg, wenn nichts offen ist', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])

    const { unmount } = renderSection()
    expect(
      await screen.findByText('Diesem Foto ist noch keine Person zugeordnet.'),
    ).toBeInTheDocument()
    unmount()

    renderSection(photo([{ person_id: 7, origin: 'recognized', face: null }]))
    await screen.findByText('Anna')
    expect(screen.queryByRole('button', { name: 'Person ergänzen' })).toBeNull()
  })
})

describe('PhotoPersonsSection: Zustände', () => {
  it('zeigt beim Laden zwei Platzhalterzeilen mit Statusansage', () => {
    vi.mocked(personsApi.listPersons).mockReturnValue(new Promise(() => {}))

    renderSection()

    expect(within(section()).getByRole('status')).toHaveTextContent('Personen werden geladen…')
  })

  it('zeigt bei einem Ladefehler einen Alert mit "Erneut versuchen" und keine Gesichterwahl', async () => {
    vi.mocked(personsApi.listPersons)
      .mockRejectedValueOnce(new ApiError(500, 'kaputt'))
      .mockResolvedValue([ANNA])
    const user = userEvent.setup()

    renderSection()

    const alert = await screen.findByRole('alert')
    expect(screen.queryByRole('button', { name: 'Gesicht zeigen' })).toBeNull()
    await user.click(within(alert).getByRole('button', { name: 'Erneut versuchen' }))
    expect(
      await screen.findByText('Diesem Foto ist noch keine Person zugeordnet.'),
    ).toBeInTheDocument()
  })

  it('zeigt ohne festgelegte Person den Satz und darunter die Gesichterwahl', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([])

    renderSection()

    expect(await screen.findByText('Noch keine Person festgelegt.')).toBeInTheDocument()
    expect(within(section()).queryByRole('list')).toBeNull()
    expect(screen.getByRole('button', { name: 'Gesicht zeigen' })).toBeInTheDocument()
  })

  it('führt über "Personen verwalten" nach /persons', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([])

    renderSection()

    expect(screen.getByRole('link', { name: 'Personen verwalten' })).toHaveAttribute(
      'href',
      '/persons',
    )
  })
})

describe('PhotoPersonsSection: Gesichterwahl', () => {
  const FACES = [
    { index: 0, box: { x: 0.1, y: 0.1, width: 0.2, height: 0.2 } },
    { index: 3, box: { x: 0.5, y: 0.1, width: 0.2, height: 0.2 } },
  ]
  let created = 0

  beforeEach(() => {
    created = 0
    vi.mocked(personsApi.createPerson).mockReset()
    vi.mocked(personsApi.addReference).mockReset()
    vi.mocked(personsApi.fetchFaceImage).mockReset()
    vi.mocked(personsApi.fetchFaceImage).mockResolvedValue(new Blob(['x']))
    vi.mocked(personsApi.listFaces).mockResolvedValue(FACES)
    Object.assign(URL, {
      createObjectURL: vi.fn(() => `blob:face-${++created}`),
      revokeObjectURL: vi.fn(),
    })
  })

  function trigger(): HTMLElement {
    return screen.getByRole('button', { name: 'Gesicht zeigen' })
  }

  async function openAndPick(user: UserEvent, tile = 'Gesicht 2 von 2') {
    await user.click(await screen.findByRole('button', { name: 'Gesicht zeigen' }))
    await user.click(await screen.findByRole('button', { name: tile }))
  }

  it('ist anfangs zugeklappt und fragt die Gesichter erst beim Aufklappen ab', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    const user = userEvent.setup()

    renderSection(photo([], 5))

    await screen.findByText('Diesem Foto ist noch keine Person zugeordnet.')
    expect(trigger()).toHaveAttribute('aria-expanded', 'false')
    expect(personsApi.listFaces).not.toHaveBeenCalled()
    await user.click(trigger())
    expect(trigger()).toHaveAttribute('aria-expanded', 'true')
    expect(await screen.findByRole('button', { name: 'Gesicht 1 von 2' })).toBeInTheDocument()
    expect(personsApi.listFaces).toHaveBeenCalledExactlyOnceWith(5)
    expect(personsApi.fetchFaceImage).toHaveBeenCalledWith(5, 3)
    await waitFor(() =>
      expect(
        within(screen.getByRole('button', { name: 'Gesicht 2 von 2' })).getByRole('presentation'),
      ).toHaveAttribute('src', expect.stringMatching(/^blob:face-/)),
    )
  })

  it('schaltet aria-pressed um: wählen, wechseln, erneut drücken hebt auf', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    const user = userEvent.setup()

    renderSection()
    await openAndPick(user, 'Gesicht 1 von 2')

    const first = screen.getByRole('button', { name: 'Gesicht 1 von 2' })
    const second = screen.getByRole('button', { name: 'Gesicht 2 von 2' })
    expect(first).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('group', { name: 'Wer ist das?' })).toBeInTheDocument()
    await user.click(second)
    expect(first).toHaveAttribute('aria-pressed', 'false')
    expect(second).toHaveAttribute('aria-pressed', 'true')
    await user.click(second)
    expect(second).toHaveAttribute('aria-pressed', 'false')
    expect(screen.queryByRole('group', { name: 'Wer ist das?' })).toBeNull()
  })

  it('hält höchstens ein Auswahl-Element offen: Gesichterwahl schließt "Person ergänzen" und umgekehrt', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA, BEN])
    const user = userEvent.setup()

    renderSection(photo([{ person_id: 7, origin: 'recognized', face: null }]))
    await user.click(await screen.findByRole('button', { name: 'Person ergänzen' }))
    expect(screen.getByRole('group', { name: 'Person ergänzen' })).toBeInTheDocument()

    await openAndPick(user)
    expect(screen.getByRole('group', { name: 'Wer ist das?' })).toBeInTheDocument()
    expect(screen.queryByRole('group', { name: 'Person ergänzen' })).toBeNull()
    expect(screen.getByRole('button', { name: 'Person ergänzen' })).toHaveAttribute(
      'aria-expanded',
      'false',
    )

    await user.click(screen.getByRole('button', { name: 'Person ergänzen' }))
    expect(screen.getByRole('group', { name: 'Person ergänzen' })).toBeInTheDocument()
    expect(screen.queryByRole('group', { name: 'Wer ist das?' })).toBeNull()
    expect(trigger()).toHaveAttribute('aria-expanded', 'false')
  })

  it('gibt beim Zuklappen jede Blob-URL frei', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    const user = userEvent.setup()

    renderSection()
    await user.click(await screen.findByRole('button', { name: 'Gesicht zeigen' }))
    await waitFor(() => expect(URL.createObjectURL).toHaveBeenCalledTimes(2))
    await user.click(trigger())

    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:face-1')
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:face-2')
    expect(screen.queryByRole('button', { name: 'Gesicht 1 von 2' })).toBeNull()
  })

  it('bietet alle Personen und "Neue Person…" an, unabhängig von ihrer Zahl', async () => {
    const many = Array.from({ length: 31 }, (_, index) => ({
      id: index + 1,
      name: `Person ${String(index + 1)}`,
      reference_count: 1,
      consider_in_album: false,
    }))
    vi.mocked(personsApi.listPersons).mockResolvedValue(many)
    const user = userEvent.setup()

    renderSection()
    await openAndPick(user)

    const group = screen.getByRole('group', { name: 'Wer ist das?' })
    expect(within(group).getAllByRole('button', { name: /^Zuordnen: / })).toHaveLength(31)
    expect(within(group).queryByLabelText('Name der neuen Person')).toBeNull()
    await user.click(within(group).getByRole('button', { name: 'Neue Person…' }))
    expect(within(group).getByLabelText('Name der neuen Person')).toHaveFocus()
  })

  it('sperrt "Festlegen" bei getrimmt leerem Namen und sendet mit Enter ab', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValueOnce([]).mockResolvedValue([ANNA])
    vi.mocked(personsApi.createPerson).mockResolvedValue(assignment(ANNA, true))
    const user = userEvent.setup()

    renderSection(photo([], 5))
    await openAndPick(user)

    const field = screen.getByLabelText('Name der neuen Person')
    expect(field).toHaveAttribute('autocomplete', 'off')
    await user.type(field, '   ')
    expect(screen.getByRole('button', { name: 'Festlegen' })).toBeDisabled()
    await user.type(field, ' Anna ')
    expect(screen.getByRole('button', { name: 'Festlegen' })).toBeEnabled()
    await user.keyboard('{Enter}')

    await waitFor(() => expect(personsApi.createPerson).toHaveBeenCalledWith('Anna', 5, 3))
    expect(await screen.findByText('Anna ist festgelegt.')).toBeInTheDocument()
    expect(trigger()).toHaveAttribute('aria-expanded', 'false')
    expect(trigger()).toHaveFocus()
    await waitFor(() => expect(personsApi.listPersons).toHaveBeenCalledTimes(2))
  })

  it('sperrt während des Zeigens alle Kacheln und Wahl-Schaltflächen', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    const pending = deferred<FaceAssignmentOut>()
    vi.mocked(personsApi.addReference).mockReturnValue(pending.promise)
    const user = userEvent.setup()

    renderSection(photo([], 5))
    await openAndPick(user)
    await user.click(
      within(screen.getByRole('group', { name: 'Wer ist das?' })).getByRole('button', {
        name: 'Zuordnen: Anna',
      }),
    )

    expect(personsApi.addReference).toHaveBeenCalledWith(7, 5, 3)
    expect(screen.getByRole('button', { name: 'Wird gespeichert…' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Gesicht 1 von 2' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Gesicht 2 von 2' })).toBeDisabled()
    pending.resolve(assignment(ANNA, true))
    expect(await screen.findByText('Gesicht als Anna gezeigt.')).toBeInTheDocument()
    expect(trigger()).toHaveFocus()
  })

  it('klappt mit "Abbrechen" zu und gibt den Fokus an "Gesicht zeigen" zurück', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    const user = userEvent.setup()

    renderSection()
    await openAndPick(user)
    await user.click(screen.getByRole('button', { name: 'Abbrechen' }))

    expect(trigger()).toHaveAttribute('aria-expanded', 'false')
    expect(trigger()).toHaveFocus()
  })

  describe('409/422 beim Festlegen oder Zeigen', () => {
    async function refuse(status: number, detail: string, persons: PersonOut[] = []) {
      vi.mocked(personsApi.listPersons).mockResolvedValue(persons)
      vi.mocked(personsApi.createPerson).mockRejectedValue(new ApiError(status, detail))
      vi.mocked(personsApi.addReference).mockRejectedValue(new ApiError(status, detail))
      const user = userEvent.setup()
      renderSection()
      await openAndPick(user)
      const newPerson = screen.queryByRole('button', { name: 'Neue Person…' })
      if (newPerson !== null) {
        await user.click(newPerson)
      }
      return user
    }

    it('markiert bei einem ungültigen Namen (422) das Feld und verknüpft die Meldung', async () => {
      const user = await refuse(422, 'Der Name ist zu lang.')

      await user.type(screen.getByLabelText('Name der neuen Person'), 'Anna')
      await user.click(screen.getByRole('button', { name: 'Festlegen' }))

      const field = screen.getByLabelText('Name der neuen Person')
      await waitFor(() => expect(field).toHaveAttribute('aria-invalid', 'true'))
      expect(field).toHaveAccessibleDescription(expect.stringContaining('Der Name ist zu lang.'))
      expect(screen.getByRole('button', { name: 'Gesicht 2 von 2' })).toHaveAttribute(
        'aria-pressed',
        'true',
      )
      expect(
        within(screen.getByRole('alert')).queryByRole('button', { name: 'Erneut versuchen' }),
      ).toBeNull()
    })

    it('markiert bei einem doppelten Namen (409) das Feld', async () => {
      const user = await refuse(409, personsApi.PERSON_REFUSALS.duplicateName, [ANNA])

      await user.type(screen.getByLabelText('Name der neuen Person'), 'Anna')
      await user.click(screen.getByRole('button', { name: 'Festlegen' }))

      await waitFor(() =>
        expect(screen.getByLabelText('Name der neuen Person')).toHaveAttribute(
          'aria-invalid',
          'true',
        ),
      )
    })

    it('lädt bei "kein Gesicht an diesem Index" die Gesichter neu und hebt die Wahl auf', async () => {
      const user = await refuse(409, personsApi.PERSON_REFUSALS.faceNotFound, [ANNA])
      await user.click(screen.getByRole('button', { name: 'Abbrechen' }))

      await user.click(
        within(screen.getByRole('group', { name: 'Wer ist das?' })).getByRole('button', {
          name: 'Zuordnen: Anna',
        }),
      )

      expect(await screen.findByRole('alert')).toHaveTextContent(
        personsApi.PERSON_REFUSALS.faceNotFound,
      )
      await waitFor(() => expect(personsApi.listFaces).toHaveBeenCalledTimes(2))
      expect(screen.queryByRole('group', { name: 'Wer ist das?' })).toBeNull()
      expect(await screen.findByRole('button', { name: 'Gesicht 2 von 2' })).toHaveAttribute(
        'aria-pressed',
        'false',
      )
    })

    it('zeigt bei "gleicht einer anderen Person" nur die Meldung', async () => {
      const user = await refuse(
        409,
        'Dieses Gesicht gleicht einer anderen Person und wird deshalb nicht übernommen.',
        [ANNA],
      )

      await user.type(screen.getByLabelText('Name der neuen Person'), 'Cleo')
      await user.click(screen.getByRole('button', { name: 'Festlegen' }))

      expect(await screen.findByRole('alert')).toHaveTextContent(
        'Dieses Gesicht gleicht einer anderen Person und wird deshalb nicht übernommen.',
      )
      expect(screen.getByLabelText('Name der neuen Person')).not.toHaveAttribute(
        'aria-invalid',
        'true',
      )
      expect(screen.getByRole('button', { name: 'Gesicht 2 von 2' })).toHaveAttribute(
        'aria-pressed',
        'true',
      )
      expect(personsApi.listPersons).toHaveBeenCalledTimes(1)
      expect(personsApi.listFaces).toHaveBeenCalledTimes(1)
    })
  })

  describe('Zustände', () => {
    beforeEach(() => {
      vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    })

    it('meldet beim Suchen drei Platzhalterkacheln', async () => {
      vi.mocked(personsApi.listFaces).mockReturnValue(new Promise(() => {}))
      const user = userEvent.setup()

      renderSection()
      await user.click(await screen.findByRole('button', { name: 'Gesicht zeigen' }))

      expect(screen.getByText('Gesichter werden gesucht…')).toHaveAttribute('role', 'status')
    })

    it('nennt eine leere Liste ruhig, ohne Alert', async () => {
      vi.mocked(personsApi.listFaces).mockResolvedValue([])
      const user = userEvent.setup()

      renderSection()
      await user.click(await screen.findByRole('button', { name: 'Gesicht zeigen' }))

      expect(
        await screen.findByText(
          'Auf diesem Foto ist kein Gesicht zu finden, das sich zeigen lässt.',
        ),
      ).toBeInTheDocument()
      expect(screen.queryByRole('alert')).toBeNull()
      expect(screen.getByRole('button', { name: 'Person ergänzen' })).toBeEnabled()
    })

    it('nennt eine fehlende Vorschau (404 "Bild wird noch verarbeitet.") ruhig, ohne Alert', async () => {
      vi.mocked(personsApi.listFaces).mockRejectedValue(
        new ApiError(404, 'Bild wird noch verarbeitet.'),
      )
      const user = userEvent.setup()

      renderSection()
      await user.click(await screen.findByRole('button', { name: 'Gesicht zeigen' }))

      expect(
        await screen.findByText(
          'Für dieses Foto gibt es noch keine Vorschau – Gesichter lassen sich erst danach zeigen.',
        ),
      ).toBeInTheDocument()
      expect(screen.queryByRole('alert')).toBeNull()
    })

    it('zeigt bei sonstigen Fehlern einen Alert mit "Erneut versuchen"', async () => {
      vi.mocked(personsApi.listFaces)
        .mockRejectedValueOnce(new ApiError(500, 'kaputt'))
        .mockResolvedValue(FACES)
      const user = userEvent.setup()

      renderSection()
      await user.click(await screen.findByRole('button', { name: 'Gesicht zeigen' }))
      await user.click(
        within(await screen.findByRole('alert')).getByRole('button', { name: 'Erneut versuchen' }),
      )

      expect(await screen.findByRole('button', { name: 'Gesicht 1 von 2' })).toBeInTheDocument()
    })

    it('lässt eine Kachel stehen, deren Ausschnitt nicht lädt', async () => {
      vi.mocked(personsApi.fetchFaceImage).mockImplementation((_photoId, index) =>
        index === 3 ? Promise.reject(new ApiError(404, 'weg')) : Promise.resolve(new Blob(['x'])),
      )
      const user = userEvent.setup()

      renderSection()
      await user.click(await screen.findByRole('button', { name: 'Gesicht zeigen' }))

      const broken = await screen.findByRole('button', {
        name: 'Gesicht 2 von 2 – Ausschnitt nicht verfügbar',
      })
      expect(broken).toHaveAttribute('aria-disabled', 'true')
      await user.click(broken)
      expect(broken).toHaveAttribute('aria-pressed', 'false')
    })
  })
})

describe('PhotoPersonsSection: gebundenes Gesicht (Spec 0551)', () => {
  beforeEach(() => {
    vi.mocked(personsApi.addReference).mockReset()
    vi.mocked(personsApi.fetchFaceImage).mockResolvedValue(new Blob(['x']))
    vi.mocked(personsApi.listFaces).mockResolvedValue([
      { index: 0, box: { x: 0.1, y: 0.1, width: 0.2, height: 0.2 } },
    ])
    Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:f'), revokeObjectURL: vi.fn() })
  })

  it('nennt ein gezeigtes und ein gewähltes Gesicht im Zustandswort', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA, BEN])

    renderSection(
      photo([
        { person_id: 7, origin: 'corrected', face: 'shown' },
        { person_id: 8, origin: 'corrected', face: 'assigned' },
      ]),
    )

    expect(await screen.findByText('Von Hand zugeordnet, Gesicht gezeigt')).toBeInTheDocument()
    expect(
      screen.getByText('Von Hand zugeordnet, Gesicht gewählt – nicht gelernt'),
    ).toBeInTheDocument()
  })

  it('heißt bei einem gezeigten Gesicht "Gesicht zurücknehmen" und sendet applies=false', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA, BEN])
    vi.mocked(personsApi.setPhotoPerson).mockResolvedValue([])
    const user = userEvent.setup()

    renderSection(
      photo(
        [
          { person_id: 7, origin: 'corrected', face: 'shown' },
          { person_id: 8, origin: 'corrected', face: 'assigned' },
        ],
        5,
      ),
    )

    await user.click(await screen.findByRole('button', { name: 'Gesicht zurücknehmen: Anna' }))
    expect(screen.getByRole('button', { name: 'Entfernen: Ben' })).toBeInTheDocument()
    await waitFor(() => expect(personsApi.setPhotoPerson).toHaveBeenCalledWith(5, 7, false))
  })

  it('meldet bei learned=false den Satz zur Obergrenze und klappt zu', async () => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    vi.mocked(personsApi.addReference).mockResolvedValue(assignment(ANNA, false))
    const user = userEvent.setup()

    renderSection()
    await user.click(await screen.findByRole('button', { name: 'Gesicht zeigen' }))
    await user.click(await screen.findByRole('button', { name: 'Gesicht 1 von 1' }))
    await user.click(
      within(screen.getByRole('group', { name: 'Wer ist das?' })).getByRole('button', {
        name: 'Zuordnen: Anna',
      }),
    )

    expect(
      await screen.findByText(
        'Als Anna benannt, aber nicht gelernt: Für Anna sind schon genug Gesichter gezeigt.',
      ),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Gesicht zeigen' })).toHaveAttribute(
      'aria-expanded',
      'false',
    )
  })

  it.each([
    personsApi.PERSON_REFUSALS.faceAlreadyOnPhoto,
    personsApi.PERSON_REFUSALS.faceOfOtherPerson,
  ])('zeigt die Abweisung "%s" als Alert und lässt die Wahl offen', async (detail) => {
    vi.mocked(personsApi.listPersons).mockResolvedValue([ANNA])
    vi.mocked(personsApi.addReference).mockRejectedValue(new ApiError(409, detail))
    const user = userEvent.setup()

    renderSection()
    await user.click(await screen.findByRole('button', { name: 'Gesicht zeigen' }))
    await user.click(await screen.findByRole('button', { name: 'Gesicht 1 von 1' }))
    await user.click(
      within(screen.getByRole('group', { name: 'Wer ist das?' })).getByRole('button', {
        name: 'Zuordnen: Anna',
      }),
    )

    expect(await screen.findByRole('alert')).toHaveTextContent(detail)
    expect(screen.getByRole('group', { name: 'Wer ist das?' })).toBeInTheDocument()
  })
})
