import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { PersonOut } from '../api/types'
import { PersonFilterGroup } from './PersonFilterGroup'

function person(id: number, name: string): PersonOut {
  return { id, name, reference_count: 1, consider_in_album: false }
}

const PERSONS = [person(4, 'Carla'), person(9, 'Anna'), person(12, 'Ben')]

function renderGroup(
  selected: number[] = [],
  options: { persons?: PersonOut[] | undefined; isError?: boolean } = {},
) {
  const onChange = vi.fn()
  const onRetry = vi.fn()
  const view = render(
    <PersonFilterGroup
      persons={'persons' in options ? options.persons : PERSONS}
      isError={options.isError ?? false}
      onRetry={onRetry}
      selected={selected}
      onChange={onChange}
    />,
  )
  return { ...view, onChange, onRetry }
}

function group(): HTMLElement {
  return screen.getByRole('group', { name: 'Personen' })
}

describe('PersonFilterGroup', () => {
  it('zeigt "Alle" und danach die Personen in Listenreihenfolge, ohne "Beide"', () => {
    renderGroup()

    expect(
      within(group())
        .getAllByRole('button')
        .map((button) => button.textContent),
    ).toEqual(['Alle', 'Carla', 'Anna', 'Ben'])
    expect(screen.queryByRole('button', { name: /Beide/ })).toBeNull()
  })

  it('drückt "Alle" genau bei leerer Auswahl und markiert jede gewählte Person', () => {
    const { unmount } = renderGroup()
    expect(screen.getByRole('button', { name: 'Alle' })).toHaveAttribute('aria-pressed', 'true')
    for (const name of ['Carla', 'Anna', 'Ben']) {
      expect(screen.getByRole('button', { name })).toHaveAttribute('aria-pressed', 'false')
    }
    unmount()

    renderGroup([9, 12])
    expect(screen.getByRole('button', { name: 'Alle' })).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByRole('button', { name: 'Carla' })).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByRole('button', { name: 'Anna' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Ben' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('fügt eine dritte Person hinzu (UND) und meldet die Auswahl in Listenreihenfolge', async () => {
    const user = userEvent.setup()
    const { onChange } = renderGroup([12, 9])

    await user.click(screen.getByRole('button', { name: 'Carla' }))

    expect(onChange).toHaveBeenCalledExactlyOnceWith([4, 9, 12])
  })

  it('nimmt eine gedrückte Person heraus, und "Alle" leert die Auswahl', async () => {
    const user = userEvent.setup()
    const { onChange } = renderGroup([4, 9, 12])

    await user.click(screen.getByRole('button', { name: 'Anna' }))
    await user.click(screen.getByRole('button', { name: 'Alle' }))

    expect(onChange.mock.calls).toEqual([[[4, 12]], [[]]])
  })

  it('bietet bei 101 Personen jede an', () => {
    const many = Array.from({ length: 101 }, (_, index) => person(index + 1, `P${index + 1}`))
    renderGroup([], { persons: many })

    expect(within(group()).getAllByRole('button')).toHaveLength(102)
  })

  it('entfällt ohne Personen oder solange sie laden', () => {
    const { container, unmount } = renderGroup([], { persons: [] })
    expect(container).toBeEmptyDOMElement()
    unmount()

    const loading = renderGroup([], { persons: undefined })
    expect(loading.container).toBeEmptyDOMElement()
  })

  it('zeigt beim Ladefehler einen Alert mit "Erneut versuchen"', async () => {
    const user = userEvent.setup()
    const { onRetry } = renderGroup([], { isError: true })

    expect(screen.getByRole('alert')).toHaveTextContent(
      'Die Personen konnten nicht geladen werden.',
    )
    await user.click(screen.getByRole('button', { name: 'Erneut versuchen' }))
    expect(onRetry).toHaveBeenCalledTimes(1)
  })

  it('rendert Namen mit Markup als reinen Text', () => {
    const { container } = renderGroup([], { persons: [person(1, '<b>Eva</b>')] })

    expect(screen.getByRole('button', { name: '<b>Eva</b>' })).toBeInTheDocument()
    expect(container.querySelector('b')).toBeNull()
  })
})
