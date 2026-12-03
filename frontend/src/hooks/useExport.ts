import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  getExportPreview,
  getExportRawPreview,
  getExportRun,
  listExportRuns,
  triggerExport,
} from '../api/export'
import { operationsQueryKey } from '../api/operations'
import type { ExportRunSummary } from '../api/types'
import { useProjectQuery } from './useProjects'
import { useTriggerConfirmation } from './useTriggerConfirmation'

/**
 * Das Detail EINES Laufs. Beendete Läufe sind unveränderlich: `staleTime: Infinity` und
 * `refetchOnMount: false` sorgen dafür, dass ein erneut aufgeklappter Lauf nicht neu geladen
 * wird. Derselbe Query-Key teilt den Cache mit dem Export-Block - kein Doppelabruf des letzten
 * Laufs.
 */
export function useExportRunDetail(
  projectId: number,
  runId: number | null,
  enabled: boolean = runId !== null,
) {
  return useQuery({
    queryKey: ['export-run', projectId, runId],
    queryFn: () => getExportRun(projectId, runId as number),
    enabled: enabled && runId !== null,
    staleTime: Infinity,
    refetchOnMount: false,
  })
}

/**
 * Die Läufe des Projekts für das Archiv. Geladen wird erst beim Öffnen (`enabled`) und bei jedem
 * Öffnen neu - kein Polling, kein Abruf beim Seitenaufbau.
 */
export function useExportRuns(projectId: number, open: boolean) {
  return useQuery({
    queryKey: ['export-runs', projectId],
    queryFn: () => listExportRuns(projectId),
    enabled: open,
  })
}

/**
 * Der Export der Endauswahl: die Antworten der Story an derselben Stelle.
 *
 * - Anzahl VORHER: `getExportPreview` (server-autoritativ, exakt die Menge, die der Export nimmt).
 *   Die RAW-Zahl ist ein EIGENER Abruf: er läuft nur bei eingeschaltetem Schalter und nicht
 *   leerer Auswahl, damit die Fotozahl nie an der Erreichbarkeit von OpenCloud hängt.
 * - Laufzustand WAEHREND: `ProjectOut.last_export_run` ueber `useProjectQuery` (pollt bei
 *   `status === "running"`, Muster `last_scan`); `useTriggerConfirmation` ueberbrueckt das Fenster
 *   zwischen 202 und erstem bestaetigendem Poll.
 * - Bestaetigung DANACH: der letzte Lauf plus `getExportRun` fuer die vollstaendige Zuordnung.
 */
export function useExport(projectId: number, includeRaw: boolean) {
  const queryClient = useQueryClient()

  const project = useProjectQuery(projectId)

  const preview = useQuery({
    queryKey: ['export-preview', projectId],
    queryFn: () => getExportPreview(projectId),
  })

  const rawPreview = useQuery({
    queryKey: ['export-preview-raw', projectId],
    queryFn: () => getExportRawPreview(projectId),
    enabled: includeRaw && (preview.data?.photo_count ?? 0) > 0,
  })

  const lastRun: ExportRunSummary | null = project.data?.last_export_run ?? null
  const runId = lastRun?.id ?? null

  // VOR der Mutation: `setAwaiting` muss im `onError` der Mutation erreichbar sein. Ohne dieses
  // Zuruecksetzen bliebe `awaiting` nach einem fehlgeschlagenen Trigger dauerhaft `true` - der
  // Ausloeser waere permanent gesperrt (Muster ScanStepPage).
  const [awaiting, setAwaiting] = useTriggerConfirmation(
    lastRun?.status ?? null,
    lastRun?.started_at ?? null,
    () => project.refetch(),
  )

  const trigger = useMutation({
    mutationFn: () => triggerExport(projectId, includeRaw),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['project', projectId] })
      // Der angenommene Vorgang steht sofort in der Projektleiste.
      void queryClient.invalidateQueries({ queryKey: operationsQueryKey(projectId) })
    },
    onError: () => setAwaiting(false),
  })

  // Die Zuordnung gibt es erst DANACH - waehrend des Laufs und solange er wartet ist der Plan
  // noch nicht geschrieben.
  const runDetail = useExportRunDetail(
    projectId,
    runId,
    lastRun !== null && lastRun.status !== 'running' && lastRun.status !== 'queued',
  )

  return { project, preview, rawPreview, trigger, lastRun, runDetail, awaiting, setAwaiting }
}
