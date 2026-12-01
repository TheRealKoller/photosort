import { useId, useState } from 'react'

import { ApiError } from '../api/client'
import { useCancelRequestFocus } from '../hooks/useCancelRequestFocus'
import { useExport } from '../hooks/useExport'
import { useCancelOperation } from '../hooks/useOperations'
import { formatDateTime } from '../utils/formatStats'
import {
  EXPORT_ARCHIVE_TRIGGER,
  EXPORT_CANCELLED_BEFORE_START_TEXT,
  EXPORT_FOLDER_STAYS_TEXT,
  EXPORT_HEADING,
  EXPORT_KIND_LABELS,
  EXPORT_RAW_PREVIEW_ERROR,
  EXPORT_RAW_PREVIEW_LOADING,
  EXPORT_RAW_TOGGLE_LABEL,
  exportRawSummary,
  failedCompanionsTitle,
  failedPhotosTitle,
  photoCountLabel,
  rawFileCountLabel,
} from '../utils/exportTexts'
import { CANCEL_TEXTS, cancelRequestedText, waitingText } from '../utils/operationTexts'
import { QUEUED_TRIGGER_LABEL } from '../utils/stepActionTexts'
import { ExportArchive } from './ExportArchive'
import { OperationCancelButton } from './OperationCancelButton'
import { RerunBlock } from './RerunBlock'
import { Alert } from './ui/alert'
import { Button } from './ui/button'
import { Checkbox } from './ui/checkbox'
import { Progress } from './ui/progress'

export { EXPORT_CANCELLED_BEFORE_START_TEXT, EXPORT_FOLDER_STAYS_TEXT }

/**
 * Der Auslöser des Exports in der Ergebnissicht der Endauswahl: Schalter, Anzahl vorher,
 * Laufzustand währenddessen, Bestätigung danach, Archiv darunter.
 *
 * Kein haftender Balken, kein Bestätigungsdialog: Der Export ist nicht destruktiv und jederzeit
 * wiederholbar; die sichtbare Anzahl ist der Schutz. Der Schalter ist laufbezogen und nicht
 * gespeichert (Grundstellung an), darum ein Auswahlkästchen und kein `Switch`. Der Auslöser
 * bleibt im Lauf DEAKTIVIERT, nicht ausgeblendet (Busy-Button-Muster); bei leerer Endauswahl
 * trägt er einen dauerhaft sichtbaren Grund statt zu verschwinden. Die Fotozahl hängt nie an der
 * RAW-Abfrage: deren Laden und Fehler stehen daneben, sperren den Auslöser aber nicht.
 */
export function ExportSection({ projectId }: { projectId: number }) {
  const [includeRaw, setIncludeRaw] = useState(true)
  const { preview, rawPreview, trigger, lastRun, runDetail, awaiting, setAwaiting } = useExport(
    projectId,
    includeRaw,
  )
  const cancelMutation = useCancelOperation(projectId)
  const [archiveOpen, setArchiveOpen] = useState(false)
  const headingId = useId()

  const photoCount = preview.data?.photo_count ?? 0
  const isEmpty = preview.isSuccess && photoCount === 0
  const runStatus = lastRun?.status ?? null
  const isTriggerPending = trigger.isPending || awaiting
  const isBusy = isTriggerPending || runStatus === 'running' || runStatus === 'queued'
  // Der Abbruch adressiert GENAU diesen Lauf.
  const isCancelRequested = lastRun?.cancel_requested_at != null
  const isCancelled = runStatus === 'cancelled'
  const statusRef = useCancelRequestFocus<HTMLDivElement>(cancelMutation.data ?? null)
  const photos = runDetail.data?.photos ?? []
  const photoRows = photos.filter((photo) => photo.kind === 'photo')
  const errors = photos.filter((photo) => photo.error !== null)
  const photoErrors = errors.filter((photo) => photo.kind === 'photo')
  const companionErrors = errors.filter((photo) => photo.kind !== 'photo')
  const failureTitle =
    photoErrors.length > 0
      ? failedPhotosTitle(photoErrors.length, photoRows.length)
      : failedCompanionsTitle(companionErrors.length)

  const triggerError =
    trigger.isError && trigger.error instanceof ApiError ? trigger.error.detail : null

  function handleTrigger(): void {
    // Doppel-Ausloesen gesperrt: waehrend des Laufs/der Trigger-Bestaetigung wird nichts erneut
    // eingereiht - sonst queued ein Doppelklick zwei Jobs. Die Wahl gilt, wie sie gerade steht.
    if (isBusy) {
      return
    }
    setAwaiting(true)
    trigger.mutate()
  }

  function handleCancel(): void {
    if (lastRun !== null) {
      cancelMutation.mutate({ kind: 'export', runId: lastRun.id })
    }
  }

  return (
    <section aria-labelledby={headingId} className="flex flex-col items-start gap-3">
      <h2 id={headingId} className="text-lg font-bold text-text-h">
        {EXPORT_HEADING}
      </h2>
      <Checkbox
        checked={includeRaw}
        onCheckedChange={setIncludeRaw}
        label={EXPORT_RAW_TOGGLE_LABEL}
        disabled={isBusy}
      />
      <div className="flex flex-col items-start gap-2 sm:flex-row sm:items-center sm:gap-3">
        <Button
          type="button"
          variant="default"
          size="sm"
          className="shrink-0"
          disabled={isEmpty || isBusy}
          busy={isBusy && runStatus !== 'queued'}
          onClick={handleTrigger}
        >
          {runStatus === 'queued' ? QUEUED_TRIGGER_LABEL : 'Nach OpenCloud exportieren'}
        </Button>
        <p className="text-sm text-text">
          {isEmpty ? (
            'Die Endauswahl ist leer — es gibt nichts zu exportieren'
          ) : (
            <>
              {photoCountLabel(photoCount)}
              {includeRaw && rawPreview.isPending && (
                <>
                  {' · '}
                  <span role="status">{EXPORT_RAW_PREVIEW_LOADING}</span>
                </>
              )}
              {includeRaw && rawPreview.data !== undefined && (
                <> · {rawFileCountLabel(rawPreview.data.raw_count)}</>
              )}
            </>
          )}
        </p>
      </div>

      {includeRaw && rawPreview.isError && (
        <Alert
          variant="warning"
          title={EXPORT_RAW_PREVIEW_ERROR}
          onRetry={() => void rawPreview.refetch()}
        >
          {rawPreview.error instanceof ApiError ? rawPreview.error.detail : null}
        </Alert>
      )}

      {/* Waehrend, wartend und abgebrochen stehen an DERSELBEN Stelle: eine Live-Region, die den
          letzten Stand nennt. Der Abbruch-Knopf sitzt beim Fortschritt seines Vorgangs; bei
          „abgebrochen" gibt es keinen mehr. */}
      {(runStatus === 'running' || runStatus === 'queued' || isCancelled) && lastRun !== null && (
        <div
          ref={statusRef}
          tabIndex={-1}
          aria-live="polite"
          className="flex w-full flex-col gap-2"
        >
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm text-text">
              {runStatus === 'running' &&
                (isCancelRequested ? cancelRequestedText('export') : 'Export läuft …')}
              {runStatus === 'queued' &&
                (isCancelRequested ? cancelRequestedText('export') : waitingText('export'))}
              {isCancelled && 'Export abgebrochen'}
            </p>
            {(runStatus === 'running' || runStatus === 'queued') && (
              <OperationCancelButton
                operation="export"
                cancelRequested={isCancelRequested}
                pending={cancelMutation.isPending}
                onCancel={handleCancel}
              />
            )}
          </div>
          {runStatus === 'running' && <Progress />}
          {isCancelled && lastRun.target_path === null && (
            <p className="text-sm text-text">{EXPORT_CANCELLED_BEFORE_START_TEXT}</p>
          )}
          {isCancelled && lastRun.target_path !== null && (
            <>
              <p className="text-sm text-text">
                Export abgebrochen ({formatDateTime(lastRun.finished_at ?? lastRun.started_at)}).{' '}
                {lastRun.exported_count} von {lastRun.photo_count} Fotos wurden bereits nach{' '}
                <span className="break-all font-mono">{lastRun.target_path}</span> kopiert.
              </p>
              <p className="text-sm text-text">{exportRawSummary(lastRun)}</p>
            </>
          )}
          {isCancelled && <p className="text-sm text-text">{EXPORT_FOLDER_STAYS_TEXT}</p>}
        </div>
      )}

      {/* Danach: Bestaetigung mit Anzahl, RAW-Zeile, Zielpfad und Zeitpunkt. */}
      {runStatus === 'success' && lastRun !== null && (
        <div className="flex flex-col items-start gap-3">
          <p className="text-sm text-text">
            {lastRun.exported_count} von {lastRun.photo_count} Fotos nach{' '}
            <span className="font-mono">{lastRun.target_path}</span> exportiert (
            {formatDateTime(lastRun.finished_at ?? lastRun.started_at)})
          </p>
          <p className="text-sm text-text">{exportRawSummary(lastRun)}</p>
          {errors.length > 0 && (
            <div className="flex w-full flex-col items-start gap-2">
              <Alert variant="warning" title={failureTitle} />
              {/* Die Liste steht als GESCHWISTER unter der Meldung: das Alert-Kind liegt in einem
                  <p>, ein <ul> darin wäre ungültiges Markup. */}
              <ul className="flex w-full flex-col gap-2">
                {errors.map((photo) => {
                  const kindLabel = EXPORT_KIND_LABELS[photo.kind]
                  return (
                    <li key={photo.destination_path} className="flex flex-col gap-1">
                      <p className="break-all font-mono text-sm text-text-h">
                        {photo.destination_path}
                      </p>
                      {kindLabel !== null && <p className="text-sm text-text">{kindLabel}</p>}
                      <p className="break-all font-mono text-sm text-text">
                        aus {photo.source_path}
                      </p>
                      <p className="break-all text-sm text-text">{photo.error}</p>
                    </li>
                  )
                })}
              </ul>
            </div>
          )}
          <RerunBlock
            rerun={{
              label: 'Erneut exportieren',
              explanation:
                'Ein neuer Export legt einen weiteren, eigenen Ordner an und lässt den vorherigen unverändert.',
            }}
            onRerun={handleTrigger}
            // Nach dem Leeren der Auswahl ist auch der Rerun gesperrt - ein Klick queued sonst
            // einen Job, der keinen Lauf anlegt.
            disabled={isEmpty || isBusy}
            busy={isBusy}
          />
        </div>
      )}

      {/* Lauf fehlgeschlagen: keine RAW-Zeile - der Lauf hat nie gelistet oder ist davor
          gescheitert. Die einzige Wiederholung ist die Hauptaktion. */}
      {runStatus === 'failed' && (
        <Alert onRetry={handleTrigger}>
          {lastRun?.error_message ?? 'Der Export ist fehlgeschlagen.'}
        </Alert>
      )}

      {/* Fehler beim Ausloesen: Server-`detail` woertlich. */}
      {triggerError !== null && <Alert onRetry={handleTrigger}>{triggerError}</Alert>}

      {cancelMutation.isError && (
        <Alert onRetry={handleCancel} retryLabel={CANCEL_TEXTS.retry}>
          {CANCEL_TEXTS.failed}
        </Alert>
      )}

      {/* Das Archiv ist das letzte Element des Export-Blocks - und haengt allein an
          `last_export_run`, nicht am Zustand der Endauswahl. */}
      {lastRun !== null && (
        <Button type="button" variant="outline" size="sm" onClick={() => setArchiveOpen(true)}>
          {EXPORT_ARCHIVE_TRIGGER}
        </Button>
      )}
      <ExportArchive
        projectId={projectId}
        open={archiveOpen}
        onClose={() => setArchiveOpen(false)}
      />
    </section>
  )
}
