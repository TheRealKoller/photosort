import type { QueryClient } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import { StrictMode, type ReactNode } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../api/client'
import * as photosApi from '../api/photos'
import * as ratingsApi from '../api/ratings'
import type { RatingFilter } from '../api/types'
import { makePhoto, projectPages } from '../test/fixtures'
import { makeQueryClient, queryWrapper } from '../test/render'
import { parsePhotoId } from '../utils/photoId'
import { type DirectEntryState, usePhotoDirectEntry } from './usePhotoDirectEntry'
import { usePhotoSequenceQuery, useSetRatingMutation } from './usePhotos'

vi.mock('../api/photos')
vi.mock('../api/ratings')

function requestedOffsets(): number[] {
  return vi.mocked(photosApi.listPhotos).mock.calls.map(([, params]) => params?.offset ?? 0)
}

function useHarness(raw: string, ratingStatus?: RatingFilter, seen?: DirectEntryState[]) {
  const photoId = parsePhotoId(raw)
  const query = usePhotoSequenceQuery(1, ratingStatus, undefined, [], photoId !== null)
  const photos = query.data?.pages.flatMap((page) => page.items) ?? []
  const entry = usePhotoDirectEntry({
    projectId: 1,
    photoId,
    ratingStatus,
    personIds: [],
    photos,
    total: query.data?.pages[0]?.total ?? 0,
    sequence: query,
  })
  seen?.push(entry.state)
  const rate = useSetRatingMutation(1)
  return { state: entry.state, retry: entry.retry, photos, rate }
}

function setup(
  raw: string,
  options: {
    strict?: boolean
    ratingStatus?: RatingFilter
    prepare?: (queryClient: QueryClient) => void
  } = {},
) {
  const queryClient = makeQueryClient()
  options.prepare?.(queryClient)
  const Inner = queryWrapper(queryClient)
  const wrapper = options.strict
    ? ({ children }: { children: ReactNode }) => (
        <StrictMode>
          <Inner>{children}</Inner>
        </StrictMode>
      )
    : Inner
  const seen: DirectEntryState[] = []
  const rendered = renderHook(
    ({ raw: current }: { raw: string }) => useHarness(current, options.ratingStatus, seen),
    { wrapper, initialProps: { raw } },
  )
  return { ...rendered, seen, queryClient }
}

beforeEach(() => {
  vi.mocked(photosApi.listPhotos).mockReset()
  vi.mocked(photosApi.getPhotoSequencePosition).mockReset()
  vi.mocked(ratingsApi.setRating).mockReset()
})

describe('usePhotoDirectEntry', () => {
  it('finds a photo on the first page without asking for its position', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))

    const { result } = setup('1060')

    await waitFor(() => expect(result.current.state).toBe('found'))
    expect(photosApi.getPhotoSequencePosition).not.toHaveBeenCalled()
    expect(requestedOffsets()).toEqual([0])
  })

  it('loads exactly one more page for the photo at index 60', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: 60 })

    const { result } = setup('1061')

    await waitFor(() => expect(result.current.state).toBe('found'))
    expect(requestedOffsets()).toEqual([0, 60])
    expect(photosApi.getPhotoSequencePosition).toHaveBeenCalledTimes(1)
    expect(photosApi.getPhotoSequencePosition).toHaveBeenCalledWith(1, 1061, {
      ratingStatus: undefined,
      personIds: [],
    })
  })

  it('reaches photo 150 of 400 and never reports "not in filter" on the way', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: 149 })

    const { result, seen } = setup('1150')

    await waitFor(() => expect(result.current.state).toBe('found'))
    expect(requestedOffsets()).toEqual([0, 60, 120])
    expect(new Set(seen)).toEqual(new Set(['locating', 'found']))
  })

  it('reaches the last photo of an incomplete last page', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(130))
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: 129 })

    const { result } = setup('1130')

    await waitFor(() => expect(result.current.state).toBe('found'))
    expect(result.current.photos).toHaveLength(130)
  })

  it('reports "not in filter" when the photo belongs to the project but not the filter', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: null })

    const { result } = setup('9999', { ratingStatus: 'unrated' })

    await waitFor(() => expect(result.current.state).toBe('not-in-filter'))
    expect(requestedOffsets()).toEqual([0])
    expect(photosApi.getPhotoSequencePosition).toHaveBeenCalledWith(1, 9999, {
      ratingStatus: 'unrated',
      personIds: [],
    })
  })

  it('reports "not in project" on a 404', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))
    vi.mocked(photosApi.getPhotoSequencePosition).mockRejectedValue(
      new ApiError(404, 'Foto nicht gefunden.'),
    )

    const { result } = setup('9999')

    await waitFor(() => expect(result.current.state).toBe('not-in-project'))
  })

  it.each(['abc', '0', '-1', '1.5', '1e3', '01', ' 1', '1000000001', '99999999999999999999'])(
    'treats the id %j as "not in project" without any request',
    async (raw) => {
      vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))

      const { result } = setup(raw)

      expect(result.current.state).toBe('not-in-project')
      await Promise.resolve()
      expect(photosApi.listPhotos).not.toHaveBeenCalled()
      expect(photosApi.getPhotoSequencePosition).not.toHaveBeenCalled()
    },
  )

  it('ends in "not in filter" when the data changed during the search', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: 149 })
    const { result } = setup('1150')
    await waitFor(() => expect(requestedOffsets()).toEqual([0]))
    // Ab jetzt hat das Projekt nur noch 100 Fotos - das gesuchte ist verschwunden.
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(100))

    await waitFor(() => expect(result.current.state).toBe('not-in-filter'))
    expect(requestedOffsets()).toEqual([0, 60])
    expect(photosApi.getPhotoSequencePosition).toHaveBeenCalledTimes(1)
  })

  it('does not ask for the position again once a held-back page has exhausted the search', async () => {
    // Die erste Seite kommt aus einem Projekt mit 400 Fotos, jede weitere verzögert aus dem
    // inzwischen auf 100 Fotos geschrumpften - das gesuchte Foto ist verschwunden, die Suche
    // erschöpft.
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(100))
    const shrunk = vi.mocked(photosApi.listPhotos).getMockImplementation()!
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))
    const full = vi.mocked(photosApi.listPhotos).getMockImplementation()!
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    vi.mocked(photosApi.listPhotos).mockImplementation(async (projectId, params) => {
      if ((params?.offset ?? 0) === 0) {
        return full(projectId, params)
      }
      await gate
      return shrunk(projectId, params)
    })
    vi.mocked(photosApi.getPhotoSequencePosition)
      .mockResolvedValueOnce({ index: 149 })
      .mockRejectedValue(new ApiError(500, 'Interner Fehler.'))
    const { result } = setup('1150')
    await waitFor(() => expect(requestedOffsets()).toEqual([0, 60]))

    release()

    await waitFor(() => expect(result.current.state).toBe('not-in-filter'))
    await act(() => new Promise<void>((resolve) => setTimeout(resolve, 50)))
    expect(result.current.state).toBe('not-in-filter')
    expect(photosApi.getPhotoSequencePosition).toHaveBeenCalledTimes(1)
  })

  it('stops after ceil(total / page size) fetches even if the server keeps announcing more', async () => {
    // Jede Seite behauptet, es kaeme noch eine - die Schleife darf dem nicht endlos folgen.
    vi.mocked(photosApi.listPhotos).mockImplementation((_projectId, params = {}) => {
      const offset = params.offset ?? 0
      return Promise.resolve({
        items: Array.from({ length: 60 }, (_, i) => makePhoto({ id: 1001 + offset + i })),
        total: offset + 150,
      })
    })
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: 5000 })

    const { result } = setup('6001')

    await waitFor(() => expect(result.current.state).toBe('not-in-filter'))
    expect(requestedOffsets()).toEqual([0, 60, 120, 180])
  })

  it('requests every offset exactly once under StrictMode', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: 249 })

    const { result } = setup('1250', { strict: true })

    await waitFor(() => expect(result.current.state).toBe('found'))
    expect(requestedOffsets()).toEqual([0, 60, 120, 180, 240])
  })

  it('does not start a second loop when the position is invalidated during the search', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: 149 })
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    const serve = vi.mocked(photosApi.listPhotos).getMockImplementation()!
    vi.mocked(photosApi.listPhotos).mockImplementation(async (projectId, params) => {
      if (params?.offset === 60) {
        await gate
      }
      return serve(projectId, params)
    })
    const { result, queryClient } = setup('1150')
    await waitFor(() => expect(requestedOffsets()).toEqual([0, 60]))

    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ['photos', 1, 'sequence-position'] })
    })
    release()

    await waitFor(() => expect(result.current.state).toBe('found'))
    expect(requestedOffsets()).toEqual([0, 60, 120])
  })

  it('asks for the position again after a rating invalidates the project lists', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValue({ index: null })
    vi.mocked(ratingsApi.setRating).mockResolvedValue({} as never)
    const { result } = setup('9999', { ratingStatus: 'unrated' })
    await waitFor(() => expect(result.current.state).toBe('not-in-filter'))

    await act(async () => {
      await result.current.rate.mutateAsync({ photoId: 9999, status: 'album_worthy' })
    })

    await waitFor(() => expect(photosApi.getPhotoSequencePosition).toHaveBeenCalledTimes(2))
  })

  it('finds a second photo whose link arrives while the search for the first is running', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))
    vi.mocked(photosApi.getPhotoSequencePosition).mockImplementation((_projectId, photoId) =>
      Promise.resolve({ index: photoId - 1001 }),
    )
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    const serve = vi.mocked(photosApi.listPhotos).getMockImplementation()!
    vi.mocked(photosApi.listPhotos).mockImplementation(async (projectId, params) => {
      if (params?.offset === 60) {
        await gate
      }
      return serve(projectId, params)
    })
    // B's Stelle steht schon bereit, während A's Schleife noch läuft - wie eine Positionsantwort,
    // die zwischen zwei Abrufen der Schleife eintrifft. Der Effekt für B trifft so auf die Sperre.
    const { result, rerender } = setup('1150', {
      prepare: (queryClient) => {
        queryClient.setQueryDefaults(['photos', 1, 'sequence-position'], { staleTime: Infinity })
        queryClient.setQueryData(['photos', 1, 'sequence-position', 1250, null], { index: 249 })
      },
    })
    await waitFor(() => expect(requestedOffsets()).toEqual([0, 60]))

    rerender({ raw: '1250' })
    release()

    await waitFor(() => expect(result.current.state).toBe('found'))
    expect(result.current.photos.some((photo) => photo.id === 1250)).toBe(true)
    expect(requestedOffsets()).toEqual([0, 60, 120, 180, 240])
  })

  it('turns a failed position request into an error that retry recovers from', async () => {
    vi.mocked(photosApi.listPhotos).mockImplementation(projectPages(400))
    vi.mocked(photosApi.getPhotoSequencePosition).mockRejectedValueOnce(
      new ApiError(500, 'Interner Fehler.'),
    )
    vi.mocked(photosApi.getPhotoSequencePosition).mockResolvedValueOnce({ index: 60 })

    const { result, seen } = setup('1061', { ratingStatus: 'unrated' })

    await waitFor(() => expect(result.current.state).toBe('error'))
    expect(seen).not.toContain('not-in-filter')

    act(() => result.current.retry())

    await waitFor(() => expect(result.current.state).toBe('found'))
    expect(photosApi.getPhotoSequencePosition).toHaveBeenCalledTimes(2)
  })
})
