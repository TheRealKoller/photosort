# 0156 - Export: Zielname aus Tag, Nummer und Event, vor der Übertragung eingefroren

**Status:** Accepted
**Datum:** 2026-11-30
**Bezug:** Issue [#601](https://github.com/TheRealKoller/photosort/issues/601), Spec 0601. Löst ADR
[`0136`](./0136-export-der-endauswahl-als-serverseitiges-copy-in-einen-eigenen-ordner.md) teilweise
ab: In Punkt 2 entfällt der Absatz „Der Zielordner bildet die Quell-Unterordnerstruktur ab“, in
Punkt 3 die Aussage „`relative_path` … zugleich Zielpfad“. Alles Übrige dort gilt weiter.

## Kontext

Bisher spiegelt der Export die Quellordner und behält die Kameranamen. Für den Albumbau sollen die
Fotos in Tagesordnern liegen und chronologisch benannt sein, nach korrigierter Aufnahmezeit und mit
dem Tag, den der Album-Entwurf einem Event gibt. Events sind Laufartefakte. Jeder Lauf und jeder
Versatz-Neuaufbau schreibt sie neu. Die Zuordnung von Quelle zu Ziel muss das überdauern.

## Entscheidung

### 1. Der Zielpfad steht im Schnappschuss, bevor das erste `COPY` läuft

`export_photos` bekommt zwei Spalten:

- `destination_path` (NOT NULL): `<JJJJ-MM-TT>/<Dateiname>`, relativ zu `export_runs.target_path`.
- `copied` (NOT NULL, Vorgabe `false`): ist erst nach einem erfolgreichen `COPY` gesetzt.

`relative_path` bleibt der eingefrorene Quellpfad und ist kein Zielpfad mehr. Der Worker plant alle
Fotos des Laufs, schreibt alle Zeilen samt `destination_path` und committet. Erst danach beginnen
`MKCOL` und `COPY`, und kopiert wird ausschließlich nach `destination_path`.

**Was gilt:** `destination_path` wird nur beim Anlegen der Zeile geschrieben. `copied` schreibt nur
der erfolgreiche `COPY`-Zweig des Workers. **Bei Verletzung:** Ein gescheitertes Foto verschöbe die
Nummern der übrigen. Ein abgebrochener Lauf zeigte außerdem Namen als vorhanden, die es auf
OpenCloud nie gab.

Die Migration setzt in Bestandszeilen `destination_path = relative_path`. Das war ihr Ziel nach
ADR 0136. `copied` wird dort `true`, wenn die Zeile kein `error` trägt und ihr Lauf `success` ist.
Für abgebrochene Altläufe ist `copied` unbekannt und bleibt deshalb `false`.

### 2. Tag und Event: die vorhandenen Regeln, ohne Rückfall aufs nächste Event

Ein Foto gehört zum Event seiner Rangzeile im Lauf der Endauswahl. Ohne Rangzeile gehört es zu
dem Event, dessen Spanne seine Aufnahmezeit enthält. Bei Berührung gewinnt das frühere Event. Diese
Enthaltensein-Stufe wird als `events.py::event_containing(spans, taken_at)` aus `event_for_time`
herausgelöst, und `event_for_time` ruft sie selbst als erste Stufe auf. Hat ein Foto ein Event, ist
sein Tag `events.calendar_day(event.started_at)`. Sonst ist es `taken_at.date()`. `taken_at` ist
bereits kamera-korrigiert und fällt schon jetzt auf das Dateidatum zurück.

Die zweite Stufe von `event_for_time` ist der Rückfall aufs nächstgelegene Event. Sie gilt für den
Export **nicht**. **Was gilt:** Ein Foto ohne eigenes Event landet im Ordner seines Datums und
bekommt keinen Event-Teil. **Bei Verletzung:** Ein Foto aus dem Bildbestand an einem Tag ohne
Events landete im Ordner eines fremden Tages. Das widerspricht der Tageszuordnung der Story.

### 3. Nummer, Reihenfolge, Dateiname

Innerhalb eines Tages wird nach `(taken_at, relative_path)` sortiert. `relative_path` ist im
Projekt eindeutig und übersteht einen Neuscan. Serienbilder aus derselben Sekunde behalten so ihre
Dateinamenfolge. Die Nummer beginnt bei 1. Ihre Breite ist `max(3, Stellen der Fotoanzahl des
Tages)` und für den ganzen Tag gleich. Der Dateiname lautet `<Tag>_<Nummer>[_<Event-Teil>]<Endung
in Kleinbuchstaben>`. Tag und Nummer machen ihn innerhalb eines Laufs eindeutig.

### 4. Der Event-Teil: die Teile des Entwurfsnamens, auf `[A-Za-z0-9-]` gebracht

Die Teile wählt dieselbe Regel wie `frontend/src/utils/timeOfDay.ts::eventPlaceName`: `landmark_name`
nur bei `place_kind = 'landmark'`, danach `place_name`. Jeder Teil wird für sich umgewandelt, und
leere Teile entfallen. Die übrigen werden mit `-` verbunden. Die Komma-Form setzt der Server nicht
zusammen. **Was gilt:** Für dieselbe Event-Zeile ergibt `export_plan.py::event_name_part` dasselbe
wie die Umwandlung von `eventPlaceName`. Die Tests beider Seiten führen dieselben vier Ausgänge.
**Bei Verletzung:** Dateiname und Überschrift benennen dasselbe Event verschieden.

1. NFC zuerst: Eine zerlegt gelieferte Schreibweise (`a` + Trema) muss die Umlautregel treffen.
2. ä, ö, ü und ß werden ausgeschrieben, auch in Großschreibung.
3. Eine feste Tabelle löst Buchstaben auf, die nicht zerlegbar sind (đ ł ø ħ æ œ, auch groß).
4. NFKD, danach entfallen die kombinierenden Zeichen.
5. Jede Folge außerhalb von `[A-Za-z0-9]` wird zu `-`, Bindestriche an den Rändern entfallen.

Ein leeres Ergebnis heißt: kein Event-Teil. Ist der Event-Teil länger als
`EVENT_NAME_PART_MAX_LENGTH = 200`, wird er dort abgeschnitten, und ein Bindestrich am neuen Ende
entfällt. **Was gilt:** Ein Dateiname bleibt unter 255 Byte, der Grenze eines Namenssegments in
WebDAV-Speichern. **Bei Verletzung:** Das `COPY` eines Fotos aus einem Event mit zwei langen,
umlautreichen Namen scheiterte bei jedem Export. Die Namensgrenzen der Quelle reichen nicht aus:
2 × 80 Zeichen können durch das Ausschreiben fast doppelt so lang werden.

**Was gilt:** Ein Zielpfad enthält ausschließlich `[A-Za-z0-9_.-]` und genau ein `/`.
`join_remote_path` bleibt der einzige Weg in den `Destination`-Header. **Wofür:** Landmark- und
Ortsnamen sind fremd erzeugter Text, der hier erstmals in einen Schreibpfad gelangt. **Bei
Verletzung:** Steuerzeichen, `/` oder `..` aus fremdem Text erreichten den Header oder den
Zielbaum.

### 5. Lesen: jedes Foto jedes Exports

`GET /projects/{id}/exports/{run_id}` liefert `photos` mit `source_path`, `destination_path`,
`copied` und `error`, sortiert nach `destination_path`. Das Feld ersetzt `failed_photos` ohne
Übergangsform. `GET /projects/{id}/exports` listet die Läufe des Projekts als `ExportRunSummary`,
den jüngsten zuerst. Beide Endpunkte hängen am bestehenden Router mit seinem Torwächter.

## Konsequenzen

- Eine Migration, die zwei Spalten anlegt und füllt. Keine neue Tabelle, `project_deletion.py`
  bleibt unverändert.
- `final_selection.included_photos` liefert zusätzlich die Lauf-Id sowie je Foto `taken_at` und die
  Event-Id seiner Rangzeile. Endauswahl und Events kommen damit aus **demselben** Lauf.
- `docs/architecture.md` beschreibt Tagesordner statt der gespiegelten Quellstruktur.
