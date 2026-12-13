import type { RefObject } from 'react'
import { Link } from 'react-router'

import { AlbumDraftCompleteDay } from './AlbumDraftCompleteDay'
import type { AlbumDraftCompleteDayProps } from './AlbumDraftCompleteDay'
import { Button } from './ui/button'

export interface AlbumDraftBarProps {
  barRef: RefObject<HTMLDivElement | null>
  dayNumber: number
  dayCount: number
  position: number
  eventCount: number
  selectionPath: string
  groupHeading: string
  /** „Tag abschließen" für den Tag, den „Tag d von T" nennt. */
  completeDay: AlbumDraftCompleteDayProps
  sizeText: string | null
  smallerProposal: string | null
}

/**
 * Die mitlaufende Leiste des Album-Entwurfs: Position, Weg zur Endauswahl, Event, Tagesabschluss
 * und Größe. Die ersten drei Zeilen sind einzeilig und brechen nie vom Inhalt abhängig um: Ein
 * Sprung misst die Unterkante der Leiste VOR dem Wechsel von Tag und Event; bräche sie danach
 * anders um, landete der Zieltag unter oder über der Kante.
 */
export function AlbumDraftBar({
  barRef,
  dayNumber,
  dayCount,
  position,
  eventCount,
  selectionPath,
  groupHeading,
  completeDay,
  sizeText,
  smallerProposal,
}: AlbumDraftBarProps) {
  return (
    <div
      ref={barRef}
      data-draft-bar=""
      className="sticky top-header z-10 flex flex-col gap-1 border-b border-separator bg-bg py-2"
    >
      <div className="flex items-center justify-between gap-2">
        <p className="min-w-0 truncate text-sm text-text-h">{`Tag ${dayNumber} von ${dayCount}`}</p>
        <Button asChild variant="secondary" size="sm" className="shrink-0">
          <Link to={selectionPath}>Zur Endauswahl</Link>
        </Button>
      </div>
      <p className="truncate text-sm text-text">
        <span className="text-text-h">{`Event ${position} von ${eventCount}`}</span>
        {groupHeading !== '' && ` · ${groupHeading}`}
      </p>
      <AlbumDraftCompleteDay {...completeDay} />
      {sizeText !== null && <p className="text-sm text-text">{sizeText}</p>}
      {smallerProposal !== null && (
        <p data-testid="smaller-proposal" className="text-sm text-text-muted">
          {smallerProposal}
        </p>
      )}
    </div>
  )
}
