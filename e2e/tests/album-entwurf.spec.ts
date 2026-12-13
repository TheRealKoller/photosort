/**
 * Der Album-Entwurf im echten Browser (specs/features/0558-album-entwurf-verstaendlich.md), in
 * beiden Breiten.
 *
 * Geprueft wird nur, was jsdom prinzipiell nicht kann: die mitlaufende Kopfleiste beim Scrollen,
 * die Lage des Rueckgaengig-Hinweises im Sichtbereich, die unveraenderte Scrollposition nach dem
 * Streichen und der Gleichstand nach einem echten Neuladen. Die Zustandslogik selbst liegt in den
 * Vitest-Faellen.
 *
 * DER ERSTE SCHREIBENDE FALL DES PRUEFSATZES. Alle Specs teilen sich EINEN geseedeten Bestand;
 * deshalb setzt er die eigenen Entscheidungen im `finally` ueber die API zurueck
 * (`lib/draft.ts`) - auch dann, wenn genau die Oberflaeche der Grund des Fehlschlags ist.
 */

import type { Locator, Page, Response } from '@playwright/test'

import { readOwnDayState, restoreOwnDayState } from '../lib/albumDraftDays.ts'
import { DEMO_PROJECTS, demoProjectId } from '../lib/demo.ts'
import { readOwnDraftStates, restoreOwnDraftStates } from '../lib/draft.ts'
import { expect, test } from '../lib/fixtures.ts'

/** Subpixel-Toleranz fuer Lage- und Scrollvergleiche. */
const TOLERANCE = 1

function draftBar(page: Page): Locator {
  return page.locator('[data-draft-bar]')
}

/** Die Zaehlerzeile der Kopfleiste: „{n} im Album · Richtwert etwa … · … gestrichen". */
function counterLine(page: Page): Locator {
  return draftBar(page).getByText(/ im Album · Richtwert etwa /)
}

async function openDraft(page: Page): Promise<number> {
  const projectId = await demoProjectId(page, DEMO_PROJECTS.rated)
  await page.goto(`/projects/${projectId}/album`)
  await expect(counterLine(page), 'Zaehlerzeile der Kopfleiste').toBeVisible()
  return projectId
}

test('die Kopfleiste nennt nach dem Scrollen das Event des Abschnitts und bleibt sichtbar', async ({
  page,
}) => {
  await openDraft(page)
  const bar = draftBar(page)
  await expect(bar).toContainText(/Event 1 von \d+/)

  const total = Number(/Event \d+ von (\d+)/.exec((await bar.textContent()) ?? '')?.[1])
  // Vorbedingung: Es gibt ein ZWEITES Event - sonst bewiese „Event 1 von 1" nach dem Scrollen nichts.
  expect(total, 'Anzahl der Events im Demo-Entwurf').toBeGreaterThan(1)

  // Ein Sprung wie beim Fokus-Scroll: `scrollIntoView` setzt den Abschnitt an seinen
  // `scroll-margin`, und die Leiste nennt danach genau dieses Event.
  const target = 2
  await page
    .locator(`section[data-draft-position="${target}"]:not([data-draft-day])`)
    .evaluate((section) => {
      section.scrollIntoView({ block: 'start' })
    })

  await expect(bar).toContainText(`Event ${target} von ${total}`)
  const box = await bar.boundingBox()
  const viewport = page.viewportSize()
  expect(box, 'Kopfleiste im Layout').not.toBeNull()
  expect(viewport).not.toBeNull()
  expect(box!.y, 'Oberkante der Kopfleiste').toBeGreaterThanOrEqual(-TOLERANCE)
  expect(box!.y + box!.height, 'Unterkante der Kopfleiste').toBeLessThanOrEqual(viewport!.height)
})

test('Streichen haelt die Scrollposition, ueberlebt ein Neuladen und ist rueckgaengig zu machen', async ({
  page,
}) => {
  const projectId = await openDraft(page)
  const before = await readOwnDraftStates(page, projectId)

  try {
    const initialCounts = await counterLine(page).textContent()

    // Das AUFGENOMMENE Foto des ersten Events: Mit Rangzeile bleibt es gestrichen in der
    // Antwortmenge und erscheint in der Gestrichen-Zeile seines Events. Es steht weit genug oben,
    // dass das Dokument unter dem Sichtbereich noch Inhalt traegt - am Seitenende muesste der
    // Browser die Scrollposition nach dem Herausfallen einer Rasterzeile zwangslaeufig kappen,
    // und die Messung saehe dann diese Kappung statt eines Scrollsprungs.
    const strike = page
      .getByRole('listitem')
      .filter({ has: page.locator('[data-album-state="taken"]') })
      .getByRole('button', { name: /^Streichen: / })
      .first()
    await expect(strike, 'Streichen an einem vorgeschlagenen Foto').toBeVisible()
    const path = ((await strike.getAttribute('aria-label')) ?? '').replace(/^Streichen: /, '')
    const position = await strike.evaluate(
      (button) =>
        button
          .closest('section[data-draft-position]:not([data-draft-day])')
          ?.getAttribute('data-draft-position') ?? '',
    )
    const section = page.locator(`section[data-draft-position="${position}"]:not([data-draft-day])`)
    const struckLine = section.getByRole('button', { name: /^\d+ gestrichen – / })
    const initialStruck = (await struckLine.count()) === 0 ? null : await struckLine.textContent()

    await strike.evaluate((button) => button.scrollIntoView({ block: 'center' }))
    const scrollBefore = await page.evaluate(() => window.scrollY)
    await strike.click()

    // Der Hinweis: im Sichtbereich, treffbar, Knopf nicht abgeschnitten.
    const undo = page.getByRole('button', { name: 'Rückgängig', exact: true })
    await expect(undo, 'Rückgängig-Hinweis').toBeVisible()
    const geometry = await undo.evaluate((button) => {
      const rect = button.getBoundingClientRect()
      const hit = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2)
      return {
        left: rect.left,
        right: rect.right,
        top: rect.top,
        bottom: rect.bottom,
        hitsButton: hit !== null && button.contains(hit),
        clipped: button.scrollWidth > button.clientWidth + 1,
        viewportWidth: document.documentElement.clientWidth,
        viewportHeight: window.innerHeight,
        scrollWidth: document.documentElement.scrollWidth,
      }
    })
    expect(geometry.left, 'linke Kante des Knopfs').toBeGreaterThanOrEqual(0)
    expect(geometry.right, 'rechte Kante des Knopfs').toBeLessThanOrEqual(geometry.viewportWidth)
    expect(geometry.top, 'Oberkante des Knopfs').toBeGreaterThanOrEqual(0)
    expect(geometry.bottom, 'Unterkante des Knopfs').toBeLessThanOrEqual(geometry.viewportHeight)
    expect(geometry.hitsButton, 'der Knopf ist an seiner Mitte treffbar').toBe(true)
    expect(geometry.clipped, 'die Beschriftung des Knopfs ist abgeschnitten').toBe(false)
    expect(geometry.scrollWidth, 'Dokumentbreite mit Hinweis').toBeLessThanOrEqual(
      geometry.viewportWidth + TOLERANCE,
    )

    const scrollAfter = await page.evaluate(() => window.scrollY)
    expect(
      Math.abs(scrollAfter - scrollBefore),
      'Scrollposition nach dem Streichen',
    ).toBeLessThanOrEqual(TOLERANCE)
    await expect(counterLine(page)).not.toHaveText(initialCounts ?? '')
    await expect(page.getByRole('button', { name: `Streichen: ${path}`, exact: true })).toHaveCount(
      0,
    )

    // Rückgängig stellt die Anfangszahlen wieder her.
    await undo.click()
    await expect(undo).toBeHidden()
    await expect(counterLine(page)).toHaveText(initialCounts ?? '')
    await expect(page.getByRole('button', { name: `Streichen: ${path}`, exact: true })).toHaveCount(
      1,
    )

    // Erneut streichen und neu laden: Kopfzahlen und Gestrichen-Zeile sind identisch.
    await page.getByRole('button', { name: `Streichen: ${path}`, exact: true }).click()
    await expect(undo).toBeVisible()
    const struckCounts = await counterLine(page).textContent()
    const struckText = await struckLine.textContent()
    expect(struckText, 'Gestrichen-Zeile nach dem Streichen').not.toBe(initialStruck)

    await page.reload()
    await expect(counterLine(page)).toHaveText(struckCounts ?? '')
    await expect(struckLine).toHaveText(struckText ?? '')
  } finally {
    await restoreOwnDraftStates(page, projectId, before)
  }
})

test('Tagesstand ueberlebt ein echtes Neuladen', async ({ page }) => {
  const projectId = await openDraft(page)
  const before = await readOwnDayState(page, projectId)

  try {
    const section = page
      .locator('section')
      .filter({ has: page.getByRole('checkbox', { name: /^Tag erledigt: / }) })
      .first()
    const box = section.getByRole('checkbox', { name: /^Tag erledigt: / })
    const toggle = section.getByRole('button').first()
    await expect(box, 'Kästchen des ersten Tages').toBeVisible()

    const wasDone = await box.isChecked()
    const wasCollapsed = (await toggle.getAttribute('aria-expanded')) === 'false'

    // `force`, weil die aufgespannte Trefferflaeche des `<label>` (44px, `tap-target`) den
    // 18px-Kasten abdeckt: Playwrights Treffpunkt-Pruefung faende am Input das Label, nicht das
    // Input. Die Treffbarkeit selbst sichert `tap-targets.spec.ts`; hier geht es um die Persistenz.
    await box.check({ force: true })
    await expect(box).toBeChecked({ checked: !wasDone })
    await toggle.click()
    await expect(toggle).toHaveAttribute('aria-expanded', wasCollapsed ? 'true' : 'false')

    const counter = page.getByText(/\d+ \/ \d+ · Tage erledigt/)
    const counterText = await counter.textContent()

    await page.reload()
    await expect(counterLine(page), 'Entwurf nach dem Neuladen').toBeVisible()
    await expect(page.getByText(counterText ?? '')).toBeVisible()

    const reloaded = page
      .locator('section')
      .filter({ has: page.getByRole('checkbox', { name: /^Tag erledigt: / }) })
      .first()
    await expect(reloaded.getByRole('checkbox', { name: /^Tag erledigt: / })).toBeChecked({
      checked: !wasDone,
    })
    await expect(reloaded.getByRole('button').first()).toHaveAttribute(
      'aria-expanded',
      wasCollapsed ? 'true' : 'false',
    )
  } finally {
    await restoreOwnDayState(page, projectId, before)
  }
})

/** „Tag abschließen" bzw. „Erledigt zurücknehmen", in der Leiste und am Tagesende. */
const COMPLETE_DAY = /^(Tag abschließen|Erledigt zurücknehmen): /

function completeInBar(page: Page): Locator {
  return draftBar(page).getByRole('button', { name: COMPLETE_DAY })
}

async function barHeight(page: Page): Promise<number> {
  return (await draftBar(page).boundingBox())!.height
}

interface Landing {
  edge: number
  top: number
  scrollY: number
  maxScroll: number
}

/** Unterkante der Leiste, Oberkante des Ziels und die Scrollgrenzen in einem Moment gemessen. */
async function measureLanding(page: Page, selector: string): Promise<Landing> {
  return page.evaluate((target) => {
    const bar = document.querySelector('[data-draft-bar]')!.getBoundingClientRect()
    return {
      edge: bar.bottom,
      top: document.querySelector(target)!.getBoundingClientRect().top,
      scrollY: window.scrollY,
      maxScroll: document.documentElement.scrollHeight - window.innerHeight,
    }
  }, selector)
}

/**
 * Landeplatz: die Oberkante höchstens 1 px über der Unterkante der Leiste; höchstens 1 px darunter,
 * sonst ist bis ans Seitenende gescrollt.
 */
function expectLanded(landing: Landing, label: string): void {
  expect(landing.top, `${label}: Oberkante nicht über der Leiste`).toBeGreaterThanOrEqual(
    landing.edge - TOLERANCE,
  )
  if (landing.top > landing.edge + TOLERANCE) {
    expect(landing.scrollY, `${label}: sonst bis ans Seitenende gescrollt`).toBeGreaterThanOrEqual(
      landing.maxScroll - TOLERANCE,
    )
  }
}

async function expectNoHorizontalScroll(page: Page): Promise<void> {
  const geometry = await page.evaluate(() => ({
    scrollX: window.scrollX,
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }))
  expect(geometry.scrollX, 'waagerecht nicht gescrollt').toBe(0)
  expect(geometry.scrollWidth, 'Dokumentbreite').toBeLessThanOrEqual(
    geometry.clientWidth + TOLERANCE,
  )
}

test('Tag abschließen über die Leiste: Abschlussbereich, gleiche Leistenhöhe, gemerkt, zurücknehmbar', async ({
  page,
}) => {
  const projectId = await openDraft(page)
  const before = await readOwnDayState(page, projectId)

  try {
    const button = completeInBar(page)
    await expect(button, 'Vorbedingung: der Tag ist offen').toHaveText(/^Tag abschließen: /)
    await page.evaluate(() => window.scrollTo(0, 0))
    const heightBefore = await barHeight(page)

    // Vor dem Klick registriert: Die Zuklappmenge geht erst NACH der Markierung raus. Ohne dieses
    // Warten träfe `reload` bei langsamer Antwort den Stand vor dem zweiten Schreibvorgang.
    const dayKey = (await page
      .locator('section[data-draft-day]')
      .first()
      .getAttribute('data-draft-day'))!
    const pathEnds = (response: Response, suffix: string) =>
      response.request().method() === 'PUT' && new URL(response.url()).pathname.endsWith(suffix)
    const writes = [
      page.waitForResponse((response) => pathEnds(response, `/album-draft/days/done/${dayKey}`)),
      ...(before.collapsed.includes(dayKey)
        ? []
        : [page.waitForResponse((response) => pathEnds(response, '/album-draft/days/collapsed'))]),
    ]
    await button.click()
    for (const write of writes) {
      expect((await write).ok(), 'Antwort des Tagesstand-Schreibvorgangs').toBe(true)
    }

    // Der Demo-Entwurf trägt einen Tag: Danach ist keiner mehr offen.
    await expect(page.getByRole('heading', { name: 'Stand des Entwurfs' })).toBeFocused()
    await expect(button, 'Vorbedingung: die Beschriftung hat gewechselt').toHaveText(
      /^Erledigt zurücknehmen: /,
    )
    const landed = await measureLanding(page, '[data-draft-closing]')
    expect(landed.scrollY, 'Vorbedingung: der Sprung hat gescrollt').toBeGreaterThan(0)
    expectLanded(landed, 'Abschlussbereich')
    expect(Math.abs((await barHeight(page)) - heightBefore), 'Höhe der Leiste').toBeLessThanOrEqual(
      TOLERANCE,
    )
    await expectNoHorizontalScroll(page)

    await page.reload()
    await expect(counterLine(page), 'Entwurf nach dem Neuladen').toBeVisible()
    const day = page.locator('section[data-draft-day]').first()
    await expect(day.getByRole('checkbox', { name: /^Tag erledigt: / })).toBeChecked()
    const toggle = day.getByRole('button').first()
    await expect(toggle).toHaveAttribute('aria-expanded', 'false')

    const scrollBefore = await page.evaluate(() => window.scrollY)
    await completeInBar(page).click()
    await expect(completeInBar(page)).toHaveText(/^Tag abschließen: /)
    await expect(day.getByRole('checkbox', { name: /^Tag erledigt: / })).not.toBeChecked()
    await expect(toggle).toHaveAttribute('aria-expanded', 'false')
    const scrollAfter = await page.evaluate(() => window.scrollY)
    expect(
      Math.abs(scrollAfter - scrollBefore),
      'Scrollposition beim Zurücknehmen',
    ).toBeLessThanOrEqual(TOLERANCE)
  } finally {
    await restoreOwnDayState(page, projectId, before)
  }
})

interface DraftEventJson {
  position: number
  started_at: string
  ended_at: string
}

/** Verteilt die Events auf zwei Kalendertage: Event 1 | alle übrigen einen Tag später. */
function splitIntoTwoDays(events: DraftEventJson[]): void {
  const ordered = [...events].sort((left, right) => left.position - right.position)
  const firstDay = ordered[0]!.started_at.slice(0, 10)
  const nextDay = new Date(Date.parse(`${firstDay}T00:00:00Z`) + 24 * 60 * 60 * 1000)
    .toISOString()
    .slice(0, 10)
  for (const event of ordered.slice(1)) {
    event.started_at = `${nextDay}${event.started_at.slice(10)}`
    event.ended_at = `${nextDay}${event.ended_at.slice(10)}`
  }
}

/**
 * Sprung zwischen zwei Tagen über einen Eingriff in die Antwort: Der Demo-Bestand trägt nur einen
 * Entwurfstag. Der Tagesstand wird ebenfalls abgefangen - ein erfundener Tag endete sonst mit 422,
 * und der geteilte Bestand bleibt unberührt.
 */
test('Tag abschließen springt zum nächsten offenen Tag, abwärts und nach oben', async ({
  page,
}) => {
  const projectId = await demoProjectId(page, DEMO_PROJECTS.rated)
  await page.route('**/api/projects/*/album-draft*', async (route) => {
    const response = await route.fetch()
    const json = (await response.json()) as { events: DraftEventJson[] }
    splitIntoTwoDays(json.events)
    await route.fulfill({ response, json })
  })
  await page.route('**/api/projects/*/album-draft/days**', async (route) => {
    if (route.request().method() === 'GET') {
      await route.fulfill({ json: { collapsed: [], done: [] } })
    } else {
      await route.fulfill({ status: 204 })
    }
  })
  await page.goto(`/projects/${projectId}/album`)
  await expect(counterLine(page)).toBeVisible()

  const boxes = page.getByRole('checkbox', { name: /^Tag erledigt: / })
  await expect(boxes, 'Vorbedingung: zwei Tage').toHaveCount(2)
  const days = page.locator('section[data-draft-day]')
  const keys = [
    (await days.nth(0).getAttribute('data-draft-day'))!,
    (await days.nth(1).getAttribute('data-draft-day'))!,
  ]
  const headings = [
    ((await boxes.nth(0).getAttribute('aria-label')) ?? '').replace(/^Tag erledigt: /, ''),
    ((await boxes.nth(1).getAttribute('aria-label')) ?? '').replace(/^Tag erledigt: /, ''),
  ]
  const firstToggle = days.nth(0).getByRole('button').first()
  const secondToggle = days.nth(1).getByRole('button').first()

  // Abwärts: vom Tagesende des ersten Tages.
  await days.nth(0).getByRole('button', { name: COMPLETE_DAY }).click()

  await expect(secondToggle).toBeFocused()
  await expect(draftBar(page)).toContainText('Tag 2 von 2')
  await expect(completeInBar(page)).toHaveText(`Tag abschließen: ${headings[1]}`)
  const down = await measureLanding(page, `[data-draft-day="${keys[1]}"]`)
  expect(down.maxScroll, 'Vorbedingung: das Ziel ist erreichbar').toBeGreaterThanOrEqual(
    down.scrollY + down.top - down.edge - TOLERANCE,
  )
  expect(
    Math.abs(down.top - down.edge),
    'Tageskopf von Tag 2 an der Leistenkante',
  ).toBeLessThanOrEqual(TOLERANCE)
  await expectNoHorizontalScroll(page)

  // Nach oben: Tag 1 wieder offen (zugeklappt), dann Tag 2 über die Leiste abschließen.
  // Ein DOM-Klick ohne Scrollen: Der zugeklappte Tag 1 liegt jetzt unter der haftenden Leiste, ein
  // Klick an seine Stelle träfe sie; und jedes Scrollen verwürfe die gehaltene Position der Leiste.
  await boxes.nth(0).dispatchEvent('click')
  await expect(boxes.nth(0)).not.toBeChecked()
  await completeInBar(page).click()

  await expect(firstToggle).toBeFocused()
  await expect(firstToggle).toHaveAttribute('aria-expanded', 'false')
  await expect(draftBar(page)).toContainText('Tag 1 von 2')
  await expect(completeInBar(page)).toHaveText(`Tag abschließen: ${headings[0]}`)
  const up = await measureLanding(page, `[data-draft-day="${keys[0]}"]`)
  expect(up.scrollY, 'nach oben gesprungen').toBeLessThan(down.scrollY)
  expectLanded(up, 'Tag 1')
  await expectNoHorizontalScroll(page)
})
