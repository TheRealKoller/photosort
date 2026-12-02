import { renderHook, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as albumSelectionApi from '../api/albumSelection'
import type { AlbumSelectionOut, PhotoOut } from '../api/types'
import { useAlbumDecisionMutation, useAlbumSelectionQuery } from './useAlbumSelection'
import { makePhoto } from '../test/fixtures'
import { makeQueryClient, queryWrapper } from '../test/render'

vi.mock('../api/albumSelection')

function photo(overrides: Partial<PhotoOut> = {}): PhotoOut {
  return makePhoto({
    relative_path: '1.jpg',
    ...overrides,
  })
}

function selection(items: PhotoOut[]): AlbumSelectionOut {
  return {
    participants: [
      { user_id: 1, username: 'daniel' },
      { user_id: 2, username: 'nora' },
    ],
    has_proposal: true,
    items,
  }
}

function sharedClient() {
  const queryClient = makeQueryClient()
  const wrapper = queryWrapper(queryClient)
  return { queryClient, wrapper }
}

beforeEach(() => {
  vi.mocked(albumSelectionApi.getAlbumSelection).mockReset()
  vi.mocked(albumSelectionApi.setAlbumDecision).mockReset()
})

describe('useAlbumSelectionQuery', () => {
  it('reads the selection under the broad photos prefix of the project', async () => {
    vi.mocked(albumSelectionApi.getAlbumSelection).mockResolvedValue(selection([photo()]))
    const { queryClient, wrapper } = sharedClient()

    const { result } = renderHook(() => useAlbumSelectionQuery(7), { wrapper })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))

    expect(albumSelectionApi.getAlbumSelection).toHaveBeenCalledWith(7)
    // Derselbe breite Praefix wie ueberall: eine Bewertung aus Raster/Einzelbild/Entwurf
    // invalidiert ihn mit.
    expect(queryClient.getQueryData<AlbumSelectionOut>(['photos', 7, 'selection'])).toBeDefined()
  })
})

describe('useAlbumDecisionMutation', () => {
  it('writes the affected entry FORWARD and reloads the selection not at all', async () => {
    // Zusicherung 25: Entscheiden laedt nicht nach. Der Zaehler auf `getAlbumSelection` traegt
    // die Zusage - eine breite Invalidierung traefe den eigenen Schluessel mit, und das
    // entschiedene Bild spraenge aus der Ergebnissicht.
    vi.mocked(albumSelectionApi.getAlbumSelection).mockResolvedValue(
      selection([photo({ id: 1, contested: true }), photo({ id: 2 })]),
    )
    vi.mocked(albumSelectionApi.setAlbumDecision).mockResolvedValue({
      photo_id: 1,
      included: true,
      updated_at: '2026-09-13T10:00:00',
    })
    const { queryClient, wrapper } = sharedClient()
    const query = renderHook(() => useAlbumSelectionQuery(7), { wrapper })
    await waitFor(() => expect(query.result.current.isSuccess).toBe(true))
    const callsBefore = vi.mocked(albumSelectionApi.getAlbumSelection).mock.calls.length

    const { result } = renderHook(() => useAlbumDecisionMutation(7), { wrapper })
    await result.current.mutateAsync({ photoId: 1, included: true })

    expect(albumSelectionApi.setAlbumDecision).toHaveBeenCalledWith(1, true)
    const cached = queryClient.getQueryData<AlbumSelectionOut>(['photos', 7, 'selection'])
    expect(cached?.items.map((item) => item.id)).toEqual([1, 2])
    expect(cached?.items[0].final_selection_decision).toBe(true)
    expect(cached?.items[0].in_final_selection).toBe(true)
    expect(cached?.items[0].contested).toBe(false)
    expect(vi.mocked(albumSelectionApi.getAlbumSelection).mock.calls.length).toBe(callsBefore)
  })

  it('invalidates the OTHER photo queries of the project and spares its own key', async () => {
    // Zwei Schluessel, einer unangetastet, einer invalidiert - sonst stuenden zwei Wahrheiten
    // ueber dasselbe Foto nebeneinander.
    vi.mocked(albumSelectionApi.setAlbumDecision).mockResolvedValue({
      photo_id: 1,
      included: false,
      updated_at: '2026-09-13T10:00:00',
    })
    const { queryClient, wrapper } = sharedClient()
    queryClient.setQueryData(['photos', 7, 'selection'], selection([photo({ id: 1 })]))
    queryClient.setQueryData(['photos', 7, null], { items: [], total: 0 })
    const invalidated: unknown[][] = []
    vi.spyOn(queryClient, 'invalidateQueries').mockImplementation((filters) => {
      const predicate = filters?.predicate
      const prefix = filters?.queryKey
      for (const query of queryClient.getQueryCache().getAll()) {
        const matchesKey =
          prefix === undefined || prefix.every((part, index) => query.queryKey[index] === part)
        const matchesPredicate = predicate === undefined || predicate(query)
        if (matchesKey && matchesPredicate) {
          invalidated.push([...query.queryKey])
        }
      }
      return Promise.resolve()
    })

    const { result } = renderHook(() => useAlbumDecisionMutation(7), { wrapper })
    await result.current.mutateAsync({ photoId: 1, included: false })

    expect(invalidated).toContainEqual(['photos', 7, null])
    expect(invalidated).not.toContainEqual(['photos', 7, 'selection'])
  })

  it('invalidates the export preview count when a decision changes the selection', async () => {
    // Die Anzahl „N Fotos" im Export-Ausloeser kommt aus `getExportPreview` unter einem ANDEREN
    // Schlüssel als die Endauswahl-Antwort - eine Entscheidung muss sie nachziehen (Spec 0263).
    vi.mocked(albumSelectionApi.setAlbumDecision).mockResolvedValue({
      photo_id: 1,
      included: false,
      updated_at: '2026-09-13T10:00:00',
    })
    const { queryClient, wrapper } = sharedClient()
    queryClient.setQueryData(['export-preview', 7], { photo_count: 3 })

    const { result } = renderHook(() => useAlbumDecisionMutation(7), { wrapper })
    await result.current.mutateAsync({ photoId: 1, included: false })

    expect(queryClient.getQueryState(['export-preview', 7])?.isInvalidated).toBe(true)
  })

  it('invalidates the RAW preview count together with the photo count', async () => {
    // Die RAW-Zahl haengt an derselben inkludierten Menge; ohne Invalidierung bliebe sie nach
    // einer Auswahländerung veraltet (Spec 0600).
    vi.mocked(albumSelectionApi.setAlbumDecision).mockResolvedValue({
      photo_id: 1,
      included: false,
      updated_at: '2026-09-13T10:00:00',
    })
    const { queryClient, wrapper } = sharedClient()
    queryClient.setQueryData(['export-preview-raw', 7], { raw_count: 4 })

    const { result } = renderHook(() => useAlbumDecisionMutation(7), { wrapper })
    await result.current.mutateAsync({ photoId: 1, included: false })

    expect(queryClient.getQueryState(['export-preview-raw', 7])?.isInvalidated).toBe(true)
  })

  it('leaves the cache alone when nothing is loaded yet', async () => {
    vi.mocked(albumSelectionApi.setAlbumDecision).mockResolvedValue({
      photo_id: 1,
      included: true,
      updated_at: '2026-09-13T10:00:00',
    })
    const { queryClient, wrapper } = sharedClient()

    const { result } = renderHook(() => useAlbumDecisionMutation(7), { wrapper })
    await result.current.mutateAsync({ photoId: 1, included: true })

    expect(queryClient.getQueryData(['photos', 7, 'selection'])).toBeUndefined()
  })
})
