import { useMutation, useQuery } from '@tanstack/react-query'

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
 */
export function useAlbumDraftDays(projectId: number): AlbumDraftDaysHook {
  const query = useQuery({
    queryKey: albumDraftDaysQueryKey(projectId),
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

  return {
    days: query.data,
    isLoading: query.isLoading,
    isSuccess: query.isSuccess,
    isError: query.isError,
    setCollapsedDays: (dayKeys) =>
      mutation.mutateAsync({ kind: 'collapsed', dayKeys }).then(() => undefined),
    markDayDone: (dayKey) => mutation.mutateAsync({ kind: 'done', dayKey }).then(() => undefined),
    unmarkDayDone: (dayKey) =>
      mutation.mutateAsync({ kind: 'undone', dayKey }).then(() => undefined),
  }
}
