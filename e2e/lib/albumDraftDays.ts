/**
 * Rücksetzung des EIGENEN Tagesstands im Album-Entwurf eines Demo-Projekts
 * (specs/features/0659-tagesfortschritt-im-album-entwurf.md).
 *
 * Alle Specs teilen sich EINEN geseedeten Datenbestand (`workers: 1`). Ein Spec, der schreibt, muss
 * ihn deshalb in seinem `finally` zurückgeben. Zurückgesetzt wird über die API, nicht über die
 * Oberfläche: Die Rücksetzung muss auch dann greifen, wenn genau die Oberfläche der Grund des
 * Fehlschlags ist.
 *
 * Der Vorzustand ist der eigene Tagesstand aus `GET …/album-draft/days`. Die Zuklapp-Menge wird als
 * Ganzes ersetzt, die Markierungen einzeln gesetzt bzw. entfernt - genau die Wege der Oberfläche.
 */

import type { Page } from '@playwright/test'

import { TOKEN_STORAGE_KEY } from './authState.ts'

const API_PREFIX = '/api'

export interface OwnDayState {
  collapsed: string[]
  done: string[]
}

async function authHeader(page: Page): Promise<Record<string, string>> {
  const token = await page.evaluate((key) => window.localStorage.getItem(key), TOKEN_STORAGE_KEY)
  if (token === null) {
    throw new Error(
      'Kein Anmelde-Token im Browser - der Tagesstand kann nicht zurückgesetzt werden.',
    )
  }
  return { Authorization: `Bearer ${token}` }
}

function daysPath(projectId: number): string {
  return `${API_PREFIX}/projects/${projectId}/album-draft/days`
}

/** Liest den eigenen Tagesstand. Die Seite muss auf der App-Origin stehen. */
export async function readOwnDayState(page: Page, projectId: number): Promise<OwnDayState> {
  const response = await page.request.get(daysPath(projectId), {
    headers: await authHeader(page),
  })
  if (!response.ok()) {
    throw new Error(`album-draft/days antwortete ${response.status()}`)
  }
  const body = (await response.json()) as OwnDayState
  return { collapsed: body.collapsed, done: body.done }
}

/** Schreibt den Vorzustand zurück: Zuklapp-Menge als Ganzes, Markierungen einzeln. */
export async function restoreOwnDayState(
  page: Page,
  projectId: number,
  before: OwnDayState,
): Promise<void> {
  const headers = await authHeader(page)
  const collapsed = await page.request.put(`${daysPath(projectId)}/collapsed`, {
    headers,
    data: { days: before.collapsed },
  })
  if (!collapsed.ok()) {
    throw new Error(`Rücksetzung der zugeklappten Tage antwortete ${collapsed.status()}`)
  }

  const now = await readOwnDayState(page, projectId)
  for (const day of now.done) {
    if (before.done.includes(day)) {
      continue
    }
    const response = await page.request.delete(`${daysPath(projectId)}/done/${day}`, { headers })
    if (!response.ok()) {
      throw new Error(`Rücksetzung der Markierung ${day} antwortete ${response.status()}`)
    }
  }
  for (const day of before.done) {
    if (now.done.includes(day)) {
      continue
    }
    const response = await page.request.put(`${daysPath(projectId)}/done/${day}`, { headers })
    if (!response.ok()) {
      throw new Error(`Wiederherstellung der Markierung ${day} antwortete ${response.status()}`)
    }
  }
}
