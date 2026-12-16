# 0161 - Beliebig viele benannte Personen, Markierung „im Album berücksichtigen"

**Status:** Accepted
**Datum:** 2026-12-16
**Bezug:** [GitHub-Issue #689](https://github.com/TheRealKoller/photosort/issues/689), Spec 0689
**Löst ab (teilweise):** ADR
[`0126`](./0126-personen-lokal-erkennen-global-festlegen-korrektur-getrennt.md) in Punkt 4
(Prüfung gegen die andere Person → gegen jede andere Person), Punkt 5 (`Person 1/2` nach Slot →
`Person <id>`) und Punkt 6 (`persons`: höchstens zwei mit `slot` → beliebig viele, `slot` entfällt,
`consider_in_album` kommt hinzu); ADR
[`0129`](./0129-personen-als-abdeckungsziel-des-auswahlvorschlags-nach-der-phase-persons.md) in
Punkt 2 (Abdeckungsziele sind nur die markierten Personen). ADR 0127 bleibt unberührt.

## Kontext

PhotoSort benennt heute höchstens zwei Personen, strukturell erzwungen durch `persons.slot` mit
`CHECK (slot IN (1, 2))` und `UNIQUE(slot)`. Für ein Urlaubsalbum sollen beliebig viele Menschen
benannt werden können, ohne über Menschen ohne Namen etwas zu speichern. Außerdem bestimmen die
Nutzer je Person ausdrücklich, ob der Auswahlvorschlag sie wie bisher die beiden Nutzer
berücksichtigt. Mit 30 und mehr Personen müssen Erkennung, Filter, Übersicht und Auswahl bedienbar
und datenseitig tragfähig bleiben.

## Entscheidung

### 1. `persons` ist unbegrenzt und hat keinen `slot` mehr

- `slot`, `ck_persons_slot` und `uq_persons_slot` entfallen. `MAX_PERSONS`, `PERSON_SLOTS`,
  `PersonLimitReached` und `taken_slots` entfallen ersatzlos; eine 31. Person lässt sich anlegen,
  auch gleichzeitig mit anderen. `UNIQUE(name_key)` bleibt und trägt den doppelten Namen, auch im
  gleichzeitigen Fall (`409`).
- Die Reihenfolge der Personen ist überall `Person.id` aufsteigend: `GET /persons`,
  `load_effective_persons`, Filterauswahl, Gesichtsauswahl, Personenübersicht. Sie ist damit
  deterministisch und hängt nie von einem Gesicht oder einer Ähnlichkeit ab. `person_probe`
  beschriftet nach `Person <id>` statt nach Slot.
- Eine Person entsteht weiterhin nur zusammen mit ihrer ersten Referenz und der Korrektur dieses
  Fotos. Die Prüfungen bleiben: die Person hat auf dem Foto höchstens ein Gesicht, das Gesicht
  gehört auf dem Foto höchstens einer Person, und eine neue Referenz, die dem Schwerpunkt einer
  anderen Person die Annäherungsschwelle erreicht, wird abgelehnt (`409`, Text „einer anderen
  Person"). Die Ablehnung prüft künftig gegen **jede** andere Person, nicht gegen genau eine.

### 2. Markierung `persons.consider_in_album`

- Neue Spalte `persons.consider_in_album BOOLEAN NOT NULL DEFAULT false`. Für eine neu festgelegte
  Person false; die bei der Migration vorhandenen Personen werden true gesetzt. Die Markierung ist
  global, gilt für beide Nutzer gemeinsam und für alle Projekte; die zuletzt gesetzte Einstellung
  gilt.
- `PersonOut` trägt `consider_in_album`; `GET /persons` liefert es mit. Gesetzt wird es über
  `PUT /persons/{person_id}/consider-in-album` mit Body `{consider_in_album: bool}` und Antwort
  `PersonOut`, unter `person_write_lock` und mit `404` für eine unbekannte Person. Kein
  `FeedbackEvent`, kein unmittelbarer Neuaufbau.
- **Nur die Markierung wirkt auf den Vorschlag, nicht auf Erkennung, Anzeige oder Filter.**
  `apply_run_selection` liest die wirksamen Zuordnungen wie bisher und schneidet die Personen-Ids
  auf die markierten zu (`persons.py::album_considered_person_ids`). `selection.py` bleibt
  unverändert. Erkennung, Filter, Detailansicht und Personenübersicht kennen weiterhin alle
  festgelegten Personen, auch unmarkierte; die Erkennungsregel vergleicht gegen jede festgelegte
  Person.
- Die Markierung wirkt spätestens mit dem nächsten Auslöser des Vorschlags (erfolgreicher
  Kriterien-Lauf, Versatz- oder Richtwert-Neuaufbau). Es entsteht kein vierter Auslöser.
  Nicht markierte Personen haben null Einfluss; sind keine markiert, ist der Vorschlag derselbe
  wie ohne Personen. Im Album-Entwurf eigene Entscheidungen bleiben unberührt (ADR 0098).

### 3. Erkennungsregel für beliebig viele Personen

- Die Konstante `MAX_FACES_PER_PHOTO` und die Schwellen bleiben unverändert. Kandidat einer
  Person ist ein verwertbares Gesicht weiterhin genau dann, wenn seine Ähnlichkeit zu ihrem
  Schwerpunkt `ACCEPT_SIMILARITY` erreicht **und** zu jeder anderen festgelegten Person um
  mindestens `DISTINCT_MARGIN` übertrifft. Gibt es keine andere Person mit Schwerpunkt, entfällt
  der Abstand. Alle Vergleiche stehen in Einschlussform (`>=`); eine NaN-Ähnlichkeit ist nie
  Kandidat.
- Das ist je Gesicht gleichbedeutend mit genau einer Regel über die beiden größten Ähnlichkeiten:
  die größte muss `ACCEPT_SIMILARITY` erreichen und von der zweitgrößten mindestens
  `DISTINCT_MARGIN` Abstand halten. Die Berechnung ist damit `O(Gesichter × Personen)` statt
  paarweise `O(Gesichter × Personen²)`. Gleichstand an der Spitze ergibt keinen Kandidaten.
- Je Gesicht gibt es höchstens einen Kandidaten und je Person höchstens eine Benennung. Erkannt ist
  eine Person nur, wenn **genau ein** Gesicht ihr Kandidat ist. Die Markierung beeinflusst diese
  Regel nicht.

### 4. Nichts über Menschen ohne Namen

Die Zusicherung aus ADR 0126 Punkt 6 und ADR 0127 Punkt 1 gilt unverändert: Für ein Gesicht ohne
Namen entstehen weder Zeile noch Merkmal, Box, Index, Ausschnitt oder Protokolleintrag; „Ohne
Namen“ rechnet weiter auf Anfrage und schreibt nichts. Die neue Spalte liegt allein an `persons`,
also an einer benannten Person. Erkennung, Merkmale und Namen verlassen den Server nicht; die
Markierung wird nur lokal im Vorschlag gelesen, nach allen Cloud-Phasen.

### 5. Entfernen und Kaskaden

- `DELETE /persons/{id}` löscht in einer Transaktion unter `person_write_lock` Korrekturen,
  Erkennungen, Referenzen und die Person selbst (damit auch ihre Markierung). Danach gibt es keine
  Zeile mit dieser `person_id` in irgendeinem Projekt und an keinem Foto; die übrigen Personen
  bleiben unverändert.
- Projektlöschung löscht Erkennungen und Korrekturen der Fotos des Projekts; Personen, Referenzen
  und Markierung bleiben und wirken in anderen Projekten weiter. Ein beim Scan verschwundenes Foto
  nimmt seine Erkennungen und Korrekturen per Kaskade mit; eine Referenz ohne Korrektur bleibt bis
  zum Entfernen ihrer Person. Die Zusicherungen aus ADR 0127 Punkt 1 bleiben unverändert.
- `selection_position` ist ein materialisiertes Lauf-Artefakt (ADR 0097) und kein Bezug auf eine
  Person; es bleibt bis zum nächsten Auslöser stehen. Das war schon für das Entfernen einer Person
  so und ändert sich nicht.

### 6. Filter und Direktlink

- `person_id` im Bildbestand und in der Positionsabfrage nimmt beliebig viele wiederholte Werte,
  dedupliziert; die Obergrenze von zwei entfällt. Ein fester Schutzdeckel
  `MAX_PERSON_FILTER_IDS = 100` je Abfrage bleibt (Werte außerhalb der Liste ergeben `422`); die
  Oberfläche verwirft überzählige Wiederholungen aus einer Adresse wie bisher, statt `422` zu
  provozieren. Jeder Wert bleibt `1 … MAX_QUERY_POSITION`.
- Die UND-Verknüpfung bleibt und wird in **einer** gruppierten Abfrage auf
  `effective_person_assignments` geprüft: `WHERE person_id IN (…) GROUP BY photo_id HAVING
  COUNT(DISTINCT person_id) = n` statt einer `IN`-Unterabfrage je Person. Ein unbekannter Wert
  trifft kein Foto und ergibt eine leere Liste. Die Einschränkung ist weiterhin rein lesend und
  verändert weder Entwurf noch Vorschlag.
- Der Direktlink trägt die Wahl wie heute als wiederholtes `?person=<id>`; Detailansicht und
  Rückweg zum Bildbestand reichen dieselbe Liste durch, und `sequence-position` nutzt denselben
  Filter. Unbekannte oder inzwischen entfernte Ids werden nach dem Laden von `GET /persons` per
  `replace` aus der Adresse entfernt; die übrige Auswahl bleibt erhalten, eine leere Auswahl heißt
  „Alle“. Im Album-Entwurf bleibt die Auswahl clientseitig über `PhotoOut.persons`, weil der
  Entwurf vollständig geliefert wird und seine Zählung unverändert bleiben muss. „Beide“ als
  Sonderfall für zwei Personen entfällt zugunsten einer Mehrfachauswahl.

### 7. Skalenfestigkeit für 30 und mehr Personen

- Neue Indizes auf `person_id` in `person_references`, `photo_person_detections` und
  `photo_person_corrections` (`ix_<tabelle>_person_id`): Entfernen einer Person, Filter über eine
  Person und Schwerpunktbildung werden nicht zu Tabellendurchläufen.
- Die Schwerpunkte werden je Lauf einmal gebildet; die Erkennung speichert je Foto nur die
  benannten Erkennungen und keine Zwischenergebnisse über unbenannte Gesichter. Die
  Referenzprüfung läuft linear über die anderen Personen.
- Die Personenübersicht erzeugt je Gruppe eine Abfrage, aktiviert sie aber erst, wenn die Gruppe
  sichtbar ist oder angesprungen wird; beim Öffnen entstehen nicht 30 gleichzeitige Fotolisten.
  Die Sprungnavigation und „Ohne Namen“ hängen allein an `GET /persons` bzw. an der unabhängigen
  Namens-Suche und warten nicht auf die Gruppen. Die Gesichtsauswahl ist **ein** geteiltes Element
  für Detailansicht und „Ohne Namen“, gespeist aus dem zwischengespeicherten `GET /persons`:
  durchsuchbar bzw. scrollbar, mit der Reihenfolge aus Punkt 1, ohne Vorauswahl, ohne Hervorhebung
  und ohne Anfrage, die ein Gesicht mit einer Person vergleicht.

### 8. Migration

Kennung aus `scripts/nummern.py migration personen-markierung`; `down_revision` ist der dann
aktuelle Head (heute `3b988c63b6cd`). Kein anderer Spaltensatz ändert sich; Namen, Referenzen,
Erkennungen und Korrekturen der bestehenden Personen bleiben unangetastet.

1. `persons.consider_in_album BOOLEAN NOT NULL DEFAULT false` anlegen.
2. `UPDATE persons SET consider_in_album = true` — betrifft alle vorhandenen Zeilen (bisher
   höchstens zwei).
3. `ck_persons_slot` und `uq_persons_slot` entfernen, danach `slot` entfernen.
4. Die drei Indizes aus Punkt 7 anlegen.

SQLite läuft im Batch-Modus. Der Downgrade bricht laut ab, sobald mehr als zwei Personen
vorhanden sind (er würde sonst Personen verlieren); bei höchstens zwei Personen vergibt er `slot`
in `id`-Reihenfolge als 1…n, stellt Prüf- und Eindeutigkeitsregel wieder her und entfernt Spalte
und Indizes. Die Markierung geht beim Downgrade verloren.

## Konsequenzen

- `docs/architecture.md` und `docs/setup.md` (OpenAPI-Export, generierte Frontend-Typen) ziehen im
  selben Pull Request nach; `backend/openapi.json` und `frontend/src/api/generated/schema.d.ts`
  werden neu erzeugt.
- Die Hinweistexte der Oberfläche sagen „Menschen ohne Namen“ statt „andere Menschen“. Die
  Ablehnung „Es sind bereits zwei Personen festgelegt.“ und ihr Frontend-Zweig entfallen.
- Tests, die die Zwei-Personen-Grenze, `slot`, den Sonderfall „Beide“ oder die paarweise
  Entscheidungsregel festschreiben, werden durch die neue Aussage ersetzt, nicht angepasst.
- Kein neuer API-Endpunkt für die Erkennung, kein neues Modul, kein neuer Import im Personen- oder
  Auswahlpfad; der Import-Graph-Wächter aus ADR 0126 bleibt unverändert.
