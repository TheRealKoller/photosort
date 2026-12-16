import { useEffect, useRef, useState } from 'react'

import { ApiError } from '../api/client'
import type { PhotoListOut, PhotoOut, RatingFilter } from '../api/types'
import { PHOTOS_PAGE_SIZE, usePhotoSequencePositionQuery } from './usePhotos'

export type DirectEntryState = 'found' | 'locating' | 'not-in-filter' | 'not-in-project' | 'error'

export interface DirectEntry {
  state: DirectEntryState
  /** Der Fehler der Positionsabfrage im Zustand `'error'`, sonst `null`. */
  error: Error | null
  /** Fragt die Position erneut ab - der Rückweg aus `'error'`. */
  retry: () => void
}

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
 * Invalidierung während der Suche). Sie bricht bei `!hasNextPage`, einem Fehler, einem Wechsel der
 * Suchlage oder Unmount ab. Steht das Foto danach nicht in der Folge, haben sich die Daten
 * geändert: `'not-in-filter'`, ohne zweite Positionsabfrage. Ohne diese Grenzen wird ein Server,
 * der stets weitere Seiten ankündigt, mit Anfragen geflutet. Ein Fehler der Positionsabfrage außer
 * 404 ist `'error'` mit `retry`, nie `'not-in-filter'`.
 */
export function usePhotoDirectEntry({
  projectId,
  photoId,
  ratingStatus,
  personIds,
  photos,
  total,
  sequence,
}: DirectEntryOptions): DirectEntry {
  const found = photoId !== null && photos.some((photo) => photo.id === photoId)
  const searchKey = [photoId, ratingStatus ?? null, ...personIds].join('|')
  const [exhaustedKey, setExhaustedKey] = useState<string | null>(null)
  const exhausted = exhaustedKey === searchKey
  // Aus bei erschöpfter Suche: Sonst fragte sie nach dem letzten Seitenabruf erneut ab, und ein
  // Fehler dieser überflüssigen Anfrage ersetzte das zutreffende "nicht in der Auswahl".
  const position = usePhotoSequencePositionQuery(
    projectId,
    photoId,
    ratingStatus,
    personIds,
    !found && !exhausted && sequence.isSuccess && !sequence.isFetching,
  )
  const index = position.data?.index ?? null
  // Zählt beendete Schleifen. Er steht in den Abhängigkeiten des Schleifeneffekts: Wechselt die
  // Suchlage, während eine Schleife läuft, kehrt der Effekt an der Sperre zurück - erst das Ende
  // der alten Schleife bewertet die neue Lage, sonst stünde die Seite dauerhaft auf "sucht".
  const [loopsDone, setLoopsDone] = useState(0)
  const loopRunning = useRef(false)
  const latestKey = useRef(searchKey)
  const mounted = useRef(true)

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
    }
  }, [])

  useEffect(() => {
    latestKey.current = searchKey
  }, [searchKey])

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
    const key = searchKey
    const maxFetches = Math.ceil(total / PHOTOS_PAGE_SIZE)
    void (async () => {
      let loaded = photos.length
      let hasNext = true
      let failed = false
      let ids: number[] = []
      for (let fetches = 0; loaded <= index && hasNext && fetches < maxFetches; fetches += 1) {
        const result = await fetchNextPage()
        if (!mounted.current || latestKey.current !== key) {
          break
        }
        if (result.isError) {
          // Kein Endzustand: Die Seite zeigt den Fehler der Folge; nach "Erneut versuchen" sucht
          // eine neue Schleife.
          failed = true
          break
        }
        ids = result.data?.pages.flatMap((page) => page.items.map((photo) => photo.id)) ?? []
        loaded = ids.length
        hasNext = result.hasNextPage
      }
      loopRunning.current = false
      if (!mounted.current) {
        return
      }
      if (!failed && latestKey.current === key && !ids.includes(photoId as number)) {
        setExhaustedKey(key)
      }
      setLoopsDone((done) => done + 1)
    })()
    // Die Schleife startet einmal je Suchlage; ihr eigenes Nachladen ändert `photos` und darf sie
    // weder abbrechen noch neu starten - die Ref-Sperre und `mounted` tragen das.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [needsLoop, searchKey, loopsDone])

  const state = ((): DirectEntryState => {
    if (found) {
      return 'found'
    }
    if (photoId === null) {
      return 'not-in-project'
    }
    if (position.error instanceof ApiError && position.error.status === 404) {
      return 'not-in-project'
    }
    // Ein Ausfall ist keine Aussage über den Filter: "nicht in der Auswahl" samt "Ohne Filter
    // öffnen" wäre hier genau die falsche Meldung, die der Direkteinstieg beseitigen soll.
    if (position.isError && !position.isFetching) {
      return 'error'
    }
    if (exhausted) {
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
  })()
  return {
    state,
    error: state === 'error' ? position.error : null,
    retry: () => void position.refetch(),
  }
}
