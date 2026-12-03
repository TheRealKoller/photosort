import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../api/client'
import type { ExportPhotoOut, ExportRunSummary } from '../api/types'
import { useExportRunDetail, useExportRuns } from '../hooks/useExport'
import { ExportArchive } from './ExportArchive'

vi.mock('../hooks/useExport', () => ({
  useExportRuns: vi.fn(),
  useExportRunDetail: vi.fn(),
}))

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

const PHOTO: ExportPhotoOut = {
  source_path: 'Quelle/a.jpg',
  destination_path: '2026-11-01/2026-11-01_001_Split.jpg',
  kind: 'photo',
  copied: true,
  error: null,
}

function setup(runs: ExportRunSummary[] | undefined, overrides: Record<string, unknown> = {}) {
  mockedUseExportRuns.mockReturnValue({
    data: runs,
    isPending: runs === undefined,
    isError: false,
    refetch: vi.fn(),
    ...overrides,
  } as never)
  mockedUseExportRunDetail.mockReturnValue({
    data: { photos: [PHOTO] },
    isPending: false,
    isError: false,
    refetch: vi.fn(),
  } as never)
}

describe('ExportArchive', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('zeigt nur beendete Läufe in Serverreihenfolge mit Statuswort und Zählern', () => {
    const first = run({ id: 2, started_at: '2026-11-02T10:00:00Z' })
    setup([
      first,
      run({ id: 1, status: 'running', finished_at: null }),
      run({ id: 3, status: 'queued', finished_at: null }),
      run({ id: 4, status: 'failed', photo_count: 2, exported_count: 1, failed_count: 1 }),
    ])

    render(<ExportArchive projectId={1} open onClose={vi.fn()} />)

    const headings = screen.getAllByRole('heading', { level: 3 })
    expect(headings).toHaveLength(2)
    expect(headings[0]).toHaveTextContent('02.11.2026')
    expect(screen.getByText('Abgeschlossen')).toBeVisible()
    expect(screen.getByText('Fehlgeschlagen')).toBeVisible()
    expect(screen.getByText(/· 1 Foto nicht übertragen/)).toBeVisible()
    expect(screen.queryByText('Läuft')).not.toBeInTheDocument()
  })

  it('zeigt Ladehinweis, Fehler mit Server-detail und den leeren Zustand', () => {
    mockedUseExportRuns.mockReturnValue({
      data: undefined,
      isPending: true,
      isError: false,
      refetch: vi.fn(),
    } as never)
    mockedUseExportRunDetail.mockReturnValue({ data: undefined } as never)
    const { rerender } = render(<ExportArchive projectId={1} open onClose={vi.fn()} />)
    expect(screen.getByRole('status')).toHaveTextContent('Exporte werden geladen…')

    mockedUseExportRuns.mockReturnValue({
      data: undefined,
      isPending: false,
      isError: true,
      error: new ApiError(500, 'Server kaputt'),
      refetch: vi.fn(),
    } as never)
    rerender(<ExportArchive projectId={1} open onClose={vi.fn()} />)
    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('Die Exporte konnten nicht geladen werden.')
    expect(alert).toHaveTextContent('Server kaputt')

    setup([])
    rerender(<ExportArchive projectId={1} open onClose={vi.fn()} />)
    expect(screen.getByText('Noch kein abgeschlossener Export.')).toBeVisible()
  })

  it('lädt die Zuordnung erst beim Aufklappen und gibt den Zustand über aria-expanded aus', async () => {
    setup([run()])
    const user = userEvent.setup()

    render(<ExportArchive projectId={1} open onClose={vi.fn()} />)

    const toggle = screen.getByRole('button', { name: /Zuordnung anzeigen/ })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(toggle).toHaveAttribute('aria-controls')
    expect(mockedUseExportRunDetail).toHaveBeenLastCalledWith(1, null)
    expect(screen.queryByText('2026-11-01_001_Split.jpg')).not.toBeInTheDocument()

    await user.click(toggle)

    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(mockedUseExportRunDetail).toHaveBeenLastCalledWith(1, 1)
    expect(screen.getByText('2026-11-01_001_Split.jpg')).toBeVisible()
    expect(screen.queryByText('Übertragen')).not.toBeInTheDocument()
    expect(screen.queryByText('Nicht übertragen')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Zuordnung ausblenden/ }))

    expect(mockedUseExportRunDetail).toHaveBeenLastCalledWith(1, null)
    expect(screen.queryByText('2026-11-01_001_Split.jpg')).not.toBeInTheDocument()
  })

  it('zeigt den Fehlerzusatz eines fehlgeschlagenen Laufs und den Rückfallsatz', () => {
    setup([
      run({ status: 'failed', error_message: 'Zielordner nicht anlegbar' }),
      run({ id: 2, status: 'failed', error_message: null, target_path: null }),
    ])

    render(<ExportArchive projectId={1} open onClose={vi.fn()} />)

    expect(screen.getByText('Zielordner nicht anlegbar')).toBeVisible()
    expect(screen.getByText('Der Export ist fehlgeschlagen.')).toBeVisible()
    expect(screen.getByText('Export abgebrochen, bevor ein Foto kopiert wurde.')).toBeVisible()
  })

  it('bietet bei einem Lauf ohne Zielordner keinen Aufklapper', () => {
    setup([run({ status: 'cancelled', target_path: null })])

    render(<ExportArchive projectId={1} open onClose={vi.fn()} />)

    expect(screen.getByText('Abgebrochen')).toBeVisible()
    expect(screen.queryByRole('button', { name: /Zuordnung/ })).not.toBeInTheDocument()
  })

  it('meldet einen leeren Plan im aufgeklappten Bereich', async () => {
    setup([run()])
    mockedUseExportRunDetail.mockReturnValue({
      data: { photos: [] },
      isPending: false,
      isError: false,
      refetch: vi.fn(),
    } as never)
    const user = userEvent.setup()

    render(<ExportArchive projectId={1} open onClose={vi.fn()} />)
    await user.click(screen.getByRole('button', { name: /Zuordnung anzeigen/ }))

    expect(screen.getByText('Für diesen Lauf wurde kein Foto geplant.')).toBeVisible()
  })

  it('setzt den Aufklappzustand bei jedem Öffnen zurück', async () => {
    setup([run()])
    const user = userEvent.setup()
    const { rerender } = render(<ExportArchive projectId={1} open onClose={vi.fn()} />)

    await user.click(screen.getByRole('button', { name: /Zuordnung anzeigen/ }))
    rerender(<ExportArchive projectId={1} open={false} onClose={vi.fn()} />)
    rerender(<ExportArchive projectId={1} open onClose={vi.fn()} />)

    const dialog = screen.getByRole('dialog')
    const toggle = within(dialog).getByRole('button', { name: /Zuordnung anzeigen/ })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
  })
})

describe('ExportArchive: RAW-Zeile', () => {
  it('zeigt die RAW-Zeile nur bei vorhandenem Zielpfad', () => {
    setup([run({ include_raw: true, raw_count: 3, raw_exported_count: 2 })])

    render(<ExportArchive projectId={1} open onClose={vi.fn()} />)

    expect(screen.getByText('2 von 3 RAW-Dateien mitgenommen')).toBeVisible()
  })

  it('zeigt ohne Zielpfad keine RAW-Zeile', () => {
    setup([run({ status: 'cancelled', target_path: null, include_raw: true, raw_count: 3 })])

    render(<ExportArchive projectId={1} open onClose={vi.fn()} />)

    expect(screen.queryByText(/RAW-Dateien/)).not.toBeInTheDocument()
  })
})
