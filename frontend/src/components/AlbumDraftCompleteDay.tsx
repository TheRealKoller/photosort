import { completeDayLabel } from '../utils/albumDraftTexts'
import { Button } from './ui/button'

export interface AlbumDraftCompleteDayProps {
  /** Die Tagesüberschrift wie im Tageskopf. */
  heading: string
  done: boolean
  onComplete: () => void
}

/**
 * „Tag abschließen" bzw. „Erledigt zurücknehmen" - in der Leiste und am Tagesende derselbe
 * Baustein. Beide Zustände gleich gefärbt, den Zustand trägt das Wort. Ein Doppelklick wirkt
 * einmal (`detail > 1` wird übergangen, die Tastatur liefert 0): Das Element in der Leiste bleibt
 * unter dem Finger und nennt nach dem Sprung schon den nächsten Tag. `truncate` steht am inneren
 * `span`, nie an der Schaltfläche - deren `overflow` schnitte sonst die Trefferfläche ab.
 */
export function AlbumDraftCompleteDay({ heading, done, onComplete }: AlbumDraftCompleteDayProps) {
  return (
    <div className="flex">
      <Button
        variant="secondary"
        size="sm"
        className="min-w-0 max-w-full"
        onClick={(event) => {
          if (event.detail <= 1) {
            onComplete()
          }
        }}
      >
        <span className="truncate">{completeDayLabel(heading, done)}</span>
      </Button>
    </div>
  )
}
