import type { RefObject } from 'react'

import { STATION_LABELS } from '../utils/projectRoutes'
import { EyeAttribution } from './EyeAttribution'

export interface AlbumDraftHeaderProps {
  headingRef: RefObject<HTMLHeadingElement | null>
  /** `null`: keine Übersichtszeile (Entwurf nicht bereit oder ohne Events). */
  overviewText: string | null
  /** `null`: keine Kennzahl - genau dann, wenn die Tagesliste nicht gerendert wird. */
  doneText: string | null
  showEye: boolean
}

/**
 * Kopf des Album-Entwurfs; die `h1` ist das Fokusziel nach einem filterversteckten Tausch.
 *
 * Die Kennzahl der erledigten Tage ist der fünfte Eintrag derselben Zeile, als eigener `<span>`
 * hinter `overviewText`: Ohne `whitespace-nowrap` bricht die Zeile bei 360 px zwischen den
 * Kennzahlen um. Kein `aria-live` - die Rückmeldung eines Handgriffs trägt das Bedienelement.
 */
export function AlbumDraftHeader({
  headingRef,
  overviewText,
  doneText,
  showEye,
}: AlbumDraftHeaderProps) {
  return (
    <header className="flex flex-col gap-1">
      <h1 ref={headingRef} tabIndex={-1} className="text-xl sm:text-2xl">
        {STATION_LABELS.album}
      </h1>
      {overviewText !== null && (
        <p className="text-sm text-text">
          <span>{overviewText}</span>
          {doneText !== null && (
            <>
              {' · '}
              <span>{doneText}</span>
            </>
          )}
        </p>
      )}
      {showEye && <EyeAttribution />}
    </header>
  )
}
