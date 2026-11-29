import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from './client'
import { getAlbumDraftDays, markDayDone, setCollapsedDays, unmarkDayDone } from './albumDraftDays'

vi.mock('./client', async (importOriginal) => ({
  ...(await importOriginal<typeof import('./client')>()),
  apiFetch: vi.fn(),
}))

afterEach(() => {
  vi.mocked(apiFetch).mockReset()
})

describe('api/albumDraftDays', () => {
  it('liest den Tagesstand der angemeldeten Person', async () => {
    vi.mocked(apiFetch).mockResolvedValue({ collapsed: ['2026-07-21'], done: ['2026-07-20'] })

    await expect(getAlbumDraftDays(5)).resolves.toEqual({
      collapsed: ['2026-07-21'],
      done: ['2026-07-20'],
    })
    expect(apiFetch).toHaveBeenCalledWith('/projects/{project_id}/album-draft/days', {
      pathParams: { project_id: 5 },
    })
  })

  it('ersetzt die zugeklappten Tage als ganze Menge', async () => {
    vi.mocked(apiFetch).mockResolvedValue(undefined)

    await setCollapsedDays(5, ['2026-07-20', '2026-07-21'])

    expect(apiFetch).toHaveBeenCalledWith('/projects/{project_id}/album-draft/days/collapsed', {
      method: 'PUT',
      pathParams: { project_id: 5 },
      body: { days: ['2026-07-20', '2026-07-21'] },
    })
  })

  it('markiert genau einen Tag als erledigt', async () => {
    vi.mocked(apiFetch).mockResolvedValue(undefined)

    await markDayDone(5, '2026-07-20')

    expect(apiFetch).toHaveBeenCalledWith('/projects/{project_id}/album-draft/days/done/{day}', {
      method: 'PUT',
      pathParams: { project_id: 5, day: '2026-07-20' },
    })
  })

  it('nimmt die Markierung genau eines Tages zurück', async () => {
    vi.mocked(apiFetch).mockResolvedValue(undefined)

    await unmarkDayDone(5, '2026-07-20')

    expect(apiFetch).toHaveBeenCalledWith('/projects/{project_id}/album-draft/days/done/{day}', {
      method: 'DELETE',
      pathParams: { project_id: 5, day: '2026-07-20' },
    })
  })
})
