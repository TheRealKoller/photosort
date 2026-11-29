import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  getAlbumDraftDays,
  markDayDone,
  setCollapsedDays,
  unmarkDayDone,
} from '../api/albumDraftDays'
import type { AlbumDraftDaysOut } from '../api/types'
import { decodeUsername } from '../auth/jwt'
import { getToken } from '../auth/token'

/**
 * Schlüssel EINSCHLIESSLICH des Nutzernamens: Der Abfrage-Cache überlebt eine Abmeldung im selben
 * Tab, und ohne den Namen sähe die nächste Person den Tagesstand der vorigen. `decodeUsername`
 * trennt nur den Cache und trägt keine Zugriffsentscheidung.
 *
 * Der Schlüssel liegt bewusst außerhalb von `['photos', projectId]`: Eine Invalidierung des
 * Entwurfs reißt den Tagesstand damit nicht mit (er ändert sich nur durch die eigene Hand).
 */
export function albumDraftDaysQueryKey(projectId: number) {
  const token = getToken()
  return ['album-draft-days', token ? decodeUsername(token) : null, projectId] as const
}

type DayWrite =
  | { kind: 'collapsed'; dayKeys: string[] }
  | { kind: 'done'; dayKey: string }
  | { kind: 'undone'; dayKey: string }

export interface AlbumDraftDaysHook {
  days: AlbumDraftDaysOut | undefined
  isLoading: boolean
  isSuccess: boolean
  isError: boolean
  setCollapsedDays: (dayKeys: string[]) => Promise<void>
  markDayDone: (dayKey: string) => Promise<void>
  unmarkDayDone: (dayKey: string) => Promise<void>
}

/**
 * Der gespeicherte Tagesstand samt seiner drei Schreibwege.
 *
 * `retry: false`, damit ein Lesefehler sofort als Fehler ankommt (die Seite bleibt dann voll
 * bedienbar und sagt, dass der Stand nicht dauerhaft gemerkt ist). `staleTime: Infinity`, weil der
 * Stand sich nur durch die eigene Hand ändert.
 *
 * ALLE Schreibwege laufen in EINEM `scope` je Projekt: Zwei schnelle Klicks landen damit in ihrer
 * Aufrufreihenfolge auf dem Server. Ein Fehler wird als abgelehntes Promise weitergereicht - wo
 * der Hinweis lebt, entscheidet die Seite.
 *
 * Jeder ERFOLGREICHE Schreibweg schreibt seinen Stand in den Abfrage-Cache. Ohne das gälte der
 * Cache nach `staleTime: Infinity` beim nächsten Mount als frisch, die Seite startete aus der
 * Antwort des ERSTEN Besuchs, und der gerade gesetzte Haken verschwände ohne Zutun der Person.
 * Ohne bekannten Stand (Lesefehler) wird nichts geschrieben: Welche übrigen Tage gesetzt sind,
 * ist dann unbekannt, und der Hinweis der Seite bleibt richtig.
 */
export function useAlbumDraftDays(projectId: number): AlbumDraftDaysHook {
  const queryClient = useQueryClient()
  const key = albumDraftDaysQueryKey(projectId)
  const query = useQuery({
    queryKey: key,
    queryFn: () => getAlbumDraftDays(projectId),
    retry: false,
    staleTime: Infinity,
  })
  const mutation = useMutation({
    scope: { id: `album-draft-days-${projectId}` },
    mutationFn: async (write: DayWrite): Promise<void> => {
      if (write.kind === 'collapsed') {
        return setCollapsedDays(projectId, write.dayKeys)
      }
      if (write.kind === 'done') {
        return markDayDone(projectId, write.dayKey)
      }
      return unmarkDayDone(projectId, write.dayKey)
    },
  })

  function writeCache(next: (current: AlbumDraftDaysOut) => AlbumDraftDaysOut): void {
    const current = queryClient.getQueryData<AlbumDraftDaysOut>(key)
    if (current === undefined) {
      return
    }
    queryClient.setQueryData(key, next(current))
  }

  return {
    days: query.data,
    isLoading: query.isLoading,
    isSuccess: query.isSuccess,
    isError: query.isError,
    setCollapsedDays: (dayKeys) =>
      mutation.mutateAsync({ kind: 'collapsed', dayKeys }).then(() => {
        writeCache((current) => ({ ...current, collapsed: [...new Set(dayKeys)].sort() }))
      }),
    markDayDone: (dayKey) =>
      mutation.mutateAsync({ kind: 'done', dayKey }).then(() => {
        writeCache((current) => ({
          ...current,
          done: [...new Set([...current.done, dayKey])].sort(),
        }))
      }),
    unmarkDayDone: (dayKey) =>
      mutation.mutateAsync({ kind: 'undone', dayKey }).then(() => {
        writeCache((current) => ({
          ...current,
          done: current.done.filter((day) => day !== dayKey),
        }))
      }),
  }
}
