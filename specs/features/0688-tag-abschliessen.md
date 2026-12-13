# 0688 - Kuratieren: Tag abschließen ohne Scrollen

**Status:** Implemented ([PR #690](https://github.com/TheRealKoller/photosort/pull/690))
**Erstellt:** 2026-12-13
**Bezug:** [Issue #688](https://github.com/TheRealKoller/photosort/issues/688)

**Umfang:** über dem Richtwert von rund 200 Zeilen, weil Sprung, Landeplatz unter der haftenden
Leiste und die feste Zeilenstruktur der Leiste je eigene, prüfbare Festlegungen brauchen.

## Ziel

Im Album-Entwurf wird ein Tag von oben nach unten durchgearbeitet; das Kästchen „Tag erledigt“
sitzt jedoch oben im Tageskopf. Wer einen langen Tag durchgesehen hat, muss deshalb zum Abhaken
erst wieder nach oben scrollen — bei jedem Tag. Der neue Handgriff „Tag abschließen“ beseitigt
diesen Umweg: Er setzt den vorhandenen Erledigt-Haken, klappt den Tag zu und bringt die Ansicht
zum nächsten noch offenen Tag. Der Fortschritt bleibt derselbe wie bisher und wird je Person und
Projekt gemerkt; es entsteht kein neuer Zustand und kein Abschluss des Schritts „Kuratierung“.

## User Story

Als Person, die ein großes Projekt über mehrere Sitzungen im Album-Entwurf kuratiert, möchte ich
einen Tag mit einem einzigen Handgriff abschließen können, ohne zur Kopfzeile scrollen zu müssen,
damit der Tag abgehakt und zugeklappt ist und ich sofort beim nächsten offenen Tag weiterarbeite;
und ich möchte denselben Handgriff unmittelbar zurücknehmen können, damit ein versehentlicher
Abschluss keinen Umweg braucht.

## Akzeptanzkriterien

- [ ] **Zwei Stellen.** „Tag abschließen“ steht genau einmal in der mitlaufenden Leiste. Es steht außerdem genau einmal am Ende jedes **aufgeklappten** Tages, im Tagesabschnitt nach dessen letztem Eventabschnitt.
  - Bei einem zugeklappten Tag hat sein Abschnitt kein solches Element.
  - Das Element in der Leiste bezieht sich auf den Tag, den die Leiste als „Tag d von T“ nennt. Vor dem ersten Abschnitt ist das Tag 1, nach einem Sprung der Zieltag. Ein zugeklappter offener Tag kann ebenfalls Bezugstag sein.
- [ ] **Beschriftung nennt den Tag.** Beide Stellen tragen denselben Wortlaut, mit der Tagesüberschrift wie im Tageskopf:
  - offener Tag: `Tag abschließen: {Tagesüberschrift}`
  - erledigter Tag: `Erledigt zurücknehmen: {Tagesüberschrift}`
  - Der sichtbare Text ist der vollständige zugängliche Name.
- [ ] **Abschließen eines offenen Tages.** Ein einziges Auslösen
  - setzt den Erledigt-Haken genau dieses Tages,
  - klappt genau diesen Tag zu, der Klapp-Zustand aller anderen Tage bleibt,
  - bringt ohne weiteren Klick den **nächsten nicht erledigten Tag unterhalb** in Sicht und überspringt dabei erledigte Tage. Ein zugeklappter offener Tag ist ein gültiges Ziel und bleibt zugeklappt.
  - Der Fokus liegt danach auf dem Klapp-Knopf des Zieltags, nie auf `body`.
  - Ein Doppelklick oder Doppeltipp wirkt als **ein** Handgriff (Festlegung aus UI/UX).
- [ ] **Ziel, wenn unten nichts mehr offen ist (Produktentscheidung).** Gibt es unterhalb keinen offenen Tag, springt die Ansicht zum **ersten** offenen Tag von oben, nicht zum nächstgelegenen darüber. Erst wenn **kein** Tag mehr offen ist (Kennzahl „n / n · Tage erledigt“), springt sie zum Abschlussbereich unter der Tagesliste. Der Fokus liegt dann auf dessen Überschrift „Stand des Entwurfs“. Bei einem Entwurf mit nur einem Tag ist das immer der Fall.
- [ ] **Zurücknehmen bei erledigtem Tag.** Derselbe Handgriff nimmt nur die Markierung zurück.
  - Kein Zuklapp-Schreibvorgang, Klapp-Zustand und Scrollposition bleiben unverändert, kein Sprung.
  - Der Fokus bleibt auf dem Bedienelement.
  - Die Beschriftung wechselt im selben Bild auf `Tag abschließen: …`.
- [ ] **Zugänglichkeit.** Der Zustand steht als Wort („Erledigt“ in der Beschriftung), beide Zustände haben dieselbe Farbe. Es ist ein natives `<button>`, auslösbar mit Enter und Leertaste. In der Leiste kommt es in der Tab-Folge nach „Zur Endauswahl“. Beide Stellen sind mindestens 44 × 44 px treffbar.
- [ ] **Entkopplung bleibt.**
  - Das Kästchen „Tag erledigt“ schreibt nur die Markierung und klappt nicht zu.
  - Der Klapp-Knopf schreibt nur die Zuklappmenge und setzt keinen Haken.
  - „Alle Tage aufklappen“ und „Alle Tage zuklappen“ ändern weder Haken noch Kennzahl.
  - Der neue Handgriff ist die einzige Stelle, die beides setzt. Die bestehenden Tests dazu bleiben **unverändert**.
- [ ] **Kein dritter Zustand.** Nach einem Auslösen, noch **bevor** eine Schreibanfrage beantwortet ist, zeigen alle vier Anzeigen den neuen Stand: das Kästchen ist angehakt, im Tageskopf steht „· erledigt“, die Kennzahl ist um 1 höher, und der Tag ist zugeklappt (`aria-expanded="false"`).
- [ ] **Gemerkt wie jeder Klapp-Zustand.**
  - Gesendet wird zuerst die Markierung des Tages. Danach wird die vollständige Zuklappmenge ersetzt, alte Menge plus dieser Tag. Ist der Tag schon zugeklappt, gibt es keinen Zuklapp-Schreibvorgang.
  - Nach Neuladen oder erneutem Öffnen ist der Tag zugeklappt und markiert.
  - „Alle Tage aufklappen“ öffnet ihn, der Haken bleibt, und es wird keine Markierung entfernt.
- [ ] **Landeplatz nach dem Sprung.**
  - Die Oberkante des Zieltag-Abschnitts (sein Tageskopf) liegt höchstens 1 px über der Unterkante der Leiste. Kann das Dokument so weit scrollen, liegt sie auch höchstens 1 px darunter. Sonst ist bis ans Seitenende gescrollt, und der Tageskopf liegt ganz unter der Leiste.
  - Die Leiste nennt den Zieltag: „Tag X von T“, die Eventzeile mit dem ersten Event des Zieltags und `Tag abschließen: {Zieltag}`.
  - Waagerecht wird nicht gescrollt (`scrollX` unverändert, Dokumentbreite ≤ Viewport + 1 px).
  - Fotoentscheidungen bleiben unverändert (kein Bewertungs-Schreibvorgang), der Klapp-Zustand anderer Tage ebenso.
- [ ] **Unabhängig von sichtbaren Fotos.** Der Handgriff wirkt auch an einem Tag ohne Album-Foto und an einem Tag, dessen Fotos der Personenfilter alle ausblendet. Das Tagesende-Element steht dort ebenfalls.
- [ ] **Je Person und Projekt.** Geschrieben wird ausschließlich über die beiden bestehenden Tagesstand-Wege des geöffneten Projekts, nichts in `localStorage` oder `sessionStorage`.
- [ ] **Fehlerfälle.** Gemeint sind drei Lagen: Lesefehler, Fehler beim Schreiben der Markierung, Fehler beim Schreiben der Zuklappmenge. In jeder Lage
  - wirkt der Handgriff in der Sitzung (Haken, Zuklappen, Sprung),
  - erscheint bzw. bleibt der Hinweis „Nicht dauerhaft gemerkt“,
  - wird nichts zurückgesetzt und kein zweites Mal gelesen.
- [ ] **Kein Rückgängig-Hinweis.** Nach dem Abschließen erscheint weder „Rückgängig“ noch eine neue Live-Region.
- [ ] **Nur im Album-Entwurf.** Die Endauswahl hat kein solches Element. Auch wenn der letzte offene Tag abgeschlossen wird, bleibt die Ansicht im Album-Entwurf: kein Seitenwechsel, kein Schreibvorgang außer den Tagesstand-Wegen, „Zur Endauswahl“ unverändert verfügbar.

## Datenmodell-Bezug

Keiner. Genutzt wird der bestehende Tagesstand je Person und Projekt (Erledigt-Menge und
Zuklappmenge, ADR 0155) über seine zwei vorhandenen Schreibwege; keine Migration, kein neuer
Endpunkt, `openapi.json` unverändert.

## Architektur / Umsetzung

### Gewählter Ansatz

Die Story wird **nur im Frontend** umgesetzt. Ein neuer Handgriff „Tag abschließen“ ruft die zwei vorhandenen Schreibwege des Tagesstands auf: die Markierung und den Mengenersatz der zugeklappten Tage. Danach springt die Seite zum nächsten Ziel. Dafür nötig sind:

- ein neuer Handler in `AlbumDraftPage`,
- eine reine Funktion für den nächsten offenen Tag,
- ein kleines Bedienelement, das an zwei Stellen eingebaut wird,
- eine Erweiterung von `useDraftPosition` um einen Sprung mit Landeplatz unter der Leiste.

**Kein Backend, kein Datenmodell, keine neue Abhängigkeit.** Es gibt keine neue Spalte, keinen neuen Endpunkt, keine Migration, und weder `openapi.json` noch die erzeugten Typen ändern sich.

### Tagesstand: Erledigt und Zuklappen gemeinsam

- **Der bestehende Speicher reicht.** Ein abgeschlossener Tag ist danach „erledigt“ und „zugeklappt“. Beides sind Zustände, die es heute schon gibt; einen dritten Zustand gibt es nicht. Beim nächsten Öffnen ist der Tag deshalb zugeklappt und markiert. „Alle Tage aufklappen“ leert weiter nur die Menge der zugeklappten Tage und lässt die Haken stehen.
- **Auf dem Server laufen die beiden Schreibvorgänge getrennt, mit Absicht.** ADR 0155, Abschnitt 1, sagt: „kein Schreibweg berührt beide“. Ein gemeinsamer Endpunkt würde gegen diese Zusage verstoßen. Der Handler ruft deshalb nacheinander auf:
  1. zuerst `dayState.markDayDone(dayKey)`,
  2. dann `dayState.setCollapsedDays([...nextCollapsed])` mit der ganzen Menge, aber nur, wenn der Tag noch nicht zugeklappt war.

  Beide laufen im vorhandenen gemeinsamen `scope` der Schreibvorgänge je Projekt (`hooks/useAlbumDraftDays.ts`). Sie kommen also in dieser Reihenfolge auf dem Server an. Die Markierung geht zuerst, weil sie der wertvollere Teil ist.
- **Gleichzeitig wirkt der Handgriff im Bild.** Beide lokalen Mengen (`setDoneDayKeys`, `setCollapsedDayKeys`) und die Sprunganforderung werden im selben Handler gesetzt. React fasst sie zu einem Render zusammen. Kästchen, Wort „erledigt“, Kennzahl im Seitenkopf und Klapp-Zustand ändern sich deshalb im selben Moment; die Zählung entsteht wie bisher im Render.
- **Fehlerfall: das vorhandene Verhalten bleibt.** Scheitert einer der beiden Aufrufe, folgt `setDaysWriteFailed(true)`. Der lokale Stand wird nicht zurückgesetzt, und der vorhandene Hinweis „nicht dauerhaft gemerkt“ erscheint. Ist der Tagesstand schon beim Lesen gescheitert, wirkt der Handgriff trotzdem in der Sitzung. Bleibt nach einem Fehler nur ein Teil gespeichert („erledigt, aber aufgeklappt“ oder „zugeklappt, aber offen“), ist auch das ein Zustand, den es heute schon gibt.
- **Zurücknehmen bei schon erledigtem Tag:** Der Handler ruft nur das vorhandene `handleToggleDone(dayKey)` auf. Es gibt keinen Klapp-Schreibvorgang, keinen Sprung und keine Fokusänderung.
- **Kein `UndoToast`.**

### Regel für den nächsten offenen Tag

`nextOpenDayKey(dayKeys, doneKeys, fromKey): string | null` in `frontend/src/utils/albumDraft.ts`, eine reine Funktion. `dayKeys` sind die Tage in Anzeigereihenfolge, `doneKeys` enthält den gerade abgeschlossenen Tag schon.

1. **Vorwärts:** Der erste Tag **nach** `fromKey`, der nicht in `doneKeys` liegt.
2. **Sonst von oben:** Der erste Tag **vor** `fromKey`, der nicht in `doneKeys` liegt, von Beginn der Liste an.
3. **Sonst `null`:** Dann geht der Sprung zum Abschlussbereich. Das passiert genau dann, wenn kein Tag mehr offen ist, also wenn die Kennzahl „n / n · Tage erledigt“ zeigt.

Erledigte Tage werden in beiden Richtungen übersprungen. `fromKey` selbst ist nie das Ergebnis, weil er in `doneKeys` liegt. Klapp-Zustand und Personenfilter spielen für die Regel keine Rolle: Ein zugeklappter offener Tag ist ein gültiges Ziel und bleibt beim Sprung zugeklappt.

### Datenfluss

1. **Auslöser.**
   - Ende eines aufgeklappten Tages: `AlbumDraftDay` → `onComplete()` für genau diesen Tag.
   - Leiste: `AlbumDraftBar` → `onComplete()` für `days[dayIndex]`.
2. **`handleCompleteDay(dayKey)` in `pages/AlbumDraftPage.tsx`:**
   - Ist der Tag erledigt: `handleToggleDone(dayKey)`, sonst nichts.
   - Sonst: `nextDone = doneKeys ∪ {dayKey}` und `nextCollapsed = collapsedKeys ∪ {dayKey}` lokal setzen, die Schreibvorgänge wie oben senden, dann `setJump(...)`:
     - mit `{ kind: 'day', dayKey: next, position: <erste Eventposition des Zieltags> }`, wenn `nextOpenDayKey(dayKeys, nextDone, dayKey)` einen Tag liefert,
     - sonst mit `{ kind: 'closing' }`.
3. **Sprung:** Ein `useLayoutEffect` auf `jump` läuft nach dem Render, in dem der Tag schon zugeklappt ist, und vor dem Zeichnen. So gibt es kein Bild an der alten Stelle.
   - Er sucht das Ziel im `containerRef`: beim Tag `[data-draft-day="{dayKey}"]`, beim Abschluss `[data-draft-closing]`.
   - Er fokussiert das Fokusziel mit `preventScroll: true`.
   - Danach ruft er `jumpTo(element, position?)` aus `useDraftPosition` auf und setzt `jump` zurück.
   - Weil das Ziel auch über dem abgeschlossenen Tag liegen kann (Regel, Schritt 2), springt die Ansicht in beide Richtungen.
4. **Tagesgrundlage:** Die Tage kommen wie bisher aus `groupEventsByDay(events, items)` und hängen nicht an den gefilterten Fotos. Personenfilter und Tage ohne sichtbares Album-Foto wirken deshalb nicht auf den Handgriff. Eventabschnitte ohne sichtbares Foto bleiben stehen (Spec 0558), also gibt es das Ende des Tages auch dann.

### Bezugstag der Leiste („gerade sichtbarer Tag“)

Der Bezugstag ist `days[dayIndex]`. `dayIndex` ist dieselbe Ableitung aus `position`, die heute schon „Tag d von T“ in der Leiste schreibt. Anzeige und Handgriff können sich damit nicht widersprechen.

Dazu kommt eine Änderung in `AlbumDraftDay`: Der Tagesabschnitt trägt `data-draft-position={erste Eventposition}` **immer**, nicht mehr nur zugeklappt. Damit zählt der Tageskopf schon als Beginn des Tages.

- **Ohne diese Änderung** liegt nach einem Sprung auf einen aufgeklappten Tag sein erster Eventabschnitt etwa 60 px unter der Leiste. Die Leiste nennt dann weiter den vorigen Tag, und das Akzeptanzkriterium „die Leiste nennt den Zieltag“ wäre verletzt.
- **Nebenwirkung, gewollt:** Beim normalen Scrollen wechselt die Leiste schon, wenn der Tageskopf unter die Leiste läuft, nicht erst beim ersten Event. Das entspricht der Regel aus 0558 „Abschnitt, dessen Oberkante zuletzt unter die Leiste gelaufen ist“.

### Sprung und Landeplatz unter der Leiste

`useDraftPosition` gibt künftig `{ position, jumpTo }` zurück. `AlbumDraftPage` ist der einzige Aufrufer.

**`jumpTo(element, position?)`:**
- Landeplatz ist die Unterkante der **haftenden** Leiste: `parseFloat(getComputedStyle(bar).top) + bar.getBoundingClientRect().height`. Der Wert gilt unabhängig davon, ob die Leiste im Moment schon haftet. Das trägt auch den Sprung nach oben zu einem frühen Tag: Jeder Tag steht im Seitenfluss unter der Leiste, also haftet sie an der berechneten Scrollposition.
- Gescrollt wird mit `window.scrollTo({ top: Math.ceil(scrollY + element.top − landing), left: scrollX })`.
  - `ceil` setzt die Oberkante auf oder höchstens 1 px über die Kante. So erkennt die bestehende Regel `top <= edge` den Tag ohne neue Toleranz.
  - `left: scrollX` schließt waagerechtes Scrollen aus.
- Die Rechnung steht als reine Funktion in `utils/draftPosition.ts`.

**Festhalten (nur mit `position`):**
- `jumpTo` merkt sich `{ position, scrollY, layoutKey }` und setzt `position` sofort.
- `update()` behält die gemerkte Position, solange `scrollY` (auf 1 px genau) und `layoutKey` gleich bleiben. Jede andere Lage verwirft sie.
- Damit gilt die Anzeige auch dann, wenn die Seite zu kurz ist, um den Zieltag bis unter die Leiste zu scrollen. Das betrifft gerade kurze Tage oder komplett ausgeblendete Tage nahe am Ende, die ausdrücklich im Umfang sind.
- Auch die Prüfung, ob die gemerkte Position noch gilt, wird eine reine Funktion in `utils/draftPosition.ts`.

**Abschluss:** `jumpTo(closingSection)` ohne Position. Es wird nichts festgehalten; die Leiste nennt dann, was an der Kante steht.

**Fokus:** Das Bedienelement am Tagesende verschwindet beim Zuklappen. Der Fokus geht deshalb —
für beide Auslöser — auf den Klapp-Knopf des Zieltags (`data-focus-key="day-toggle-{dayKey}"`)
bzw. auf die Überschrift des Abschlussbereichs (`tabIndex={-1}`,
`data-focus-key="draft-closing"`). Er fällt nie auf `body`.

**Auflage an das Leistenlayout:** Keine Zeile der Leiste darf vom Inhalt (Tagesname, Zähler)
abhängig umbrechen, auch bei 360 px. Der Landeplatz wird vor dem Sprung gemessen; bricht die
Leiste danach anders um, landet der Zieltag unter oder über der Kante.

### Betroffene Dateien

**Frontend, geändert:**
- `frontend/src/pages/AlbumDraftPage.tsx` — `handleCompleteDay`, Sprunganforderung samt `useLayoutEffect`, Verdrahtung beider Stellen; `firstEventPosition` immer übergeben.
- `frontend/src/components/AlbumDraftDay.tsx`
  - neue Prop `onComplete`; das Bedienelement steht im Panel nach `children`, also nur aufgeklappt;
  - `data-draft-position` immer, dazu `data-draft-day`;
  - `data-focus-key` am Klapp-Knopf;
  - Doc-Block anpassen: Die Kopplung von Kästchen und Klapp-Knopf bleibt strukturell getrennt, der neue Handgriff ist die eine Stelle, die beides setzt.
- `frontend/src/components/AlbumDraftBar.tsx` — neue Prop `completeDay: { heading, done, onComplete }`.
- `frontend/src/components/AlbumDraftClosing.tsx` — `data-draft-closing`, Überschrift mit `tabIndex={-1}` und `data-focus-key`.
- `frontend/src/hooks/useDraftPosition.ts` — `jumpTo` und Festhalten; die Rückgabe wird ein Objekt.
- `frontend/src/utils/draftPosition.ts` — Landeplatz-Rechnung und Gültigkeit der gemerkten Position (rein).
- `frontend/src/utils/albumDraft.ts` — `nextOpenDayKey` nach der Regel oben.
- `frontend/src/utils/albumDraftTexts.ts` — `completeDayLabel(heading, done)`, Wortlaut siehe UI/UX.

**Frontend, neu:**
- `frontend/src/components/AlbumDraftCompleteDay.tsx` — ein Bedienelement auf `ui/button.tsx` (Trefferfläche über `tap-target`) für beide Stellen. So gibt es nur eine Beschriftungsregel und einen Zustand als Wort.

**Unverändert:**
- `hooks/useAlbumDraftDays.ts`, `api/albumDraftDays.ts`, das gesamte Backend, `AlbumDraftDayControls`
- `AlbumSelectionPage`: In der Endauswahl gibt es den Handgriff nicht, und „Zur Endauswahl“ bleibt der einzige Weg weiter.

**Doku:**
- `docs/architecture.md`: bei der Beschreibung von `AlbumDraftPage` die Leiste um „Tag abschließen“ ergänzen.

### Wiederverwendet und neu

**Wiederverwendet:**
- die beiden Schreibvorgänge samt `scope`-Reihenfolge und Cache-Nachschrift (`useAlbumDraftDays`)
- optimistischer lokaler Stand ohne Zurücksetzen, und der Hinweis „nicht dauerhaft gemerkt“
- `dayIndex`/`position` aus `useDraftPosition` und `currentSectionPosition` (unverändert)
- Fokusziele über `data-focus-key` und Suche im `containerRef` (wie `focusRequest`)
- `ui/button.tsx` mit `tap-target`

**Neu:**
- der Sprung mit gemessenem Landeplatz und Festhalten (eine Stelle, `useDraftPosition`)
- die Tagesabschnitte tragen immer einen Positionshaken
- `nextOpenDayKey`

### Umsetzungsreihenfolge

1. Reine Funktionen: `nextOpenDayKey`, Landeplatz, gemerkte Position.
2. `useDraftPosition` mit `jumpTo`.
3. `AlbumDraftCompleteDay`, dann `AlbumDraftDay` und `AlbumDraftBar` mit den neuen Props.
4. `handleCompleteDay` und den Sprung in `AlbumDraftPage` verdrahten; Seitentests.
5. e2e (neuer Fall, Locator anpassen), Doku.

### Offene technische Risiken

- **Landeplatz:** Die Unterkante der Leiste wird vor dem Sprung gemessen. Das stimmt nur mit der Auflage oben (Höhe unabhängig vom Tagesnamen). Belastbar prüft das nur e2e; jsdom kennt keine Lage.
- **Zu wenig Platz am Seitenende:** Steht der Zieltag nahe am Ende, kann er unterhalb der Kante stehen bleiben. Sichtbar ist er trotzdem; die Leiste nennt ihn über das Festhalten, bis die Person selbst scrollt. Absichtlich gibt es kein Ausgleichsfeld am Seitenende, weil das eine sichtbare Leerfläche wäre.
- **Sprung nach oben:** Über dem Ziel klappt nichts zu, nur der abgeschlossene Tag darunter. Der Landeplatz bleibt damit gültig. Für Personen, die sonst nur nach unten arbeiten, ist der Sprung nach oben ein sichtbarer Ortswechsel. Fokus und Leistenanzeige tragen ihn; einen eigenen Hinweis gibt es nicht, weil die Story keinen weiteren Hinweis zulässt.
- **Scroll Anchoring:** Bilder, die nach dem Sprung fertig laden, können `scrollY` verschieben. Dann gilt die gemerkte Position nicht mehr und die normale Ermittlung greift. Das ist so gewollt; im ungünstigen Fall nennt die Leiste kurz den Nachbartag.
- **Wechsel der Leistenanzeige:** Die Leiste wechselt beim normalen Scrollen schon am Tageskopf statt am ersten Event.
- **Nicht Teil dieser Story:** `scroll-mt-40` an `DraftEventSection` passt nicht genau zur Leistenhöhe; der neue Sprung nutzt es nicht.

## UI/UX

Es gibt keinen `## Design`-Abschnitt und keinen Penpot-Entwurf zu dieser Story. `design/penpot/views.json` hat keinen Eintrag dazu. Gebaut wird nur mit vorhandenen Bausteinen; es gibt kein neues Token, kein neues Symbol und keine neue Abhängigkeit.

### Bedienelement und Wortlaut

`components/AlbumDraftCompleteDay.tsx` ist **ein** Baustein für beide Stellen. Er ist ein `Button variant="secondary" size="sm"`, also aus derselben Familie wie „Alle Tage aufklappen/zuklappen“. Er bekommt `type="button"` und ist in beiden Zuständen gleich gefärbt: Den Zustand trägt nur das Wort, nicht die Farbe.

Die Beschriftung kommt aus **einer** Funktion in `utils/albumDraftTexts.ts`, `completeDayLabel(heading, done)`. Dabei ist `heading` die Tagesüberschrift aus `formatDayHeading`, also genau der Text aus dem Tageskopf.

| Zustand des Tages | Beschriftung (Leiste **und** Tagesende, wortgleich) |
|---|---|
| offen | `Tag abschließen: Donnerstag 20.07.2026` |
| erledigt | `Erledigt zurücknehmen: Donnerstag 20.07.2026` |

- **Die Beschriftung nennt die Handlung**, wie im Muster „Die Entscheidungsfläche nennt die Handlung, nicht den Zustand“, in der Form `{Handlung}: {Bezug}`. Das passt zum Kästchen `Tag erledigt: {Tagesüberschrift}`.
- **Das Wort `Erledigt` zeigt den Zustand.** Wie im Tageskopf steht beim offenen Tag kein Zustandswort; beim erledigten Tag steht `erledigt`.
- **Der sichtbare Text ist der vollständige zugängliche Name.** Es gibt kein `aria-label`, kein `aria-pressed` und kein `sr-only`. WCAG 2.5.3 (der sichtbare Text ist im Namen enthalten) ist damit von selbst erfüllt.
- **Es gibt keinen Lade- und keinen Sperrzustand** (`busy`/`disabled`). Wie beim Kästchen wirkt der Handgriff sofort lokal, und die beiden Schreibvorgänge laufen im Hintergrund.
- **Ein Doppelklick oder Doppeltipp wirkt nur einmal.** Der Handler übergeht einen Druck mit `event.detail > 1`; die Tastatur liefert `0`. Das Element in der Leiste bleibt unter dem Finger stehen und nennt nach dem Sprung schon den nächsten Tag; ein zweiter Tipp schlösse sonst einen ungesehenen Tag ab.

### Platzierung in der mitlaufenden Leiste

`AlbumDraftBar` bekommt eine **feste Zeilenstruktur**, die in allen Breiten derselbe DOM-Baum ist. **Jede Zeile ist einzeilig**, ihre Höhe hängt also nicht vom Inhalt ab:

1. **Positionszeile:** `Tag 3 von 5` (`p`, `text-sm text-text-h`, `min-w-0 truncate`), rechts wie bisher `Zur Endauswahl` (`secondary sm`, `shrink-0`). Höhe 32 px, vorgegeben durch die Schaltfläche.
2. **Eventzeile:** `Event 12 von 40 · Abendessen am Hafen` (`p truncate text-sm text-text`). Der Zähler steht in einem `span` in `text-text-h`; der Trenner ` · ` steht nur, wenn ein Eventname da ist. Höhe 20 px.
3. **Neue Zeile:** `div className="flex"` mit dem Bedienelement, linksbündig. Höhe 32 px.
4. und 5. Größe und kleinerer Vorschlag bleiben unverändert. Ein Sprung ändert sie nicht.

Die Positionsangabe wird geteilt, weil `Tag d von T · Event p von E` neben `Zur Endauswahl` bei
360 px je nach Zahlen umbricht und der Sprung genau diese Zahlen ändert (Auflage oben). Beide
Beschriftungen des neuen Elements passen bei 360 px einzeilig in die Inhaltsbreite.

**Schutz gegen waagerechtes Scrollen bei breiterer Systemschrift:** Das Bedienelement bekommt `min-w-0 max-w-full`, die Beschriftung steht in einem inneren `<span className="truncate">`. Notfalls wird also das Ende gekürzt; die Beschriftung bricht nie um und schiebt nie seitlich.

- **`truncate` nie an die Schaltfläche selbst.** Sonst schneidet ihr `overflow: hidden` die Aufspannung der Trefferfläche ab (Regel 4 der Trefferflächen).

**Trefferfläche und Abstände:**
- Sichtbar 32 px, treffbar 44 px über das automatische `tap-target` aus `ui/button.tsx`. Das ist kein heißer Pfad, also kein `h-11`.
- Zwischen `Zur Endauswahl` (Zeile 1) und dem neuen Element (Zeile 3) liegen 4 + 20 + 4 = 28 px. Das sind mehr als 12 px, die Aufspannungen überlappen nicht.
- Nach unten ragt die Aufspannung 6 px in reinen Text bzw. in die 8 px `py-2`.

**Höhe der Leiste:** Sie wird in jeder Breite um 36 px höher (Zeile 3 plus `gap-1`). Das ist der unvermeidbare Preis dafür, dass das Element laut Akzeptanzkriterium in der Leiste steht.

**Bezugstag** ist `days[dayIndex]`, dieselbe Ableitung wie `Tag d von T`. Steht man vor dem ersten Abschnitt, ist es Tag 1, und die Beschriftung nennt ihn ausdrücklich. Ein **zugeklappter** offener Tag ist ebenfalls ein gültiger Bezug.

### Platzierung am Tagesende

- Im Panel von `AlbumDraftDay` nach `children`, also nur bei aufgeklapptem Tag. Es ist derselbe Baustein mit derselben Beschriftung in einer `div className="flex"`, linksbündig unter dem Kästchen des Tageskopfs.
- Es gibt keine eigene Trennlinie. Abstand zum letzten Event ist das vorhandene `gap-6` (24 px), zum nächsten Tageskopf ebenfalls 24 px.
- Gilt auch für Tage ohne sichtbares Album-Foto oder unter Personenfilter: Die Eventabschnitte bleiben stehen, also auch das Tagesende.
- Beziehen sich Leiste und Tagesende auf denselben Tag, gibt es kurz zwei Schaltflächen mit gleichem Namen. Das ist gewollt, denn sie tun dasselbe. Tests müssen sie über `within(bar)` bzw. `within(daySection)` unterscheiden.

### Verhalten nach dem Druck

**Offener Tag:** Im selben Bild ändern sich Kästchen, Wort `· erledigt` im Tageskopf, Kennzahl `{n} / {m} · Tage erledigt` und Klapp-Zustand. Dann springt die Ansicht sofort, ohne `behavior: 'smooth'` und ohne Animation.

- Der Sprung geht zum nächsten offenen Tag unterhalb, sonst zum ersten offenen Tag von oben, sonst zum Abschlussbereich.
- Der Zieltag steht mit seinem Kopf direkt unter der Leiste. Die Leiste zeigt dann `Tag X von T`, die Eventzeile das erste Event des Tags, und Zeile 3 sagt `Tag abschließen: {Zieltag}`.

**Fokusziel nach dem Sprung:** Es gilt der Vorschlag des Architekten, für **beide** Auslöser gleich:

- **Tag als Ziel:** der Klapp-Knopf im Kopf des Zieltags (`data-focus-key="day-toggle-{dayKey}"`), auch wenn der Zieltag zugeklappt ist.
  - Der Screenreader liest dann den Tagesnamen samt aufgeklappt/zugeklappt vor. Das ist die einzige Ansage des Ortswechsels, und sie gilt auch beim Sprung nach oben.
  - Mit Tab geht es danach direkt in den Inhalt des Zieltags.
- **Abschlussbereich als Ziel:** die Überschrift `Stand des Entwurfs` (`h2` mit `tabIndex={-1}`, `data-focus-key="draft-closing"`). Das ist das Muster der Sprungleiste aus 0551.
- **Gegen das Liegenlassen des Fokus in der Leiste spricht:** Ein zweites Enter würde den nächsten Tag ungesehen abschließen, und der Sprung bliebe für den Screenreader stumm.
- Fokus immer mit `preventScroll: true`. Nie auf `body`.

**Erledigter Tag („Erledigt zurücknehmen“):** Nur die Markierung fällt weg, die Beschriftung wechselt im selben Bild zu `Tag abschließen: …`. Klapp-Zustand, Scrollposition und Fokus bleiben, wo sie sind.

**Kein Rückgängig-Hinweis, keine Live-Region.** Leiste und Kennzahl bleiben nicht live, wie im Design-System festgelegt. Die Rückmeldung tragen der verschobene Fokus und das Wort.

### Betroffene Zustände

| Zustand | Verhalten |
|---|---|
| Laden, Lade-/Projektfehler, leer, ohne Cloud-Freigabe, Eye abgeschaltet | Leiste und Tage werden nicht gezeigt, also gibt es auch kein Bedienelement. Nichts Neues. |
| Ein einziger Tag | Der Handgriff springt zum Abschlussbereich. Der ist immer gerendert, sobald die Seite bereit ist und Events hat, weil `effective_selection_target` nie leer ist. |
| Alle Tage erledigt | Die Leiste zeigt für den gerade sichtbaren Tag `Erledigt zurücknehmen: …`. |
| Tagesstand nicht lesbar | Wirkt in der Sitzung. Der vorhandene Hinweis `Nicht dauerhaft gemerkt` steht schon. |
| Schreibfehler | Der Hinweis erscheint, der lokale Stand bleibt stehen. Es gibt keinen Fehlerzustand am Bedienelement selbst. |
| Endauswahl | Kein Bedienelement. |

### Barrierefreiheit

- Ein natives `<button>`, auslösbar mit Enter und Leertaste.
- Tab-Reihenfolge in der Leiste: `Zur Endauswahl`, dann das neue Element (DOM-Reihenfolge).
- Fokusdarstellung über die eine globale `:focus-visible`-Regel, ohne `outline-none`.
- Treffbar mindestens 44 px. Der Zustand steht als Wort, nie nur als Farbe.
- Der Name unterscheidet sich vom Kästchen (`Tag erledigt: …`) und vom Klapp-Knopf.
- Die Leiste bleibt ohne `aria-live`: Die Beschriftung wechselt beim Scrollen, ohne vorgelesen zu werden.

### Bezug zum Design-System

- Erweitert werden die Muster „Mitlaufende Kopfleiste mit Position“ (Zeilenstruktur, Tagesabschluss, Sprung) und „Fortschritt am Kalendertag“.
- Wiederverwendet werden:
  - die Trefferflächen-Regeln 1, 2 und 4,
  - „Die Entscheidungsfläche nennt die Handlung“,
  - das Fokusmuster mit `data-focus-key`,
  - der Fokus auf eine `h2` mit `tabIndex={-1}` aus der Sprungleiste,
  - die Regel „Feste Höhe verlangt Umbruchfreiheit“ aus den fixierten Bereichen am oberen Rand.

## Teststrategie

Alle Vitest-Fälle laufen gegen die bestehenden Mocks unter `vi.mock('../api/albumDraftDays')`.

**Unit `utils/albumDraft.test.ts` – `nextOpenDayKey` als Tabelle:**
- vorwärts zum nächsten offenen Tag, nicht zum letzten;
- vorwärts mit einem übersprungenen erledigten Tag;
- **Sprung nach oben auf den ersten offenen, nicht den nächstgelegenen** ([A offen, B offen, C erledigt, D = Ausgangstag] → A; das trennt die beiden Lesarten);
- Sprung nach oben mit übersprungenem erledigtem Tag am Anfang;
- alle erledigt → `null`;
- nur ein Tag → `null`;
- Ausgangstag ist der erste Tag.

**Unit `completeDayLabel`:** beide Wortlaute exakt.

**Unit `utils/draftPosition.test.ts`:**
- **Landeplatz:** `parseFloat(top) + height`, mit `top` = `0px` und mit einem Wert ungleich 0, Höhe gebrochen.
- **Scrollziel `ceil(scrollY + top − landing)`:** ein Fall `x,4` → aufgerundet (trennt `ceil` von `round`), ganzzahlig unverändert, negatives Delta (Sprung nach oben).
- **Gegenprobe gegen die bestehende Regel:** Das berechnete Scrollziel ergibt eine neue Oberkante. Mit der Kante = Landeplatz in `currentSectionPosition` eingesetzt, muss der Zieltag herauskommen, ohne neue Toleranz.
- **Gehaltene Position:** gleiches `scrollY` → gilt; |Δ| = 1 → gilt; |Δ| > 1 in beide Richtungen → fällt; anderer `layoutKey` → fällt. Die Grenze „≤ 1 px“ habe ich selbst festgelegt.
- **Neuer Tabellenfall:** Ein Tageskopf liegt an der Kante, das erste Event darunter. Ergebnis ist die Position des ersten Events.

**Seitentest, neue Teildatei `AlbumDraftPage.complete.test.tsx`** im Muster „Entwurfsseite – Teil: …“, damit `days.test.tsx` nicht auf rund 700 Zeilen wächst.

- **Stellen und Bezug.**
  - Leiste und Tagesende trennen über `within(bar)` bzw. `within(daySection)`.
  - Ein zugeklappter Tag hat kein Tagesende-Element.
  - Über einen treibbaren Beobachter liegt die Lage auf Tag 2. Das Element in der Leiste nennt dann Tag 2.
- **Ein Moment.** Die Schreib-Mocks werden zu nie auflösenden Promises. Nach einem Klick gelten alle vier Anzeigen.
- **Reihenfolge der Schreibvorgänge.** Markierung vor Mengenersatz, belegt über `mock.invocationCallOrder`. Die Menge ist alt ∪ {Tag}. Ein Mal belegt rot sehen, indem man die beiden Aufrufe tauscht.
- **Bezugstag in der Leiste ist zugeklappt.** Es gibt keinen `setCollapsedDays`-Aufruf.
- **Sprung.**
  - `window.scrollTo` als Spion, weil jsdom nicht scrollt.
  - `getBoundingClientRect` wird auf Leiste und Ziel gestubbt, dazu `getComputedStyle(bar).top`. In jsdom fehlt das Tailwind-CSS, ohne Stub entstünde `NaN`.
  - Erwartet wird die **exakte** Zahl und `left: scrollX`.
  - **Die Stub-Oberkante des Ziels hängt davon ab, ob das Panel des abgeschlossenen Tages noch im DOM steht.** So wird eine Messung vor dem Render rot.
  - Drei Fälle: vorwärts, Sprung nach oben (negatives Delta), Abschlussbereich (auch bei einem Entwurf mit nur einem Tag).
- **Fokus.** Fokusziel ist der Klapp-Knopf des Zieltags (auch zugeklappt; der Zieltag bleibt zugeklappt) bzw. die `h2` „Stand des Entwurfs“. Ein Spion auf `focus` prüft `{ preventScroll: true }`, und `activeElement ≠ body`.
- **Gehaltene Position.**
  - Nach dem Auslösen in der Leiste meldet der Beobachter eine Lage, die den alten Tag ergäbe. Die Leiste nennt trotzdem „Tag X von T“ und `Tag abschließen: {Zieltag}`.
  - Danach `scrollY` um 2 verschieben und ein `scroll`-Ereignis auslösen: Die Leiste folgt wieder der Lage. Ebenso nach einem Wechsel von `layoutKey` (anderen Tag zuklappen).
- **Zurücknehmen.** An beiden Stellen nur `unmarkDayDone`, kein `setCollapsedDays`, kein `scrollTo`. Fokus und `aria-expanded` bleiben, die Beschriftung wechselt.
- **Tastatur.**
  - Enter und Leertaste lösen aus, Tab-Folge in der Leiste wie oben.
  - Nach Enter liegt der Fokus auf dem Ziel. Ein zweites Enter klappt den Zieltag auf oder zu und schließt nichts ab.
- **Doppelklick.** `userEvent.dblClick` auf das Element in der Leiste ergibt genau ein `markDayDone`. Der Zieltag bleibt unmarkiert.
- **Fehler.** Drei Fälle: Lesefehler, `markDayDone` lehnt ab, `setCollapsedDays` lehnt ab. Jeweils mit Hinweis, Haken und Zuklappen bleiben stehen, Sprung findet statt, `getAlbumDraftDays` einmal.
- **Gemerkt.** Mit demselben `QueryClient` neu einbinden (Muster aus `days.test.tsx:102`): zugeklappt und markiert. Danach „Alle Tage aufklappen“: Panel sichtbar, Haken und Kennzahl unverändert, `setCollapsedDays([])`, kein `unmarkDayDone`.
- **Fotos und Filter.**
  - Ein Tag nur mit leeren Events lässt sich abschließen.
  - Personenfilter über den Unterbau von `AlbumDraftPage.persons.test.tsx`. Der vorhandene Fall in `days.test.tsx:318` ist mit `if (filter)` bedingt und trägt nichts.
- **Je Person und Projekt.**
  - Aufrufargumente mit `projectId`.
  - Spion auf `Storage.prototype.setItem` erwartet keinen Aufruf (Muster aus #566).
  - Die Matrix Person × Projekt steht unverändert im Backend: `test_api_album_draft_days.py:259`, `:286`, `:563`. Das Backend ändert sich nicht, also kein neuer Fall.
- **Kein Rückgängig.** Weder ein Button „Rückgängig“ noch ein neuer `role="status"`.
- **Kuratierung nicht abgeschlossen.** Nach dem letzten Tag: keine Aufrufe an Bewertungs- oder Projekt-Schreibwege, Seite bleibt (Abschluss-Überschrift fokussiert), beide Links „Zur Endauswahl“ unverändert.
- **Endauswahl.** Kein Test, sondern eine Prüfung am Diff: `AlbumSelectionPage.tsx` importiert weder `AlbumDraftCompleteDay` noch Leiste oder Tag.

**E2E in `album-entwurf.spec.ts`, beide Viewports. Jeder Fall wird beim Einführen einmal belegt rot gesehen**, zum Beispiel mit einem Landeplatz ohne Leistenhöhe oder einem Bedienelement, das bei 360 px umbricht.

- **Fall A, echter Tag mit echten Schreibwegen.** Vorbedingung: Die Beschriftung beginnt mit `Tag abschließen:`.
  1. Auslösen über die Leiste bei `scrollY = 0`.
  2. Erwartet: `scrollY` ist gewachsen (Vorbedingung gegen einen leeren Erfolg). Die Abschluss-Überschrift ist fokussiert. Die Oberkante des Abschlussbereichs erfüllt das Landeplatz-Kriterium, bei zu kurzer Seite gilt der Seitenende-Zweig.
  3. Die Höhe der Leiste ist vorher und nachher gleich (±1 px). Vorbedingung dafür: Die Beschriftung hat sich unterschieden (`Tag abschließen` → `Erledigt zurücknehmen`, der längste Fall). Das ist die Umkehrung der Unterschiedsregel.
  4. `scrollWidth ≤ clientWidth + 1`.
  5. `reload` → zugeklappt und markiert.
  6. „Erledigt zurücknehmen“ → `scrollY` ±1 px gleich, Klapp-Zustand unverändert.
  7. Im `finally` `restoreOwnDayState`.
- **Fall B, Sprung von Tag zu Tag über einen Eingriff in die Antwort.** Das ist bestehendes Muster (`foto-karte-raster.spec.ts:322`, Testkonzept-Sektion 0638 Punkt 4).
  - `page.route` auf `**/api/projects/*/album-draft`: `started_at`/`ended_at` der vier Events so auf **zwei** Kalendertage verteilen, dass der Abwärtssprung erreichbar ist (z. B. Event 1 | Events 2–4).
  - Zusätzlich `**/album-draft/days**` abfangen: GET mit `{collapsed: [], done: []}`, PUT/DELETE mit 204. Sonst endet ein erfundener Tag mit 422, und der Hinweis verschiebt das Layout. Der geteilte Bestand bleibt unberührt.
  - Vorbedingung: genau 2 Kästchen „Tag erledigt“, und das Ziel ist erreichbar (`scrollHeight − innerHeight ≥ Soll-Scroll`).
  - **Abwärts:** Tagesende von Tag 1 → Tageskopf von Tag 2 an der Leistenkante (±1 px), Leiste nennt „Tag 2 von 2“ und `Tag abschließen: {Tag 2}`, Fokus auf dem Klapp-Knopf.
  - **Nach oben:** Haken an Tag 1 über das Kästchen entfernen, dann Tag 2 über die Leiste abschließen → Tag 1 (zugeklappt) an der Kante, `scrollY` kleiner geworden, Leiste nennt Tag 1.
- **Bestehende E2E-Specs nachziehen.**
  - `tap-targets.spec.ts`: beide neuen Stellen aufnehmen, `EXPECTED_CONTROL_COUNT` + 2.
  - `no-horizontal-scroll.spec.ts` deckt die neue Zeile der Leiste schon über die Album-Route ab.

**Bestehende Vitest-Tests, die betroffen sind:**
- `AlbumDraftPage.editing.test.tsx:154/177/188/190`: Die Erwartung ändert sich auf die zwei Zeilen „Tag d von T“ und „Event p von E…“. Das ist ein neues Verhalten, keine Lockerung.
- `AlbumDraftPage.days.test.tsx:150`: Die Zeile verliert ihre Aussage, weil der Tagesabschnitt das Merkmal jetzt immer trägt. Sie wird ersetzt durch einen neuen Fall in `editing.test.tsx`: Der Tageskopf liegt an der Kante, das erste Event darunter, und die Leiste nennt „Tag 2 von 2“.
- Die Entkopplungsfälle in `days.test.tsx:139–199` bleiben **unverändert**. Jede angepasste Erwartung dort ist ein Befund.

**Bestehende E2E-Lokalisierer, die eindeutig werden müssen:**
- `album-entwurf.spec.ts:55` und `:93`: Wenn das Streichen in Event 1 liegt, trifft `section[data-draft-position="1"]` auch den Tagesabschnitt.
- `foto-karte-raster.spec.ts:235` (die Schleife), dazu zur Robustheit `:165`.
- Für alle vier: auf Eventabschnitte einschränken, z. B. `section[data-draft-position]:not([data-draft-day])`. Das ist robuster als `.last()`.

Zusätzlich gilt aus UI/UX: `AlbumDraftPage.editing.test.tsx` (alter Zeilentext
`Tag d von T · Event p von E`) wird auf die zwei neuen Zeilen der Leiste umgestellt; neu in E2E:
Bei 360 px ist die Höhe der Leiste vor und nach dem Handgriff gleich.

## Security

nicht relevant — kein neuer Endpunkt, keine neue Eingabe von außen, keine Änderung an Auth,
Berechtigung, Datenmodell oder Datensichtbarkeit zwischen den Nutzern; geschrieben wird über die
zwei bestehenden, je Person und Projekt gebundenen Tagesstand-Wege.

## Entscheidungen

- **Sprungziel (Produktentscheidung Daniel, 2026-12-13):** zuerst der nächste offene Tag
  unterhalb, sonst der erste offene Tag von oben; der Abschlussbereich nur, wenn kein Tag mehr
  offen ist.
- **Keine ADR:** keine neue Technologie, kein Datenmodell, keine Abhängigkeit; ADR 0155 (kein
  gemeinsamer Schreibweg für Markierung und Zuklappen) wird eingehalten.
- **Zwei Schreibvorgänge, Markierung zuerst**, im gemeinsamen `scope` je Projekt.
- **Tagesabschnitt trägt `data-draft-position` immer;** die Leiste wechselt damit schon am
  Tageskopf.
- **Positionszeile der Leiste wird geteilt** (`Tag d von T` / `Event p von E · Name`), damit keine
  Zeile vom Inhalt abhängig umbricht.
- **Fokus nach dem Sprung** auf den Klapp-Knopf des Zieltags bzw. die Überschrift des
  Abschlussbereichs, für beide Auslöser.
- **Doppelklick/-tipp wirkt einmal** (`event.detail > 1` wird übergangen).
- **E2E für den Sprung zwischen zwei Tagen über Eingriff in die Antwort** (`page.route`), weil der
  Demo-Bestand nur einen Entwurfstag trägt; kein neuer Seed-Tag.
- **Gehaltene Position:** gilt bei |Δ scrollY| ≤ 1 px und unverändertem `layoutKey`.
- Design-System (`specs/architecture/0004-design-system.md`, Muster „Mitlaufende Kopfleiste mit
  Position“ und „Fortschritt am Kalendertag“), Skill `design-system` und Testkonzept
  (`specs/architecture/0002-testkonzept.md`) sind mit dieser Spec ergänzt.
- security-engineer nicht konsultiert (Schritt 3): Die Story berührt weder Auth, externe
  Schnittstellen, Secrets, neue Eingaben von außen, Berechtigungen, Datenmodell noch die
  Datensichtbarkeit zwischen den Nutzern — sie ruft ausschließlich zwei bestehende, unveränderte
  Schreibwege des eigenen Tagesstands auf.

## Offene Fragen

Keine.

## Out of Scope

- Ein zusätzlicher Rückgängig-Hinweis nach dem Abschluss.
- Der Handgriff in der Endauswahl; ein Abschluss des Schritts „Kuratierung“.
- Ein zweiter Entwurfstag im Demo-Bestand.
- Die bekannte Ungenauigkeit von `scroll-mt-40` an `DraftEventSection`.
