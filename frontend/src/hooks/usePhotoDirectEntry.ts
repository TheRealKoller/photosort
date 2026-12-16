import { useEffect, useRef, useState } from 'react'

import { ApiError } from '../api/client'
import type { PhotoListOut, PhotoOut, RatingFilter } from '../api/types'
import { PHOTOS_PAGE_SIZE, usePhotoSequencePositionQuery } from './usePhotos'

export type DirectEntryState = 'found' | 'locating' | 'not-in-filter' | 'not-in-project'

interface SequenceSnapshot {
  isSuccess: boolean
  isFetching: boolean
  hasNextPage: boolean
  fetchNextPage: () => Promise<{
    data?: { pages: PhotoListOut[] }
    hasNextPage: boolean
    isError: boolean
  }>
}

interface DirectEntryOptions {
  projectId: number
  /** Bereits streng gelesen (`parsePhotoId`); `null` = keine gültige Id. */
  photoId: number | null
  ratingStatus: RatingFilter | undefined
  personIds: readonly number[]
  /** Die geladene Folge - derselbe Cache-Eintrag wie im Grid, immer ab Offset 0. */
  photos: readonly PhotoOut[]
  total: number
  sequence: SequenceSnapshot
}

/**
 * Der Direkteinstieg in die Detailseite: Steht das Foto nicht in den geladenen Seiten, wird seine
 * Stelle abgefragt und die Folge mit `fetchNextPage` nachgeladen, bis die Stelle geladen ist.
 * Zähler und Blättern laufen danach unverändert über dieselbe Folge wie beim Weg über das Grid.
 *
 * Die Nachladeschleife ist begrenzt (S8): höchstens `ceil(total / PHOTOS_PAGE_SIZE)` Abrufe, streng
 * nacheinander, und eine Ref-Sperre verhindert eine zweite parallele Schleife (StrictMode,
 * Invalidierung während der Suche). Sie bricht bei `!hasNextPage`, einem Fehler oder Unmount ab.
 * Steht das Foto danach nicht in der Folge, haben sich die Daten geändert: `'not-in-filter'`, ohne
 * zweite Positionsabfrage. Ohne diese Grenzen wird ein Server, der stets weitere Seiten ankündigt,
 * mit Anfragen geflutet.
 */
export function usePhotoDirectEntry({
  projectId,
  photoId,
  ratingStatus,
  personIds,
  photos,
  total,
  sequence,
}: DirectEntryOptions): DirectEntryState {
  const found = photoId !== null && photos.some((photo) => photo.id === photoId)
  const position = usePhotoSequencePositionQuery(
    projectId,
    photoId,
    ratingStatus,
    personIds,
    !found && sequence.isSuccess && !sequence.isFetching,
  )
  const index = position.data?.index ?? null
  const searchKey = [photoId, ratingStatus ?? null, ...personIds].join('|')
  const [exhaustedKey, setExhaustedKey] = useState<string | null>(null)
  const exhausted = exhaustedKey === searchKey
  const loopRunning = useRef(false)
  const mounted = useRef(true)

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
    }
  }, [])

  const needsLoop =
    !found &&
    !exhausted &&
    index !== null &&
    index >= photos.length &&
    sequence.hasNextPage &&
    sequence.isSuccess &&
    !position.isFetching

  const { fetchNextPage } = sequence
  useEffect(() => {
    if (!needsLoop || loopRunning.current) {
      return
    }
    loopRunning.current = true
    const maxFetches = Math.ceil(total / PHOTOS_PAGE_SIZE)
    void (async () => {
      let loaded = photos.length
      let hasNext = true
      let ids: number[] = []
      for (let fetches = 0; loaded <= index && hasNext && fetches < maxFetches; fetches += 1) {
        const result = await fetchNextPage()
        if (!mounted.current || result.isError) {
          break
        }
        ids = result.data?.pages.flatMap((page) => page.items.map((photo) => photo.id)) ?? []
        loaded = ids.length
        hasNext = result.hasNextPage
      }
      loopRunning.current = false
      if (mounted.current && !ids.includes(photoId as number)) {
        setExhaustedKey(searchKey)
      }
    })()
    // Die Schleife startet einmal je Suchlage; ihr eigenes Nachladen ändert `photos` und darf sie
    // weder abbrechen noch neu starten - die Ref-Sperre und `mounted` tragen das.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [needsLoop, searchKey])

  if (found) {
    return 'found'
  }
  if (photoId === null) {
    return 'not-in-project'
  }
  if (position.error instanceof ApiError && position.error.status === 404) {
    return 'not-in-project'
  }
  if (exhausted || position.isError) {
    return 'not-in-filter'
  }
  if (!sequence.isSuccess || position.isPending || position.isFetching) {
    return 'locating'
  }
  if (index === null) {
    return 'not-in-filter'
  }
  if (index >= photos.length && (sequence.hasNextPage || loopRunning.current)) {
    return 'locating'
  }
  if (sequence.isFetching) {
    return 'locating'
  }
  return 'not-in-filter'
}
