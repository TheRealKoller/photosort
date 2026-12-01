import { useId, useState } from 'react'

import { ApiError } from '../api/client'
import type { ExportRunSummary } from '../api/types'
import { useExportRunDetail, useExportRuns } from '../hooks/useExport'
import {
  EXPORT_ARCHIVE_CLOSE,
  EXPORT_ARCHIVE_DESCRIPTION,
  EXPORT_ARCHIVE_EMPTY,
  EXPORT_ARCHIVE_ERROR,
  EXPORT_ARCHIVE_LOADING,
  EXPORT_ARCHIVE_TITLE,
  EXPORT_CANCELLED_BEFORE_START_TEXT,
  EXPORT_DETAIL_EMPTY,
  EXPORT_DETAIL_ERROR,
  EXPORT_DETAIL_LOADING,
  EXPORT_FAILED_FALLBACK,
  EXPORT_PLAN_HIDE,
  EXPORT_PLAN_SHOW,
  exportRawSummary,
  exportStatusTag,
  failedCounterSuffix,
} from '../utils/exportTexts'
import { formatDateTime } from '../utils/formatStats'
import { ExportPhotoList } from './ExportPhotoList'
import { StatusTag } from './StatusTag'
import { Alert } from './ui/alert'
import { Button } from './ui/button'
import { Dialog } from './ui/dialog'

function ArchiveRun({ projectId, run }: { projectId: number; run: ExportRunSummary }) {
  const [expanded, setExpanded] = useState(false)
  const detailId = useId()
  const detail = useExportRunDetail(projectId, expanded ? run.id : null)
  const startedAt = formatDateTime(run.started_at)
  const status = exportStatusTag(run.status)

  return (
    <li className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-semibold text-text-h">{startedAt}</h3>
        <StatusTag status={status.status} label={status.label} />
      </div>
      <p className="text-sm text-text">
        {run.exported_count} von {run.photo_count} Fotos
        {run.failed_count > 0 && ` ${failedCounterSuffix(run.failed_count)}`}
      </p>
      {run.target_path === null ? (
        <p className="text-sm text-text">{EXPORT_CANCELLED_BEFORE_START_TEXT}</p>
      ) : (
        <p className="break-all font-mono text-sm text-text">{run.target_path}</p>
      )}
      {run.target_path !== null && <p className="text-sm text-text">{exportRawSummary(run)}</p>}
      {run.status === 'failed' && (
        <p className="text-sm text-text">{run.error_message ?? EXPORT_FAILED_FALLBACK}</p>
      )}
      {run.target_path !== null && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-expanded={expanded}
          aria-controls={detailId}
          aria-label={`${expanded ? EXPORT_PLAN_HIDE : EXPORT_PLAN_SHOW}: ${startedAt}`}
          onClick={() => setExpanded((value) => !value)}
        >
          {expanded ? EXPORT_PLAN_HIDE : EXPORT_PLAN_SHOW}
        </Button>
      )}
      {expanded && (
        <div id={detailId} className="flex flex-col gap-2">
          {detail.isPending && (
            <p role="status" className="text-sm text-text">
              {EXPORT_DETAIL_LOADING}
            </p>
          )}
          {detail.isError && (
            <Alert title={EXPORT_DETAIL_ERROR} onRetry={() => void detail.refetch()}>
              {detail.error instanceof ApiError ? detail.error.detail : null}
            </Alert>
          )}
          {detail.data !== undefined && detail.data.photos.length === 0 && (
            <p className="text-sm text-text">{EXPORT_DETAIL_EMPTY}</p>
          )}
          {detail.data !== undefined && detail.data.photos.length > 0 && (
            <ExportPhotoList photos={detail.data.photos} />
          )}
        </div>
      )}
    </li>
  )
}

/**
 * Das Archiv der beendeten Exporte. Geladen wird beim Öffnen, nie beim Seitenaufbau; der Dialog
 * enthält nur beendete Läufe - ein laufender steht im Live-Bereich, damit hier keine
 * Statusanzeige veraltet. Die Zuordnung eines Laufs lädt erst beim ersten Aufklappen.
 */
export function ExportArchive({
  projectId,
  open,
  onClose,
}: {
  projectId: number
  open: boolean
  onClose: () => void
}) {
  const runs = useExportRuns(projectId, open)
  const finished = (runs.data ?? []).filter(
    (run) => run.status === 'success' || run.status === 'failed' || run.status === 'cancelled',
  )

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={EXPORT_ARCHIVE_TITLE}
      description={EXPORT_ARCHIVE_DESCRIPTION}
      cancelLabel={EXPORT_ARCHIVE_CLOSE}
    >
      {runs.isPending && (
        <p role="status" className="text-sm text-text">
          {EXPORT_ARCHIVE_LOADING}
        </p>
      )}
      {runs.isError && (
        <Alert title={EXPORT_ARCHIVE_ERROR} onRetry={() => void runs.refetch()}>
          {runs.error instanceof ApiError ? runs.error.detail : null}
        </Alert>
      )}
      {runs.data !== undefined && finished.length === 0 && (
        <p className="text-sm text-text">{EXPORT_ARCHIVE_EMPTY}</p>
      )}
      {finished.length > 0 && (
        <ul className="flex flex-col gap-6">
          {finished.map((run) => (
            <ArchiveRun key={run.id} projectId={projectId} run={run} />
          ))}
        </ul>
      )}
    </Dialog>
  )
}
