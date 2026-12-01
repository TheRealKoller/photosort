import { describe, expect, it, vi } from 'vitest'

import { apiFetch } from './client'
import { getExportRawPreview, getExportRun, listExportRuns, triggerExport } from './export'

vi.mock('./client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('./client')>()),
  apiFetch: vi.fn(),
}))

describe('api/export', () => {
  it('lädt die Läufe über GET /projects/{id}/exports', async () => {
    vi.mocked(apiFetch).mockResolvedValue([])

    const result = await listExportRuns(4)

    expect(apiFetch).toHaveBeenCalledWith('/projects/{project_id}/exports', {
      pathParams: { project_id: 4 },
    })
    expect(result).toEqual([])
  })

  it('lädt das Detail über GET /projects/{id}/exports/{run_id}', async () => {
    vi.mocked(apiFetch).mockResolvedValue({ photos: [] })

    await getExportRun(4, 9)

    expect(apiFetch).toHaveBeenCalledWith('/projects/{project_id}/exports/{run_id}', {
      pathParams: { project_id: 4, run_id: 9 },
    })
  })

  it('sendet die RAW-Wahl als Pflichtfeld an den Auslöser', async () => {
    vi.mocked(apiFetch).mockResolvedValue({ status: 'queued' })

    await triggerExport(4, true)

    expect(apiFetch).toHaveBeenCalledWith('/projects/{project_id}/export', {
      method: 'POST',
      pathParams: { project_id: 4 },
      body: { include_raw: true },
    })
  })

  it('lädt die RAW-Anzahl über GET /projects/{id}/export-preview/raw', async () => {
    vi.mocked(apiFetch).mockResolvedValue({ raw_count: 12 })

    const result = await getExportRawPreview(4)

    expect(apiFetch).toHaveBeenCalledWith('/projects/{project_id}/export-preview/raw', {
      pathParams: { project_id: 4 },
    })
    expect(result).toEqual({ raw_count: 12 })
  })
})
