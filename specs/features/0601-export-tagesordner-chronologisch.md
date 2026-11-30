# 0601 - Export legt die Endauswahl chronologisch benannt in Tagesordnern ab

**Status:** Implemented ([PR #677](https://github.com/TheRealKoller/photosort/pull/677))
**Erstellt:** 2026-11-30
**Bezug:** Issue [#601](https://github.com/TheRealKoller/photosort/issues/601)
**Umfang:** über dem Richtwert von rund 200 Zeilen, weil die Namensregel, der eingefrorene Plan
und die vier Konsultationsabschnitte (Architektur, UI/UX, Security, Teststrategie) hier getrennt
nachweisbar sein müssen; die Architekturentscheidung selbst steht in
[ADR 0156](../decisions/0156-export-zielname-aus-tag-nummer-und-event-vor-der-uebertragung-eingefroren.md).

## Ziel

Der Export der Endauswahl diente bisher dem Albumbau nur mit Nacharbeit: Er bildete die
Ordnerstruktur der Quelle nach und behielt die Kameranamen, sodass Fotos von Handy und Kamera
getrennt und ungeordnet lagen. Künftig liegt jedes Foto in einem Ordner seines Tages und trägt
einen Namen aus Datum, laufender Nummer und – falls bekannt – Event, gebildet aus der korrigierten
Aufnahmezeit. Handy- und Kamerafotos desselben Moments stehen damit nebeneinander und in
zeitlicher Reihenfolge. Die Originale auf OpenCloud bleiben unverändert.

## User Story

Als einer der beiden Nutzer eines Projekts möchte ich, dass der Export die Endauswahl nach Tagen
ordnet und jedes Foto chronologisch und lesbar benennt, damit ich die Fotos ohne Umsortieren in
einen Druckdienst laden und daraus ein Album in der richtigen Reihenfolge bauen kann.

## Akzeptanzkriterien

**Aufbau**

- [ ] Jeder Export legt die Fotos ausschließlich in Tagesordnern ab, die direkt im Export-Ordner
      liegen und `JJJJ-MM-TT` heißen. Die Ordnerstruktur der Quelle kommt im Export nicht mehr
      vor; es gibt keinen Schalter für das bisherige Verhalten.
- [ ] Ein Tagesordner entsteht nur für Tage mit mindestens einem Foto der Endauswahl.
- [ ] Der Export-Ordner selbst bleibt wie bisher: einer je Export, eindeutig benannt aus
      Projektname und Zeitpunkt.

**Tageszuordnung**

- [ ] Der Tag eines Fotos ist das Datum seiner korrigierten Aufnahmezeit, also nach der
      Zeitkorrektur seiner Kamera. Ein Kamerafoto, das ohne Korrektur an einem anderen Tag läge,
      landet im Ordner des korrigierten Tags.
- [ ] Gehört ein Foto zu einem Event, das über Mitternacht geht, kommt es in den Ordner des Tages,
      an dem das Event begann – so wie der Album-Entwurf den Tag eines Events zeigt. Ein Foto von
      00:20 aus einem Event, das um 23:30 begann, liegt also im Ordner des Vortags.
- [ ] Fotos, für die nur das Dateidatum bekannt ist (keine Aufnahmezeit in der Datei), werden wie
      alle anderen nach diesem Datum einsortiert.

**Dateiname**

- [ ] Ein Foto mit benanntem Event heißt `<JJJJ-MM-TT>_<Nummer>_<Event>.<endung>`, alle anderen
      `<JJJJ-MM-TT>_<Nummer>.<endung>`. Das Datum im Namen ist das des Tagesordners, in dem das
      Foto liegt.
- [ ] Die Nummer zählt je Tagesordner ab 1 in der Reihenfolge der korrigierten Aufnahmezeit und
      läuft über Eventwechsel und Fotos ohne Event hinweg weiter (z. B. `…_001_Split`,
      `…_002_Split`, `…_003`, `…_004_Dubrovnik-Altstadt`).
- [ ] Die Nummer hat mindestens drei Stellen mit führenden Nullen (`001`); hat ein Tag mehr als
      999 Fotos, bekommen alle Fotos dieses Tages gleich viele, entsprechend mehr Stellen. Die
      alphabetische Reihenfolge eines Ordners entspricht damit der zeitlichen.
- [ ] Haben zwei Fotos dieselbe korrigierte Aufnahmezeit, entscheidet eine feste Reihenfolge, die
      bei jedem Export gleich ist.
- [ ] Die Nummern stehen fest, bevor die Übertragung beginnt. Scheitert ein einzelnes Foto, bleibt
      seine Nummer frei; die übrigen werden nicht neu nummeriert.
- [ ] Die Endung der Quelldatei bleibt erhalten und wird kleingeschrieben (`.JPG` → `.jpg`); das
      Dateiformat wird nicht umgewandelt.

**Event-Teil des Namens**

- [ ] Aus dem Event-Namen entsteht der Namensteil so: Umlaute und ß werden ausgeschrieben
      (ä→ae, ö→oe, ü→ue, ß→ss), andere Akzente entfallen (é→e, č→c), jede Folge aus Leerzeichen,
      Komma, Schrägstrich oder anderen Sonderzeichen wird zu einem Bindestrich, Bindestriche am
      Anfang und Ende entfallen, Groß- und Kleinschreibung bleibt. Übrig bleiben nur Buchstaben
      a–z/A–Z, Ziffern und Bindestriche. Beispiele: „Dubrovnik, Altstadt“ → `Dubrovnik-Altstadt`,
      „Mönchsberg / Salzburg“ → `Moenchsberg-Salzburg`.
- [ ] Ein Foto ohne Event, mit unbenanntem Event oder mit einem Event-Namen, von dem nach dieser
      Regel nichts übrig bleibt, bekommt keinen Event-Teil.
- [ ] Jedes Foto trägt höchstens einen Event-Teil.

**Eindeutigkeit, Quelle, Wiederholbarkeit**

- [ ] Innerhalb eines Exports haben keine zwei Fotos denselben Zielnamen; gleichnamige
      Quelldateien aus verschiedenen Quellordnern landen ohne Kollision.
- [ ] Der Export verändert die Quelle weiterhin nicht: nichts wird verschoben, umbenannt oder
      gelöscht; jede Kopie entspricht inhaltlich exakt dem Original.
- [ ] Bleiben Endauswahl, Zeitkorrekturen und Events gleich, erzeugt ein erneuter Export in seinem
      neuen Export-Ordner dieselben Tagesordner und Dateinamen. Frühere Exporte bleiben
      unverändert.

**Rückverfolgbarkeit**

- [ ] In PhotoSort lässt sich zu jedem Export je Foto ablesen, aus welcher Quelldatei es entstand
      und unter welchem Tagesordner und Namen es liegt – auch dann noch, wenn sich Events oder
      Quelle später ändern.
- [ ] Die Meldung über nicht übertragene Fotos nennt je Foto den Quellnamen und den vorgesehenen
      neuen Namen.
- [ ] Im Export-Ordner liegen ausschließlich die Fotos, keine Zuordnungsliste oder andere
      Zusatzdatei.

## Datenmodell-Bezug

`ExportPhoto` erhält `destination_path` (Zielpfad unter `export_runs.target_path`, NOT NULL) und
`copied` (NOT NULL, Vorgabe `false`). `relative_path` bleibt der eingefrorene Quellpfad und ist
kein Zielpfad mehr. Einzelheiten in
[`docs/architecture.md`](../../docs/architecture.md) und
[ADR 0156](../decisions/0156-export-zielname-aus-tag-nummer-und-event-vor-der-uebertragung-eingefroren.md).

## Architektur / Umsetzung

Die Entscheidung steht als ADR
[`0156`](../decisions/0156-export-zielname-aus-tag-nummer-und-event-vor-der-uebertragung-eingefroren.md).
Sie löst ADR
[`0136`](../decisions/0136-export-der-endauswahl-als-serverseitiges-copy-in-einen-eigenen-ordner.md)
**teilweise** ab: dort entfällt der Absatz „Der Zielordner bildet die Quell-Unterordnerstruktur ab“
(Punkt 2) und die Gleichsetzung `relative_path` = Zielpfad (Punkt 3). Alles Übrige — COPY statt
Re-Upload, Wurzelordner `PhotoSort-Export`, ein Lauf-Ordner je Export, Schnappschusstabletten,
Teilfehler enden `success` — gilt unverändert.

### Gewählter Ansatz

Drei Regeln, die es schon gibt, werden **wiederverwendet** statt nachgebaut; neu ist nur ein
reines Planungsmodul und der Zeitpunkt, zu dem es läuft.

| Frage | Antwort, eine Stelle |
|---|---|
| Welche Fotos | `final_selection.included_photos` (unverändert die geteilte Ableitung) |
| Tag eines Events | `events.calendar_day(started_at)` (dieselbe Funktion wie der Album-Entwurf) |
| Gehört das Foto zu einem Event | Rangzeile des Laufs vor `events.event_containing(spans, taken_at)` — die erste Stufe von `event_for_time`, herausgelöst und von diesem selbst weiter benutzt |
| Wie heißt das Event | dieselben Teile wie `frontend/src/utils/timeOfDay.ts::eventPlaceName` (`landmark_name` nur bei `place_kind='landmark'`, danach `place_name`) |

Der Export bekommt **keine** zweite Zugehörigkeitsregel: die zweite Stufe von `event_for_time`
(Rückfall aufs nächstgelegene Event) gilt hier nicht. Ein Foto ohne eigenes Event liegt im Ordner
seines Datums und trägt keinen Event-Teil. Grund: die Tageszuordnung der Story ist das Datum der
korrigierten Aufnahmezeit; ein fremder Tag entstünde nur aus einer Näherung.

**Zielpfad je Foto:** `<JJJJ-MM-TT>/<Tag>_<Nummer>[_<Event-Teil>]<endung>`. Tag = `calendar_day` des
Events, sonst `taken_at.date()`. Nummer je Tag ab 1 in der Reihenfolge `(taken_at, relative_path)`;
`relative_path` ist im Projekt eindeutig und übersteht einen Neuscan. Breite
`max(3, Stellen der Fotoanzahl des Tages)`. Endung = Suffix von `relative_path`, kleingeschrieben.
Der Event-Teil ist dieselbe Teilwahl wie oben, je Teil durch `export_plan.slug` auf `[A-Za-z0-9-]`
gebracht (NFC → ä/ö/ü/ß ausgeschrieben → feste Tabelle für đ ł ø ħ æ œ → NFKD ohne kombinierende
Zeichen → alles andere zu `-`), gekappt bei `EVENT_NAME_PART_MAX_LENGTH = 200`. Damit besteht ein
Zielpfad aus `[A-Za-z0-9_.-]` und genau einem `/`; der `Destination`-Header läuft weiterhin
ausschließlich über `join_remote_path`.

### Datenfluss

1. `POST /projects/{id}/export` → wartender `ExportRun` + enqueue (unverändert).
2. `worker/export.py::run_export` übernimmt den Lauf (oder legt ihn an).
3. `final_selection.included_photos` liefert jetzt ein `IncludedSelection`: Lauf-Id plus je Foto
   `photo_id`, `relative_path`, `taken_at` und die Event-Id seiner Rangzeile. Endauswahl und Events
   kommen damit aus **demselben** Lauf.
4. Eine Abfrage auf `events` dieses Laufs liefert `id`, `started_at`, `ended_at`, `place_kind`,
   `landmark_name`, `place_name` (nur die sechs Spalten, kein `SELECT *`).
5. `export_plan.plan_export(photos, spans, event_facts)` → je Foto `destination_path`, in
   Kopierreihenfolge (Tag aufsteigend, innerhalb des Tages Nummer aufsteigend).
6. Alle `ExportPhoto`-Zeilen mit `destination_path` und `copied=False` einfügen,
   `run.photo_count = len(plan)`, **ein** Commit. Ab hier ist der Plan unveränderlich.
7. `resolve_drive`, Space-Abgleich und Scan-Wurzel-Prüfung (unverändert), dann `MKCOL` für
   `PhotoSort-Export`, den Lauf-Ordner und **je Tagesordner genau einmal**, aufsteigend sortiert.
8. `COPY` je Foto in Planreihenfolge: Quelle `relative_path`, Ziel `destination_path`, Kopf
   `Overwrite: F` (ein vorhandenes Ziel wird nie ersetzt, S4 im Security-Abschnitt). Erfolg setzt
   `copied=True` und zählt `exported_count`; `OpenCloudError` schreibt `error` und lässt `copied`
   auf `false`. Ein gescheitertes Foto lässt seine Nummer frei, die übrigen werden nicht neu
   nummeriert.
9. Commit-Blöcke, `cancel_requested_at`, `finish_cancelled`, `fail_export_run`,
   `last_progress_at` bleiben unverändert.

### Migration

Revision über `scripts/nummern.py migration export-tagesordner`, `down_revision` = zum
Umsetzungszeitpunkt tatsächlicher Head; Datei sofort anlegen.

1. `batch_alter_table("export_photos")`: `destination_path` nullable hinzufügen.
2. `UPDATE export_photos SET destination_path = relative_path` — das war das Ziel nach ADR 0136,
   deshalb gibt es keinen NULL-Zustand und keinen Sonderzweig im Lesepfad.
3. `batch_alter_table`: `destination_path` auf NOT NULL; `copied` NOT NULL mit
   `server_default="false"` hinzufügen.
4. `UPDATE export_photos SET copied = true WHERE error IS NULL AND export_run_id IN (SELECT id FROM
   export_runs WHERE status = 'success')`. Für abgebrochene Altläufe ist der Kopierstand nicht
   bekannt; `false` ist dort die ehrliche Auskunft.
5. `downgrade`: beide Spalten per `batch_alter_table` droppen.

`project_deletion.py` bleibt unverändert (keine neue Tabelle); der Vollständigkeitswächter gegen
`Base.metadata` deckt die Spalten nicht ab, die vorhandenen Migrationstests dafür schon.

### API-Form

`backend/src/photosort/api/export.py` (Router, Auth-Dependency unverändert am Router):

```python
class ExportPhotoOut(BaseModel):        # ersetzt ExportPhotoErrorOut
    source_path: str                    # = eingefrorener relative_path
    destination_path: str
    copied: bool
    error: str | None

class ExportRunDetailOut(BaseModel):    # failed_photos entfällt
    ... unverändert ...
    photos: list[ExportPhotoOut]        # ORDER BY destination_path
```

- `GET /projects/{project_id}/exports/{run_id}` — wie bisher projekt-skopiert (`404` ohne Orakel),
  jetzt mit **jeder** Zeile; die Fehlerliste ist die Teilmenge mit `error`.
- **Neu** `GET /projects/{project_id}/exports` → `list[ExportRunSummary]`, den jüngsten zuerst
  (`started_at desc, id desc`), `404` bei unbekanntem Projekt. `ExportRunSummary` wird aus
  `api/projects.py` importiert, nicht zweitdefiniert (kein Zyklus: `projects.py` importiert
  `export.py` nicht). Damit bleibt jeder Export nachlesbar, nicht nur der letzte.
- Unverändert: `export-preview`, `POST …/export`, `ProjectOut.last_export_run`.

### Betroffene/neue Dateien

Backend:

- **neu** `backend/src/photosort/export_plan.py` — rein (keine `api/`-, keine DB-Imports):
  `ExportEntry`/`EventFacts`/`PlannedPhoto` (frozen dataclasses), `slug`, `event_name_part`,
  `number_width`, `plan_export`. Keine Uhr, kein Zufall.
- `backend/src/photosort/events.py` — `event_containing(spans, taken_at)` herauslösen;
  `event_for_time` ruft sie als erste Stufe, die Näherungsstufe bleibt (Entwurf/Endauswahl
  unverändert).
- `backend/src/photosort/final_selection.py` — `IncludedPhoto` um `taken_at` und `ranked_event_id`
  erweitern, `IncludedSelection(run_id, photos)` als Rückgabe. **Der Name `included_photos`
  bleibt** (Wächter in `tests/test_models.py` erlaubt genau diesen Namen).
- `backend/src/photosort/models.py` — zwei Spalten, Docstrings.
- **neu** `backend/alembic/versions/<kennung>_export_tagesordner.py`.
- `backend/src/photosort/worker/export.py` — Plan statt Quellstruktur; `MKCOL` je Tagesordner;
  `COPY`-Ziel aus `destination_path` und über `join_remote_path`; `copied` beim Erfolg;
  **`_parent_folders` entfällt**.
- `backend/src/photosort/opencloud/client.py` — `copy()` trägt `Overwrite: F`.
- `backend/src/photosort/api/export.py` — Modelle, Detail-Endpunkt, Listen-Endpunkt.
- `backend/openapi.json` neu erzeugt (`backend/scripts/export_openapi.py`).

Frontend:

- `frontend/src/api/generated/schema.d.ts` (`npm run api:generate`), `frontend/src/api/types.ts`,
  `frontend/src/api/export.ts` (Listen-Aufruf), `frontend/src/components/ExportSection.tsx`,
  ggf. `frontend/src/hooks/useExport.ts`.

### Reihenfolge der Umsetzung

1. Migration + Modell (Schema zuerst).
2. `events.py::event_containing` + `export_plan.py` (reine Funktionen, ohne DB testbar).
3. `final_selection.included_photos` erweitern (`taken_at`, `ranked_event_id`, Lauf-Id).
4. Worker (Plan, Tagesordner, `destination_path`, `copied`).
5. API (Modelle, Listen-Endpunkt, Detail auf `photos`).
6. `openapi.json` + Frontend-Typen + `ExportSection`.

### Bestehende Prüfungen, die sich bewusst ändern

- `backend/tests/test_migration_export.py` prüft die Spaltenmenge von `export_photos` exakt — der
  alte Fall bleibt auf dem alten Stand (er prüft `0b9d6f8d620b`, nicht den Head); die neue
  Migration bekommt ihren eigenen Spalten-/Backfill-Test.
- `backend/tests/test_worker_export.py::test_subfolders_get_one_deduplicated_mkcol_each` behauptet
  die gespiegelte Quellstruktur — wird ersetzt, nicht angepasst.
- `backend/tests/test_models.py::_ALLOWED_DECISION_MODEL_READERS` nennt
  `final_selection.py::included_photos` — der Name bleibt, der Eintrag auch.
- `backend/tests/test_auth_guard.py` listet Router, nicht Endpunkte — unverändert.
- Frontend: `ExportSection.test.tsx`-Fälle mit `failed_photos` werden auf `photos` umgestellt.

### Unterhalb der Abgabeschwelle getroffene Entscheidungen

- **Tie-Break `relative_path`** statt `photo_id`: `relative_path` ist je Projekt eindeutig und
  übersteht einen Neuscan.
- **Kein Näherungs-Rückfall für den Export**: die Story nennt als einzige Ausnahme das Event über
  Mitternacht.
- **`copied` als eigene Spalte**: ohne sie behauptete die Rückverfolgbarkeit bei abgebrochenen
  Läufen Dateien, die nicht existieren.
- **Kappung des Event-Teils bei 200 Zeichen**: die Namensgrenzen der Quelle (2 × 80) reichen bei
  Umlaut-Ausschreibung nicht für die Byte-Grenze eines Namenssegments.
- **`source_path` in der API**, `relative_path` in der DB: der Lesepfad benennt beide Seiten
  symmetrisch.

## UI/UX

Betroffen ist die Ergebnissicht der Endauswahl (`pages/AlbumSelectionPage.tsx`, `view === 'all'`)
mit `components/ExportSection.tsx`. Es gibt keinen `## Design`-Block zur Story; maßgeblich sind
dieser Abschnitt und [`specs/architecture/0004-design-system.md`](../architecture/0004-design-system.md).

### Leitentscheidung

Die Export-Seite bekommt genau ein neues Bedienelement: unter dem bestehenden Export-Block eine
nachrangige Schaltfläche `Exporte anzeigen`, die eine Überlagerung `Exporte` öffnet. Darin steht je
beendetem Export eine Zeile, die sich bis auf die einzelne Fotozeile aufklappen lässt (Tagesordner,
Zielname, Quelle, Zustand). Kein neuer Navigationspunkt, keine eigene Route, keine dauerhaft
sichtbare Liste.

Das Archiv enthält **nur beendete Läufe** (`success`, `failed`, `cancelled`); ein laufender Export
steht ausschließlich im Live-Bereich, damit im geöffneten Dialog keine Statusanzeige veraltet.

### Bausteine

- **Abschnittskopf:** `ExportSection` erhält eine `h2` (`text-lg`) `Export`; die `<section>` verweist
  per `aria-labelledby` darauf. Überschriftenleiter: `h1` Endauswahl → `h2` Export → `h2` Tage der
  Endauswahl.
- **Auslöser und Live-Zustand** bleiben unverändert (Fortschritt, `aria-live="polite"`, Abbrechen,
  `RerunBlock`). Einzige Korrektur: die Anzahlzeile benutzt einen gemeinsamen Plural (`1 Foto` /
  `{n} Fotos`).
- **Meldung über nicht übertragene Fotos:** `Alert variant="warning"`, Titel allein ohne Beitext,
  mit `role="alert"`. Fassungen: `Kein Foto konnte übertragen werden`, `1 von {n} Fotos konnte
  nicht übertragen werden`, `{n} von {m} Fotos konnten nicht übertragen werden`. Die Liste steht
  **unter** der Meldung als Geschwister (das `Alert`-Kind wird in `<p>` gesetzt, ein `<ul>` darin
  wäre ungültiges Markup), flach, in Serverreihenfolge (`destination_path`), vollständig, ohne
  Kappung. Je Foto drei Zeilen: Zielname (`break-all font-mono text-sm text-text-h`), `aus
  {source_path}` (`break-all font-mono text-sm text-text`), `{error}` (`break-all text-sm
  text-text`). Die Oberfläche baut nichts nach: Zielname aus `destination_path`, Quelle aus
  `source_path`; keine Namensregel im Frontend. Abgebrochene und fehlgeschlagene Läufe bekommen
  keine Teilliste — ihre vollständige Belegung steht im Archiv.
- **Archiv `Exporte`:** Auslöser `Button variant="outline" size="sm"`, sichtbar genau dann, wenn
  `ProjectOut.last_export_run !== null`, letztes Element des Export-Blocks, unabhängig vom Zustand
  der Endauswahl. Überlagerung über `components/ui/dialog.tsx` (Titel `Exporte`, Beschreibung siehe
  Texte, `cancelLabel="Schließen"`, keine Aktionen). Liste beim Öffnen über
  `GET /projects/{id}/exports`, nicht beim Seitenaufbau, kein Polling; jeder Öffnen-Vorgang lädt
  neu; Anzeige gefiltert auf beendete Läufe, Serverreihenfolge, ohne Suche, Paginierung oder
  Virtualisierung; `<ul>` ohne Trennlinien.
- **Laufzeile:** `h3` mit `formatDateTime(started_at)` und daneben `StatusTag` mit den Wörtern
  `Abgeschlossen` / `Fehlgeschlagen` / `Abgebrochen` (Ton nie allein tragend); Zähler
  `{exported_count} von {photo_count} Fotos`, bei `failed_count > 0` zusätzlich `· 1 Foto nicht
  übertragen` bzw. `· {n} Fotos nicht übertragen`; `target_path` in `break-all font-mono text-sm
  text-text`, fehlt er: `Export abgebrochen, bevor ein Foto kopiert wurde.`; `error_message` bei
  `failed`, Rückfall `Der Export ist fehlgeschlagen.`; Aufklapper `Button variant="ghost"
  size="sm"` mit `aria-expanded`/`aria-controls`, sichtbar `Zuordnung anzeigen` / `Zuordnung
  ausblenden`, zugänglicher Name `Zuordnung anzeigen: {formatDateTime(started_at)}`, nur bei
  gesetztem `target_path`.
- **Aufgeklappter Bereich:** Detailabruf `GET /projects/{id}/exports/{run_id}` **erst beim ersten
  Aufklappen**, je Lauf gecacht und nicht neu geladen (beendete Läufe sind unveränderlich); der
  letzte Lauf teilt den Query-Key mit dem Export-Block, kein Doppelabruf. Laden: `<p
  role="status">Zuordnung wird geladen…</p>`; Fehler: `Alert` (Fehler) `Die Zuordnung konnte nicht
  geladen werden.` mit Server-`detail` als Text und `Erneut versuchen`; leer: `Für diesen Lauf
  wurde kein Foto geplant.`
- **Fotozeilen:** Gruppen je Tagesordner (`destination_path` hat genau ein `/`), `h4` mit
  Ordnername `font-mono` plus `· {n} Fotos` (`1 Foto`) in `text-text`; je Foto Zielname
  (`break-all font-mono text-sm text-text-h`), `aus {source_path}`, und nur auf einer **nicht**
  kopierten Zeile das Zustandswort `Nicht übertragen` (`text-sm font-semibold text-text-h`) mit
  Fehlertext darunter. Auf kopierten Zeilen steht **kein** Zustandswort - der Normalfall bleibt
  ruhig. Die Kopier-Zeile ist die einzige Stelle mit dem Zustand; die Zählerzeile schließt die
  Rechnung. Kein Häkchen, kein Symbol, kein Farbkennzeichen, keine Links auf eingefrorene Pfade.
- Pfade brechen um (`break-all`), werden nie gekürzt; kein waagerechtes Scrollen bei 360 px; keine
  Aufklappanimation.

### Zustände

| Zustand | Darstellung |
|---|---|
| Kein Export im Projekt | Kein Archiv-Auslöser (kein leerer oder deaktivierter Knopf) |
| Leere Endauswahl | Grundtext, Auslöser gesperrt, Archiv bedienbar |
| Lauf läuft oder wartet | Live-Region, Fortschritt, Abbrechen; Archiv ohne diesen Lauf |
| Erfolg ohne Teilfehler | Erfolgssatz, kein Alert, Archiv |
| Erfolg mit Teilfehlern | Erfolgssatz + Warnung mit Anzahl + vollständige Liste darunter |
| Fehlgeschlagen | Fehler-Alert mit `error_message`; Archivzeile mit Fehlertext und Zielordner |
| Abgebrochen vor dem ersten Foto | Abbruchblock; Archivzeile ohne Zielordner und ohne Zuordnung |
| Abgebrochen nach Fotos | Abbruchblock mit Zähler und Ordner-Hinweis; Archivzeile mit Zuordnung, nicht kopierte Zeilen sagen `Nicht übertragen` |
| Quelle oder Events später geändert | Kein Zustand, keine Prüfung: die Zuordnung ist eingefroren, die Oberfläche rechnet nichts neu; der Satz unter der Dialogbeschreibung sagt das dauerhaft |
| Archiv lädt / Fehler / leer | `Exporte werden geladen…` (`role="status"`) / `Alert` `Die Exporte konnten nicht geladen werden.` + `detail` + `Erneut versuchen` / `Noch kein abgeschlossener Export.` |
| Viele Exporte oder Fotos | Dialog scrollt, vollständige Liste, keine Paginierung, keine Virtualisierung, kein neues Paket |

### Texte

| Stelle | Wortlaut |
|---|---|
| Abschnittsüberschrift | `Export` |
| Anzahlzeile | `1 Foto` / `{n} Fotos` |
| Archiv-Auslöser | `Exporte anzeigen` |
| Dialogtitel | `Exporte` |
| Dialogbeschreibung | `Die Namen in einem Export stehen fest, seit er geplant wurde — spätere Änderungen an Events oder an der Quelle ändern sie nicht.` |
| Dialog schließen | `Schließen` |
| Statuswörter | `Abgeschlossen` · `Fehlgeschlagen` · `Abgebrochen` |
| Zähler | `{exported} von {total} Fotos` · `· 1 Foto nicht übertragen` · `· {n} Fotos nicht übertragen` |
| Fataler Lauf ohne `error_message` | `Der Export ist fehlgeschlagen.` |
| Aufklapper | `Zuordnung anzeigen` / `Zuordnung ausblenden`; zugänglich `Zuordnung anzeigen: {Zeit}` |
| Zuordnung lädt / Fehler / leer | `Zuordnung wird geladen…` / `Die Zuordnung konnte nicht geladen werden.` / `Für diesen Lauf wurde kein Foto geplant.` |
| Tagesgruppe | `{JJJJ-MM-TT}` + `· {n} Fotos` / `· 1 Foto` |
| Fotozeile | `{Zielname}` · `aus {Quellpfad}` · `Übertragen` / `Nicht übertragen` · `{error}` |
| Warnung bei Teilfehlern | `Kein Foto konnte übertragen werden` · `1 von {n} Fotos konnte nicht übertragen werden` · `{n} von {m} Fotos konnten nicht übertragen werden` |
| Archiv lädt / Fehler / leer | `Exporte werden geladen…` / `Die Exporte konnten nicht geladen werden.` / `Noch kein abgeschlossener Export.` |

Unverändert weiterverwendet: `Export läuft …`, `Export wartet`, `Export wird abgebrochen…`, `Export
abgebrochen`, `{exported} von {total} Fotos nach {target_path} exportiert ({Zeit})`, `Export
abgebrochen, bevor ein Foto kopiert wurde.`, `Der Ordner bleibt bestehen — PhotoSort löscht ihn
nicht. Bei Bedarf in OpenCloud von Hand entfernen.`

### Tastatur und Barrierefreiheit

Archiv-Auslöser und Aufklapper sind native `<button>`; der Aufklapper trägt `aria-expanded` und
`aria-controls`, sein sichtbarer Text steckt im zugänglichen Namen (WCAG 2.5.3). Sichtbar 32 px
plus `tap-target` (44 px), Abstand zwischen Bedienelementen ≥ 12 px. Der Dialog liefert Fokusfalle,
Esc, Erstfokus auf `Schließen` und Fokusrückgabe. Überschriften: Dialog `h2` → Lauf `h3` →
Tagesordner `h4`; Fotos sind Listeneinträge. Auf- und Zuklappen verschiebt keinen Fokus; der
Aufklappzustand wird nicht gespeichert, jedes Öffnen beginnt zugeklappt. Zustände stehen als Wort
da, nie allein als Farbe. Alle Texte liegen auf `--overlay` und tragen AA (`--text-h`, `--text`);
`--text-muted` wird für die Quellzeile bewusst nicht verwendet (Inhalt, kein Metadatum).

### Design-System-Bezug

Unverändert verwendet: `ui/dialog.tsx`, `ui/alert.tsx`, `ui/button.tsx` (`outline`/`ghost`, `sm`),
`StatusTag`, `RerunBlock`, `ui/progress.tsx`, `formatDateTime`; Flächen, Typo und Abstände aus dem
Dark-Utility-Register; `font-mono` für Pfade und Dateinamen; `break-all` statt Kürzung;
`--separator` wird im Dialog nicht verwendet. Keine neue Farbe, kein neues Symbol, keine neue
Abhängigkeit, kein neues Primitiv, keine Änderung an `index.css` oder `alert.tsx`.

Das Muster „Eingefrorene Zuordnung sichtbar machen“ (nur beendete Läufe, Name zuerst und Quelle als
`aus …`, Zustandswort nur außerhalb des kopierten Normalfalls, Gruppierung je Tagesordner, keine
Links auf eingefrorene Pfade, keine Kappung, keine Trennlinien auf `--overlay`) wird im
Design-System nachgetragen; ein Penpot-Entwurf für diese Ansicht fehlt und ist dort als Lücke
vermerkt.

### Bewusst nicht gebaut

Keine eigene Route und kein Navigationsziel; keine Suche, Filter, Paginierung oder Virtualisierung;
keine Aktionen je Lauf (kein Löschen, kein erneutes Exportieren, kein Öffnen in OpenCloud); keine
Verlinkung von Fotozeilen; keine Zuordnungsliste zum Herunterladen; kein Polling im Dialog; kein
eigenes Kennzeichen für Teilfehler; keine Prüfung, ob die Quelle noch existiert.

### Betroffene Frontend-Dateien

Geändert: `frontend/src/components/ExportSection.tsx`, `frontend/src/api/export.ts`,
`frontend/src/hooks/useExport.ts`, `frontend/src/api/types.ts`,
`frontend/src/api/generated/schema.d.ts`, `frontend/src/components/ExportSection.test.tsx`.
Neu: `frontend/src/components/ExportArchive.tsx`, `frontend/src/components/ExportPhotoList.tsx`,
`frontend/src/utils/exportTexts.ts`.

## Security

Sicherheitsrelevant, kein Blocker. Der Export bleibt der einzige Schreibpfad auf OpenCloud;
Wurzelordner, App-Token, `join_remote_path` und der Torwächter sind unverändert. Neu sind drei
Flächen: Der Ziel-Dateiname trägt erstmals fremd erzeugten Text (Sehenswürdigkeits- und Ortsnamen
aus Ortsdatensatz und Vision-Antwort), zwei Lesepfade liefern die eingefrorene Zuordnung
vollständig aus, und `copied` behauptet gegenüber der Oberfläche, ob eine Datei existiert.

### S1 — Der Zielpfad ist ASCII, hat genau einen Trenner und verlässt den Lauf-Ordner nie

**Was gilt:** Jede neu geplante, **kopierbare** Zeile erfüllt
`^[0-9]{4}-[0-9]{2}-[0-9]{2}/[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{3,}(?:_[A-Za-z0-9-]+)?\.[a-z0-9]{1,5}$`
— genau ein `/`, kein Segment beginnt mit `.`, kein Segment ist `.` oder `..`, alles ASCII. Der
optionale `_<Event-Teil>`-Abschnitt ist der einzige Platz für fremden Text im Zielnamen.

**Wofür:** Der Event-Teil ist die einzige Stelle, an der Fremdtext in den Zielpfad gelangt
(Landmark- und Ortsnamen aus Ortsdatensatz und Vision-Modellantwort, je Teil höchstens 80 Zeichen).
Roh weitergereicht könnten `..`, `/`, `\`, CR/LF, NUL, Bidi-Overrides oder Homoglyphen aus dem
Lauf-Ordner herausführen, eine versteckte Datei erzeugen oder einen anderen Namen vortäuschen; auch
die Endung stammt aus einem Fremdwert (`relative_path`).

**Ausnahme, und nur diese:** Trägt die Quelldatei eine Endung außerhalb `IMAGE_EXTENSIONS`, bleibt
die Zeile als **geplanter Einzelfehler** im Schnappschuss: `destination_path` ist dann der
eingefrorene `relative_path`, `copied` bleibt `false`, `error` trägt den festen Satz
`Die Quelldatei hat eine nicht unterstuetzte Bildendung.`, und die Zeile wird **nie** als
`Destination` verwendet. **Wofür:** Die geschlossene Endungsmenge ist die Grenze des Bildbestands;
eine erfundene Endung wäre eine Falschaussage über das Dateiformat, ein Kopierversuch mit fremdem
Suffix verschöbe den Fehler erst auf den fremden Server. **Bei Verletzung:** Ein solches Suffix
dürfte als Ziel in den `Destination`-Header gelangen oder die Zeile verschwände aus der
Rückverfolgbarkeit. In der Praxis ist der Fall durch `worker/scan.py` unerreichbar.

**Gegenmaßnahme:** Fremdtext passiert ausschließlich `export_plan.py::slug`/`event_name_part`
(NFC → ä/ö/ü/ß ausgeschrieben → feste Tabelle → NFKD ohne kombinierende Zeichen → jede Folge
außerhalb `[A-Za-z0-9]` wird `-` → Rand-Bindestriche entfallen → leer heißt „kein Event-Teil“).
Tagessegment und Datumspräfix entstehen aus einem `date`-Objekt, formatiert, nie aus einer
Zeichenkette geschnitten; die Nummer aus dem Zähler; die Endung aus dem kleingeschriebenen Suffix
**nach** Prüfung gegen die geschlossene Menge `IMAGE_EXTENSIONS` — ein Suffix außerhalb ist ein
Einzelfehler mit festem Satz. Homoglyphen bleiben unschädlich: NFC/NFKD bilden nie über Alphabete
hinweg ab, kyrillisch `а` wird `-`; dass zwei Event-Namen auf denselben Slug fallen, ist
unschädlich, weil die Nummer je Tag eindeutig ist.

**Nachweis:** `backend/tests/test_export_plan.py` mit feindlichen Eingaben (`../../etc`, `a/b`,
`%2e%2e`, CR/LF, NUL, U+202E, Zero-Width, `а`, `Ａ`, `...`, leer nach Umwandlung), den beiden
dokumentierten Beispielen, einem Kyrillisch-Fall, einem Fall je Segment ohne führenden Punkt und
einem Suffix außerhalb `IMAGE_EXTENSIONS`.

### S2 — Der `Destination`-Header entsteht ausschließlich über `join_remote_path`

**Was gilt:** Jedes Ziel wird als `join_remote_path(webdav_url, f"{target_path}/{destination_path}")`
gebildet; keine manuelle Zusammensetzung mit rohen Namen, auch nicht für das Tagessegment.

**Wofür:** Der Wert entsteht jetzt aus drei Teilen; CR/LF darin wäre eine Header-Injection, ein
`..`-Segment ein Ausbruch aus `PhotoSort-Export`. `join_remote_path` quotet jedes Segment und lehnt
`..` ab; der Lauf-Ordner stammt weiter aus `sanitize_project_name` plus Zeitstempel. `copy()`
bekommt die fertige URL und setzt sie unverändert als `Destination`.

**Nachweis:** `test_worker_export.py` prüft jede aufgezeichnete `dest_url` auf fehlendes `\r`/`\n`,
ASCII, WebDAV-Basis und gültigen Pfad; die bestehenden `copy`/`mkcol`-Ablehnungsfälle bleiben grün.

### S3 — Längen- und Byte-Grenzen

**Was gilt:** Der Event-Teil wird nach dem Slug bei `EVENT_NAME_PART_MAX_LENGTH = 200` gekappt
(ASCII ⇒ Zeichen = Byte), ein Bindestrich am neuen Ende entfällt; jeder Zielname bleibt unter 255
Byte (Worst Case 228 bei Nummernbreite ≤ 10).

**Wofür:** Ein Segment über 255 Byte ließe jedes `COPY` dieses Tages scheitern — die Verfügbarkeit
des Exports hinge an einem Ortsnamen; eine Überschreitung der Kopfzeilengrenze scheiterte erst am
fremden System.

**Nachweis:** `test_export_plan.py`: Grenzfall 200/201 Zeichen, Byte-Messung des Worst-Case-Plans,
`number_width` an 999/1000/10^6.

### S4 — Eine Namenskollision wird sichtbar, nie still überschrieben

**Was gilt:** Jedes `COPY` trägt `Overwrite: F`; existiert das Ziel, entsteht ein sichtbarer
Einzelfehler (`copied=false`, `error`), statt eine fremde Datei zu ersetzen.

**Wofür:** Ohne den Kopf ersetzt das zweite `COPY` nach RFC 4918 standardmäßig das erste
(`Overwrite: T`) — ein Foto fehlt im Album, ohne dass irgendwo ein Fehler steht. Grenze der
Aussage: `Overwrite: F` ist RFC-konform und gegen die eigene Instanz nicht gemessen; ignoriert der
Server den Kopf, bleibt es beim bisherigen Verhalten, und die Tragfähigkeit ruht allein auf der
Eindeutigkeit des Plans.

**Nachweis:** `test_export_plan.py` prüft die Eindeutigkeit (gleiche Aufnahmezeit, gleicher Slug aus
verschiedenen Namen, gleicher Dateiname aus verschiedenen Quellordnern);
`test_opencloud_client.py::test_copy_sends_overwrite_false` prüft den Kopf; ein 412 des
Fake-Clients erzeugt eine Fehlerzeile mit `copied=false`.

### S5 — Beide Lesepfade sind torwächtig, projektgebunden und ohne Orakel

**Was gilt:** Beide Endpunkte liegen im bestehenden `export.router` mit routerweiter
Auth-Dependency; `GET …/exports` antwortet auf ein unbekanntes Projekt mit `404`, nicht `200 []`;
`GET …/exports/{run_id}` löst den Lauf mit `id` **und** `project_id` in derselben Anweisung auf und
antwortet für „unbekannt“ und „fremd“ gleich; gelesen wird DB-only, ohne OpenCloud-Aufruf.

**Wofür:** Die Historie enthält Ziel- und Quellpfade, Projektnamen, Zeitpunkte und Fehlertexte. Ohne
Torwächter wäre sie ein unauthentifizierter Lesepfad, ohne Projektbindung lieferte sie die Läufe
eines anderen Projekts, und ein unterschiedlicher `404` wäre eine Existenzauskunft.

**Nachweis:** `test_api_export.py`: Liste ohne Token abgelehnt, unbekanntes Projekt `404` statt
leerer Liste, fremder Lauf `404` mit demselben Text, Liste und Detail je Projekt vollständig
getrennt; `test_auth_guard.py` bleibt unverändert (Routerliste).

### S6 — Keine neue Sichtbarkeitsasymmetrie zwischen den beiden Nutzern

**Was gilt:** `export_runs`/`export_photos` bleiben ohne `user_id`; beide Endpunkte sind reine
Projekt-Projektionen ohne Owner-Filter, beide Nutzer erhalten byte-identische Antworten; das Modell
trägt kein Feld über `source_path`, `destination_path`, `copied`, `error` hinaus.

**Wofür:** Eine versehentlich eingeführte Nutzerdimension machte Exporte für die andere Person
unsichtbar oder suggerierte eine Trennung, die es nicht gibt.

**Nachweis:** `test_both_users_see_the_same_list_and_the_same_detail` (zwei JWTs, gleicher Rumpf)
und `test_the_detail_carries_exactly_the_frozen_fields` als Wächter gegen nachwachsende Felder.

### S7 — `copied` sagt nur, was das `COPY` bewiesen hat

**Was gilt:** `destination_path` wird genau einmal geschrieben, beim Anlegen der Zeile;
`worker/export.py` ist die einzige Schreibstelle. `copied` setzt ausschließlich der Erfolgszweig
nach Rückkehr von `copy()`; der Fehlerzweig setzt `error` und lässt `copied` auf `false`. Eine Zeile
mit `copied=true` **und** gesetztem `error` darf nicht entstehen.

**Wofür:** Ein `copied=true` ohne Datei ließe die Oberfläche „Übertragen“ behaupten, während das
Album eine Seite ohne Bild druckt; ein zweiter Schreiber auf `destination_path` benennt einen
bestehenden Lauf um und zerstört die Rückverfolgbarkeit. Ein falsches `false` ist ehrlich und
hinnehmbar, ein falsches `true` nie. Der Worker sieht über `ExportClient` nur `copy` und `mkcol` —
kein Verschieben, Überschreiben oder Löschen.

**Nachweis:** `test_worker_export.py`: Erfolg → `true`; Fehlschlag → `false` und `error`; Abbruch vor
dem ersten `COPY` → alle `false`; kein `copied` und `error` zugleich. `test_models.py` prüft per
Syntaxbaum, dass genau ein Modul `destination_path` schreibt.

### S8 — Fehlertexte tragen Status und Satz, keine Zugangsdaten, keine Umgebung

**Was gilt:** Was in `error`/`error_message` landet, ist eine `OpenCloudError`-Meldung (Statuscode
und Reason-Phrase, kein Header, kein Body, kein Token) oder ein fester deutscher Satz; kein `repr`,
kein Traceback, keine Settings-Werte, keine fremden Projektnamen.

**Wofür:** Diese Texte stehen in der API-Antwort und in der Oberfläche, teils dauerhaft in der
Datenbank; ein eingebetteter Traceback oder `settings`-Wert legte App-Token, DB-URL oder Host offen.

**Nachweis:** Der Detail-Endpunkt gibt einen vom Fake gesetzten `error` wörtlich zurück;
`test_the_error_message_never_contains_the_app_token` bleibt grün. Bekannte, nicht durch dieses
Feature geöffnete Lücke: die Reason-Phrase eines externen Systems wird unsaniert gespeichert und nur
als React-Textknoten gerendert.

### S9 — Keine neue Logzeile; Fremdtext erreicht das Log gar nicht

**Was gilt:** `export_plan.py`, `worker/export.py` und `api/export.py` führen keinen Logger; eine
künftige Zeile hält die geschlossene Feldmenge `project_id`, `run_id`, `photo_id`, Anzahlen,
Statuswort ein — nie `source_path`, `destination_path`, `target_path`, Projekt-/Eventname oder
`error`.

**Wofür:** Ein Dateiname aus WebDAV darf Zeilenumbrüche enthalten; im Logformular entstünden
gefälschte zweite Zeilen, und Pfade sowie Ortsnamen landeten dauerhaft in `docker compose logs`.

**Nachweis:** `test_the_export_modules_add_no_logging`: die drei Module importieren kein `logging`.

### S10 — Fremdtext erscheint als React-Textknoten, nie als Markup, Attribut oder Link

**Was gilt:** Zielname, Quelle, Fehlertext und `target_path` stehen ausschließlich als React-Kinder,
vollständig und ungekürzt; kein `dangerouslySetInnerHTML`, kein Attribut trägt diese Werte, kein
Link auf einen eingefrorenen Pfad.

**Wofür:** `source_path` und `error` sind fremder Text; als Markup, in `href`/`src`/`style`/`title`
oder als zusammengesetzter String würden sie zu XSS bzw. zu einer optischen Täuschung. Eine Kürzung
des Fehlertexts wäre eine stille Falschaussage.

**Nachweis:** Frontend-Tests mit feindlichen Werten (`<img src=x onerror=…>`, `\n`, `%0a`,
Bidi-Zeichen) prüfen, dass der Wert als `textContent` erscheint, kein Element erzeugt und in keinem
Attribut steht. Screenshots und PR-Anhänge entstehen weiterhin nur gegen synthetische Demo-Daten
(Prozessauflage des Sicherheitskonzepts zur Screenshot-Regel, kein automatisierter Nachweis).

### S11 — Migration und Backfill: Altzeilen sind Anzeige, nie Schreibziel

**Was gilt:** Kein Lesepfad gibt einen gespeicherten `destination_path` an `join_remote_path`,
`copy` oder ein Dateisystem weiter; kopiert wird ausschließlich der Plan des eigenen Laufs.
`copied` wird nur `true`, wenn `error IS NULL` **und** der Lauf `success` ist; für
`failed`/`cancelled` bleibt es `false`. Die Migration gibt keine Zeile aus.

**Wofür:** Der Backfill setzt `destination_path = relative_path` — Altläufe spiegeln die
Quellstruktur und erfüllen S1 nicht; vertraute ein künftiger Codepfad diesem Wert, käme der
Traversal-Pfad durch die Hintertür zurück. Ein zu großzügiges `copied` verfälschte die
Rückverfolgbarkeit, und eine ausgebende Migration schriebe Pfade ins CI-Log.

**Nachweis:** `test_migration_export.py` mit der Backfill-Matrix (success/ohne Fehler → `true`,
success/mit Fehler → `false`, failed und cancelled → `false`), NOT NULL nach dem Lauf, `downgrade`
ohne beide Spalten, `capsys` leer; ein neuer Lauf kopiert nur S1-konforme Pfade, auch wenn ein
Altlauf im Projekt existiert.

### S12 — Die neuen Modelle veröffentlichen keine Umgebungswerte

**Was gilt:** Beschreibungen an `ExportPhotoOut`, `ExportRunDetailOut` und am Listen-Endpunkt nennen
nur Verhalten an der HTTP-Grenze; `Field(examples=…)` nur synthetisch, wenn überhaupt; die Datei
entsteht ausschließlich über `backend/scripts/export_openapi.py`.

**Wofür:** Diese Texte landen in der eingecheckten, öffentlichen `openapi.json`; ein echter
Projektname, Pfad, Host oder Port wäre dauerhaft veröffentlicht.

**Nachweis:** Der bestehende `test_openapi_vertrag.py`-Sentinel bleibt grün, der Diff von
`backend/openapi.json` wird im Pull Request gelesen.

### Ohne Befund

Symlink und lokales Dateisystem: `destination_path` wird nur DB-Text und URL-Segment, kein lokaler
Schreibzugriff. SSRF unverändert (`webdav_url` aus der Konfiguration). Keine neuen Secrets, kein CSRF
(Bearer-Header). Ressourcenwirkung: `MKCOL` höchstens je Tag statt je Quellordner, `COPY` unverändert
je Foto; beide GETs sind DB-only. Wiederholtes Auslösen per gestohlenem JWT bleibt das im
Sicherheitskonzept akzeptierte Restrisiko.

### Fortschreibung des Sicherheitskonzepts

`specs/architecture/0003-securitykonzept.md` wird nachgetragen: die neue Angriffsfläche
„fremder Ortsname im Ziel-Dateinamen“ mit `export_plan.py::slug` als einziger Übergangsstelle, die
vier Anker (Zielpfad-Invariante, `Overwrite: F`, `copied` nur im Erfolgszweig und einziger
Schreiber von `destination_path`, projektgebundene Auflösung beider Lesepfade) und der Export-Dialog
unter der bestehenden Screenshot-Regel.

## Teststrategie

Drei Zusagen tragen die Story: Der Plan ist eine reine, deterministische Funktion; er ist
committet, bevor der erste Schreibzugriff läuft; und `copied` unterscheidet „geplant“ von
„kopiert“. Geprüft wird in der Reihenfolge der Umsetzung. Kürzel für dieses Kapitel: A = Aufbau,
T = Tageszuordnung, D = Dateiname, E = Event-Teil, W = Eindeutigkeit/Quelle/Wiederholbarkeit,
R = Rückverfolgbarkeit, F = Oberfläche aus dem UI/UX-Abschnitt; Zählung von oben innerhalb des
Blocks.

### Geschärfte Akzeptanzkriterien

| AK | Testscharfe Fassung |
|---|---|
| A1 | Tagesordner sind exakt die verschiedenen **Zieltage des Plans**, nicht die Quellordner; je Tagesordner genau ein `MKCOL`, aufsteigend, nach Wurzel- und Lauf-Ordner. Ein Tag, dessen einziges Foto später scheitert, behält seinen Ordner — Ordner entstehen aus dem Plan, nicht aus dem Kopiererfolg. |
| A2 | Im Lauf-Ordner liegen ausschließlich Tagesordner und kopierte Fotos; der Worker ruft nur `resolve_drive`, `mkcol`, `copy`. |
| A3 | Zwei Exporte desselben Projekts haben verschiedene `target_path`; der zweite ändert keine Zeile, keinen Zähler und keinen Status des ersten. |
| T1 | Gelesen wird `photos.taken_at` (bereits kamera-korrigiert), nie `taken_at_original`; ohne EXIF-Zeit ist es das Dateidatum. Ein Kamera-Versatz verschiebt den Zieltag. |
| T2 | Mit Event ist der Zieltag `calendar_day(event.started_at)` — auch bei unbenanntem Event; der Dateiname trägt dasselbe Datum wie der Ordner. |
| T3 | Ohne Event ist der Zieltag `taken_at.date()`; die Näherungsstufe von `event_for_time` gilt hier nicht. |
| T4 | Die Rangzeile schlägt das Enthaltensein: Nennt sie Event A, während die Zeit in Event B liegt, gilt A für Tag und Namensteil. |
| D1 | `<JJJJ-MM-TT>_<Nummer>[_<Event-Teil>]<endung>`; ohne Event-Teil entfällt auch der zweite Unterstrich; Datum = Zieltag. |
| D2 | Sortierschlüssel je Zieltag `(taken_at, relative_path)` aufsteigend; `photo_id` entscheidet nie; der Plan ist unabhängig von der Eingabereihenfolge (Permutationstest). |
| D3 | Nummer = 1-basierte Position in der sortierten Tagesliste, über Eventwechsel und Fotos ohne Event hinweg; sie steht im committeten Plan, ein gescheitertes Foto hinterlässt eine Lücke. |
| D4 | Breite = `max(3, len(str(n)))` mit `n` = Anzahl der **geplanten** Fotos des Tages; 999 → 3, 1000 → 4, 10000 → 5; lexikographische Ordnung = zeitliche. |
| D5 | Endung = letztes Suffix von `relative_path`, ASCII-kleingeschrieben, kein Formatwechsel. |
| D6 | Alle `destination_path` eines Exports sind paarweise verschieden. |
| E1 | NFC → ä/ö/ü/ß ausschreiben → feste Tabelle đ ł ø ħ æ œ → NFKD ohne kombinierende Zeichen → jede Folge außerhalb `[A-Za-z0-9]` zu genau einem `-` → Randstriche entfernen; Ergebnis nur `[A-Za-z0-9-]`, nie `--`. |
| E2 | Teilwahl wie `eventPlaceName`: `landmark_name` nur bei `place_kind='landmark'`, sonst `place_name`; leere Teile entfallen, vorhandene mit `-` verbunden. Vier Ausgänge: beide, nur Landmark, nur Ort, keiner. |
| E3 | Bleibt nichts übrig oder fehlt der Name, entfällt der Event-Teil; jedes Foto trägt höchstens einen. Ein unbenanntes Event bestimmt weiterhin den Zieltag. |
| E4 | Der verbundene Event-Teil wird bei 200 Zeichen gekappt, ein `-` am neuen Ende entfällt; der Zielname bleibt unter 255 Byte. |
| W1 | Der Export verändert die Quelle nicht: kein Download/Upload, kein Move/Delete, nur serverseitiges `COPY`. |
| W2 | Bei gleicher Auswahl, gleichen `taken_at`-Werten und gleichen Event-Zeilen entsteht dieselbe geordnete `destination_path`-Liste; nur `target_path` unterscheidet sich, frühere Läufe bleiben unverändert. |
| W3 | Das Ziel entsteht ausschließlich über `join_remote_path(webdav_url, f"{target_path}/{destination_path}")`; ein `..` im Quellpfad ist ein Einzelfehler, kein Laufabbruch. |
| R1 | Das Detail liefert **jede** Zeile als `source_path`, `destination_path`, `copied`, `error`, aufsteigend nach `destination_path`; `failed_photos` existiert nicht mehr. |
| R2 | Unbekannte Lauf-Id und Lauf eines fremden Projekts liefern denselben Status und denselben `detail`-Text; beide Nutzer desselben Projekts lesen denselben Lauf. |
| R3 | Die Liste liefert alle Läufe des Projekts, jüngster zuerst (`started_at desc, id desc`); ohne Exporte `200 []`, unbekanntes Projekt `404`. |
| R4 | Die Meldung nennt je Foto `source_path`, `destination_path` und `error`; das Frontend leitet keinen Namen her. |
| R5 | `copied` ist `false` bis zum erfolgreichen `COPY`; bei Teilfehler `false` plus `error`, der Lauf endet `success`; Abbruch: kopierte Zeilen `true`, übrige `false`; fatal vor dem ersten `COPY`: alle `false`. |
| R6 | Im Export-Ordner liegt keine Zuordnungsliste; die Zuordnung lebt ausschließlich in `export_photos` und wird über die API gelesen. |
| R7 | Migration: `destination_path` = `relative_path` für alle Bestandszeilen (nie NULL); `copied` nur `true` bei `error IS NULL` und Lauf `success`; beide Spalten NOT NULL, `copied` mit `server_default false`; `downgrade` droppt beide. |
| F1–F7 | Wie im UI/UX-Abschnitt: Auslöser genau bei gesetztem `last_export_run`; Archiv lädt beim Öffnen, filtert auf beendete Läufe, keine Umordnung; Aufklapper nur mit `target_path`, Detail je Lauf genau einmal; Fokus und Überschriftenleiter; drei Warntexte mit Liste als Geschwister; Fotozeilen je Tagesordner, das Zustandswort `Nicht übertragen` nur auf nicht kopierten Zeilen (kopierte tragen keins); Zustände und Wortlaute exakt. |

### Testebenen

| Ebene | Gegenstand | Ort | Abgrenzung |
|---|---|---|---|
| Unit (rein) | `slug`, `event_name_part`, `number_width`, `plan_export`, `event_containing` | `backend/tests/test_export_plan.py` (neu), `test_events_lookup_and_cells.py` | keine DB, keine Uhr, kein Zufall; Tabellen und Permutationen sind hier billig |
| Backend-Integration | `included_photos`, `run_export` gegen Fake-OpenCloud, API, Migration | `test_final_selection.py`, `test_worker_export.py`, `test_api_export.py`, `test_migration_export_tagesordner.py` (neu) | echte In-Memory-SQLite, externe Schnittstelle als Double, Socket-Sperre bleibt |
| Struktur/Vertrag | OpenAPI-Artefakt, Schema-Namen, Migrationskette, Modellspalten, Purität von `export_plan` | `test_openapi_vertrag.py`, `test_openapi_beschreibungen.py`, `test_migration_chain.py`, `test_models.py`, `tests/import_closure.py` | fängt stille Schema- und Kopplungsdrift |
| Frontend | `exportTexts`; `ExportSection`, `ExportArchive`, `ExportPhotoList`; `useExport`; API-Modul | `frontend/src/components/*.test.tsx`, `hooks/useExport.test.tsx`, `api/export.test.ts`, `utils/exportTexts.test.ts` | echter `QueryClient`, gemockte `api/*`-Module, keine Snapshots |
| E2E | kein neuer Fall | — | Fokusfalle und Esc sind in `useModalDialog`/`dialog.test.tsx` jsdom-testbar; Layout bleibt manuell |

### Edge Cases

`export_plan.py` (Unit): Breitenwechsel an 999/1000/10000; Slug-Tabelle mit den beiden
dokumentierten Beispielen, `MÖNCHSBERG`, zerlegtem `a` + Trema, `Fußweg`, `é`/`č`, `Đakovo Łódź
Ørsted Ħaġar Ægir Œuvre`, `C++ / C#`, `--`, Emoji und fremder Schrift (leer); Kappung an 200/201;
vier Ausgänge der Teilwahl inklusive `place_kind='coordinate'`; Mitternachts-Event; Rangzeile gegen
Enthaltensein; Zeit außerhalb jeder Spanne ohne Event (kein Näherungsrückfall); gleiche `taken_at`
mit `relative_path` als Tie-Break, `photo_id` invertiert (Permutation muss denselben Plan liefern);
Nummerierung über Eventwechsel hinweg; gleiche Dateinamen aus verschiedenen Quellordnern; Pfadform
(genau ein `/`, nur `[A-Za-z0-9_.-]`, kein `..`, kein Randstrich); leere Auswahl → `[]`.

`events.event_containing`: innen, beide Grenzen inklusiv, Nähe schlägt nicht, Berührung
(`ended_at(A) == started_at(B)`) entscheidet auf das frühere Event, zwei enthaltende Spannen →
frühere `started_at`, außerhalb → `None`, Permutation. `TestEventForTime` bleibt grün.

`run_export`: fataler Fehler vor dem ersten `COPY` → alle Zeilen existieren mit
`destination_path` und `copied=False`, Lauf `failed`; `MKCOL` exakt Wurzel, Lauf-Ordner, dann
Tagesordner aufsteigend; `dest_url` je Foto exakt aus `join_remote_path`; Kopierreihenfolge =
Planreihenfolge; mittleres Foto scheitert → `001`, `003`; Abbruch nach Fotos; Quelle oder Event
später geändert → Schnappschuss unverändert; Mitternachts- und Umlautfall Ende-zu-Ende;
`relative_path` mit `..` → Einzelfehler, Lauf `success`; keine Zusatzdatei; Zähler aus dem Plan.

API: jede Zeile und die Reihenfolge `ORDER BY destination_path`; `copied`-Matrix; leerer Lauf →
`photos: []`; 404-Gleichheit; Listenreihenfolge inklusive gleicher `started_at`; Liste ohne Token
abgelehnt; OpenAPI-Shape ohne zweite Modellkopie.

Migration: exakter Spaltensatz, NOT NULL, `copied`-Backfill-Matrix (success/ohne Fehler `true`,
success/mit Fehler `false`, cancelled/failed `false`), Default in Modell und Migration,
`downgrade`, `project_graph.py` mit `destination_path` (sonst bricht die Projektlöschung an NOT
NULL).

Frontend: Wortlaut-Tabelle in `exportTexts`; Archiv lädt beim Öffnen genau einmal, bei erneutem
Öffnen neu, kein Polling; Detail erst beim ersten Aufklappen und nur einmal; Fokus (Erstfokus
`Schließen`, Esc, Rückgabe an den Auslöser, kein Fokusverlust beim Auf-/Zuklappen, jedes Öffnen
zugeklappt); h2/h3/h4; Gruppen je Tagesordner; `copied=false` ohne `error` zeigt `Nicht
übertragen` ohne Fehlertext; keine Links auf eingefrorene Pfade; feindlicher Fehlertext bleibt
Textknoten.

### Bestehende Prüfungen, die sich ändern

- `test_worker_export.py::test_subfolders_get_one_deduplicated_mkcol_each` wird durch den
  Tagesordner-Test ersetzt, nicht angepasst.
- `test_worker_export.py::test_a_photo_whose_name_violates_the_path_rules_is_a_single_failure` wird
  gelöscht: Er pinnt `relative_path` als Zielpfad. Die Zielpfad-Sicherheit wandert als
  Zeichenvorratstest nach `test_export_plan.py`; die Quellabwehr deckt
  `test_opencloud_client.py::test_join_rejects_parent_traversal_segment`.
- Alle Ziel-Assertions in `test_worker_export.py` und die `failed_photos`-Fälle in
  `test_api_export.py`/`ExportSection.test.tsx` werden auf `destination_path` bzw. `photos`
  umgestellt; Fixtures bekommen beide neuen Spalten, `TestAuth` den Listen-Endpunkt.
- `test_final_selection.py` liest über `.photos` und prüft `run_id`, `taken_at`,
  `ranked_event_id`.
- Unverändert bleiben `test_auth_guard.py`, `test_migration_export.py` (prüft `0b9d6f8d620b`),
  `test_migration_chain.py`, `test_project_deletion.py`, `TestEventForTime`,
  `test_export_preview_returns_the_included_count` und
  `test_the_export_trigger_without_a_selection_creates_no_run`.

### Bewusst nicht automatisiert

Echter OpenCloud-`COPY`/`MKCOL` samt Byte-Gleichheit Original↔Kopie (manueller Smoke vor dem Merge
mit Umlaut-Event, Mitternachts-Event und Kamera-Versatz); Export mit 1000 echten DB-Zeilen (die
Breitenregel belegt der reine Plantest); Layout bei 360 px und `break-all` (jsdom hat keine
Layout-Engine); Screenreader-Verhalten im echten Browser; Datenwirkung der Migration gegen echtes
Postgres, weil `upgrade()` Datenschritte enthält, die `create_mock_engine` nicht rendert — der
Boolean-Default wird über den SQLite-Migrationstest und den Compose-Smoke abgesichert.

### Ergänzungsbedarf Testkonzept

`specs/architecture/0002-testkonzept.md` wird beim Umsetzen nachgezogen: die bestehende
Export-Sektion (Ziel `Lauf-Ordner/relative_path`, `MKCOL` je Quellordner) ist durch ADR 0156
teilweise überholt und wird entsprechend markiert, `copied` kommt als Zusage hinzu; neu eine
Backend-Sektion „Ein eingefrorener Zielplan“ (reine Funktion mit Puritätswächter,
Permutationsnachweis, Plan-Commit vor dem ersten Schreibzugriff, Tagesordner statt Quellspiegel,
`copied` und Lücken, `ORDER BY destination_path`, `IncludedSelection`); beim Dialog-/Aufklapp-Muster
zwei Sätze zu Detailabruf beim Aufklappen und unveränderter Serverreihenfolge. Die
Postgres-DDL-Grenze dieser Revision wird dort als Grenze benannt, nicht als neues Muster.

## Offene Fragen

Keine.

## Out of Scope

- RAW-Partner und Bearbeitungsdateien (#600; dort gilt: ein RAW-Partner bekommt denselben neuen
  Namen wie sein Foto).
- Ordner oder Nummerierung je Event statt je Tag.
- Ein wählbares Namensschema.
- Ändern der Originale oder ihrer Metadaten; Umwandlung des Dateiformats.
