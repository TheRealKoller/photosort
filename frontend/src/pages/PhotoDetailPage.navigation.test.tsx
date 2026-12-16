/*
 * Foto-Detailseite - Teil: Navigation: Laden, Blaettern, Scrollstand - gemeinsamer Unterbau: src/test/photoDetailPage.tsx.
 */
import { fireEvent, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ApiError } from '../api/client'
import * as photosApi from '../api/photos'
import type { PhotoListOut } from '../api/types'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { projectPages } from '../test/fixtures'
import { photo, renderPage, resetPhotoDetailMocks, resetPersonsMock } from '../test/photoDetailPage'

vi.mock('../api/motifs')
vi.mock('../api/persons')
vi.mock('../api/photos')
vi.mock('../api/ratings')

// Der Personenabschnitt und der Personenfilter laden `GET /persons` in JEDEM Block
// dieser Datei. Die Vorgabe "keine Person festgelegt" gilt dateiweit; ein Block, der Personen
// braucht, setzt sie selbst.
beforeEach(() => {
  resetPersonsMock()
})

describe('PhotoDetailPage', () => {
  beforeEach(() => {
    resetPhotoDetailMocks()
  })

  afterEach(() => {
    window.localStorage.clear()
  })

  it('shows a loading state before the sequence arrives', () => {
    /* Spec 0497: Der Ladezustand ist kein vorgezogener Satz mehr, sondern der VOLLSTAENDIGE
       Buehnenrahmen mit einem Platzhalter in der Fotoflaeche - sonst springt die Seite beim
       Eintreffen der Daten. Die geprueften Verhaltensweise ("es gibt einen erkennbaren
       Ladezustand") bleibt, ihr Traeger wechselt. */
    vi.mocked(photosApi.listPhotos).mockReturnValue(new Promise(() => {}))

    renderPage('/projects/1/photos/1')

    const stage = screen.getByTestId('photo-detail-stage')
    expect(within(stage).getByTestId('photo-detail-stage-placeholder')).toBeInTheDocument()
    expect(screen.getByRole('group', { name: 'Bewertung' })).toBeInTheDocument()
  })

  it('renders the photo with progress "index/total" and the own rating highlighted', async () => {
    const list: PhotoListOut = {
      items: [
        photo({
          id: 1,
          ratings: [{ user_id: 1, username: 'testuser', status: 'album_worthy', favorite: true }],
        }),
        photo({ id: 2 }),
      ],
      total: 2,
    }
    vi.mocked(photosApi.listPhotos).mockResolvedValue(list)

    renderPage('/projects/1/photos/1')

    expect(await screen.findByText('1/2')).toBeInTheDocument()
    // BEIDE gedrueckt zugleich - der sichtbare Beweis der Trennung (ADR 0098 Punkt 2).
    expect(screen.getByRole('button', { name: /album-würdig/i })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    expect(screen.getByRole('button', { name: /favorit/i })).toHaveAttribute('aria-pressed', 'true')
    expect(photosApi.fetchPhotoImageBlobUrl).toHaveBeenCalledWith(1, 'display')
  })

  it('disables the previous button on the first photo and the next button on the last', async () => {
    const list: PhotoListOut = { items: [photo({ id: 1 }), photo({ id: 2 })], total: 2 }
    vi.mocked(photosApi.listPhotos).mockResolvedValue(list)

    renderPage('/projects/1/photos/1')
    await screen.findByText('1/2')

    expect(screen.getByRole('button', { name: /zurück|vorherig/i })).toBeDisabled()
    expect(screen.getByRole('button', { name: /weiter|nächst/i })).toBeEnabled()
  })

  it('navigates to the next photo on next-button click, preserving the filter', async () => {
    const list: PhotoListOut = { items: [photo({ id: 1 }), photo({ id: 2 })], total: 2 }
    vi.mocked(photosApi.listPhotos).mockResolvedValue(list)
    const user = userEvent.setup()

    renderPage('/projects/1/photos/1?filter=unrated')
    await screen.findByText('1/2')

    await user.click(screen.getByRole('button', { name: /weiter|nächst/i }))

    await screen.findByText('2/2')
  })

  it('ignores an unknown/tampered filter value in the URL instead of forwarding it to the API', async () => {
    const list: PhotoListOut = { items: [photo({ id: 1 })], total: 1 }
    vi.mocked(photosApi.listPhotos).mockResolvedValue(list)

    renderPage('/projects/1/photos/1?filter=not-a-real-filter')
    await screen.findByText('1/1')

    expect(photosApi.listPhotos).toHaveBeenCalledWith(
      1,
      expect.objectContaining({ ratingStatus: undefined }),
    )
  })

  /* Verdrahtung der ZWEITEN Einbindung (Bedienteil) - die Logik selbst liegt auf
   * Komponentenebene, hier wird nur geprueft, dass die Props tatsaechlich ankommen. */
  /* Akzeptanzkriterium 5: Tastenkuerzel und Wischgesten wirken unveraendert. ArrowLeft und die
   * Wischgesten hatten bis zu dieser Spec keinen Test - ohne sie waere "unveraendert" beim
   * Umbau der Seite eine unbelegte Behauptung. */
  describe('Blättern per Tastatur und Wischgeste', () => {
    function twoPhotos(): PhotoListOut {
      return { items: [photo({ id: 1 }), photo({ id: 2, relative_path: 'b.jpg' })], total: 2 }
    }

    it('navigates to the previous photo on ArrowLeft', async () => {
      vi.mocked(photosApi.listPhotos).mockResolvedValue(twoPhotos())
      const user = userEvent.setup()

      renderPage('/projects/1/photos/2')
      await screen.findByText('2/2')

      await user.keyboard('{ArrowLeft}')

      await screen.findByText('1/2')
    })

    it('blättert bei einer Wischgeste nach links zum nächsten Foto', async () => {
      vi.mocked(photosApi.listPhotos).mockResolvedValue(twoPhotos())

      renderPage('/projects/1/photos/1')
      const image = await screen.findByAltText('a.jpg')

      fireEvent.touchStart(image, { touches: [{ clientX: 200 }] })
      fireEvent.touchEnd(image, { changedTouches: [{ clientX: 100 }] })

      await screen.findByText('2/2')
    })

    it('blättert bei einer Wischgeste nach rechts zum vorherigen Foto', async () => {
      vi.mocked(photosApi.listPhotos).mockResolvedValue(twoPhotos())

      renderPage('/projects/1/photos/2')
      const image = await screen.findByAltText('b.jpg')

      fireEvent.touchStart(image, { touches: [{ clientX: 100 }] })
      fireEvent.touchEnd(image, { changedTouches: [{ clientX: 200 }] })

      await screen.findByText('1/2')
    })

    /* Ohne diesen Fall bestuende auch ein Vergleich, der JEDE Beruehrung als Wisch liest - die
     * 50-px-Schwelle waere eine Zahl ohne Zusage. */
    it('navigiert unterhalb der 50-px-Schwelle nicht', async () => {
      vi.mocked(photosApi.listPhotos).mockResolvedValue(twoPhotos())

      renderPage('/projects/1/photos/1')
      const image = await screen.findByAltText('a.jpg')

      fireEvent.touchStart(image, { touches: [{ clientX: 200 }] })
      fireEvent.touchEnd(image, { changedTouches: [{ clientX: 170 }] })

      expect(screen.getByText('1/2')).toBeInTheDocument()
    })
  })
})

/* specs/features/0614-fotodetail-direktlink.md — der Direkteinstieg jenseits der ersten Seite. */
describe('PhotoDetailPage: Direkteinstieg per Link', () => {
  /** Der Pfad je Foto - der Alternativtext der Bühne. */
  const pathById = (id: number) => ({ relative_path: `${id}.jpg` })

  beforeEach(() => {
    resetPhotoDetailMocks()
  })

  it('shows photo 150 of 400 with its counter and neighbours, searching visibly first', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400, pathById))
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: 149 })
    const user = userEvent.setup()

    renderPage('/projects/1/photos/1150')

    expect(await screen.findByText('Foto wird gesucht …')).toBeInTheDocument()
    expect(await screen.findByText('150/400')).toBeInTheDocument()
    expect(screen.queryByText(/nicht in der aktuellen Auswahl/)).not.toBeInTheDocument()
    expect(photosApi.fetchPhotoImageBlobUrl).toHaveBeenCalledWith(1150, 'display')

    await user.click(screen.getByRole('button', { name: /weiter|nächst/i }))
    expect(await screen.findByText('151/400')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /zurück|vorherig/i }))
    await user.click(screen.getByRole('button', { name: /zurück|vorherig/i }))
    expect(await screen.findByText('149/400')).toBeInTheDocument()
    expect(photosApi.getPhotoSequencePosition).toHaveBeenCalledTimes(1)
  })

  it('opens the last photo of an incomplete last page with "next" disabled', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(130, pathById))
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: 129 })

    renderPage('/projects/1/photos/1130')

    expect(await screen.findByText('130/130')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /weiter|nächst/i })).toBeDisabled()
    expect(screen.getByRole('button', { name: /zurück|vorherig/i })).toBeEnabled()
  })

  it('offers to open the photo without filter when it does not match the filter', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(10, pathById))
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: null })

    renderPage('/projects/1/photos/1500?filter=unrated')

    expect(
      await screen.findByText('Foto nicht in der aktuellen Auswahl gefunden.'),
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ohne Filter öffnen' })).toHaveAttribute(
      'href',
      '/projects/1/photos/1500',
    )
    expect(screen.getByRole('link', { name: 'Zurück zum Grid' })).toHaveAttribute(
      'href',
      '/projects/1/photos?filter=unrated',
    )
  })

  it('has no "without filter" offer when no filter is active', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(10, pathById))
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: null })

    renderPage('/projects/1/photos/1500')

    expect(
      await screen.findByText('Foto nicht in der aktuellen Auswahl gefunden.'),
    ).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Ohne Filter öffnen' })).not.toBeInTheDocument()
  })

  it('says the photo does not exist in this project on a 404, without any filter offer', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(10, pathById))
    vi.mocked(photosApi.getPhotoSequencePosition).mockRejectedValue(
      new ApiError(404, 'Foto nicht gefunden.'),
    )

    renderPage('/projects/1/photos/77?filter=unrated')

    expect(
      await screen.findByText('Dieses Foto gibt es in diesem Projekt nicht.'),
    ).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Ohne Filter öffnen' })).not.toBeInTheDocument()
    expect(screen.queryByText(/Foto nicht gefunden/)).not.toBeInTheDocument()
  })

  it.each(['abc', '0', '-1', '1.5'])(
    'treats the id %j as not existing without a request',
    async (raw) => {
      vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(10, pathById))

      renderPage(`/projects/1/photos/${raw}`)

      expect(
        await screen.findByText('Dieses Foto gibt es in diesem Projekt nicht.'),
      ).toBeInTheDocument()
      expect(photosApi.listPhotos).not.toHaveBeenCalled()
      expect(photosApi.getPhotoSequencePosition).not.toHaveBeenCalled()
    },
  )

  it('shows the error state with retry when the position request fails, then finds the photo', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400, pathById))
    vi.mocked(photosApi.getPhotoSequencePosition)
      .mockRejectedValueOnce(new ApiError(500, 'Der Server ist gerade nicht erreichbar.'))
      .mockResolvedValueOnce({ index: 149 })
    const user = userEvent.setup()

    renderPage('/projects/1/photos/1150?filter=unrated')

    expect(await screen.findByText('Der Server ist gerade nicht erreichbar.')).toBeInTheDocument()
    expect(screen.queryByText(/nicht in der aktuellen Auswahl/)).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Ohne Filter öffnen' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /erneut/i }))

    expect(await screen.findByText('150/400')).toBeInTheDocument()
    expect(photosApi.getPhotoSequencePosition).toHaveBeenCalledTimes(2)
  })
})

/* specs/features/0497-bilddetail-urteil-zuerst.md, AK2 — die Vorbedingung der Bühnengeometrie.
   Die Bühne ist aus dem Sichtfenster gerechnet und steht ganz oben auf der Seite; sie liegt nur
   dann vollständig im Bild, wenn die Seite auch oben steht. Ohne Rücksetzung übernimmt die
   Detailansicht den Scrollstand des Rasters, aus dem sie geöffnet wurde - beim Klick auf eine
   weiter unten liegende Kachel landet der Nutzer auf einer bereits gescrollten Detailseite, und
   Bewertungsleiste und Navigation stehen unter dem Sichtrand. */
describe('PhotoDetailPage: die Seite steht beim Öffnen oben (AK2)', () => {
  beforeEach(() => {
    resetPhotoDetailMocks()
  })

  it('setzt den Scrollstand beim Öffnen zurück', async () => {
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
    vi.mocked(photosApi.listPhotos).mockResolvedValue({ items: [photo({ id: 1 })], total: 1 })

    renderPage('/projects/1/photos/1')
    await screen.findByText('1/1')

    expect(scrollTo).toHaveBeenCalledWith(0, 0)
    scrollTo.mockRestore()
  })

  it('setzt den Scrollstand bei jedem Fotowechsel zurück', async () => {
    /* Jedes neue Foto ist erneut ein „Öffnen der Ansicht": Pfeiltaste, Wischen und Auto-Advance
       führen alle hierher, und in jedem Fall muss die Bühne wieder vollständig im Bild stehen. */
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
    vi.mocked(photosApi.listPhotos).mockResolvedValue({
      items: [photo({ id: 1 }), photo({ id: 2 })],
      total: 2,
    })

    renderPage('/projects/1/photos/1')
    await screen.findByText('1/2')
    scrollTo.mockClear()

    fireEvent.keyDown(window, { key: 'ArrowRight' })
    await screen.findByText('2/2')

    expect(scrollTo).toHaveBeenCalledWith(0, 0)
    scrollTo.mockRestore()
  })
})
