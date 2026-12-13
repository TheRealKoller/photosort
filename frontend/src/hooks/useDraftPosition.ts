import { useCallback, useEffect, useRef, useState } from 'react'
import type { RefObject } from 'react'

import {
  barLanding,
  currentSectionPosition,
  heldPositionValid,
  jumpScrollTop,
} from '../utils/draftPosition'
import type { HeldPosition } from '../utils/draftPosition'

export type ObserverFactory = (callback: () => void) => {
  observe: (target: Element) => void
  disconnect: () => void
}

export interface DraftPosition {
  /** „Event p" der Leiste. */
  position: number
  /**
   * Springt ohne Animation, bis die Oberkante von `element` an der Unterkante der haftenden
   * Leiste steht, ohne waagerecht zu scrollen. Mit `position` gilt diese als „Event p", bis
   * gescrollt wird oder das Layout wechselt - auch wenn die Seite zu kurz ist, um das Ziel ganz
   * unter die Leiste zu bringen.
   */
  jumpTo: (element: HTMLElement, position?: number) => void
}

const defaultObserver: ObserverFactory = (callback) =>
  new IntersectionObserver(callback, { threshold: [0, 1] })

/**
 * „Event p" der mitlaufenden Kopfleiste: Jeder Tagesabschnitt und jeder Eventabschnitt trägt
 * `data-draft-position`; bei jeder Meldung des Beobachters wird aus den Oberkanten und der
 * Unterkante der Leiste neu bestimmt (`currentSectionPosition`). Der Beobachter ist injizierbar,
 * jsdom kennt keinen. `layoutKey` wechselt, wenn Abschnitte entstehen oder verschwinden.
 */
export function useDraftPosition(
  containerRef: RefObject<HTMLElement | null>,
  barRef: RefObject<HTMLElement | null>,
  layoutKey: string,
  createObserver: ObserverFactory = defaultObserver,
): DraftPosition {
  const [position, setPosition] = useState(1)
  const heldRef = useRef<(HeldPosition & { position: number }) | null>(null)

  useEffect(() => {
    const container = containerRef.current
    if (
      container === null ||
      (createObserver === defaultObserver && typeof IntersectionObserver === 'undefined')
    ) {
      return
    }
    const sections = [...container.querySelectorAll<HTMLElement>('[data-draft-position]')]
    const update = () => {
      const held = heldRef.current
      if (held !== null) {
        if (heldPositionValid(held, window.scrollY, layoutKey)) {
          setPosition(held.position)
          return
        }
        heldRef.current = null
      }
      const edge = barRef.current?.getBoundingClientRect().bottom ?? 0
      setPosition(
        currentSectionPosition(
          sections.map((section) => ({
            position: Number(section.dataset.draftPosition),
            top: section.getBoundingClientRect().top,
            landing: Number.parseFloat(window.getComputedStyle(section).scrollMarginTop) || 0,
          })),
          edge,
        ),
      )
    }
    const observer = createObserver(update)
    for (const section of sections) {
      observer.observe(section)
    }
    window.addEventListener('scroll', update, { passive: true })
    update()
    return () => {
      observer.disconnect()
      window.removeEventListener('scroll', update)
    }
  }, [containerRef, barRef, layoutKey, createObserver])

  const jumpTo = useCallback(
    (element: HTMLElement, target?: number) => {
      const bar = barRef.current
      const landing =
        bar === null
          ? 0
          : barLanding(window.getComputedStyle(bar).top, bar.getBoundingClientRect().height)
      window.scrollTo({
        top: jumpScrollTop(window.scrollY, element.getBoundingClientRect().top, landing),
        left: window.scrollX,
      })
      if (target === undefined) {
        heldRef.current = null
        return
      }
      heldRef.current = { position: target, scrollY: window.scrollY, layoutKey }
      setPosition(target)
    },
    [barRef, layoutKey],
  )

  return { position, jumpTo }
}
