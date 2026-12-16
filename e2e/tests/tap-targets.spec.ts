/**
 * Trefferflaechen der Bedienelemente des heissen Pfads bei 360 px.
 *
 * TREFFERTEST STATT KASTENMESSUNG: Bedienelemente sind seit dem Dark Utility Register sichtbar
 * 32 px hoch und werden ueber ein transparentes `::after`-Pseudo-Element (`tap-target` /
 * `tap-target-square` in `index.css`) auf >= 44 x 44 px aufgespannt. Ein Pseudo-Element taucht in
 * KEINER `boundingBox()` auf - eine Messung des Elementkastens meldete dauerhaft 32 px und waere
 * entweder falsch-rot oder auf 32 px "kalibriert" und damit wertlos. Geprueft wird deshalb per
 * `document.elementFromPoint()` an den vier Ecken des beabsichtigten 44 x 44-Bereichs.
 *
 * Dasselbe Verfahren deckt zwei weitere, zuvor als unpruefbar gefuehrte Fehlerklassen mit ab: das
 * Klippen durch einen Vorfahren mit `overflow: hidden` (dann liefert der Treffertest den
 * Vorfahren) und ueberlappende aufgespannte Trefferflaechen benachbarter Bedienelemente (dann
 * liefert er das NACHBARelement).
 *
 * Rot-Nachweis bei Einfuehrung (2026-09-05): siehe PR-Beschreibung - mit unterdruecktem
 * `::after`-Pseudo-Element (`button::after { content: none }`) meldete der Spec fuer
 * "Vorheriges Foto" an allen vier Ecken "Fremdelement <div>" statt "Bedienelement". Genau die
 * Elemente also, die ihre 44 px NUR aus der Aufspannung beziehen - die 44 px hohen
 * Bewertungs-Schaltflaechen blieben davon unberuehrt, was den Treffertest zusaetzlich bestaetigt.
 */

import type { Locator } from '@playwright/test'

import {
  DEMO_PERSONS,
  DEMO_PROJECTS,
  demoProjectId,
  duplicateTiles,
  openDuplicateGroup,
  overrideDuplicateRatios,
  photoTiles,
} from '../lib/demo.ts'
import { readOwnDraftStates, restoreOwnDraftStates } from '../lib/draft.ts'
import { expect, test } from '../lib/fixtures.ts'

test.use({
  expectedServerErrors: [
    // Der Pruefstack laeuft ohne OpenCloud; die RAW-Vorschau der Endauswahl antwortet fail-closed.
    { urlPattern: /\/api\/projects\/\d+\/export-preview\/raw$/, status: 503 },
  ],
})

/** Zugesicherte Mindest-Trefferflaeche in px (Design-System). */
const TAP_TARGET_SIZE = 44

/**
 * Die Bedienelemente des heissen Pfads, die dieser Spec prueft. Die Zahl ist am Ende Gegenstand
 * einer eigenen Zusicherung: ohne sie bestuende der Spec auch dann, wenn er - etwa nach einer
 * Umbenennung eines aria-Labels - gar kein Element mehr faende.
 */
const EXPECTED_CONTROL_COUNT = 59

async function assertTappable(
  control: Locator,
  label: string,
  options: { ariaDisabled?: boolean } = {},
): Promise<void> {
  await expect(control, `Bedienelement "${label}"`).toBeVisible()
  if (options.ariaDisabled === true) {
    // Der gesperrte Schritt der Schrittleiste (specs/features/0387-schrittleiste-fortschritt.md)
    // traegt `aria-disabled`, NIE `disabled` - Playwright zaehlt `aria-disabled` zu "disabled",
    // `toBeEnabled()` waere hier also falsch-rot. Dass Zeigerereignisse ihn trotzdem erreichen,
    // belegt der Treffertest unten selbst; mit `disabled` waere er es nicht, und der Sperrgrund
    // am Telefon unerreichbar. Beide Attribute werden geprueft, damit die Ausnahme nicht
    // versehentlich ein wirklich deaktiviertes Element durchwinkt.
    await expect(control, `"${label}" traegt aria-disabled`).toHaveAttribute(
      'aria-disabled',
      'true',
    )
    await expect(control, `"${label}" traegt kein disabled`).not.toHaveAttribute('disabled', /.*/)
  } else {
    // `disabled:pointer-events-none` im Button-Stil wuerde den Treffertest zwangslaeufig auf einen
    // Vorfahren umlenken - ein deaktiviertes Element waere also falsch-rot statt aussagekraeftig.
    await expect(control, `Bedienelement "${label}" ist bedienbar`).toBeEnabled()
  }

  // Mittig in den Sichtbereich rollen statt nur "gerade so hinein": die sticky Kopfzeile liegt
  // sonst ueber einem knapp oben stehenden Element, und der Treffertest meldete SIE.
  await control.evaluate((element) => element.scrollIntoView({ block: 'center' }))

  const hits = await control.evaluate((element, size) => {
    const rect = element.getBoundingClientRect()
    const centerX = rect.x + rect.width / 2
    const centerY = rect.y + rect.height / 2
    // Knapp innerhalb der Ecken des beabsichtigten Bereichs - exakt auf der Kante entschiede die
    // Rundung des Browsers, nicht die geprueft Eigenschaft.
    const half = size / 2 - 0.5
    const corners: [number, number][] = [
      [centerX - half, centerY - half],
      [centerX + half, centerY - half],
      [centerX - half, centerY + half],
      [centerX + half, centerY + half],
    ]
    return corners.map(([x, y]) => {
      const hit = document.elementFromPoint(x, y)
      if (hit === null) {
        return 'nichts getroffen (Punkt ausserhalb des Sichtbereichs)'
      }
      if (hit === element || element.contains(hit)) {
        return 'Bedienelement'
      }
      return `Fremdelement <${hit.tagName.toLowerCase()}>`
    })
  }, TAP_TARGET_SIZE)

  expect(hits, `Treffer an den vier Ecken der ${TAP_TARGET_SIZE}px-Flaeche von "${label}"`).toEqual(
    ['Bedienelement', 'Bedienelement', 'Bedienelement', 'Bedienelement'],
  )
}

test('Bedienelemente des heissen Pfads sind auf 44 x 44 px treffbar', async ({ page }) => {
  const projectId = await demoProjectId(page, DEMO_PROJECTS.rated)
  const checked: string[] = []

  // --- Detailansicht: Bewertung und Weiter/Zurueck -----------------------------------------
  await page.goto(`/projects/${projectId}/photos`)
  const tiles = photoTiles(page)
  await expect(tiles.first()).toBeVisible()
  // Bewusst die ZWEITE Kachel: auf dem ersten Foto der Sequenz ist "Vorheriges Foto" deaktiviert
  // und damit per `pointer-events-none` gar nicht treffbar - der Spec pruefte dann einen Zustand,
  // den es auf dem heissen Pfad so nicht gibt.
  await tiles.nth(1).getByRole('link').first().click()
  await expect(page.getByRole('group', { name: 'Bewertung' })).toBeVisible()

  const ratingButtons = page.getByRole('group', { name: 'Bewertung' }).getByRole('button')
  // Exakte Kardinalitaet: die drei Bewertungsstatus des Produkts.
  await expect(ratingButtons, 'Bewertungs-Schaltflaechen').toHaveCount(3)
  for (const label of ['Favorit', 'Album-würdig', 'Verwerfen']) {
    await assertTappable(page.getByRole('button', { name: label, exact: true }), label)
    checked.push(label)
  }

  for (const label of ['Vorheriges Foto', 'Nächstes Foto']) {
    await assertTappable(page.getByRole('button', { name: label }), label)
    checked.push(label)
  }

  // --- Personenabschnitt derselben Detailansicht -------------------------------------------
  // Die zweite Kachel ist im Demo-Bestand das Foto, dem die erste Person von Hand zugeordnet ist
  // und die zweite nicht - dort stehen die Aktion der ersten Person und "Ergänzen" in zwei Zeilen
  // UNTEREINANDER, also genau die Fehlerklasse "ueberlappende aufgespannte Trefferflaechen" in der
  // Senkrechten. Ein Fehlgriff schreibt eine Korrektur, die fuer beide Nutzer gilt. Seit Spec 0551
  // traegt die erste Person dort ein gezeigtes Gesicht; ihre Aktion heisst deshalb "Gesicht
  // zuruecknehmen" statt "Entfernen".
  // Seit Spec 0689 stehen nur die getragenen Personen als Zeile; die zweite Person erreicht man
  // ueber "Person ergänzen" und das gemeinsame Auswahl-Element.
  await assertTappable(
    page.getByRole('button', { name: `Gesicht zurücknehmen: ${DEMO_PERSONS.short}`, exact: true }),
    'Gesicht zurücknehmen (Personenabschnitt)',
  )
  checked.push('Gesicht zurücknehmen im Personenabschnitt')
  await page.getByRole('button', { name: 'Person ergänzen', exact: true }).click()
  await assertTappable(
    page.getByRole('button', { name: `Ergänzen: ${DEMO_PERSONS.longest}`, exact: true }),
    'Ergänzen (Auswahl-Element im Personenabschnitt)',
  )
  checked.push('Ergänzen im Auswahl-Element')

  // --- Motivkorrektur in der Einzelbildansicht ----------------------------------------------
  // Die frueher hier gepruefte Trefferflaeche "Alle Kategorien" ist mit den Kategorien entfallen
  // (Spec 0427). An ihre Stelle treten die Korrekturschalter der Motivstaerke - und sie stehen
  // NICHT im Popover der Kachel (dort ist der Baustein schreibgeschuetzt), sondern in der
  // Einzelbildansicht. Genau diese Verschiebung macht den eigenen Testschritt noetig.
  //
  // SEIT SPEC 0490 ERST NACH EINEM KLICK: Die Schalter stehen in der Detailzeile unter der
  // Symbolreihe, nicht mehr an acht Listenzeilen. Gesucht wird deshalb im Abschnitt
  // (`data-testid="motifs-section"`), nicht in der Liste - die Zeile steht AUSSERHALB von <ul>.
  //
  // Die acht Symbole selbst gehoeren BEWUSST NICHT in diesen Pruefsatz (ADR 0113 Punkt 5): Sie
  // spannen nur die kurze Achse auf, waagerecht sind sie ein Achtel der Reihenbreite. Acht
  // nebeneinanderliegende 44-px-Flaechen brauchten 352 px zuzueglich Zwischenraeumen und
  // vertruegen sich nicht mit "alle acht in einer Zeile ohne waagerechtes Scrollen" - der
  // Treffertest meldete an den Ecken zwangslaeufig das Nachbarsymbol. Ihre Mindestgroesse
  // (WCAG 2.5.8, 24 x 24 px) belegt `no-horizontal-scroll.spec.ts`.
  await page.goto(`/projects/${projectId}/photos`)
  await expect(tiles.first()).toBeVisible()
  await tiles.nth(1).getByRole('link').first().click()
  const motifSection = page.getByTestId('motifs-section')
  await expect(motifSection).toBeVisible()

  const motifSymbol = motifSection.getByRole('list', { name: 'Motive' }).getByRole('button').first()
  await expect(motifSymbol, 'erstes Motivsymbol').toBeVisible()
  await motifSymbol.click()

  const appliesButton = motifSection.getByRole('button', { name: /^Trifft zu:/ }).first()
  await assertTappable(appliesButton, 'Trifft zu (Motivkorrektur)')
  checked.push('Trifft zu')

  // --- Die Handgriffe des Album-Entwurfs (specs/features/0430-..., 0558-...) -----------------
  // Heisser Pfad nach derselben Begruendung wie die Bewertungsleiste: Beim Durchgehen des Album-
  // Entwurfs wird hier viele Male hintereinander gedrueckt, und ein Fehlgriff schreibt einen
  // falschen Datenwert. "Streichen" und "Alternativen" stehen bei 360 px unmittelbar
  // NEBENEINANDER (im Symbolmodus sichtbar 44 x 44 px mit 12 px Abstand) - das ist genau die
  // Fehlerklasse "ueberlappende aufgespannte Trefferflaechen benachbarter Bedienelemente", die der
  // Treffertest mit abdeckt: er meldete dann das
  // Nachbarelement. Band, Panel und Gestrichen-Zeile entstehen erst durch einen Druck und werden
  // deshalb geoeffnet, bevor ihre Handgriffe gemessen werden.
  await page.goto(`/projects/${projectId}/album`)
  // Spec 0659: Kästchen und Tages-Klapp-Knopf stehen mit 12 px Abstand nebeneinander. Geprueft
  // wird die 44px-Zeile des Kästchens (das `<label>` traegt `min-h-11`; das 18px-Input allein
  // spannt keine eigene Flaeche auf) und der Klapp-Knopf.
  const dayRow = page
    .locator('label')
    .filter({ has: page.getByRole('checkbox', { name: /^Tag erledigt: / }) })
    .first()
  await assertTappable(dayRow, 'Tag erledigt (Tageskopf)')
  checked.push('Tag erledigt des Tages')
  const dayToggle = page
    .locator('section')
    .filter({ has: page.getByRole('checkbox', { name: /^Tag erledigt: / }) })
    .first()
    .getByRole('button')
    .first()
  await assertTappable(dayToggle, 'Tages-Klapp-Knopf')
  checked.push('Tages-Klapp-Knopf')
  const strike = page.getByRole('button', { name: /^Streichen: / }).first()
  await expect(strike, 'erste Entwurfskachel').toBeVisible()
  await assertTappable(strike, 'Streichen (Entwurfskachel)')
  checked.push('Streichen der Entwurfskachel')

  await assertTappable(
    page.locator('[data-draft-bar]').getByRole('link', { name: 'Zur Endauswahl' }),
    'Zur Endauswahl (Kopfleiste)',
  )
  checked.push('Zur Endauswahl der Kopfleiste')
  // Spec 0688: „Tag abschließen" in der Leiste (Zeile 3, 28 px unter „Zur Endauswahl") und am Ende
  // eines aufgeklappten Tages - sichtbar 32 px, treffbar 44 px über `tap-target`.
  const completeDay = /^(Tag abschließen|Erledigt zurücknehmen): /
  await assertTappable(
    page.locator('[data-draft-bar]').getByRole('button', { name: completeDay }),
    'Tag abschließen (Kopfleiste)',
  )
  checked.push('Tag abschließen der Kopfleiste')
  await assertTappable(
    page.locator('section[data-draft-day]').getByRole('button', { name: completeDay }).first(),
    'Tag abschließen (Tagesende)',
  )
  checked.push('Tag abschließen am Tagesende')

  const alternatives = page.getByRole('button', { name: /^Alternativen: / }).first()
  await assertTappable(alternatives, 'Alternativen (Entwurfskachel)')
  checked.push('Alternativen der Entwurfskachel')
  await alternatives.click()
  const band = page.locator(`[id="${await alternatives.getAttribute('aria-controls')}"]`)
  const exchange = band.getByRole('button', { name: /^Tauschen: / }).first()
  await expect(exchange, 'mindestens eine Alternative im Band').toBeVisible()
  await assertTappable(exchange, 'Tauschen (Alternativen-Band)')
  checked.push('Tauschen im Band')
  await assertTappable(
    band.getByRole('button', { name: /^Hinzufügen: / }).first(),
    'Hinzufügen (Alternativen-Band)',
  )
  checked.push('Hinzufügen im Band')
  const toggle = band.getByRole('button', { name: 'Alle Fotos des Events', exact: true })
  await assertTappable(toggle, 'Alle Fotos des Events (Umschalter)')
  checked.push('Umschalter des Bands')
  await assertTappable(
    band.getByRole('button', { name: 'Schließen', exact: true }),
    'Schließen (Alternativen-Band)',
  )
  checked.push('Schließen des Bands')
  // Aufgeklappte Reihe: dieselben Handgriffe in derselben Fläche. Der Demo-Bestand hat kein Event
  // mit mehr als einer Seite (60) Alternativen; damit „Weitere Fotos" überhaupt erscheint, meldet
  // die echte Serverantwort der vollen Reihe (mit `photo_id`, ohne `series`) eine Folgeseite. Nur
  // `total` wird angehoben - Fotos, Reihenfolge und Marke bleiben die des Servers. Die Folgeseite
  // wird nie abgerufen: geprüft wird die Treffbarkeit, nicht das Nachladen (das belegt vitest).
  const fullRow = /\/api\/projects\/\d+\/draft-alternatives\?(?=.*photo_id=)(?!.*series=)/
  await page.route(fullRow, async (route) => {
    const response = await route.fetch()
    const body = (await response.json()) as { items: unknown[]; offset: number; total: number }
    await route.fulfill({
      response,
      json: { ...body, total: body.offset + body.items.length + 1 },
    })
  })
  await toggle.click()
  const collapse = band.getByRole('button', { name: 'Weniger anzeigen', exact: true })
  await expect(collapse, 'aufgeklappter Umschalter').toHaveAttribute('aria-expanded', 'true')
  const rowExchange = band.getByRole('button', { name: /^Tauschen: / }).first()
  await expect(rowExchange, 'mindestens eine Alternative in der aufgeklappten Reihe').toBeVisible()
  await assertTappable(rowExchange, 'Tauschen (aufgeklappte Reihe)')
  checked.push('Tauschen in der Reihe')
  await assertTappable(
    band.getByRole('button', { name: /^Hinzufügen: / }).first(),
    'Hinzufügen (aufgeklappte Reihe)',
  )
  checked.push('Hinzufügen in der Reihe')
  await assertTappable(collapse, 'Weniger anzeigen (Umschalter)')
  checked.push('Umschalter der Reihe')
  const more = band.getByRole('button', { name: 'Weitere Fotos', exact: true })
  await assertTappable(more, 'Weitere Fotos (aufgeklappte Reihe)')
  checked.push('Weitere Fotos in der Reihe')
  await page.unroute(fullRow)
  await alternatives.click()

  const addTrigger = page.getByRole('button', { name: /^Foto hinzufügen: / }).first()
  await assertTappable(addTrigger, 'Foto hinzufügen (Hinzufügen-Feld)')
  checked.push('Foto hinzufügen')
  await addTrigger.click()
  const add = page.getByRole('button', { name: /^Hinzufügen: / }).first()
  await expect(add, 'mindestens ein Foto im Hinzufügen-Panel').toBeVisible()
  await assertTappable(add, 'Hinzufügen (Hinzufügen-Panel)')
  checked.push('Hinzufügen im Panel')
  await addTrigger.click()

  const struckToggle = page.getByRole('button', { name: /^\d+ gestrichen – anzeigen$/ }).first()
  await assertTappable(struckToggle, 'Gestrichen-Zeile')
  checked.push('Gestrichen-Zeile')
  await struckToggle.click()
  const readd = page.getByRole('button', { name: /^Wieder aufnehmen: / }).first()
  await expect(readd, 'eine gestrichene Kachel').toBeVisible()
  await assertTappable(readd, 'Wieder aufnehmen (gestrichene Kachel)')
  checked.push('Wieder aufnehmen')

  // „Rückgängig" steht nur nach einem Streichen da - der einzige SCHREIBENDE Schritt dieses Specs.
  // Er wird mit „Rückgängig" selbst zurueckgenommen; die API-Ruecksetzung im `finally` greift
  // auch dann, wenn genau dieser Weg scheitert.
  const draftBefore = await readOwnDraftStates(page, projectId)
  try {
    await page
      .getByRole('button', { name: /^Streichen: / })
      .first()
      .click()
    const undo = page.getByRole('button', { name: 'Rückgängig', exact: true })
    await expect(undo, 'Rückgängig-Hinweis nach dem Streichen').toBeVisible()
    await assertTappable(undo, 'Rückgängig (Hinweis)')
    checked.push('Rückgängig')
    await undo.click()
    await expect(undo).toBeHidden()
  } finally {
    await restoreOwnDraftStates(page, projectId, draftBefore)
  }

  // --- Die Großansicht aus dem Entwurf (specs/features/0531-...) ------------------------------
  // „Schließen" und „Details" beziehen ihre 44 px aus der Aufspannung, und beide liegen nur
  // 12 px neben der Bühne, deren freie Fläche SCHLIESST: Ein Fehlgriff neben „Details"
  // schlösse die Großansicht, statt die Details aufzuklappen.
  await page
    .getByRole('button', { name: /^Großansicht: / })
    .first()
    .click()
  const lightbox = page.getByRole('dialog')
  await expect(lightbox, 'Großansicht').toBeVisible()
  for (const label of ['Schließen', 'Details']) {
    await assertTappable(lightbox.getByRole('button', { name: label, exact: true }), label)
    checked.push(`${label} (Großansicht)`)
  }
  await page.keyboard.press('Escape')
  await expect(lightbox).toBeHidden()

  // --- Die Bedienelemente der Endauswahl (specs/features/0431-...) ---------------------------
  // ERGAENZUNG, kein Nachziehen: Die abgeloeste Vergleichsseite stand nie in diesem Spec, weil
  // sie nur las. Die Endauswahl schreibt - und sie ist heisser Pfad nach derselben Begruendung
  // wie die Entwurfskachel: Beim Durchgehen der Unterschiede wird viele Male hintereinander
  // gedrueckt, und ein Fehlgriff aendert die Bildmenge, die als Album gilt.
  //
  // Die beiden Entscheidungsflaechen liegen unmittelbar NEBENEINANDER - genau die Fehlerklasse
  // "ueberlappende aufgespannte Trefferflaechen benachbarter Bedienelemente". Beide beziehen ihre
  // 44 px vollstaendig aus der Aufspannung: sie tragen bewusst KEINE eigene Hoehenklasse, und ein
  // `::after`-Pseudoelement ist in jsdom prinzipiell nicht messbar.
  await page.goto(`/projects/${projectId}/selection`)
  for (const label of ['Aufnehmen', 'Nicht aufnehmen']) {
    const control = page.getByRole('button', { name: new RegExp(`^${label}: `) }).first()
    await expect(control, `Entscheidungsflaeche "${label}" der Arbeitssicht`).toBeVisible()
    await assertTappable(control, `${label} (Kachel der Endauswahl)`)
    checked.push(`${label} der Endauswahl-Kachel`)
  }

  // Die beiden Umschalter der Sichten. Sie stehen mit 8 px Abstand nebeneinander - dem
  // Mindestabstand, unterhalb dessen sich zwei aufgespannte Trefferflaechen ueberlappen wuerden,
  // und in einer Ueberlappung gewinnt das obenliegende Element.
  for (const label of ['Unterschiede', 'Endauswahl']) {
    await assertTappable(
      page.getByRole('button', { name: label, exact: true }),
      `${label} (Umschalter der Endauswahl)`,
    )
    checked.push(`Umschalter ${label}`)
  }

  // Die Ergebnissicht ist ein anderes DOM: je Kachel EINE Schaltflaeche, hier „Herausnehmen"
  // (specs/features/0563-..., AK5). Sie entsteht nur ueber den Umschalter.
  await page.getByRole('button', { name: 'Endauswahl', exact: true }).click()
  const remove = page.getByRole('button', { name: /^Herausnehmen: / }).first()
  await expect(
    remove,
    'mindestens eine Kachel mit "Herausnehmen" in der Ergebnissicht',
  ).toBeVisible()
  await assertTappable(remove, 'Herausnehmen (Kachel der Ergebnissicht)')
  checked.push('Herausnehmen der Ergebnissicht')

  // --- Projekt-Navigationsgruppe in der Kopfzeile (Spec 0298, AK11c) -------------------------
  // Bei 360 px ist ausschliesslich der Menue-Ausloeser sichtbar; er ist ein `size="icon"`-Button
  // und bezieht seine 44 x 44 px vollstaendig aus der Aufspannung (`tap-target-square`) - genau
  // die Fehlerklasse, gegen die der Treffertest oben antritt.
  await page.goto(`/projects/${projectId}/photos`)
  const navTrigger = page.getByRole('button', { name: 'Projektbereiche' })
  await assertTappable(navTrigger, 'Projektbereiche (Menue-Ausloeser der Kopfzeile)')
  checked.push('Projektbereiche')

  // Ein Eintrag der Personen-Filtergruppe. Die Gruppe ist bei 360 px ein
  // eigener waagerechter Scrollbereich - und ein Scrollbereich schneidet in BEIDEN Achsen ab. Ob
  // die senkrechte Aufspannung dort ueberhaupt ankommt, zeigt nur der Treffertest.
  await assertTappable(
    page
      .getByRole('group', { name: 'Personen' })
      .getByRole('button', { name: DEMO_PERSONS.short, exact: true }),
    'Eintrag der Personen-Filtergruppe',
  )
  checked.push('Eintrag der Personen-Filtergruppe')

  // Die PANELZEILEN werden bewusst NICHT aufgespannt (Design-System-Regel "zeilenweise Listen
  // werden nicht aufgespannt") - dort ist die Zeile selbst die Trefferflaeche und traegt `min-h-11`.
  // Der Treffertest gilt trotzdem: 44 px sind 44 px, unabhaengig davon, woher sie kommen.
  //
  // SIEBEN ZEILEN SEIT specs/features/0551-personenuebersicht-je-projekt.md und
  // specs/features/0616-klassifizierungsverfahren-vergleichen.md: unterhalb `lg:` fuehrt das Panel
  // alle Ziele - erst die drei Hauptziele, dann die vier Nebenziele.
  await navTrigger.click()
  const navPanel = page.getByRole('dialog')
  await expect(navPanel).toBeVisible()
  const navRows = navPanel.getByRole('link')
  await expect(navRows, 'Ziele im Panel der Projekt-Navigation').toHaveCount(7)
  await assertTappable(navRows.first(), 'Projekt (Panelzeile der Projekt-Navigation)')
  checked.push('Projekt (Panelzeile)')

  // "Statistik" ist das mit Spec 0347 neu erreichbare Bedienelement und liegt unterhalb der
  // Trennlinie im zweiten Block. Bewusst zusaetzlich geprueft: die Absetzung darf die
  // Trefferflaeche nicht beschneiden.
  await assertTappable(
    navPanel.getByRole('link', { name: 'Statistik' }),
    'Statistik (Panelzeile der Projekt-Navigation)',
  )
  checked.push('Statistik (Panelzeile)')

  // --- Personenuebersicht (specs/features/0551-personenuebersicht-je-projekt.md) ---------------
  // Die Aktion einer Karte der Personengruppe, in beiden Beschriftungen. Die Demo-Daten tragen je
  // eine Karte "Gesicht gezeigt" und eine "Erkannt"-Karte. Die Zuordnen-Schaltflaechen von "Ohne
  // Namen" sind im Pruefstack nicht erreichbar: Die Demo-Bilder enthalten keine Gesichter.
  await page.goto(`/projects/${projectId}/persons`)
  for (const label of ['Gesicht zurücknehmen', 'Name entfernen']) {
    const control = page.getByRole('button', { name: new RegExp(`^${label}: `) }).first()
    await expect(control, `Aktion "${label}" einer Karte der Personengruppe`).toBeVisible()
    await assertTappable(control, `${label} (Karte der Personengruppe)`)
    checked.push(`${label} der Personengruppe`)
  }
  // Die haftende Gruppenleiste (Spec 0689): Auswahlfeld und der feste Weg zu "Ohne Namen".
  await assertTappable(
    page.getByRole('combobox', { name: 'Zu Gruppe springen' }),
    'Zu Gruppe springen (Gruppenleiste)',
  )
  checked.push('Zu Gruppe springen')
  await assertTappable(
    page.getByRole('button', { name: 'Ohne Namen', exact: true }),
    'Ohne Namen (Gruppenleiste)',
  )
  checked.push('Ohne Namen der Gruppenleiste')

  // Der Schalter "Im Album berücksichtigen" auf der globalen Personenseite (Spec 0689).
  await page.goto('/persons')
  await assertTappable(
    page.getByRole('switch', { name: 'Im Album berücksichtigen' }).first(),
    'Im Album berücksichtigen (Personenkarte)',
  )
  checked.push('Im Album berücksichtigen')

  // --- Schrittleiste der Pipeline (specs/features/0387-schrittleiste-fortschritt.md) -----------
  // Der Wechsel von `tap-target-square` am Marker auf `tap-target` am spaltenfuellenden
  // Bedienelement loest genau die beiden hier pruefbaren Fehlerklassen aus: waagerechter Ueberhang
  // und ueberlappende Trefferflaechen benachbarter Bedienelemente. Bei 360px ist eine Spalte nur
  // rund 72px breit - dort schlaegt ein Ueberhang sofort durch. Die Leiste ist auf jeder
  // Pipeline-Seite dauerhaft sichtbar und damit heisser Pfad nach derselben Begruendung, mit der
  // Spec 0298 den Kopfzeilen-Ausloeser aufgenommen hat.
  //
  // Geprueft werden ZWEI Bedienelemente: der ERSTE Schritt (Randspalte, dort ist ein Ueberhang am
  // wahrscheinlichsten) und ein GESPERRTER Schritt. Letzterer ist der neue `aria-disabled`-Knopf,
  // und der Treffertest ist zugleich der Nachweis, dass Zeigerereignisse ihn ueberhaupt erreichen -
  // mit `disabled` taeten sie es nicht, und der Sperrgrund waere am Telefon unerreichbar.
  //
  // Eigenes Demo-Projekt: im "bewertet"-Projekt ist jeder Schritt erreichbar, es gaebe dort gar
  // keinen gesperrten Schritt zu pruefen.
  const pipelineProjectId = await demoProjectId(page, DEMO_PROJECTS.error)
  await page.goto(`/projects/${pipelineProjectId}/pipeline/scan`)
  const stepper = page.getByRole('navigation', { name: 'Fortschritt der Pipeline' })
  await expect(stepper).toBeVisible()

  await assertTappable(
    stepper.getByRole('link', { name: /^Schritt 1 von 4: Scan/ }),
    'Schritt 1 der Schrittleiste (Randspalte)',
  )
  checked.push('Schritt 1 der Schrittleiste')

  const gesperrt = stepper.getByRole('button', { name: /, gesperrt$/ })
  await expect(gesperrt, 'gesperrte Schritte der Leiste').toHaveCount(1)
  await assertTappable(gesperrt, 'gesperrter Schritt der Schrittleiste', { ariaDisabled: true })
  checked.push('gesperrter Schritt der Schrittleiste')

  // --- Abbrechen eines wartenden Vorgangs (specs/features/0641-vorgaenge-abbrechen.md) --------
  // Heisser Pfad: Ein Fehlgriff auf den Abbrechen-Knopf beendet einen Lauf ohne Rueckfrage. Der
  // Knopf der Aktionsleiste steht direkt neben dem gesperrten Ausloeser, "Alle abbrechen" in der
  // Projektleiste darueber - beide also in Nachbarschaft weiterer Flaechen. Das Projekt traegt
  // einen wartenden Scan OHNE Abbruchwunsch, beide Knoepfe sind deshalb bedienbar.
  const operationsProjectId = await demoProjectId(page, DEMO_PROJECTS.operations)
  await page.goto(`/projects/${operationsProjectId}/pipeline/scan`)
  await assertTappable(
    page.getByRole('button', { name: 'Alle abbrechen' }),
    'Alle abbrechen (Projektleiste)',
  )
  checked.push('Alle abbrechen')
  await assertTappable(
    page
      .getByRole('group', { name: 'Nächste Aktion' })
      .getByRole('button', { name: 'Scan abbrechen' }),
    'Scan abbrechen (Aktionsleiste)',
  )
  checked.push('Scan abbrechen')

  // --- Die Wahlzeile der Duplikat-Vergleichsansicht (specs/features/0374-...) ----------------
  // Heisser Pfad nach derselben Begruendung wie die Entwurfskachel: Beim Durchgehen einer Serie
  // wird hier viele Male hintereinander gedrueckt. Ein Fehlgriff wiegt hier SCHWERER als dort -
  // er bestimmt mit, welche Bilddaten den Homeserver Richtung Cloud-Anbieter verlassen.
  //
  // Die beiden Flaechen liegen unmittelbar NEBENEINANDER und beziehen ihre 44 px vollstaendig aus
  // der Aufspannung: genau die Fehlerklasse "ueberlappende aufgespannte Trefferflaechen".
  const duplicatesProjectId = await demoProjectId(page, DEMO_PROJECTS.duplicates)
  await openDuplicateGroup(page, duplicatesProjectId, 'gross')
  for (const label of ['Behalten', 'Ausschuss']) {
    const control = page.getByRole('button', { name: new RegExp(`^${label}: `) }).first()
    await expect(control, `Wahlflaeche "${label}" der Vergleichsansicht`).toBeVisible()
    await assertTappable(control, `${label} (Kachel des Duplikat-Vergleichs)`)
    checked.push(`${label} der Duplikat-Kachel`)
  }

  // --- Die Gruppennavigation derselben Ansicht (specs/features/0486-...) ---------------------
  // Der heisse Pfad dieser Story: Zwischen zwei Gruppen wird beim Durchgehen einer Urlaubsserie
  // haeufiger gedrueckt als auf jede einzelne Wahlflaeche. Sie liegen ebenfalls unmittelbar
  // nebeneinander und beziehen ihre 44 px aus der Aufspannung.
  //
  // Die ERSTE Gruppe ist offen, "zurueck" dort also `disabled` und von `assertTappable` nicht
  // messbar - gemessen wird deshalb "vor". Ohne Aufnahme hier fehlte der einzige Nachweis der
  // 44-px-Zusage fuer diese beiden.
  const weiter = page.getByRole('button', { name: 'Nächste Gruppe' })
  await expect(weiter, 'Gruppennavigation der Vergleichsansicht').toBeVisible()
  await assertTappable(weiter, 'Naechste Gruppe')
  checked.push('Naechste Gruppe')

  await weiter.click()
  const zurueck = page.getByRole('button', { name: 'Vorherige Gruppe' })
  await expect(zurueck, 'Gruppennavigation nach dem Blaettern').toBeEnabled()
  await assertTappable(zurueck, 'Vorherige Gruppe')
  checked.push('Vorherige Gruppe')

  // --- Das Blaettern innerhalb der Grossansicht (specs/features/0533-...) --------------------
  // Dieselbe Begruendung wie die Gruppennavigation, unmittelbar neben der Wahlzeile der
  // Seitenspalte. Geoeffnet wird das MITTLERE Mitglied der kleinen Gruppe, damit keine der beiden
  // Schaltflaechen am Rand `disabled` ist.
  await duplicateTiles(page)
    .nth(1)
    .getByRole('button', { name: /vergrößern$/ })
    .click()
  await expect(page.getByRole('heading', { level: 2, name: 'Aufnahme 2 von 3' })).toBeVisible()
  for (const label of ['Vorherige Aufnahme', 'Nächste Aufnahme']) {
    await assertTappable(page.getByRole('button', { name: label, exact: true }), label)
    checked.push(`${label} der Grossansicht`)
  }

  // --- Der Vorschau-Streifen mit dem schmalsten zugelassenen Feld (specs/features/0638-...) ----
  // 0,3 ist das Verhaeltnis, bei dem `min-w-11` zuerst greift: Das Feld ist dann 44 px breit und
  // 64 px hoch, und der Nachbar liegt unmittelbar daneben. Ohne diese Messung bliebe die
  // Trefferflaeche genau an der Grenze unbelegt; der Demo-Bestand traegt nur Verhaeltnisse im
  // Normalband, deshalb kommt der Wert aus dem Antwort-Eingriff.
  await overrideDuplicateRatios(page, [0.3])
  await page.reload()
  await expect(
    page.getByRole('heading', { name: /^Gruppe \d+ von \d+ · / }),
    'Vergleichsansicht nach dem Neuladen',
  ).toBeVisible()
  await duplicateTiles(page)
    .nth(0)
    .getByRole('button', { name: /vergrößern$/ })
    .click()
  await expect(
    page.getByRole('heading', { level: 2, name: /^Aufnahme 1 von \d+$/ }),
    'Grossansicht offen',
  ).toBeVisible()
  const vorschau = page
    .getByRole('list', { name: 'Alle Aufnahmen der Gruppe' })
    .getByRole('button')
    .first()
  await assertTappable(vorschau, 'Vorschau mit Hochformat 0,3')
  checked.push('Vorschau der Grossansicht (schmales Hochformat)')
  // Vorbedingung: gemessen wird wirklich das schmale Feld, nicht eine beliebige Vorschau.
  expect((await vorschau.boundingBox())?.width ?? 0, 'Vorbedingung: 44-px-Feld').toBeCloseTo(44, 0)

  // --- Die vier Urteilsflaechen der Klassifizierungspruefung (specs/features/0616-...) --------
  // Heisser Pfad eigener Art: Ein Urteil schreibt einen gespeicherten Zustand, ein Fehlgriff
  // daneben landet auf dem NACHBARURTEIL desselben Falls. Die vier liegen zu zweit in einem
  // Raster mit 8 px Abstand und beziehen ihre 44 px aus `min-h-11` - die Flaechen sind also
  // sichtbar hoch, und der Treffertest deckt zusaetzlich ab, dass kein Nachbar hineinragt.
  await page.goto(`/projects/${projectId}/klassifizierung-pruefen`)
  const reviewLink = page.getByRole('link', { name: /angelegt von / }).first()
  await expect(reviewLink, 'Zeile der geseedeten Pruefung').toBeVisible()
  await reviewLink.click()
  const fall = page.locator('li[data-testid^="review-case-"]').first()
  await expect(fall, 'Fall der Fallansicht').toBeVisible()
  for (const label of ['A besser', 'B besser', 'beide ok', 'beide falsch']) {
    const control = fall.getByRole('button', { name: new RegExp(`^${label}`) })
    await assertTappable(control, `${label} (Urteil)`)
    checked.push(label)
  }

  // Ohne diese Zusicherung bestuende der Spec auch dann, wenn keine der Lokalisierungen oben noch
  // etwas faende und jede Schleife ueber eine leere Menge liefe.
  expect(checked.length, 'Anzahl tatsaechlich gepruefter Bedienelemente').toBe(
    EXPECTED_CONTROL_COUNT,
  )
})

/*
 * Die Ablaufuebersicht: Auslöser "Ablauf", jede
 * Öffnen-Schaltflaeche und "Schliessen" sind auf 44 x 44 px treffbar - und Oeffnen wie Schliessen
 * gehen einmal per Fingertipp. Im "bewertet"-Projekt ist jeder Eintrag erreichbar; es traegt
 * damit alle sechs Öffnen-Schaltflaechen.
 */
test.describe('Ablaufuebersicht per Fingertipp', () => {
  test.use({ hasTouch: true })

  test('Auslöser, Eintraege und Schliessen sind auf 44 x 44 px treffbar', async ({ page }) => {
    const ratedId = await demoProjectId(page, DEMO_PROJECTS.rated)
    await page.goto(`/projects/${ratedId}/pipeline/scan`)

    const ausloeser = page.getByRole('button', { name: 'Ablauf' })
    await assertTappable(ausloeser, 'Ablauf')
    await ausloeser.tap()

    const dialog = page.getByRole('dialog', { name: 'Ablauf im Überblick' })
    await expect(dialog, 'per Fingertipp geoeffnete Uebersicht').toBeVisible()

    const oeffnen = dialog.getByRole('link', { name: / öffnen$/ })
    await expect(oeffnen, 'Öffnen-Schaltflaechen der Uebersicht').toHaveCount(6)
    for (const link of await oeffnen.all()) {
      await assertTappable(link, (await link.textContent()) ?? 'Öffnen-Schaltflaeche')
    }
    await assertTappable(
      dialog.getByRole('link', { name: 'Zu den Projekteinstellungen' }),
      'Zu den Projekteinstellungen',
    )

    const schliessen = dialog.getByRole('button', { name: 'Schließen' })
    await assertTappable(schliessen, 'Schließen')
    await schliessen.tap()
    await expect(dialog, 'per Fingertipp geschlossene Uebersicht').toBeHidden()
  })
})
