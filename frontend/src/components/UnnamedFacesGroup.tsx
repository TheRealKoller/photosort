import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import type { RefObject } from 'react'

import { ApiError } from '../api/client'
import { PERSON_REFUSALS } from '../api/persons'
import type { PersonOut, UnnamedFaceOut } from '../api/types'
import { assignmentMessage, useFaceAssignment } from '../hooks/useFaceAssignment'
import type { FaceChoice } from '../hooks/useFaceAssignment'
import { PERSONS_QUERY_KEY } from '../hooks/usePersons'
import type { UnnamedFaces } from '../hooks/useUnnamedFaces'
import { photoCount, ROW_CARD_CLASSES, ROW_CARD_LIST_CLASSES } from '../utils/personOverview'
import { StaticFaceCropTile } from './FaceCropTile'
import { PersonChoicePicker } from './PersonChoicePicker'
import type { PersonChoiceRefusal } from './PersonChoicePicker'
import { Alert } from './ui/alert'
import { Button } from './ui/button'
import { Progress } from './ui/progress'
import { Skeleton } from './ui/skeleton'

const SAVE_ERROR = 'Das Gesicht konnte nicht gespeichert werden.'
const SEARCH_ERROR = 'Die Suche nach Gesichtern ist unterbrochen.'

function cardKey(face: UnnamedFaceOut): string {
  return `${face.photo_id}-${face.face_index}`
}

interface UnnamedFacesGroupProps {
  projectId: number
  /** Die festgelegten Personen in der Reihenfolge von `GET /persons`; `undefined`, solange sie
   * laden oder nicht geladen werden konnten - dann ist "Person wählen" gesperrt. */
  persons: readonly PersonOut[] | undefined
  unnamed: UnnamedFaces
  headingId: string
  headingRef: RefObject<HTMLHeadingElement | null>
}

/**
 * "Ohne Namen": jedes gefundene Gesicht des Projekts, das keiner Person zugeordnet ist, als
 * flache Liste in der Reihenfolge Foto-Id, dann Index. Je Karte öffnet genau ein Auslöser „Person
 * wählen" das gemeinsame Auswahl-Element; die Karte verlässt die Liste nach erfolgreicher
 * Zuordnung, und die Statusleiste bleibt beim Scrollen sichtbar.
 *
 * Nichts hier zeigt eine Zahl zu einem Gesicht, schlägt eine Person vor oder fasst Gesichter
 * zusammen: Alle Auswahl-Elemente sind auf jeder Karte gleich.
 */
export function UnnamedFacesGroup({
  projectId,
  persons,
  unnamed,
  headingId,
  headingRef,
}: UnnamedFacesGroupProps) {
  const queryClient = useQueryClient()
  const assignment = useFaceAssignment(projectId, { refreshGroup: true })
  const panelId = useId()
  const progressId = useId()
  const [busy, setBusy] = useState<ReadonlyMap<string, FaceChoice>>(new Map())
  const [refusals, setRefusals] = useState<ReadonlyMap<string, PersonChoiceRefusal>>(new Map())
  const [message, setMessage] = useState('')
  const [openFor, setOpenFor] = useState<string | null>(null)
  const [focusTriggerFor, setFocusTriggerFor] = useState<string | null>(null)
  /** Die Stelle der Karte, die zuletzt gegangen ist - Fokusziel nach dem nächsten Rendern. */
  const [focusIndex, setFocusIndex] = useState<number | null>(null)
  const actionRefs = useRef(new Map<string, HTMLDivElement>())
  const facesRef = useRef(unnamed.faces)

  const { faces, status, progress } = unnamed

  useEffect(() => {
    facesRef.current = faces
  }, [faces])

  useLayoutEffect(() => {
    if (focusIndex === null) {
      return
    }
    const next = faces[focusIndex] ?? faces[focusIndex - 1]
    const column = next === undefined ? undefined : actionRefs.current.get(cardKey(next))
    const target = column?.querySelector('button') ?? headingRef.current
    target?.focus()
    setFocusIndex(null)
  }, [focusIndex, faces, headingRef])

  useLayoutEffect(() => {
    if (focusTriggerFor === null) {
      return
    }
    const column = actionRefs.current.get(focusTriggerFor)
    const target = column?.querySelector('button')
    ;(target ?? headingRef.current)?.focus()
    setFocusTriggerFor(null)
  }, [focusTriggerFor, headingRef])

  function leaveCard(key: string): void {
    setFocusIndex(facesRef.current.findIndex((face) => cardKey(face) === key))
  }

  function closePicker(key: string): void {
    setOpenFor(null)
    setRefusals((current) => {
      const next = new Map(current)
      next.delete(key)
      return next
    })
    setFocusTriggerFor(key)
  }

  function togglePicker(key: string): void {
    if (openFor === key) {
      closePicker(key)
      return
    }
    setOpenFor(key)
    setRefusals((current) => {
      const next = new Map(current)
      next.delete(key)
      return next
    })
  }

  async function assign(face: UnnamedFaceOut, choice: FaceChoice): Promise<void> {
    const key = cardKey(face)
    setBusy((current) => new Map(current).set(key, choice))
    setRefusals((current) => {
      const next = new Map(current)
      next.delete(key)
      return next
    })
    try {
      const result = await assignment.mutateAsync({
        choice,
        photoId: face.photo_id,
        faceIndex: face.face_index,
      })
      unnamed.removeFace(face.photo_id, face.face_index)
      setMessage(assignmentMessage(choice.kind, result.person.name, result.learned))
      setOpenFor((current) => (current === key ? null : current))
      leaveCard(key)
    } catch (cause) {
      const known = cause instanceof ApiError && [404, 409, 422].includes(cause.status)
      const detail = known && cause.detail.length > 0 ? cause.detail : SAVE_ERROR
      if (detail === PERSON_REFUSALS.faceNotFound) {
        // Die Datei hat sich geändert: Die Gesichter des Fotos werden an ihrer Stelle neu
        // gesucht, die Karte ist ersetzt - deshalb steht die Meldung in der Statusleiste.
        unnamed.removeFace(face.photo_id, face.face_index)
        unnamed.refreshPhoto(face.photo_id, null)
        setMessage(detail)
        setOpenFor((current) => (current === key ? null : current))
        leaveCard(key)
        return
      }
      if (cause instanceof ApiError && cause.status === 404) {
        void queryClient.invalidateQueries({ queryKey: PERSONS_QUERY_KEY })
      }
      const nameInvalid =
        choice.kind === 'create' &&
        cause instanceof ApiError &&
        (cause.status === 422 || detail === PERSON_REFUSALS.duplicateName)
      setRefusals((current) => new Map(current).set(key, { detail, nameInvalid }))
    } finally {
      setBusy((current) => {
        const next = new Map(current)
        next.delete(key)
        return next
      })
    }
  }

  let progressText: string
  if (status === 'initial') {
    progressText = 'Gesichter werden gesucht…'
  } else if (status === 'empty') {
    progressText = 'Das Projekt hat noch keine Fotos.'
  } else if (progress === null) {
    progressText = 'Suche unterbrochen.'
  } else if (status === 'running') {
    progressText = `Gesichter werden gesucht – ${progress.done} von ${photoCount(progress.total)} durchgesehen.`
  } else if (status === 'interrupted') {
    progressText = `Suche unterbrochen – ${progress.done} von ${photoCount(progress.total)} durchgesehen.`
  } else {
    progressText = `Suche abgeschlossen: ${photoCount(progress.total)} durchgesehen.`
  }
  const searching = status === 'initial' || status === 'running'

  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <h2
          id={headingId}
          ref={headingRef}
          tabIndex={-1}
          className="scroll-mt-below-groupbar text-lg"
        >
          Ohne Namen
        </h2>
        <p className="text-sm text-text">
          Gesichter, die noch keiner Person zugeordnet sind – auch auf Fotos, die schon einen Namen
          tragen. Über Menschen ohne Namen speichert PhotoSort nichts.
        </p>
      </div>

      <div
        data-unnamed-status-bar
        className="sticky top-below-groupbar z-10 flex flex-col gap-2 border-b border-separator bg-bg py-3"
      >
        <p id={progressId} className="text-sm text-text">
          {progressText}
        </p>
        {status === 'initial' && <Progress aria-labelledby={progressId} />}
        {status === 'running' && progress !== null && (
          <Progress aria-labelledby={progressId} value={progress.done} max={progress.total} />
        )}
        {status === 'interrupted' && (
          <Alert onRetry={unnamed.retry}>
            {unnamed.error instanceof ApiError && unnamed.error.detail.length > 0
              ? unnamed.error.detail
              : SEARCH_ERROR}
          </Alert>
        )}
        {unnamed.notReadyCount > 0 && (
          <p className="text-sm text-text">
            {photoCount(unnamed.notReadyCount)} nicht bereit – noch ohne Vorschau oder nicht lesbar.
            Gesichter darauf fehlen hier.
          </p>
        )}
        <p role="status" className="text-sm text-text">
          {message}
        </p>
        {unnamed.refreshFailures.map((failure) => (
          <Alert key={failure.photoId} onRetry={() => unnamed.retryRefresh(failure.photoId)}>
            {failure.fileName === null
              ? 'Die Gesichter eines Fotos konnten nicht neu gesucht werden.'
              : `Das Gesicht auf ${failure.fileName} konnte nicht wieder aufgenommen werden.`}
          </Alert>
        ))}
      </div>

      {(faces.length > 0 || searching) && (
        <ul className={ROW_CARD_LIST_CLASSES}>
          {faces.map((face) => {
            const key = cardKey(face)
            const pressed = busy.get(key)
            const refusal = refusals.get(key) ?? null
            const open = openFor === key
            return (
              <li key={key} className={ROW_CARD_CLASSES}>
                <StaticFaceCropTile source={face.crop_jpeg} alt="Gesicht ohne Namen" />
                <div
                  ref={(element) => {
                    if (element === null) {
                      actionRefs.current.delete(key)
                    } else {
                      actionRefs.current.set(key, element)
                    }
                  }}
                  className="flex min-w-0 flex-1 flex-col gap-3"
                >
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-auto min-h-11 self-start whitespace-normal break-words sm:min-h-8"
                    disabled={pressed !== undefined || persons === undefined}
                    aria-expanded={open}
                    aria-controls={`${panelId}-${key}`}
                    onClick={() => togglePicker(key)}
                  >
                    Person wählen
                  </Button>
                  {/* Ist die Personenwahl dieser Karte inzwischen zu (eine andere wurde geöffnet),
                      steht ihre Ablehnung an der Karte - sonst bliebe sie unsichtbar. */}
                  {!open && refusal !== null && <Alert>{refusal.detail}</Alert>}
                  {open && persons !== undefined && (
                    <div id={`${panelId}-${key}`}>
                      <PersonChoicePicker
                        persons={persons}
                        action="assign"
                        groupLabel="Person wählen"
                        pending={pressed}
                        refusal={refusal}
                        onChoose={(choice) => void assign(face, choice)}
                        onCancel={() => closePicker(key)}
                      />
                    </div>
                  )}
                </div>
              </li>
            )
          })}
          {searching &&
            [0, 1, 2].map((slot) => (
              <li key={`platzhalter-${slot}`} aria-hidden="true">
                <Skeleton className="h-28 w-full rounded-lg" />
              </li>
            ))}
        </ul>
      )}

      {status === 'complete' && faces.length === 0 && (
        <p className="text-sm text-text">Kein Gesicht ohne Namen.</p>
      )}
    </section>
  )
}
