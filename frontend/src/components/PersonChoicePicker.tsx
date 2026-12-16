import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent, KeyboardEvent } from 'react'

import type { PersonOut } from '../api/types'
import type { FaceChoice } from '../hooks/useFaceAssignment'
import { Alert } from './ui/alert'
import { Button } from './ui/button'
import { Input } from './ui/input'

export interface PersonChoiceRefusal {
  detail: string
  nameInvalid: boolean
}

interface PersonChoicePickerProps {
  /** Die festgelegten Personen in `GET /persons`-Reihenfolge. */
  persons: readonly PersonOut[]
  /** „Zuordnen" oder „Ergänzen" im zugänglichen Namen der Personenschaltflächen. */
  action?: 'assign' | 'append'
  /** Kontextzeile oben (Detailansicht); als `aria-labelledby` an die Gruppe gebunden. */
  heading?: string
  /** Zugänglicher Name der Gruppe, wenn keine Kontextzeile steht. */
  groupLabel?: string
  /** „Neue Person…" erlaubt; beim Ergänzen ohne Gesicht entfällt sie. */
  allowCreate?: boolean
  pending?: FaceChoice | undefined
  refusal?: PersonChoiceRefusal | null
  onChoose: (choice: FaceChoice) => void
  onCancel: () => void
}

const HOT_PATH_BUTTON_CLASSES = 'h-auto min-h-11 whitespace-normal break-words sm:min-h-8'

/**
 * Das gemeinsame Auswahl-Element für ein Gesicht oder eine Person aus der Liste der festgelegten
 * Personen: inline, ohne Dialog/Popover/Fokusfalle, Reihenfolge `Person.id`, keine Vorauswahl und
 * keine Hervorhebung. Die Suche filtert nur im Client; „Neue Person…" steht außerhalb des
 * scrollbaren Personenbereichs.
 */
export function PersonChoicePicker({
  persons,
  action = 'assign',
  heading,
  groupLabel,
  allowCreate = true,
  pending,
  refusal = null,
  onChoose,
  onCancel,
}: PersonChoicePickerProps) {
  const labelId = useId()
  const searchId = useId()
  const formId = useId()
  const refusalId = useId()
  const searchRef = useRef<HTMLInputElement>(null)
  const nameRef = useRef<HTMLInputElement>(null)
  const newPersonRef = useRef<HTMLButtonElement>(null)
  const [search, setSearch] = useState('')
  const [formOpen, setFormOpen] = useState(false)
  const [name, setName] = useState('')
  const [focusNewPerson, setFocusNewPerson] = useState(false)
  const busy = pending !== undefined
  const actionLabel = action === 'append' ? 'Ergänzen' : 'Zuordnen'
  const formVisible = allowCreate && (formOpen || persons.length === 0)
  const hasSearch = persons.length > 0
  const needle = search.toLocaleLowerCase()
  const filtered =
    needle === ''
      ? persons
      : persons.filter((person) => person.name.toLocaleLowerCase().includes(needle))

  // Beim Öffnen liegt der Fokus im Suchfeld bzw. im Namensfeld, wenn keine Person festgelegt ist -
  // nur beim ersten Öffnen, nicht bei jeder Änderung der Personenliste.
  const initialFocus = useRef(hasSearch ? searchRef : formVisible ? nameRef : null)
  useEffect(() => {
    initialFocus.current?.current?.focus()
  }, [])

  useEffect(() => {
    if (formOpen && persons.length > 0) {
      nameRef.current?.focus()
    }
  }, [formOpen, persons.length])

  useEffect(() => {
    if (focusNewPerson) {
      newPersonRef.current?.focus()
      setFocusNewPerson(false)
    }
  }, [focusNewPerson])

  function openForm(): void {
    setFormOpen(true)
    setName('')
  }

  function closeForm(): void {
    setFormOpen(false)
    setName('')
    setFocusNewPerson(true)
  }

  function cancelForm(): void {
    if (persons.length === 0) {
      onCancel()
    } else {
      closeForm()
    }
  }

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault()
    if (!busy && name.trim() !== '') {
      onChoose({ kind: 'create', name: name.trim() })
    }
  }

  function handleRootKeyDown(event: KeyboardEvent<HTMLDivElement>): void {
    if (event.key !== 'Escape' || event.defaultPrevented) {
      return
    }
    event.preventDefault()
    if (formOpen && persons.length > 0) {
      closeForm()
    } else if (search !== '') {
      setSearch('')
      searchRef.current?.focus()
    } else {
      onCancel()
    }
  }

  return (
    <div
      role="group"
      aria-labelledby={heading !== undefined ? labelId : undefined}
      aria-label={heading === undefined ? (groupLabel ?? 'Person wählen') : undefined}
      onKeyDown={handleRootKeyDown}
      className="flex flex-col gap-3"
    >
      {heading !== undefined && (
        <p id={labelId} className="text-sm text-text-h">
          {heading}
        </p>
      )}
      {hasSearch && (
        <div className="flex flex-col gap-1">
          <label htmlFor={searchId} className="text-xs font-medium text-text-h">
            Person suchen
          </label>
          <Input
            ref={searchRef}
            id={searchId}
            type="text"
            autoComplete="off"
            autoCorrect="off"
            spellCheck={false}
            disabled={busy}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter') {
                event.preventDefault()
              } else if (event.key === 'Escape') {
                event.preventDefault()
                event.stopPropagation()
                if (search !== '') {
                  setSearch('')
                } else {
                  onCancel()
                }
              }
            }}
          />
        </div>
      )}
      {hasSearch && (
        <div className="flex flex-col gap-2">
          <div className="max-h-64 overflow-y-auto -m-2 p-2">
            <div className="flex flex-wrap gap-3">
              {filtered.map((person) => {
                const saving = pending?.kind === 'reference' && pending.personId === person.id
                return (
                  <Button
                    key={person.id}
                    type="button"
                    variant="outline"
                    size="sm"
                    className={HOT_PATH_BUTTON_CLASSES}
                    disabled={busy}
                    busy={saving}
                    aria-label={saving ? undefined : `${actionLabel}: ${person.name}`}
                    onClick={() => onChoose({ kind: 'reference', personId: person.id })}
                  >
                    {saving ? 'Wird gespeichert…' : person.name}
                  </Button>
                )
              })}
            </div>
          </div>
          {filtered.length === 0 && (
            <p className="text-sm text-text">Keine Person mit diesem Namen.</p>
          )}
        </div>
      )}
      {allowCreate && !formVisible && (
        <Button
          ref={newPersonRef}
          type="button"
          variant="ghost"
          size="sm"
          className="self-start"
          disabled={busy}
          aria-expanded={false}
          aria-controls={formId}
          onClick={openForm}
        >
          Neue Person…
        </Button>
      )}
      {formVisible && (
        <form id={formId} className="flex flex-col gap-2" onSubmit={submit}>
          <label htmlFor={`${formId}-name`} className="text-xs font-medium text-text-h">
            Name der neuen Person
          </label>
          <Input
            ref={nameRef}
            id={`${formId}-name`}
            value={name}
            disabled={busy}
            autoComplete="off"
            aria-invalid={refusal?.nameInvalid || undefined}
            aria-describedby={refusal?.nameInvalid ? refusalId : undefined}
            onChange={(event) => setName(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Escape') {
                event.preventDefault()
                event.stopPropagation()
                cancelForm()
              }
            }}
          />
          <div className="flex flex-wrap gap-3">
            <Button
              type="submit"
              busy={pending?.kind === 'create'}
              disabled={busy || name.trim() === ''}
            >
              {pending?.kind === 'create' ? 'Wird gespeichert…' : 'Festlegen'}
            </Button>
            <Button type="button" variant="ghost" disabled={busy} onClick={cancelForm}>
              Abbrechen
            </Button>
          </div>
        </form>
      )}
      {refusal !== null && (
        <div id={refusalId}>
          <Alert>{refusal.detail}</Alert>
        </div>
      )}
      {!formVisible && (
        <Button
          type="button"
          variant="ghost"
          className="self-start"
          disabled={busy}
          onClick={onCancel}
        >
          Abbrechen
        </Button>
      )}
    </div>
  )
}
