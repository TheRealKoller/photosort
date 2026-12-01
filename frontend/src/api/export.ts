import { apiFetch } from './client'
import type {
  ExportPreviewOut,
  ExportRawPreviewOut,
  ExportRunDetailOut,
  ExportRunSummary,
  TriggerQueuedOut,
} from './types'

/**
 * Die Anzahl der Endauswahl-Fotos vor dem Auslösen - server-autoritativ: exakt die Menge, die der
 * Export gleich nimmt (`backend final_selection.py::included_photos`). Das Frontend zählt die
 * Anzahl nie selbst aus der geladenen Endauswahl-Antwort.
 */
export function getExportPreview(projectId: number): Promise<ExportPreviewOut> {
  return apiFetch('/projects/{project_id}/export-preview', {
    pathParams: { project_id: projectId },
  })
}

/**
 * Die Zahl der RAW-Partner derselben Auswahl - ein eigener Endpunkt, damit die Fotozahl nie an
 * der Erreichbarkeit von OpenCloud hängt. Bearbeitungsdateien zählen nicht mit.
 */
export function getExportRawPreview(projectId: number): Promise<ExportRawPreviewOut> {
  return apiFetch('/projects/{project_id}/export-preview/raw', {
    pathParams: { project_id: projectId },
  })
}

/**
 * Der Auslöser. Antwortet 202; der Lauf selbst ist ein Hintergrund-Job, dessen Zustand über
 * `ProjectOut.last_export_run` gepollt wird. `includeRaw` ist Pflicht: es wird immer die ganze
 * Endauswahl exportiert, nie eine Auswahl einzelner Fotos.
 */
export function triggerExport(projectId: number, includeRaw: boolean): Promise<TriggerQueuedOut> {
  return apiFetch('/projects/{project_id}/export', {
    method: 'POST',
    pathParams: { project_id: projectId },
    body: { include_raw: includeRaw },
  })
}

/**
 * Alle Läufe des Projekts, den jüngsten zuerst - die Quelle des Archivs. Serverreihenfolge,
 * keine Filterung im Client.
 */
export function listExportRuns(projectId: number): Promise<ExportRunSummary[]> {
  return apiFetch('/projects/{project_id}/exports', {
    pathParams: { project_id: projectId },
  })
}

/**
 * Der Lauf samt JEDER Zeile des eingefrorenen Plans (Art, Quelle, Ziel, Kopierstand, Fehler).
 */
export function getExportRun(projectId: number, runId: number): Promise<ExportRunDetailOut> {
  return apiFetch('/projects/{project_id}/exports/{run_id}', {
    pathParams: { project_id: projectId, run_id: runId },
  })
}
