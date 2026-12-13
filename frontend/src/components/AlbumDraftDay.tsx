import type { ReactNode } from 'react'

import { cn } from '../lib/utils'
import { formatDraftPhotoCount } from '../utils/albumDraft'
import { AlbumDraftCompleteDay } from './AlbumDraftCompleteDay'
import { Button } from './ui/button'
import { Checkbox } from './ui/checkbox'

export interface AlbumDraftDayProps {
  dayKey: string
  heading: string
  collapsed: boolean
  count: number
  /** Ob DIESE Person den Tag als erledigt markiert hat. */
  done: boolean
  /** Positionshaken des Tagesabschnitts: die Position seines ersten Events. */
  firstEventPosition: number | undefined
  panelId: string
  onToggle: () => void
  onToggleDone: () => void
  /** „Tag abschließen" am Tagesende - nur aufgeklappt sichtbar. */
  onComplete: () => void
  children: ReactNode
}

/**
 * Ein Tag des Album-Entwurfs mit aufklappbarer Überschrift.
 *
 * Das Kästchen „Tag erledigt" ist ein GESCHWISTER des Klapp-Knopfs, nie darin: Ein Klick auf das
 * Kästchen klappt nicht auf oder zu, ein Klick auf den Titel setzt keinen Haken - strukturell,
 * nicht durch Abfangen von Events. „Tag abschließen" am Ende des Panels ist die eine Stelle, die
 * beides setzt. Der Zustand steht als Wort `erledigt` in der Kopfzeile (auch zugeklappt); die
 * Dämpfung von Titel und Fotoanzahl ist nur die dritte, schwächste Spur.
 */
export function AlbumDraftDay({
  dayKey,
  heading,
  collapsed,
  count,
  done,
  firstEventPosition,
  panelId,
  onToggle,
  onToggleDone,
  onComplete,
  children,
}: AlbumDraftDayProps) {
  return (
    <section
      data-draft-day={dayKey}
      data-draft-position={firstEventPosition}
      className="flex flex-col gap-4"
    >
      <div className="flex items-center gap-3">
        <Checkbox
          checked={done}
          onCheckedChange={onToggleDone}
          label="Tag erledigt"
          aria-label={`Tag erledigt: ${heading}`}
          className="shrink-0"
        />
        <h2 className="min-w-0 flex-1">
          <Button
            variant="ghost"
            aria-expanded={!collapsed}
            aria-controls={panelId}
            onClick={onToggle}
            data-focus-key={`day-toggle-${dayKey}`}
            className={cn(
              'h-auto min-h-11 w-full flex-wrap justify-start whitespace-normal px-2 py-1 text-left text-lg font-normal',
              done && 'text-text-muted',
            )}
          >
            <span aria-hidden="true">{collapsed ? '▶' : '▼'}</span>
            <span>{heading}</span>
            {done && (
              <>
                {' '}
                <span className="font-normal text-text">· erledigt</span>
              </>
            )}
            {collapsed && (
              <>
                {' '}
                <span className="font-normal text-text-muted">
                  {`(${formatDraftPhotoCount(count)})`}
                </span>
              </>
            )}
          </Button>
        </h2>
      </div>
      {!collapsed && (
        <div id={panelId} className="flex flex-col gap-6">
          {children}
          <AlbumDraftCompleteDay heading={heading} done={done} onComplete={onComplete} />
        </div>
      )}
    </section>
  )
}
