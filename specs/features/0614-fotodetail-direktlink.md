# 0614 - Fotodetailseite per Direktlink jenseits der ersten 60 Fotos

**Status:** Implemented ([PR #693](https://github.com/TheRealKoller/photosort/pull/693))
**Erstellt:** 2026-12-16
**Bezug:** [Issue #614](https://github.com/TheRealKoller/photosort/issues/614)

**Umfang:** knapp über dem Richtwert von rund 200 Zeilen, weil acht Security-Muss-Kriterien und
die Reihenfolge-Invariante zwischen Seitenabruf und Positionsabfrage je eigene Prüfaussagen sind.

## Ziel

Auf der Fotodetailseite wird ein Foto heute nur gefunden, wenn es unter den ersten 60 Fotos der
Projekt-Folge steht oder man es über das Grid erreicht hat. Wer die Seite auf anderem Weg öffnet —
Lesezeichen, Link in einem neuen Tab, Link aus einer Prüfauswertung, Neuladen nach dem Blättern
über Foto 60 hinaus, auch unbemerkt, wenn der Mobilbrowser einen Hintergrund-Tab verwirft —, sieht
„Foto nicht in der aktuellen Auswahl gefunden.“, obwohl das Foto im Projekt existiert. In Projekten
mit mehreren hundert bis tausend Fotos betrifft das den größten Teil des Bestands.

## User Story

Als jemand, der die Fotos eines Projekts durchsieht und bewertet, möchte ich jedes Foto über einen
direkten Link öffnen können, egal an welcher Stelle der Folge es steht, damit ich nach einem
Neuladen, aus einem Lesezeichen oder aus einer Prüfauswertung ohne Umweg über das Grid
weiterarbeite und keine falsche „nicht gefunden“-Meldung bekomme.

## Akzeptanzkriterien

- [ ] **Weit hinten in der Folge:** In einem Projekt mit z. B. 400 Fotos zeigt ein direkt
  geöffneter Link auf Foto Nr. 150 (ohne Filter) dieses Foto an. Während der Suche zeigt die Seite
  den Ladezustand; der Hinweis „nicht in der aktuellen Auswahl“ erscheint dabei zu keinem
  Zeitpunkt, auch nicht kurz.
- [ ] **Zähler und Blättern wie über das Grid:** Nach dem Öffnen von Foto 150 per Link zeigt der
  Zähler „150 von 400“, also dieselbe Position wie beim Einstieg über das Grid. „Zurück“ führt zu
  Foto 149, „Weiter“ zu Foto 151, in derselben Reihenfolge wie im Grid — auch bei Fotos mit
  gleicher Aufnahmezeit.
- [ ] **Neuladen:** Wer über das Grid über Foto 60 hinaus blättert und die Seite neu lädt, sieht
  dasselbe Foto mit demselben Zähler.
- [ ] **Ende der Folge:** Ein Link auf das letzte Foto der Folge zeigt es an. „Weiter“ ist dort wie
  beim Weg über das Grid nicht möglich, „Zurück“ führt zum vorletzten Foto.
- [ ] **Mit Filter, Foto passt:** Ein Link mit Filter (Bewertung, Vorschlag oder Person) auf ein
  passendes Foto weit hinten in der gefilterten Folge zeigt das Foto. Zähler und Blättern beziehen
  sich auf die gefilterte Folge.
- [ ] **Mit Filter, Foto passt nicht:** Gehört das Foto zum Projekt, passt aber nicht zum Filter im
  Link (z. B. weil es inzwischen bewertet ist), erscheint weiterhin der Hinweis, dass es nicht in
  der aktuellen Auswahl ist. Zusätzlich gibt es das Angebot, das Foto ohne Filter zu öffnen. Danach
  beziehen sich Zähler und Blättern auf das ganze Projekt.
- [ ] **Foto gibt es in diesem Projekt nicht:** Ein Link auf ein nicht vorhandenes Foto oder auf
  ein Foto eines anderen Projekts zeigt eine eigene, klare Meldung, dass es das Foto in diesem
  Projekt nicht gibt. Es gibt dabei kein Angebot „ohne Filter öffnen“. Ein Foto eines anderen
  Projekts wird nie im falschen Projekt angezeigt.
- [ ] **Bestehendes Verhalten bleibt:** Wer über das Grid einsteigt, blättert wie bisher. Ein Foto,
  das während einer Personenkorrektur nicht mehr zum aktiven Personenfilter passt, bleibt wie
  bisher stehen und springt nicht auf die Meldung um.

## Datenmodell-Bezug

Keine Änderung. Gelesen werden `Photo` (`taken_at` NOT NULL, `id`, `project_id`) und die
bestehenden Filterbeziehungen (Bewertung je Nutzer, Personen).

## Architektur / Umsetzung

**Ansatz:** Grid und Detailansicht nutzen weiter dieselbe Folge (denselben Cache-Eintrag von
`usePhotoSequenceQuery`, immer ab Offset 0). Neu ist eine Positionsabfrage: Steht das Foto nicht in
den geladenen Seiten, fragt die Detailseite seine Stelle in der gefilterten Folge ab und lädt mit
dem vorhandenen `fetchNextPage` nach, bis die Stelle geladen ist. Zähler, Blättern, Auto-Advance
und „Zurück zum Grid“ bleiben unverändert. Eine zweite Folge, die an der Fotostelle beginnt, wird
nicht eingeführt.

**Backend**
- `api/photos/_reads.py`: `filtered_photo_ids` aufteilen in
  `filtered_photos_select(project_id, current_user_id, rating_status, camera_id, person_ids) -> Select`
  und die Konstante `PHOTO_SEQUENCE_ORDER = (Photo.taken_at, Photo.id)`; `filtered_photo_ids`
  verhält sich wie bisher. Neu `photo_sequence_index(session, …, photo_id) -> int | None` über
  `row_number() OVER (ORDER BY *PHOTO_SEQUENCE_ORDER) - 1` auf `filtered_photos_select(...).subquery()`.
- **Invariante:** Seitenabruf und Position verwenden dieselbe Filterabfrage und dieselbe
  Sortier-Konstante; `Photo.id` entscheidet bei gleichem `taken_at`. Weichen beide ab, zeigt der
  Zähler eine falsche Stelle und Blättern springt.
- Neuer Endpunkt in `api/photos/album_draft.py` neben `list_photos`:
  `GET /projects/{project_id}/photos/{photo_id}/sequence-position`, Query `rating_status` und
  `person_id` wie bei `list_photos`. Antwort `PhotoSequencePositionOut {index: int | None}`
  (`_conversion.py`). Ablauf: `get_project_or_404`; dann `Photo.id == photo_id AND
  Photo.project_id == project_id`, kein Treffer → 404 „Foto nicht gefunden.“; sonst 200 mit
  `index` (0-basiert) oder `null` (im Projekt, nicht im Filter). Keine Hydratation.
- Route mit Docstring in `tests/test_openapi_beschreibungen.py::DOCUMENTED_ROUTES`;
  `backend/openapi.json` exportieren, `npm run api:generate`.

**Frontend**
- `api/photos.ts`: `getPhotoSequencePosition(projectId, photoId, {ratingStatus, personIds})`.
- `hooks/usePhotos.ts`: `usePhotoSequencePositionQuery(...)`, Schlüssel
  `['photos', projectId, 'sequence-position', photoId, ratingStatus ?? null, ...personIds]` — unter
  dem breiten Präfix, damit Bewertungen und Personenkorrekturen ihn invalidieren; `retry: false`.
- Neu `hooks/usePhotoDirectEntry.ts`, aufgerufen aus `PhotoDetailPage`, liefert
  `'found' | 'locating' | 'not-in-filter' | 'not-in-project'`:
  - Positionsabfrage nur, wenn das Foto nicht in der geladenen Folge steht, die Folge erfolgreich
    geladen ist und nicht gerade lädt.
  - Bei `index != null` Schleife `await fetchNextPage()` bis geladen > `index` oder
    `!hasNextPage`; Grenzen siehe Security S8.
  - Steht das Foto danach nicht in der Folge (Daten haben sich geändert) → `'not-in-filter'`, ohne
    Wiederholungsschleife. 404 → `'not-in-project'`.
- `components/PhotoDetailStates.tsx`: `'not-found'` entfällt zugunsten von `'not-in-filter'` und
  `'not-in-project'`; `'locating'` nutzt den bestehenden Ladezustand.
- `PhotoDetailPage.tsx`: die Bedingung `!currentPhoto` geht auf den Zustand des neuen Hooks.

**Personenkorrektur:** `storePhotoPersons` (`refetchType: 'none'`) lässt das aktuelle Foto in der
geladenen Folge; damit steht es gefunden da, und die Positionsabfrage wird nie ausgelöst.

**Doku:** `docs/architecture.md` im selben PR — Endpunktliste (neben `GET /projects/{id}/photos`)
und Abschnitt Bilddetailansicht (Direkteinstieg: Position abfragen, ab Offset 0 nachladen, drei
Zustände). Keine ADR (keine neue Technologie, kein Datenmodell, keine Abhängigkeit).

## UI/UX

Kein Entwurf (kein `## Design`-Abschnitt im Issue). Alle Zustände nutzen vorhandene Bausteine
(`PhotoDetailStage`, `Skeleton`, `Button`); das Design-System bleibt unverändert.

- **Suche (`locating`):** Ladezustand der Bühne (Skeleton, Bewertung und Blättern gesperrt,
  „Zurück zum Grid“ `ghost` erreichbar). Darunter eine ständig eingehängte
  `<p role="status" className="text-sm text-text">`, die nur während `locating` „Foto wird
  gesucht …“ trägt und sonst weder Text noch Höhe hat. Kein Fortschrittsbalken, kein Seitenzähler.
- **Nicht in der aktuellen Auswahl (`not-in-filter`):** Satz wörtlich wie bisher „Foto nicht in der
  aktuellen Auswahl gefunden.“ (`text-text`, kein `Alert`). Darunter Aktionszeile
  (`flex flex-wrap gap-3`): nur bei aktivem Filter „Ohne Filter öffnen“ als
  `Button asChild variant="secondary"` um einen `<Link>` auf `/projects/{id}/photos/{photoId}` ohne
  `filter`/`person`; immer „Zurück zum Grid“ (`ghost`, bisheriger `gridPath` mit Filter).
- **Gibt es in diesem Projekt nicht (`not-in-project`):** „Dieses Foto gibt es in diesem Projekt
  nicht.“ (`text-text`, kein `Alert`), darunter nur „Zurück zum Grid“ (`secondary`). Fehlend und
  projektfremd haben denselben Text, ohne Id, ohne Projektname, ohne Servertext.
- **Barrierefreiheit:** Die Meldungssätze stehen in `<p role="status">`; der Fokus wird nicht
  verschoben; alle Aktionen sind echte Links mit Fokusring.
- **Mobil (< `sm`):** Aktionszeile bricht um, Aktionen ≥ 44 px hoch; die Bühne behält während
  `locating` ihre Höhe.

## Security

Sicherheitsrelevant (gering): neuer Lese-Endpunkt in `photos.router` (keine router-weite
Dependency) und neue Eingabe aus URL/Query. Keine neue Datenklasse: Projekte tragen keine
Nutzerbindung, getrennt ist die Bewertung, nicht die Sichtbarkeit.

Bedrohungen: fehlender Torwächter → unauthentifizierte Auskunft über Projektinhalt; projektfremde
Foto-Id → Anzeige im falschen Projekt oder Enumeration über unterscheidbare Antworten; fremde
Bewertungsfolge über eingeschleuste `user_id`; übergroße Ids → 500 statt 422; endlose
Nachladeschleife → Anfragensturm gegen den Homeserver.

- **S1** `current_user: User = Depends(get_current_user)` ausgeschrieben am Endpunkt; 401-Test, der
  vor jeder Aussage über Projekt/Foto greift; Eintrag in `DOCUMENTED_ROUTES`.
- **S2** Projektbindung in derselben Anweisung, die die Id auflöst (`Photo.id == photo_id AND
  Photo.project_id == project_id`); die Position läuft über `filtered_photos_select(project_id, …)`.
  Test: Foto eines anderen Projekts → 404, nie ein `index`.
- **S3** Fehlendes und projektfremdes Foto ergeben eine byte-identische 404 ohne Id im Text; Test
  vergleicht Status und Body.
- **S4** `user_id` für den Bewertungsfilter ausschließlich aus `current_user.id`. Test: Bewertungen
  von Nutzer B verändern den `index` von Nutzer A nicht.
- **S5** Eingabegrenzen deklarativ, 422 vor jeder Abfrage: `project_id`, `photo_id`
  `ge=1, le=MAX_QUERY_POSITION`; `person_id` wie in `list_photos`; `rating_status` nur als
  `RatingFilter`. Test: `photo_id=2**63` → 422.
- **S6** Antwort enthält nur `{index}`, keine Foto- oder Projektdaten.
- **S7** Frontend parst `photoId` streng (`^[1-9]\d*$`, ≤ Obergrenze; nicht `Number()`); sonst
  sofort `'not-in-project'` ohne Anfrage. Der Link „Ohne Filter öffnen“ entsteht über
  `generatePath`, nie durch Verkettung roher URL-Werte.
- **S8** Nachladeschleife: höchstens `ceil(total / PHOTOS_PAGE_SIZE)` Abrufe, streng nacheinander,
  Ref-Sperre gegen eine zweite parallele Schleife (StrictMode, Invalidierung), Abbruch bei
  `!hasNextPage`, Fehler oder Unmount. Test: ein `index` jenseits von `total` endet nach der
  Obergrenze mit `'not-in-filter'`; ein zweiter Auslöser während der Schleife fordert nichts an.

Sicherheitskonzept: keine neue Auflage; die Ankerzeile „Auth-Torwächter je Endpunkt in `photos`
und `ratings`“ bekommt im selben PR den neuen 401-Test.

## Teststrategie

- **pytest** (`test_api_photos_sequence_position.py`): Abgleich als Orakel — alle Seiten von
  `list_photos` abrufen und für jedes Foto prüfen, dass `sequence-position` genau seine Stelle
  liefert, ohne Filter, mit Bewertungs- und mit Personenfilter; Daten mit gleichem `taken_at` und
  absichtlich nicht chronologisch angelegten Ids. Dazu `null` bei nicht passendem Filter und S1–S5.
- **vitest** (`usePhotoDirectEntry`, `PhotoDetailPage.navigation.test.tsx`): Index 59 → keine
  Positionsabfrage; Index 60 → genau ein Nachladen mit `offset=60`, Zähler und Zurück/Weiter
  stimmen; letzte, unvollständige Seite mit gesperrtem Weiter; `not-in-filter` mit/ohne Filter;
  `not-in-project` ohne Angebot; ungültige Ids (`abc`, `0`, `-1`, `1.5`) ohne Netzaufruf; Neuladen
  mit frischem `QueryClient`; Datenänderung während der Suche endet definiert (S8); Test unter
  `<StrictMode>` (jeder Offset genau einmal); Invalidierung des Positionsschlüssels nach Bewertung.
  `PhotoDetailPage.persons.test.tsx` prüft zusätzlich, dass `getPhotoSequencePosition` bei der
  Personenkorrektur nicht aufgerufen wird.
- **Playwright** (`bilddetail-buehne.spec.ts`, Demo-Projekt mit 72 Fotos): `goto` auf Foto Nr. 66
  zeigt „66 von 72“, Weiter führt zu 67; über das Grid über 60 hinaus blättern, `page.reload()` →
  dasselbe Foto.
- **Testkonzept** (`specs/architecture/0002-testkonzept.md`, Deep-Link-Muster) im selben PR
  ergänzen: Liefert ein Endpunkt eine Stelle, die ein anderer Abruf seitenweise erreicht, ist das
  Orakel ein Abgleich über alle Seiten und Filterkombinationen; die Nachladeschleife wird auf Ende
  und Anzahl der Abrufe geprüft.

## Entscheidungen

- Nachladen ab Offset 0 statt einer Folge, die an der Fotostelle beginnt: bis ~17 Seitenabrufe bei
  1000 Fotos, dafür ist die Grid-Reihenfolge durch die Bauart gesichert und es gibt nur ein
  Navigationsmodell.
- Eigener Positions-Endpunkt statt eines `photo_id`-Parameters an `list_photos`.
- Ändern sich die Daten während der Suche, endet die Schleife in `'not-in-filter'`; keine zweite
  Positionsabfrage.
- Strenges Parsen der Foto-Id (S7) gilt für die gesamte Detailseite, da der Direkteinstieg dieselbe
  Route ist.
- Alle vier Konsultationen (architect, ux-ui-designer, test-engineer, security-engineer) gelaufen;
  keine übersprungen, keine Produktentscheidung offen.

## Offene Fragen

Keine.

## Out of Scope

- Paralleles Vorladen von Seiten zur Verkürzung der Suche.
- Änderungen an der Grid-Ansicht oder an der Sortierung selbst.
