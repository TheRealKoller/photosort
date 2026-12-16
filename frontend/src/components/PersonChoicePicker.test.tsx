import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { PersonOut } from '../api/types'
import type { FaceChoice } from '../hooks/useFaceAssignment'
import { PersonChoicePicker } from './PersonChoicePicker'
import type { PersonChoiceRefusal } from './PersonChoicePicker'

function person(id: number, name: string): PersonOut {
  return { id, name, reference_count: 1, consider_in_album: id % 2 === 0 }
}

const PERSONS = [person(3, 'Carla'), person(5, 'Anna'), person(9, 'Ben')]

function renderPicker(
  options: {
    persons?: PersonOut[]
    pending?: FaceChoice
    refusal?: PersonChoiceRefusal | null
    allowCreate?: boolean
  } = {},
) {
  const onChoose = vi.fn()
  const onCancel = vi.fn()
  const view = render(
    <PersonChoicePicker
      persons={options.persons ?? PERSONS}
      heading="Wer ist das?"
      pending={options.pending}
      refusal={options.refusal ?? null}
      allowCreate={options.allowCreate}
      onChoose={onChoose}
      onCancel={onCancel}
    />,
  )
  return { ...view, onChoose, onCancel }
}

function personButtons(): HTMLElement[] {
  return within(screen.getByRole('group', { name: 'Wer ist das?' })).getAllByRole('button', {
    name: /^Zuordnen: /,
  })
}

describe('PersonChoicePicker', () => {
  it('zeigt die Personen in der übergebenen Reihenfolge, ohne Vorauswahl und Fokus auf einem Eintrag', () => {
    renderPicker()

    const buttons = personButtons()
    expect(buttons.map((button) => button.textContent)).toEqual(['Carla', 'Anna', 'Ben'])
    for (const button of buttons) {
      expect(button).not.toHaveAttribute('aria-pressed')
      expect(button).not.toHaveFocus()
      expect(button.className).toBe(buttons[0].className)
    }
    expect(screen.getByLabelText('Person suchen')).toHaveFocus()
  })

  it('filtert beim Suchen nur, ohne umzusortieren, und meldet keinen Treffer ruhig', async () => {
    const user = userEvent.setup()
    renderPicker({ persons: [person(1, 'Bernd'), person(2, 'Anna'), person(4, 'Ben')] })

    await user.type(screen.getByLabelText('Person suchen'), 'be')
    expect(personButtons().map((button) => button.textContent)).toEqual(['Bernd', 'Ben'])

    await user.type(screen.getByLabelText('Person suchen'), 'x')
    expect(screen.queryByRole('button', { name: /^Zuordnen: / })).toBeNull()
    expect(screen.getByText('Keine Person mit diesem Namen.')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('stellt bei 31 Personen alle in den Scrollbereich und "Neue Person…" außerhalb davon', () => {
    const many = Array.from({ length: 31 }, (_, index) => person(index + 1, `Person ${index + 1}`))
    renderPicker({ persons: many })

    const buttons = personButtons()
    expect(buttons).toHaveLength(31)
    const scrollArea = buttons[0].closest('.overflow-y-auto')
    expect(scrollArea).not.toBeNull()
    const newPerson = screen.getByRole('button', { name: 'Neue Person…' })
    expect(scrollArea).not.toContainElement(newPerson)
  })

  it('meldet die Wahl einer Person mit ihrer Id', async () => {
    const user = userEvent.setup()
    const { onChoose } = renderPicker()

    await user.click(screen.getByRole('button', { name: 'Zuordnen: Anna' }))

    expect(onChoose).toHaveBeenCalledExactlyOnceWith({ kind: 'reference', personId: 5 })
  })

  it('legt über das Namensformular eine neue Person mit getrimmtem Namen fest', async () => {
    const user = userEvent.setup()
    const { onChoose } = renderPicker()

    await user.click(screen.getByRole('button', { name: 'Neue Person…' }))
    const field = screen.getByLabelText('Name der neuen Person')
    expect(field).toHaveFocus()
    expect(screen.getByRole('button', { name: 'Festlegen' })).toBeDisabled()
    await user.type(field, '  Dora  {Enter}')

    expect(onChoose).toHaveBeenCalledExactlyOnceWith({ kind: 'create', name: 'Dora' })
  })

  it('zeigt ohne festgelegte Person direkt das Namensformular', () => {
    renderPicker({ persons: [] })

    expect(screen.queryByLabelText('Person suchen')).toBeNull()
    expect(screen.getByLabelText('Name der neuen Person')).toHaveFocus()
  })

  it('lässt "Neue Person…" weg, wenn Anlegen nicht erlaubt ist', () => {
    renderPicker({ allowCreate: false })

    expect(screen.queryByRole('button', { name: 'Neue Person…' })).toBeNull()
  })

  it('leert mit Esc zuerst die Suche und bricht dann ab; Esc im Formular schließt nur das Formular', async () => {
    const user = userEvent.setup()
    const { onCancel } = renderPicker()

    await user.type(screen.getByLabelText('Person suchen'), 'An')
    await user.keyboard('{Escape}')
    expect(screen.getByLabelText('Person suchen')).toHaveValue('')
    expect(onCancel).not.toHaveBeenCalled()

    await user.click(screen.getByRole('button', { name: 'Neue Person…' }))
    await user.keyboard('{Escape}')
    expect(screen.queryByLabelText('Name der neuen Person')).toBeNull()
    expect(screen.getByRole('button', { name: 'Neue Person…' })).toHaveFocus()
    expect(onCancel).not.toHaveBeenCalled()

    screen.getByLabelText('Person suchen').focus()
    await user.keyboard('{Escape}')
    expect(onCancel).toHaveBeenCalledTimes(1)
  })

  it('zeigt Busy nur an der gewählten Person und sperrt die übrigen', () => {
    renderPicker({ pending: { kind: 'reference', personId: 5 } })

    expect(screen.getByRole('button', { name: 'Wird gespeichert…' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Zuordnen: Carla' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Zuordnen: Ben' })).toBeDisabled()
    expect(screen.getAllByText('Wird gespeichert…')).toHaveLength(1)
  })

  it('zeigt eine Ablehnung als Alert und markiert das Namensfeld nur bei ungültigem Namen', async () => {
    const user = userEvent.setup()
    const { rerender, onChoose, onCancel } = renderPicker({ persons: [] })

    rerender(
      <PersonChoicePicker
        persons={[]}
        heading="Wer ist das?"
        refusal={{ detail: 'Der Name ist zu lang.', nameInvalid: true }}
        onChoose={onChoose}
        onCancel={onCancel}
      />,
    )
    const field = screen.getByLabelText('Name der neuen Person')
    expect(screen.getByRole('alert')).toHaveTextContent('Der Name ist zu lang.')
    expect(field).toHaveAttribute('aria-invalid', 'true')
    expect(field).toHaveAccessibleDescription(expect.stringContaining('Der Name ist zu lang.'))
    await user.type(field, 'x')
    expect(field).toHaveValue('x')
  })

  it('rendert Namen mit Markup als reinen Text', () => {
    const { container } = renderPicker({ persons: [person(1, '<b>Eva</b>')] })

    expect(screen.getByRole('button', { name: 'Zuordnen: <b>Eva</b>' })).toHaveTextContent(
      '<b>Eva</b>',
    )
    expect(container.querySelector('b')).toBeNull()
  })
})
