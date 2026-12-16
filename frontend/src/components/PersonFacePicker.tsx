import { useQuery } from '@tanstack/react-query'
import type { UseQueryResult } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState } from 'react'

import { ApiError } from '../api/client'
import { PERSON_REFUSALS, fetchFaceImage, listFaces } from '../api/persons'
import type { FaceOut, PersonOut, PhotoOut } from '../api/types'
import { assignmentMessage, useFaceAssignment } from '../hooks/useFaceAssignment'
import type { FaceChoice } from '../hooks/useFaceAssignment'
import { SelectableFaceCropTile } from './FaceCropTile'
import { PersonChoicePicker } from './PersonChoicePicker'
import type { PersonChoiceRefusal } from './PersonChoicePicker'
import { Alert } from './ui/alert'
import { Button } from './ui/button'
import { Skeleton } from './ui/skeleton'

const GENERIC_DETAIL = 'Das Gesicht konnte nicht gespeichert werden.'
const FAILED = 'failed'

interface PersonFacePickerProps {
  projectId: number
  photo: PhotoOut
  persons: PersonOut[]
  /** Aufgeklappt? Gesteuert vom Abschnitt: Es ist höchstens ein Auswahl-Element offen. */
  expanded: boolean
  onExpandedChange: (expanded: boolean) => void
}

type Choice = FaceChoice

/**
 * Die Gesichterwahl des Personenabschnitts: ein Gesicht des Fotos als Person zeigen
 * oder mit ihm eine neue Person festlegen.
 *
 * `GET /photos/{id}/faces` läuft erst beim Aufklappen, nie beim Blättern. Die Ausschnitte kommen
 * nur als Blob-URL und werden beim Zuklappen freigegeben; beim Fotowechsel bindet der Aufrufer den
 * Abschnitt neu ein, was dieselbe Freigabe auslöst.
 */
export function PersonFacePicker({
  projectId,
  photo,
  persons,
  expanded,
  onExpandedChange,
}: PersonFacePickerProps) {
  const panelId = useId()
  const triggerRef = useRef<HTMLButtonElement>(null)
  const [selected, setSelected] = useState<number | null>(null)
  const [refusal, setRefusal] = useState<PersonChoiceRefusal | null>(null)
  const [status, setStatus] = useState('')

  // Zugeklappt von außen (ein anderes Auswahl-Element öffnet): Wahl und Meldung verwerfen, den
  // Fokus aber nicht anfassen - er liegt schon dort, wo der Nutzer gedrückt hat.
  useEffect(() => {
    if (!expanded) {
      setSelected(null)
      setRefusal(null)
    }
  }, [expanded])

  const facesQuery = useQuery({
    queryKey: ['photo-faces', photo.id],
    queryFn: () => listFaces(photo.id),
    enabled: expanded,
  })

  const mutation = useFaceAssignment(projectId)

  function collapse(): void {
    onExpandedChange(false)
    setSelected(null)
    setRefusal(null)
    triggerRef.current?.focus()
  }

  async function choose(choice: Choice, faceIndex: number): Promise<void> {
    setRefusal(null)
    try {
      const result = await mutation.mutateAsync({ choice, photoId: photo.id, faceIndex })
      setStatus(assignmentMessage(choice.kind, result.person.name, result.learned))
      collapse()
    } catch (cause) {
      const detail =
        cause instanceof ApiError && cause.detail.length > 0 ? cause.detail : GENERIC_DETAIL
      const conflict = cause instanceof ApiError && cause.status === 409
      setRefusal({
        detail,
        nameInvalid:
          choice.kind === 'create' &&
          cause instanceof ApiError &&
          (cause.status === 422 || (conflict && detail === PERSON_REFUSALS.duplicateName)),
      })
      if (conflict && detail === PERSON_REFUSALS.faceNotFound) {
        setSelected(null)
        void facesQuery.refetch()
      }
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <Button
          ref={triggerRef}
          type="button"
          variant="secondary"
          size="sm"
          aria-expanded={expanded}
          aria-controls={panelId}
          onClick={() => (expanded ? collapse() : onExpandedChange(true))}
        >
          Gesicht zeigen
        </Button>
        <p role="status" className="text-sm text-text">
          {status}
        </p>
      </div>
      {expanded && (
        <div id={panelId} className="flex flex-col gap-3">
          <FacesBody
            query={facesQuery}
            photoId={photo.id}
            selected={selected}
            disabled={mutation.isPending}
            onSelect={(index) => {
              setRefusal(null)
              setSelected((current) => (current === index ? null : index))
            }}
          />
          {/* Ohne gewähltes Gesicht (nach "kein Gesicht mehr" ist die Wahl aufgehoben) steht die
              Meldung allein, denn das Auswahl-Element ist dann zu. */}
          {selected === null && refusal !== null && <Alert>{refusal.detail}</Alert>}
          {selected !== null && (
            <PersonChoicePicker
              persons={persons}
              action="assign"
              heading="Wer ist das?"
              pending={mutation.isPending ? mutation.variables.choice : undefined}
              refusal={refusal}
              onChoose={(choice) => void choose(choice, selected)}
              onCancel={collapse}
            />
          )}
        </div>
      )}
    </div>
  )
}

function FacesBody({
  query,
  photoId,
  selected,
  disabled,
  onSelect,
}: {
  query: UseQueryResult<FaceOut[]>
  photoId: number
  selected: number | null
  disabled: boolean
  onSelect: (index: number) => void
}) {
  if (query.isPending) {
    return (
      <div className="flex flex-col gap-2">
        <div className="flex gap-3">
          <Skeleton className="size-16 rounded-md" />
          <Skeleton className="size-16 rounded-md" />
          <Skeleton className="size-16 rounded-md" />
        </div>
        <p role="status" className="sr-only">
          Gesichter werden gesucht…
        </p>
      </div>
    )
  }
  if (query.isError) {
    // 404/409: Die Display-Variante fehlt noch - kein Fehler, sondern ein Zustand.
    if (query.error instanceof ApiError && [404, 409].includes(query.error.status)) {
      return (
        <p className="text-sm text-text">
          Für dieses Foto gibt es noch keine Vorschau – Gesichter lassen sich erst danach zeigen.
        </p>
      )
    }
    return (
      <Alert onRetry={() => void query.refetch()}>
        Die Gesichter konnten nicht geladen werden.
      </Alert>
    )
  }
  if (query.data.length === 0) {
    return (
      <p className="text-sm text-text">
        Auf diesem Foto ist kein Gesicht zu finden, das sich zeigen lässt.
      </p>
    )
  }
  // Neu geladene Gesichter (nach "kein Gesicht an diesem Index") binden die Kacheln neu ein - die
  // alten Ausschnitte werden dabei freigegeben.
  return (
    <FaceTiles
      key={query.dataUpdatedAt}
      faces={query.data}
      photoId={photoId}
      selected={selected}
      disabled={disabled}
      onSelect={onSelect}
    />
  )
}

function FaceTiles({
  faces,
  photoId,
  selected,
  disabled,
  onSelect,
}: {
  faces: FaceOut[]
  photoId: number
  selected: number | null
  disabled: boolean
  onSelect: (index: number) => void
}) {
  // Die Blobs werden hier abgefragt; die Kachel macht daraus die Blob-URL und gibt sie frei.
  const [blobs, setBlobs] = useState<Record<number, Blob | typeof FAILED>>({})

  useEffect(() => {
    let cancelled = false
    for (const face of faces) {
      fetchFaceImage(photoId, face.index).then(
        (blob) => {
          if (!cancelled) {
            setBlobs((current) => ({ ...current, [face.index]: blob }))
          }
        },
        () => {
          if (!cancelled) {
            setBlobs((current) => ({ ...current, [face.index]: FAILED }))
          }
        },
      )
    }
    return () => {
      cancelled = true
    }
  }, [faces, photoId])

  return (
    <ul className="flex flex-wrap gap-3">
      {faces.map((face, position) => {
        const blob = blobs[face.index]
        return (
          <li key={face.index}>
            <SelectableFaceCropTile
              source={blob === FAILED ? undefined : blob}
              failed={blob === FAILED}
              label={`Gesicht ${position + 1} von ${faces.length}`}
              pressed={selected === face.index}
              disabled={disabled}
              onSelect={() => onSelect(face.index)}
            />
          </li>
        )
      })}
    </ul>
  )
}
