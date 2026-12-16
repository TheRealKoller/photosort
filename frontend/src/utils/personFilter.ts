import type { PhotoOut } from '../api/types'

/**
 * Der Personenfilter als reine Funktionen: `?person=<id>`, beliebig oft bis
 * `MAX_PERSON_FILTER_IDS`. Im Bildbestand geht die Auswahl an den Server; im Album-Entwurf blendet
 * sie clientseitig über `PhotoOut.persons` aus, damit die Zählung des Entwurfs unverändert bleibt.
 */
export const PERSON_PARAM = 'person'

/** Höchstens so viele Werte sendet die Oberfläche je Abfrage (`MAX_PERSON_FILTER_IDS` des Servers). */
export const MAX_PERSON_FILTER_IDS = 100

/** Dieselbe Obergrenze wie `MAX_QUERY_POSITION` des Servers. */
const MAX_PERSON_ID = 1_000_000_000

/** Positive, ganzzahlige, verschiedene Ids in der Reihenfolge der Adresse, gekappt auf
 * `MAX_PERSON_FILTER_IDS`. Alles andere fällt weg - ungültige Werte werden nie gesendet. */
export function parsePersonIds(params: URLSearchParams): number[] {
  const ids: number[] = []
  for (const raw of params.getAll(PERSON_PARAM)) {
    if (!/^[1-9]\d{0,9}$/.test(raw)) {
      continue
    }
    const id = Number(raw)
    if (id > MAX_PERSON_ID || ids.includes(id)) {
      continue
    }
    if (ids.length >= MAX_PERSON_FILTER_IDS) {
      break
    }
    ids.push(id)
  }
  return ids
}

/** Setzt die Auswahl in eine Kopie der Adressparameter; eine leere Auswahl entfernt sie. */
export function withPersonIds(params: URLSearchParams, ids: readonly number[]): URLSearchParams {
  const next = new URLSearchParams(params)
  next.delete(PERSON_PARAM)
  for (const id of ids) {
    next.append(PERSON_PARAM, String(id))
  }
  return next
}

/** Trägt das Foto JEDE gewählte Person wirksam? Ein von Hand entfernter Name fehlt in `persons`. */
export function carriesPersons(photo: PhotoOut, ids: readonly number[]): boolean {
  return ids.every((id) => photo.persons.some((entry) => entry.person_id === id))
}

export function filterByPersons(photos: readonly PhotoOut[], ids: readonly number[]): PhotoOut[] {
  return ids.length === 0 ? [...photos] : photos.filter((photo) => carriesPersons(photo, ids))
}
