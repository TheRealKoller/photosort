import { useEffect } from 'react'
import type { SetURLSearchParams } from 'react-router'

import { parsePersonIds, withPersonIds } from '../utils/personFilter'
import { usePersonsQuery } from './usePersons'

/**
 * Der Personenfilter einer Ansicht über `?person=<id>`. Unbekannte oder inzwischen entfernte Ids
 * werden erst NACH dem Laden der Personen per `replace` aus der Adresse entfernt - solange die
 * Liste lädt, bleibt die Adresse unverändert. Die übrige Auswahl bleibt in der Reihenfolge von
 * `GET /persons` stehen.
 */
export function usePersonFilter(
  searchParams: URLSearchParams,
  setSearchParams: SetURLSearchParams,
) {
  const personsQuery = usePersonsQuery()
  const personIds = parsePersonIds(searchParams)
  const known = personsQuery.data
  const knownIds = known?.map((person) => person.id)
  const ordered =
    knownIds === undefined ? personIds : knownIds.filter((id) => personIds.includes(id))
  const needsReplace =
    known !== undefined &&
    (ordered.length !== personIds.length || ordered.join(',') !== personIds.join(','))

  useEffect(() => {
    if (!needsReplace || known === undefined) {
      return
    }
    const kept = known.map((person) => person.id).filter((id) => personIds.includes(id))
    setSearchParams(withPersonIds(searchParams, kept), { replace: true })
  }, [needsReplace, known, personIds, searchParams, setSearchParams])

  function setPersonIds(ids: readonly number[]): void {
    const next = knownIds === undefined ? [...ids] : knownIds.filter((id) => ids.includes(id))
    setSearchParams(withPersonIds(searchParams, next))
  }

  return { personsQuery, personIds: ordered, setPersonIds }
}
