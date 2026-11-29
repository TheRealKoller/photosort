import { QueryClient } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import * as daysApi from '../api/albumDraftDays'
import { clearToken, setToken } from '../auth/token'
import { queryWrapper } from '../test/render'
import { albumDraftDaysQueryKey, useAlbumDraftDays } from './useAlbumDraftDays'

vi.mock('../api/albumDraftDays')

const STATE = { collapsed: ['2026-07-21'], done: ['2026-07-20'] }

function tokenFor(username: string): string {
  const payload = btoa(JSON.stringify({ sub: '1', username }))
  return `header.${payload}.signature`
}

/** Bewusst OHNE Vorgaben: Ein im Hook vergessenes `retry: false` fiele sonst nicht auf. */
function makeWrapper(queryClient = new QueryClient()) {
  return { queryClient, wrapper: queryWrapper(queryClient) }
}

async function mounted(projectId = 7, queryClient?: QueryClient) {
  setToken(tokenFor('daniel'))
  vi.mocked(daysApi.getAlbumDraftDays).mockResolvedValue(STATE)
  const wrapper = makeWrapper(queryClient)
  const hook = renderHook(() => useAlbumDraftDays(projectId), { wrapper: wrapper.wrapper })
  await waitFor(() => expect(hook.result.current.isSuccess).toBe(true))
  return { ...hook, queryClient: wrapper.queryClient }
}

afterEach(() => {
  clearToken()
  vi.resetAllMocks()
})

describe('useAlbumDraftDays', () => {
  it('trägt den Nutzernamen und die Projekt-Id im Schlüssel', async () => {
    await mounted(7)

    expect(albumDraftDaysQueryKey(7)).toEqual(['album-draft-days', 'daniel', 7])
  })

  it('meldet einen Lesefehler sofort, mit genau einem Aufruf ohne Wiederholung', async () => {
    setToken(tokenFor('daniel'))
    vi.mocked(daysApi.getAlbumDraftDays).mockRejectedValue(new Error('kaputt'))
    const { wrapper } = makeWrapper()

    const { result } = renderHook(() => useAlbumDraftDays(7), { wrapper })

    await waitFor(() => expect(result.current.isError).toBe(true))
    expect(daysApi.getAlbumDraftDays).toHaveBeenCalledTimes(1)
  })

  it('lädt weder bei erneutem Rendern noch bei einer Entwurfs-Invalidierung nach', async () => {
    const { rerender, queryClient } = await mounted(7)

    rerender()
    renderHook(() => useAlbumDraftDays(7), { wrapper: queryWrapper(queryClient) })
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: ['photos', 7] })
    })

    expect(daysApi.getAlbumDraftDays).toHaveBeenCalledTimes(1)
  })

  it('schreibt jeden erfolgreichen Schreibweg in den Abfrage-Cache', async () => {
    const { result, queryClient } = await mounted(7)
    vi.mocked(daysApi.setCollapsedDays).mockResolvedValue(undefined)
    vi.mocked(daysApi.markDayDone).mockResolvedValue(undefined)
    vi.mocked(daysApi.unmarkDayDone).mockResolvedValue(undefined)
    const key = albumDraftDaysQueryKey(7)

    await act(async () => {
      await result.current.setCollapsedDays(['2026-07-22', '2026-07-20'])
    })
    expect(queryClient.getQueryData(key)).toEqual({
      collapsed: ['2026-07-20', '2026-07-22'],
      done: ['2026-07-20'],
    })

    await act(async () => {
      await result.current.markDayDone('2026-07-21')
    })
    expect(queryClient.getQueryData(key)).toEqual({
      collapsed: ['2026-07-20', '2026-07-22'],
      done: ['2026-07-20', '2026-07-21'],
    })

    await act(async () => {
      await result.current.unmarkDayDone('2026-07-20')
    })
    expect(queryClient.getQueryData(key)).toEqual({
      collapsed: ['2026-07-20', '2026-07-22'],
      done: ['2026-07-21'],
    })
  })

  it('liefert einem zweiten Mount den geschriebenen Stand ohne neuen Leseaufruf', async () => {
    const { result, unmount, queryClient } = await mounted(7)
    vi.mocked(daysApi.markDayDone).mockResolvedValue(undefined)
    await act(async () => {
      await result.current.markDayDone('2026-07-21')
    })
    unmount()

    const second = renderHook(() => useAlbumDraftDays(7), {
      wrapper: queryWrapper(queryClient),
    })

    await waitFor(() =>
      expect(second.result.current.days).toEqual({
        collapsed: ['2026-07-21'],
        done: ['2026-07-20', '2026-07-21'],
      }),
    )
    expect(daysApi.getAlbumDraftDays).toHaveBeenCalledTimes(1)
  })

  it('schreibt im gemeinsamen Scope in der Reihenfolge der Aufrufe', async () => {
    const { result } = await mounted(7)
    let release: () => void = () => {}
    const first = new Promise<void>((resolve) => {
      release = resolve
    })
    vi.mocked(daysApi.setCollapsedDays).mockReturnValue(first)
    vi.mocked(daysApi.markDayDone).mockResolvedValue(undefined)

    let firstWrite: Promise<void> = Promise.resolve()
    act(() => {
      firstWrite = result.current.setCollapsedDays(['2026-07-21'])
      void result.current.markDayDone('2026-07-20')
    })
    await Promise.resolve()

    expect(daysApi.setCollapsedDays).toHaveBeenCalledWith(7, ['2026-07-21'])
    expect(daysApi.markDayDone).not.toHaveBeenCalled()

    await act(async () => {
      release()
      await firstWrite
    })
    await waitFor(() => expect(daysApi.markDayDone).toHaveBeenCalledWith(7, '2026-07-20'))
  })

  it('reicht einen Schreibfehler als abgelehntes Promise weiter', async () => {
    const { result } = await mounted(7)
    vi.mocked(daysApi.setCollapsedDays).mockRejectedValue(new Error('kaputt'))

    await expect(
      act(async () => {
        await result.current.setCollapsedDays([])
      }),
    ).rejects.toThrow('kaputt')
  })
})
