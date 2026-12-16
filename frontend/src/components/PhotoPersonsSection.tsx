import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState } from 'react'
import type { RefObject } from 'react'
import { Link } from 'react-router'

import { ApiError } from '../api/client'
import { setPhotoPerson } from '../api/persons'
import type { PersonOrigin, PersonOut, PhotoOut } from '../api/types'
import { usePhotoPersonControls, storePhotoPersons } from '../hooks/usePhotoPersons'
import { PERSONS_QUERY_KEY, usePersonsQuery } from '../hooks/usePersons'
import { PersonChoicePicker } from './PersonChoicePicker'
import type { PersonChoiceRefusal } from './PersonChoicePicker'
import { PersonFacePicker } from './PersonFacePicker'
import { Alert } from './ui/alert'
import { Button } from './ui/button'
import { Skeleton } from './ui/skeleton'

interface PhotoPersonsSectionProps {
  projectId: number
  photo: PhotoOut
}

/** Das Zustandswort einer Zeile. Die Herkunft ist nur ein Wort - kein Badge, keine Farbe, kein
 * Symbol (Design-System: "Zuordnung mit Herkunft"). */
const STATE_WORDS: Record<PersonOrigin, string> = {
  recognized: 'Erkannt',
  corrected: 'Von Hand zugeordnet',
}

const GENERIC_ASSIGN_ERROR = 'Die Zuordnung konnte nicht gespeichert werden.'

/**
 * Der Personenabschnitt der Detailansicht: nur die Personen, die das Foto tatsächlich trägt, mit
 * Zustand und Entfernen, darunter „Person ergänzen" über das gemeinsame Auswahl-Element und die
 * Gesichterwahl. Namen sind Fremdtext und stehen nur als Textknoten.
 *
 * Der Aufrufer bindet den Abschnitt je Foto neu ein (`key`): Ein Fotowechsel setzt Busy, Meldung
 * und Gesichterwahl zurück.
 */
export function PhotoPersonsSection({ projectId, photo }: PhotoPersonsSectionProps) {
  const personsQuery = usePersonsQuery()
  const headingRef = useRef<HTMLHeadingElement>(null)
  const appendTriggerRef = useRef<HTMLButtonElement>(null)
  // Höchstens ein Auswahl-Element offen: "Person ergänzen" oder die Gesichterwahl.
  const [panel, setPanel] = useState<'append' | 'face' | null>(null)

  return (
    <section
      className="flex flex-col gap-3 rounded-md border border-border bg-surface p-4"
      aria-labelledby="persons-heading"
    >
      <div className="flex items-center justify-between gap-3">
        <h2
          id="persons-heading"
          ref={headingRef}
          tabIndex={-1}
          className="text-xs font-semibold tracking-wide text-text-h uppercase"
        >
          Personen
        </h2>
        <Button asChild variant="ghost" size="sm">
          <Link to="/persons">Personen verwalten</Link>
        </Button>
      </div>
      {personsQuery.isPending ? (
        <div className="flex flex-col gap-2">
          <Skeleton className="h-8 w-full rounded-lg" />
          <Skeleton className="h-8 w-full rounded-lg" />
          <p role="status" className="sr-only">
            Personen werden geladen…
          </p>
        </div>
      ) : personsQuery.isError ? (
        <Alert onRetry={() => void personsQuery.refetch()}>
          Die Personen konnten nicht geladen werden.
        </Alert>
      ) : (
        <>
          <PersonRows
            projectId={projectId}
            photo={photo}
            persons={personsQuery.data}
            fallbackRefs={[appendTriggerRef, headingRef]}
          />
          <AddPersonControl
            projectId={projectId}
            photo={photo}
            persons={personsQuery.data}
            headingRef={headingRef}
            triggerRef={appendTriggerRef}
            open={panel === 'append'}
            onOpenChange={(next) => setPanel(next ? 'append' : null)}
          />
          <PersonFacePicker
            projectId={projectId}
            photo={photo}
            persons={personsQuery.data}
            expanded={panel === 'face'}
            onExpandedChange={(next) => setPanel(next ? 'face' : null)}
          />
        </>
      )}
    </section>
  )
}

function PersonRows({
  projectId,
  photo,
  persons,
  fallbackRefs,
}: {
  projectId: number
  photo: PhotoOut
  persons: PersonOut[]
  /** Fokusziele in dieser Reihenfolge, wenn nach dem Entfernen keine Zeile mehr nachrückt. */
  fallbackRefs: readonly RefObject<HTMLElement | null>[]
}) {
  const controls = usePhotoPersonControls(projectId)
  const actionRefs = useRef(new Map<number, HTMLButtonElement>())
  /** Die zuletzt entfernte Person und ihre Stelle - Fokusziel, sobald ihre Zeile weg ist. */
  const [removed, setRemoved] = useState<{ personId: number; index: number } | null>(null)
  const byId = new Map(persons.map((person) => [person.id, person]))
  const carried = [...photo.persons]
    .sort((left, right) => left.person_id - right.person_id)
    .flatMap((entry) => {
      const person = byId.get(entry.person_id)
      return person === undefined ? [] : [{ person, entry }]
    })

  // Nach "Entfernen"/"Gesicht zurücknehmen" verschwindet die Zeile samt fokussierter Schaltfläche.
  // Der Fokus geht auf die nachrückende Zeile, sonst die vorige, sonst "Person ergänzen", sonst
  // die Überschrift - nie auf body. Als passiver Effekt: "Person ergänzen" entsteht im selben
  // Commit, und seine Referenz hängt erst nach den Layout-Effekten dieser Zeilen.
  useEffect(() => {
    if (removed === null || carried.some(({ person }) => person.id === removed.personId)) {
      return
    }
    const next = carried[removed.index] ?? carried[removed.index - 1]
    const target =
      (next === undefined ? undefined : actionRefs.current.get(next.person.id)) ??
      fallbackRefs.map((ref) => ref.current).find((element) => element !== null)
    target?.focus()
    setRemoved(null)
  }, [removed, carried, fallbackRefs])

  async function remove(personId: number, index: number): Promise<void> {
    if (await controls.setApplies(photo.id, personId, false)) {
      setRemoved({ personId, index })
    }
  }

  return (
    <>
      {carried.length === 0 ? (
        <p className="text-sm text-text">
          {persons.length === 0
            ? 'Noch keine Person festgelegt.'
            : 'Diesem Foto ist noch keine Person zugeordnet.'}
        </p>
      ) : (
        <ul className="flex flex-col gap-2">
          {carried.map(({ person, entry }, index) => {
            const state = entry.origin
            const action = entry.face === 'shown' ? 'Gesicht zurücknehmen' : 'Entfernen'
            const faceWord =
              entry.face === 'shown'
                ? ', Gesicht gezeigt'
                : entry.face === 'assigned'
                  ? ', Gesicht gewählt – nicht gelernt'
                  : ''
            return (
              <li
                key={person.id}
                className="flex items-center justify-between gap-3"
                data-person-state={state}
              >
                <div className="flex min-w-0 flex-wrap items-baseline gap-x-2">
                  <span className="text-sm font-medium text-text-h">{person.name}</span>
                  <span className="text-sm text-text">
                    {STATE_WORDS[state]}
                    {faceWord}
                  </span>
                </div>
                <Button
                  ref={(element) => {
                    if (element === null) {
                      actionRefs.current.delete(person.id)
                    } else {
                      actionRefs.current.set(person.id, element)
                    }
                  }}
                  type="button"
                  variant="outline"
                  size="sm"
                  aria-label={`${action}: ${person.name}`}
                  busy={controls.pendingIds.includes(person.id)}
                  onClick={() => void remove(person.id, index)}
                >
                  {action}
                </Button>
              </li>
            )
          })}
        </ul>
      )}
      {controls.error !== null && <Alert>{controls.error}</Alert>}
    </>
  )
}

function AddPersonControl({
  projectId,
  photo,
  persons,
  headingRef,
  triggerRef,
  open,
  onOpenChange,
}: {
  projectId: number
  photo: PhotoOut
  persons: PersonOut[]
  headingRef: RefObject<HTMLHeadingElement | null>
  triggerRef: RefObject<HTMLButtonElement | null>
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const panelId = useId()
  const [pendingPersonId, setPendingPersonId] = useState<number | null>(null)
  const [refusal, setRefusal] = useState<PersonChoiceRefusal | null>(null)
  const [restoreFocus, setRestoreFocus] = useState(false)
  const carriedIds = new Set(photo.persons.map((entry) => entry.person_id))
  const missing = persons.filter((person) => !carriedIds.has(person.id))
  const mutation = useMutation({
    mutationFn: (personId: number) => setPhotoPerson(photo.id, personId, true),
    onSuccess: (effective) => storePhotoPersons(queryClient, projectId, photo.id, effective),
  })

  useEffect(() => {
    if (!restoreFocus) {
      return
    }
    ;(triggerRef.current ?? headingRef.current)?.focus()
    setRestoreFocus(false)
  }, [restoreFocus, headingRef, triggerRef, missing.length])

  // Von außen zugeklappt (die Gesichterwahl öffnet): die Meldung verwerfen.
  useEffect(() => {
    if (!open) {
      setRefusal(null)
    }
  }, [open])

  if (missing.length === 0) {
    return null
  }

  async function choose(personId: number): Promise<void> {
    setPendingPersonId(personId)
    setRefusal(null)
    try {
      await mutation.mutateAsync(personId)
      onOpenChange(false)
      setRestoreFocus(true)
    } catch (cause) {
      const detail =
        cause instanceof ApiError && cause.detail.length > 0 ? cause.detail : GENERIC_ASSIGN_ERROR
      setRefusal({ detail, nameInvalid: false })
      if (cause instanceof ApiError && cause.status === 404) {
        void queryClient.invalidateQueries({ queryKey: PERSONS_QUERY_KEY })
      }
    } finally {
      setPendingPersonId(null)
    }
  }

  function close(): void {
    onOpenChange(false)
    setRefusal(null)
    setRestoreFocus(true)
  }

  const pending =
    pendingPersonId === null
      ? undefined
      : ({ kind: 'reference', personId: pendingPersonId } as const)

  return (
    <div className="flex flex-col gap-3">
      <Button
        ref={triggerRef}
        type="button"
        variant="outline"
        size="sm"
        className="self-start"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => (open ? close() : onOpenChange(true))}
      >
        Person ergänzen
      </Button>
      {open && (
        <div id={panelId}>
          <PersonChoicePicker
            persons={missing}
            action="append"
            heading="Person ergänzen"
            allowCreate={false}
            pending={pending}
            refusal={refusal}
            onChoose={(choice) => {
              if (choice.kind === 'reference') {
                void choose(choice.personId)
              }
            }}
            onCancel={close}
          />
        </div>
      )}
    </div>
  )
}
