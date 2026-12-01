import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi, beforeEach } from 'vitest'

import type { ExportPhotoOut, ExportRunSummary } from '../api/types'
import {
  EXPORT_CANCELLED_BEFORE_START_TEXT,
  EXPORT_FOLDER_STAYS_TEXT,
  ExportSection,
} from './ExportSection'
import { useExport, useExportRunDetail, useExportRuns } from '../hooks/useExport'

const cancelMock = vi.hoisted(() => ({ mutate: vi.fn(), isPending: false, isError: false }))

import { EXPORT_RAW_TOGGLE_LABEL } from '../utils/exportTexts'

vi.mock('../hooks/useExport', () => ({
  useExport: vi.fn(),
  useExportRuns: vi.fn(),
  useExportRunDetail: vi.fn(),
}))
vi.mock('../hooks/useOperations', () => ({ useCancelOperation: () => cancelMock }))

const mockedUseExport = vi.mocked(useExport)
const mockedUseExportRuns = vi.mocked(useExportRuns)
const mockedUseExportRunDetail = vi.mocked(useExportRunDetail)

function run(overrides: Partial<ExportRunSummary> = {}): ExportRunSummary {
  return {
    id: 1,
    status: 'success',
    started_at: '2026-11-01T10:00:00Z',
    finished_at: '2026-11-01T10:00:05Z',
    target_path: 'PhotoSort-Export/Costa Rica 2026-11-01 10-00-00.000000',
    photo_count: 3,
    exported_count: 3,
    failed_count: 0,
    include_raw: false,
    raw_count: 0,
    raw_exported_count: 0,
    error_message: null,
    cancel_requested_at: null,
    ...overrides,
  }
}

function photo(overrides: Partial<ExportPhotoOut> = {}): ExportPhotoOut {
  return {
    source_path: 'Quelle/a.jpg',
    destination_path: '2026-11-01/2026-11-01_001.jpg',
    kind: 'photo',
    copied: true,
    error: null,
    ...overrides,
  }
}

function setup(overrides: Record<string, unknown> = {}) {
  mockedUseExport.mockReturnValue({
    project: { data: undefined, refetch: vi.fn() },
    preview: { data: { photo_count: 3 }, isSuccess: true },
    rawPreview: {
      data: undefined,
      isPending: false,
      isError: false,
      error: null,
      refetch: vi.fn(),
    },
    trigger: { isPending: false, isError: false, error: null, mutate: vi.fn() },
    lastRun: null,
    runDetail: { data: undefined },
    awaiting: false,
    setAwaiting: vi.fn(),
    ...overrides,
  } as never)
  mockedUseExportRuns.mockReturnValue({
    data: undefined,
    isPending: false,
    isError: false,
    refetch: vi.fn(),
  } as never)
  mockedUseExportRunDetail.mockReturnValue({
    data: undefined,
    isPending: false,
    isError: false,
    refetch: vi.fn(),
  } as never)
}

describe('ExportSection', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('zeigt die Anzahl und den Auslöser unter der Abschnittsüberschrift', () => {
    setup()

    render(<ExportSection projectId={1} />)

    expect(screen.getByRole('heading', { level: 2, name: 'Export' })).toBeVisible()
    expect(screen.getByText('3 Fotos')).toBeVisible()
    expect(screen.getByRole('button', { name: 'Nach OpenCloud exportieren' })).not.toBeDisabled()
  })

  it('hat den RAW-Schalter in Grundstellung an und sperrt ihn während des Laufs', () => {
    setup({ lastRun: run({ status: 'running', finished_at: null }) })

    render(<ExportSection projectId={1} />)

    const toggle = screen.getByRole('checkbox', { name: EXPORT_RAW_TOGGLE_LABEL })
    expect(toggle).toBeChecked()
    expect(toggle).toBeDisabled()
  })

  it('zeigt die RAW-Zahl erst nach dem Zählen neben der Fotozahl', () => {
    setup({
      rawPreview: {
        data: { raw_count: 12 },
        isPending: false,
        isError: false,
        error: null,
        refetch: vi.fn(),
      },
    })

    render(<ExportSection projectId={1} />)

    expect(screen.getByText('3 Fotos · 12 RAW-Dateien')).toBeVisible()
  })

  it('zeigt beim Zählen eine Live-Zeile statt der RAW-Zahl', () => {
    setup({
      rawPreview: {
        data: undefined,
        isPending: true,
        isError: false,
        error: null,
        refetch: vi.fn(),
      },
    })

    render(<ExportSection projectId={1} />)

    expect(screen.getByRole('status')).toHaveTextContent('RAW-Dateien werden gezählt…')
  })

  it('nennt eine und keine RAW-Dateien in der passenden Form', () => {
    setup({
      rawPreview: {
        data: { raw_count: 1 },
        isPending: false,
        isError: false,
        error: null,
        refetch: vi.fn(),
      },
    })
    const { unmount } = render(<ExportSection projectId={1} />)

    expect(screen.getByText('3 Fotos · 1 RAW-Datei')).toBeVisible()

    unmount()
    setup({
      rawPreview: {
        data: { raw_count: 0 },
        isPending: false,
        isError: false,
        error: null,
        refetch: vi.fn(),
      },
    })
    render(<ExportSection projectId={1} />)

    expect(screen.getByText('3 Fotos · keine RAW-Dateien')).toBeVisible()
  })

  it('zeigt bei einem Vorschaufehler eine Warnung und lässt den Auslöser bedienbar', async () => {
    const refetch = vi.fn()
    setup({
      rawPreview: {
        data: undefined,
        isPending: false,
        isError: true,
        error: new Error('503'),
        refetch,
      },
    })
    const user = userEvent.setup()

    render(<ExportSection projectId={1} />)

    expect(screen.getByText('3 Fotos')).toBeVisible()
    expect(screen.getByRole('button', { name: 'Nach OpenCloud exportieren' })).toBeEnabled()
    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('Die RAW-Dateien konnten nicht gezählt werden.')
    await user.click(within(alert).getByRole('button', { name: 'Erneut versuchen' }))

    expect(refetch).toHaveBeenCalled()
  })

  it('blendet RAW-Zahl und Warnung sofort aus, wenn der Schalter aus ist', async () => {
    setup({
      rawPreview: {
        data: { raw_count: 12 },
        isPending: false,
        isError: false,
        error: null,
        refetch: vi.fn(),
      },
    })
    const user = userEvent.setup()

    render(<ExportSection projectId={1} />)

    expect(screen.getByText('3 Fotos · 12 RAW-Dateien')).toBeVisible()
    await user.click(screen.getByRole('checkbox', { name: EXPORT_RAW_TOGGLE_LABEL }))

    expect(screen.queryByText('3 Fotos · 12 RAW-Dateien')).not.toBeInTheDocument()
    expect(screen.getByText('3 Fotos')).toBeVisible()
    expect(mockedUseExport).toHaveBeenLastCalledWith(1, false)
  })

  it('zeigt im Erfolg die RAW-Zeile unter dem Fotosesatz', () => {
    setup({ lastRun: run({ include_raw: true, raw_count: 3, raw_exported_count: 2 }) })

    render(<ExportSection projectId={1} />)

    expect(screen.getByText('2 von 3 RAW-Dateien mitgenommen')).toBeVisible()
  })

  it('zeigt im Abbruch mit Zielpfad die RAW-Zeile, ohne Zielpfad keine', () => {
    setup({
      lastRun: run({
        status: 'cancelled',
        include_raw: true,
        raw_count: 2,
        raw_exported_count: 1,
      }),
    })
    const { unmount } = render(<ExportSection projectId={1} />)

    expect(screen.getByText('1 von 2 RAW-Dateien mitgenommen')).toBeVisible()

    unmount()
    setup({
      lastRun: run({
        status: 'cancelled',
        target_path: null,
        include_raw: true,
        raw_count: 2,
      }),
    })
    render(<ExportSection projectId={1} />)

    expect(screen.queryByText(/RAW-Dateien mitgenommen/)).not.toBeInTheDocument()
  })

  it('nennt bei ausschließlich gescheiterten Begleitdateien die eigene Überschrift', () => {
    setup({
      lastRun: run({ include_raw: true, raw_count: 1, raw_exported_count: 0 }),
      runDetail: {
        data: {
          photos: [
            photo(),
            photo({
              kind: 'raw',
              source_path: 'Quelle/a.CR2',
              destination_path: '2026-11-01/2026-11-01_001.CR2',
              copied: false,
              error: 'COPY kaputt',
            }),
          ],
        },
      } as never,
    })

    render(<ExportSection projectId={1} />)

    expect(
      screen.getByText('1 RAW- oder Bearbeitungsdatei konnte nicht übertragen werden'),
    ).toBeVisible()
    expect(screen.getByText('RAW-Datei')).toBeVisible()
  })

  it('benutzt den gemeinsamen Plural "1 Foto"', () => {
    setup({ preview: { data: { photo_count: 1 }, isSuccess: true } })

    render(<ExportSection projectId={1} />)

    expect(screen.getByText('1 Foto')).toBeVisible()
    expect(screen.queryByText('1 Fotos')).not.toBeInTheDocument()
  })

  it('sperrt den Auslöser bei leerer Endauswahl mit sichtbarem Grund', () => {
    setup({ preview: { data: { photo_count: 0 }, isSuccess: true } })

    render(<ExportSection projectId={1} />)

    expect(screen.getByRole('button', { name: 'Nach OpenCloud exportieren' })).toBeDisabled()
    expect(
      screen.getByText('Die Endauswahl ist leer — es gibt nichts zu exportieren'),
    ).toBeVisible()
  })

  it('zeigt während des Laufs Statuszeile und sperrt den Auslöser', () => {
    setup({ lastRun: run({ status: 'running', finished_at: null }) })

    render(<ExportSection projectId={1} />)

    expect(screen.getByText('Export läuft …')).toBeVisible()
    expect(screen.getByRole('button', { name: 'Nach OpenCloud exportieren' })).toBeDisabled()
  })

  it('zeigt nach Abschluss Anzahl, Zielpfad und den Rerun-Auslöser', () => {
    setup({ lastRun: run() })

    render(<ExportSection projectId={1} />)

    expect(screen.getByText(/3 von 3 Fotos nach/)).toBeVisible()
    expect(screen.getByText(run().target_path as string)).toBeVisible()
    expect(screen.getByRole('button', { name: 'Erneut exportieren' })).toBeVisible()
  })

  it('zeigt bei Teilfehlern die drei Fassungen der Meldung und die vollständige Liste', () => {
    setup({
      lastRun: run({ exported_count: 2, failed_count: 1 }),
      runDetail: {
        data: {
          photos: [
            photo(),
            photo({
              source_path: 'Quelle/kaputt.jpg',
              destination_path: '2026-11-01/2026-11-01_003.jpg',
              copied: false,
              error: 'COPY kaputt',
            }),
          ],
        },
      } as never,
    })

    render(<ExportSection projectId={1} />)

    expect(screen.getByText('1 von 2 Fotos konnte nicht übertragen werden')).toBeVisible()
    expect(screen.getByText('aus Quelle/kaputt.jpg')).toBeVisible()
    expect(screen.getByText('2026-11-01/2026-11-01_003.jpg')).toBeVisible()
    expect(screen.getByText('COPY kaputt')).toBeVisible()
    // Die Liste steht als Geschwister UNTER der Meldung, nicht in ihrem <p>.
    const alert = screen.getByRole('alert')
    expect(within(alert).queryByText('Quelle/kaputt.jpg')).not.toBeInTheDocument()
  })

  it('zeigt "Kein Foto konnte übertragen werden", wenn alle scheitern', () => {
    setup({
      lastRun: run({ exported_count: 0, failed_count: 1 }),
      runDetail: {
        data: { photos: [photo({ copied: false, error: 'COPY kaputt' })] },
      } as never,
    })

    render(<ExportSection projectId={1} />)

    expect(screen.getByText('Kein Foto konnte übertragen werden')).toBeVisible()
    expect(screen.getByText('COPY kaputt')).toBeVisible()
  })

  it('zeigt bei einem fehlgeschlagenen Lauf eine Fehlermeldung statt eines RerunBlocks', () => {
    setup({ lastRun: run({ status: 'failed', error_message: 'Zielordner nicht anlegbar' }) })

    render(<ExportSection projectId={1} />)

    expect(screen.getByText('Zielordner nicht anlegbar')).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Erneut exportieren' })).not.toBeInTheDocument()
  })

  it('löst den Export beim Klick aus', async () => {
    const mutate = vi.fn()
    setup({ trigger: { isPending: false, isError: false, error: null, mutate } as never })

    const user = userEvent.setup()
    render(<ExportSection projectId={1} />)

    await user.click(screen.getByRole('button', { name: 'Nach OpenCloud exportieren' }))

    expect(mutate).toHaveBeenCalledTimes(1)
  })

  it('zeigt ohne Export kein Archiv und keinen leeren Knopf', () => {
    setup()

    render(<ExportSection projectId={1} />)

    expect(screen.queryByRole('button', { name: 'Exporte anzeigen' })).not.toBeInTheDocument()
  })

  it('öffnet das Archiv auch bei leerer Endauswahl und lädt die Zuordnung erst beim Aufklappen', async () => {
    setup({
      preview: { data: { photo_count: 0 }, isSuccess: true },
      lastRun: run(),
      runDetail: { data: { photos: [] } } as never,
    })
    mockedUseExportRuns.mockReturnValue({
      data: [run()],
      isPending: false,
      isError: false,
      refetch: vi.fn(),
    } as never)
    mockedUseExportRunDetail.mockReturnValue({
      data: { photos: [photo()] },
      isPending: false,
      isError: false,
      refetch: vi.fn(),
    } as never)
    const user = userEvent.setup()

    render(<ExportSection projectId={1} />)

    expect(screen.getByRole('button', { name: 'Nach OpenCloud exportieren' })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Exporte anzeigen' }))

    const dialog = screen.getByRole('dialog')
    expect(within(dialog).getByRole('heading', { level: 2, name: 'Exporte' })).toBeVisible()
    expect(within(dialog).getByText('Abgeschlossen')).toBeVisible()
    expect(within(dialog).queryByText('2026-11-01_001.jpg')).not.toBeInTheDocument()

    await user.click(within(dialog).getByRole('button', { name: /Zuordnung anzeigen/ }))

    expect(within(dialog).getByText('2026-11-01_001.jpg')).toBeVisible()
    expect(within(dialog).queryByText('Übertragen')).not.toBeInTheDocument()
    expect(within(dialog).queryByText('Nicht übertragen')).not.toBeInTheDocument()
    expect(mockedUseExportRunDetail).toHaveBeenLastCalledWith(1, 1)
  })
})

describe('ExportSection: Abbrechen (Spec 0641)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    cancelMock.isPending = false
    cancelMock.isError = false
  })

  it.each(['running', 'queued'] as const)(
    'zeigt bei "%s" genau einen Abbrechen-Knopf, der ohne Rückfrage diesen Lauf abbricht',
    async (status) => {
      setup({ lastRun: run({ id: 7, status, finished_at: null }) })
      const user = userEvent.setup()
      render(<ExportSection projectId={1} />)

      expect(screen.getAllByRole('button', { name: /abbrechen$/i })).toHaveLength(1)
      await user.click(screen.getByRole('button', { name: 'Export abbrechen' }))

      expect(cancelMock.mutate).toHaveBeenCalledWith({ kind: 'export', runId: 7 })
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    },
  )

  it.each(['success', 'failed', 'cancelled'] as const)(
    'zeigt bei "%s" keinen Abbrechen-Knopf',
    (status) => {
      setup({ lastRun: run({ status }) })

      render(<ExportSection projectId={1} />)

      expect(screen.queryByRole('button', { name: /abbrechen/i })).not.toBeInTheDocument()
    },
  )

  it('zeigt ohne Lauf keinen Abbrechen-Knopf', () => {
    setup()

    render(<ExportSection projectId={1} />)

    expect(screen.queryByRole('button', { name: /abbrechen/i })).not.toBeInTheDocument()
  })

  it('zeigt "wartet" mit gesperrtem Auslöser ohne Ladezeichen', () => {
    setup({ lastRun: run({ status: 'queued', finished_at: null }) })

    render(<ExportSection projectId={1} />)

    expect(screen.getByText('Export wartet')).toBeVisible()
    const trigger = screen.getByRole('button', { name: 'Wartet auf Start…' })
    expect(trigger).toBeDisabled()
    expect(within(trigger).queryByTestId('button-spinner')).not.toBeInTheDocument()
  })

  it('sperrt den Knopf bei angefordertem Abbruch und nennt den Zustand', () => {
    setup({
      lastRun: run({
        status: 'running',
        finished_at: null,
        cancel_requested_at: '2026-11-01T10:00:03Z',
      }),
    })

    render(<ExportSection projectId={1} />)

    expect(screen.getByText('Export wird abgebrochen…')).toBeVisible()
    expect(screen.getByRole('button', { name: 'Export wird abgebrochen…' })).toBeDisabled()
  })

  it('nennt beim abgebrochenen Export Zielpfad, Anzahl und den dauerhaften Hinweis', () => {
    const cancelled = run({ status: 'cancelled', exported_count: 2, photo_count: 5 })
    setup({ lastRun: cancelled })

    render(<ExportSection projectId={1} />)

    expect(screen.getByText(/2 von 5 Fotos wurden bereits nach/)).toBeVisible()
    const path = screen.getByText(cancelled.target_path as string)
    expect(path).toHaveClass('font-mono', 'break-all')
    expect(screen.getByText(EXPORT_FOLDER_STAYS_TEXT)).toBeVisible()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    // Kein Lösch-/Verwerfen-Angebot - Auslöser und Archiv bleiben, sonst nichts.
    expect(screen.getAllByRole('button').map((button) => button.textContent)).toEqual([
      'Nach OpenCloud exportieren',
      'Exporte anzeigen',
    ])
    expect(screen.getByRole('button', { name: 'Nach OpenCloud exportieren' })).toBeEnabled()
  })

  it('nennt beim Abbruch vor dem ersten Foto nur diesen Satz', () => {
    setup({ lastRun: run({ status: 'cancelled', target_path: null, exported_count: 0 }) })

    render(<ExportSection projectId={1} />)

    expect(screen.getByText(EXPORT_CANCELLED_BEFORE_START_TEXT)).toBeVisible()
    expect(screen.queryByText(/wurden bereits nach/)).not.toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('zeigt bei gescheiterter Übermittlung einen Alert mit Wiederholung', async () => {
    cancelMock.isError = true
    setup({ lastRun: run({ id: 7, status: 'running', finished_at: null }) })
    const user = userEvent.setup()
    render(<ExportSection projectId={1} />)

    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('Der Abbruch konnte nicht übermittelt werden.')
    await user.click(within(alert).getByRole('button', { name: 'Erneut versuchen' }))

    expect(cancelMock.mutate).toHaveBeenCalledWith({ kind: 'export', runId: 7 })
  })
})
