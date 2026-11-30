import { describe, expect, it, vi } from 'vitest'

import { apiFetch } from './client'
import { getExportRun, listExportRuns } from './export'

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
})
