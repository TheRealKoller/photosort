import { useId } from 'react'

import type { PersonOut } from '../api/types'
import { Alert } from './ui/alert'
import { Button } from './ui/button'

interface PersonFilterGroupProps {
  persons: PersonOut[] | undefined
  isError: boolean
  onRetry: () => void
  selected: readonly number[]
  onChange: (ids: number[]) => void
}

/**
 * Die beschriftete zweite Filterdimension (Design-System: "Beschriftete Filtergruppe"): "Alle",
 * danach jede Person in `GET /persons`-Reihenfolge. Mehrere Personen sind gleichzeitig wählbar und
 * UND-verknüpft; "Alle" ist genau bei leerer Auswahl gedrückt und setzt sie leer. Unter `sm` ein
 * eigener waagerechter Scrollbereich; Namen werden nie gekürzt und nur als Textknoten gerendert.
 */
export function PersonFilterGroup({
  persons,
  isError,
  onRetry,
  selected,
  onChange,
}: PersonFilterGroupProps) {
  const labelId = useId()
  if (isError) {
    return <Alert onRetry={onRetry}>Die Personen konnten nicht geladen werden.</Alert>
  }
  if (persons === undefined || persons.length === 0) {
    return null
  }
  const list = persons
  const active = new Set(selected)
  function toggle(id: number): void {
    onChange(
      list
        .filter((person) => (person.id === id ? !active.has(person.id) : active.has(person.id)))
        .map((person) => person.id),
    )
  }
  return (
    <div className="flex flex-col" data-person-filter>
      <span id={labelId} className="text-xs font-semibold tracking-wide text-text-h uppercase">
        Personen
      </span>
      {/* Unter `sm` ein Scrollbereich, und der schneidet in BEIDEN Achsen ab: `py-2` gibt der
          senkrechten Aufspannung der Einträge (6px je Seite) Platz im Scrollkasten, `-mb-2` nimmt
          den unteren Innenabstand aus dem Fluss. Abstand zur Beschriftung bleibt 8px. */}
      <div
        role="group"
        aria-labelledby={labelId}
        className="-mb-2 flex gap-2 overflow-x-auto py-2 sm:flex-wrap sm:overflow-x-visible"
      >
        <Button
          type="button"
          size="sm"
          variant={selected.length === 0 ? 'default' : 'outline'}
          aria-pressed={selected.length === 0}
          onClick={() => onChange([])}
          className="shrink-0 whitespace-nowrap"
        >
          Alle
        </Button>
        {persons.map((person) => {
          const pressed = active.has(person.id)
          return (
            <Button
              key={person.id}
              type="button"
              size="sm"
              variant={pressed ? 'default' : 'outline'}
              aria-pressed={pressed}
              onClick={() => toggle(person.id)}
              className="shrink-0 whitespace-nowrap"
            >
              {person.name}
            </Button>
          )
        })}
      </div>
    </div>
  )
}
