import { apiFetch } from './client'
import type { AlbumDraftDaysOut } from './types'

/*
 * Der Tagesstand des Album-Entwurfs der angemeldeten Person. `projectId` ist eine geprüfte
 * Ganzzahl, nie ein Rohwert aus der Adresszeile: Ein Segment wie `1/../..` lenkte den
 * authentifizierten Schreibweg sonst auf einen anderen Pfad derselben API.
 *
 * SICHERHEIT: Diese Datei schreibt nichts in `localStorage`, `sessionStorage` oder IndexedDB -
 * der Stand gehört auf den Server, und ein Tagesschlüssel überlebte das Abmelden im Browserprofil.
 */

const DAYS_PATH = '/projects/{project_id}/album-draft/days'

export function getAlbumDraftDays(projectId: number): Promise<AlbumDraftDaysOut> {
  return apiFetch(DAYS_PATH, { pathParams: { project_id: projectId } })
}

/** Der vollständige Zuklapp-Zustand - ersetzt die eigene Menge, keine Einzeländerung. */
export function setCollapsedDays(projectId: number, dayKeys: string[]): Promise<void> {
  return apiFetch('/projects/{project_id}/album-draft/days/collapsed', {
    method: 'PUT',
    pathParams: { project_id: projectId },
    body: { days: dayKeys },
  })
}

export function markDayDone(projectId: number, dayKey: string): Promise<void> {
  return apiFetch('/projects/{project_id}/album-draft/days/done/{day}', {
    method: 'PUT',
    pathParams: { project_id: projectId, day: dayKey },
  })
}

export function unmarkDayDone(projectId: number, dayKey: string): Promise<void> {
  return apiFetch('/projects/{project_id}/album-draft/days/done/{day}', {
    method: 'DELETE',
    pathParams: { project_id: projectId, day: dayKey },
  })
}
