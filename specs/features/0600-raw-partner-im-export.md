# 0600 - RAW-Dateien beim Export der Endauswahl mitnehmen

**Status:** Implemented ([PR #679](https://github.com/TheRealKoller/photosort/pull/679))
**Erstellt:** 2026-12-01
**Bezug:** [Issue #600](https://github.com/TheRealKoller/PhotoSort/issues/600)
**Umfang:** leicht über dem Richtwert, weil vier Konsultationen (Architektur, UI/UX, Security, Test)
jeweils eigene Muss-Kriterien tragen.

## Ziel

Wer ein Albumfoto später nachbearbeiten will, braucht die Rohdatei. Künftig nimmt der Export zu
jedem Foto der Endauswahl dessen RAW-Partner samt Bearbeitungsdatei mit, im selben Zielordner.
Weil RAW-Dateien groß sind, lässt sich das vor dem Auslösen abschalten. RAW-Dateien erscheinen
weiterhin nicht in Sichtung, Bewertung, Ausschuss, Kuratierung oder Endauswahl.

## User Story

Als einer der beiden Nutzer eines Projekts möchte ich beim Export der Endauswahl wählen können,
dass zu jedem Foto auch die zugehörige RAW-Datei mit in den Zielordner kommt, ohne sie in
PhotoSort sichten oder auswählen zu müssen, damit ich für jedes Albumfoto die Rohdatei zur
Nachbearbeitung griffbereit habe.

## Akzeptanzkriterien

- [ ] **P1 Paar:** Partner ist nur ein Eintrag im Elternordner des Fotos (`Depth: 1`), keine
      Sammlung, mit exakt `<Stamm><Rest>`. Stamm = Fotoname ohne letzte Endung, zeichengenau.
      Gleichnamige Dateien in Nachbar-, Unter- oder Oberordnern sind keine Partner.
- [ ] **P2 RAW-Formate:** RAW-Endungen sind genau cr2, cr3, nef, arw, raf, orf, rw2, dng; Endung
      zählt ohne Rücksicht auf Groß-/Kleinschreibung, nur ASCII-kleingeschrieben verglichen.
      `RAW_EXTENSIONS` und `IMAGE_EXTENSIONS` bleiben disjunkt.
- [ ] **P3 Jedes Foto:** Die Regel gilt für jede Endung aus `IMAGE_EXTENSIONS`. Ein Foto, dessen
      Endung außerhalb liegt (Planzeile mit `error`), bekommt keine Begleitdateien.
- [ ] **P4 Mehrere RAW-Varianten:** Alle Treffer werden mitgenommen, je Treffer eine Zeile
      `kind=raw`. Reihenfolge: RAW nach Name, danach Bearbeitungsdateien nach Name.
- [ ] **P5 Bearbeitungsdatei:** `<Stamm>.<R>.xmp` nur, wenn exakt `<Stamm>.<R>` als RAW-Partner
      gefunden wurde; `<Stamm>.xmp` nur, wenn das Foto mindestens einen RAW-Partner hat. Beides ist
      `kind=sidecar`. Nie Begleiter: `.xmp` ohne RAW, `.mov`, `.mp4`, `.tif`, `.CR2.bak`, ein
      Nachbarfoto wie `<Stamm>.jpeg` neben `<Stamm>.jpg`.
- [ ] **S1 Schalter:** `POST …/export` verlangt `{"include_raw": bool}`; ohne Body oder mit
      Zusatzfeld `422`. Der Wert steht an `export_runs.include_raw`. Bei `false`: kein Listing,
      keine Zeile mit `kind≠photo`, beide RAW-Zähler `0`, und die Folge der `MKCOL`/`COPY`-Aufrufe
      ist identisch zum Stand vor dieser Spec.
- [ ] **S2 Fehlendes RAW:** Kein Partner heißt keine Zeile, kein `error`. Ohne jeden Partner endet
      der Lauf `success` mit `raw_count = 0`.
- [ ] **S3 Nur zur Endauswahl:** Ein RAW, dessen Foto nicht zur Endauswahl gehört, und ein RAW
      ohne Foto erzeugen weder Zeile noch `COPY`. Begleitzeilen entstehen nur zu kopierbaren
      Planzeilen.
- [ ] **Z1 Ablage im Ziel:** Begleitdateien liegen im selben Tagesordner wie ihr Foto, unter dem
      neuen Namen ihres Fotos mit ihrer ursprünglichen Endung:
      `<Zielpfad des Fotos ohne Endung><Rest der Quelle>`, Rest in der Schreibweise der Quelle
      (`.CR2`, `.CR2.xmp`, `.xmp`). `relative_path` ist `<Elternordner>/<Name aus dem Listing>`.
- [ ] **Z2 Eindeutigkeit:** Alle `destination_path` eines Laufs sind paarweise verschieden, auch
      bei `IMG_1.jpg`/`IMG_1.heic` in einem Ordner. Jeder Zielname bleibt bei höchstens 236 Byte,
      `[A-Za-z0-9_.-]`, genau ein `/`.
- [ ] **Z3 Unverändert:** Je Begleitzeile genau ein `COPY`, Quelle = `relative_path`, Ziel nur über
      `join_remote_path`, `Overwrite: F`. Kein Download, Upload, Move oder Delete, kein `MKCOL`
      über die Tagesordner des Plans hinaus.
- [ ] **N1 Anzahl vorher:** `GET …/export-preview/raw` liefert `raw_count` = Zahl der
      `kind=raw`-Treffer über alle kopierbaren Fotos, Bearbeitungsdateien zählen nicht. Ein RAW,
      das zwei Fotos mit gleichem Stamm dient, zählt zweimal. Leere Auswahl → `0` ohne Netzzugriff.
      `GET …/export-preview` bleibt ohne Netzzugriff.
- [ ] **N2 Anzahl vorher:** Jeder `OpenCloudError` ergibt `503` mit festem `detail` ohne
      Fehlertext; unbekanntes Projekt dieselbe Antwort wie bei `export-preview`.
- [ ] **N3 Anzahl nachher:** `raw_count` steht vor dem ersten `MKCOL`; `raw_exported_count` zählt
      genau die `kind=raw`-Zeilen mit `copied=true`. Foto- und Fehlerzähler zählen nur
      `kind=photo`. Beide neuen Felder plus `include_raw` erscheinen in `ExportRunSummary`.
- [ ] **F1 Fehler:** Scheitert eine Begleitdatei, bekommt nur ihre Zeile `error`, der Lauf endet
      `success`, Foto- und Fehlerzähler bleiben unverändert, das Foto bleibt kopiert. Scheitert das
      Foto, werden seine Begleitdateien trotzdem kopiert. Nie `copied=true` und `error` zugleich.
- [ ] **F2 Fehler:** Scheitert ein Listing, endet der Lauf `failed`, bevor `MKCOL` oder `COPY` lief;
      die Fotozeilen bleiben mit `copied=false` stehen.
- [ ] **F3 Fehler:** `cancel_requested` wird vor jedem `COPY` geprüft; ein Abbruch nach dem
      Foto-`COPY` lässt dessen Begleitdateien ungeschrieben. `raw_exported_count` ist in allen
      Fehler- und Abbruchzweigen persistiert.
- [ ] **F4 Nachvollziehbar:** Das Detail liefert je Zeile `kind`, `source_path`,
      `destination_path`, `copied`, `error`, sortiert nach `destination_path`. `include_raw` steht
      am Lauf; Bestandsläufe lesen sich als `false`/`photo`/`0`.
- [ ] **U1 Sonst unverändert:** Scan, `IMAGE_EXTENSIONS`, Sichtung, Bewertung, Ausschuss,
      Kuratierung und Endauswahl bleiben ohne Codeänderung (bestehende Pins und Filtertests).
- [ ] **U2 Oberfläche:** wie im Abschnitt UI/UX, Wortlaute in `utils/exportTexts.ts`.

## Datenmodell-Bezug

`export_photos.kind` (`photo`/`raw`/`sidecar`, `default "photo"`), `export_runs.include_raw`
(`false`), `export_runs.raw_count`, `export_runs.raw_exported_count` (`0`). Neue Revision über
`scripts/nummern.py migration export-raw-partner`, `down_revision` ist der tatsächliche Head.
Keine neue Tabelle; `project_deletion.py` bleibt unverändert, weil Begleitzeilen wie Fotozeilen
über `export_photos` gelöscht werden.

## Architektur / Umsetzung

Festgelegt in [`ADR 0157`](../decisions/0157-raw-partner-beim-export-im-quellordner-ermittelt-unter-dem-zielnamen-ihres-fotos.md).

| Frage | Antwort |
|---|---|
| Wo ermittelt | Beim Export, je Elternordner ein `PROPFIND` mit `Depth: 1`; Scan, `IMAGE_EXTENSIONS` und Fotodatenmodell unverändert, keine Index-Tabelle |
| Wer entscheidet „Partner“ | nur `export_plan.py::companions_of(photo_relative_path, folder_file_names)` |
| Wer listet | nur `export_source.py`; Vorschau und Worker rufen dieselben Funktionen |
| Name im Ziel | `<Zielpfad des Fotos ohne Endung><Rest der Quelle>`, Rest in Quellschreibweise |
| Schalter | `export_runs.include_raw`, von der API gesetzt, vom Worker gelesen |
| Zählung | `raw_count`/`raw_exported_count` zählen nur `kind=raw`; Foto- und Fehlerzähler bleiben Fotozähler |

**`companions_of`.** Drei Restformen: `.<R>` mit `R` ∈ `RAW_EXTENSIONS` → `raw`; `.<R>.xmp` nur bei
exakt gefundenem `<Stamm>.<R>` → `sidecar`; `.xmp` nur bei mindestens einem RAW-Partner →
`sidecar`. Einträge mit `is_collection` zählen nie. Rückgabe: RAW nach Name, dann Sidecars nach
Name. Fotoendung außerhalb `IMAGE_EXTENSIONS` → leer.

**Datenfluss.** `GET …/export-preview` unverändert. Neu `GET …/export-preview/raw` →
`ExportRawPreviewOut { raw_count }`: `_ensure_project`, `included_photos` (leer → `0` ohne Netz),
`export_source.resolve_project_drive`, `export_source.list_parent_folders`, Summe der
`raw`-Treffer; `OpenCloudError` → `503` fester Satz; Client aus `api/deps.py::get_opencloud_client`.
`POST …/export` bekommt `ExportTriggerIn { include_raw: bool }` (`extra="forbid"`).

Worker `worker/export.py::run_export`: unverändert bis zum ersten Commit (Plan, Fotozeilen,
`photo_count`); dann `resolve_project_drive` (mithin der bisherige Drive-Abgleich mit derselben
Meldung). Nur bei `include_raw`: `list_parent_folders` (je verschiedenem Ordner ein
`client.list_folder(…, depth="1")`, begrenzt parallel über
`settings.opencloud_folder_count_concurrency`), `plan_companions` → `PlannedCompanion(photo_id,
kind, relative_path, destination_path)`, Begleitzeilen einfügen plus `raw_count`, zweiter Commit.
`MKCOL` unverändert. `COPY` in Planreihenfolge je Foto: Foto, RAW, Sidecar; Erfolg setzt
`copied=True` und zählt `raw_exported_count` nur bei `kind=raw`; Fehler schreibt `error` nur in die
eigene Zeile. Commit-Blöcke zählen `COPY`s, nicht Fotos. `ExportRunSummary` (in `api/projects.py`,
damit auch `last_export_run` und Archivliste) bekommt `include_raw`, `raw_count`,
`raw_exported_count`; `ExportPhotoOut` bekommt `kind`.

**Dateien.** Neu `backend/src/photosort/export_source.py` (`resolve_project_drive`,
`list_parent_folders`; importiert nie `api/` oder `worker/`, kein Logger) und die
Alembic-Revision. Geändert `export_plan.py`, `models.py`, `worker/export.py`, `api/export.py`,
`api/projects.py`, `backend/openapi.json`, `docs/architecture.md`; Frontend
`api/generated/schema.d.ts`, `api/types.ts`, `api/export.ts` (`triggerExport(projectId, includeRaw)`,
`getExportRawPreview`), `hooks/useExport.ts` (Query `['export-preview-raw', projectId]`, aktiv nur
bei eingeschaltetem Schalter und nicht leerer Auswahl), `components/ExportSection.tsx`,
`ExportPhotoList.tsx`, `ExportArchive.tsx`, `utils/exportTexts.ts`.

**Reihenfolge.** Migration und Modell → `export_plan` → `export_source` (inkl. Umzug des
Drive-Abgleichs) → Worker → API → `openapi.json` → Frontend → `docs/architecture.md`.

**Bewusst geänderte Bestandsprüfungen.** Alle `POST …/export`-Aufrufe senden
`{"include_raw": false}` (ohne Body `422`); der Fake-Client des Workers bekommt `list_folder`, Fälle
mit `include_raw` laufen über einen wartenden Lauf (`run_id`); Feldwächter bekommen `kind`;
`test_openapi_vertrag.py` den neuen Endpunkt und Body; `project_graph.py` eine Begleitzeile;
Frontend-Erwartungen an `triggerExport` bekommen `includeRaw`.

## UI/UX

Kein `## Design`-Block, `design/penpot/views.json` ohne Export-Eintrag; diese Lücke ist im
Design-System vermerkt und bleibt offen.

**Vorher.** Im Block: `h2` „Export“ → Auswahlkästchen (`ui/checkbox.tsx`, kein `Switch`:
laufbezogene Entscheidung, keine Dauereinstellung) → Auslöser mit Anzahlzeile → Lauf-,
Bestätigungs- und Fehlerbereich → „Exporte anzeigen“. Beschriftung „RAW-Dateien samt
Bearbeitungsdateien mitnehmen“, ganze Zeile anklickbar, keine Erklärzeile. Grundstellung **an**,
lokaler Zustand, nicht gespeichert; „Erneut exportieren“/„Erneut versuchen“ nehmen den aktuellen
Stand. `disabled` während `isBusy`, nicht ausgeblendet.

Anzahlzeile: leer → „Die Endauswahl ist leer — es gibt nichts zu exportieren“ (keine RAW-Abfrage);
Kästchen aus → `24 Fotos`; an, lädt → `24 Fotos · ` + `<span role="status">RAW-Dateien werden
gezählt…</span>`; an, fertig → `24 Fotos · 12 RAW-Dateien` (bzw. `1 RAW-Datei` / `keine RAW-Dateien`);
an, `503` → `24 Fotos` plus `Alert variant="warning"` „Die RAW-Dateien konnten nicht gezählt
werden.“ mit dem festen Serversatz und `onRetry` → `refetch()` „Erneut versuchen“. Die Fotozahl
hängt nie an der RAW-Abfrage; der Auslöser bleibt bei Laden und Fehler bedienbar. Kästchen aus
blendet RAW-Teil und Warnung sofort aus.

**Nachher.** Ein Helfer `exportRawSummary(run)`, benutzt in Bestätigung, Abbruchblock und Archiv:
`include_raw=false` → „Ohne RAW-Dateien“; `raw_count>0` → „{raw_exported_count} von {raw_count}
RAW-Dateien mitgenommen“; `raw_count=0` und `success` → „Mit RAW-Dateien — keine gefunden“; sonst
„Mit RAW-Dateien“ (Lauf hat nie gelistet, behauptet keine Vollständigkeit). Erfolg: bisheriger
Fotosesatz, darunter eigener `<p>` mit der RAW-Zeile. Abbruch mit `target_path`: nach „… kopiert.“,
vor dem Ordner-Hinweis; ohne `target_path` keine RAW-Zeile. Fehlgeschlagen: keine RAW-Zeile.

**Fehlerliste.** Gefiltert über `error !== null`, alle Arten. Titel: gibt es Fotozeilen mit Fehler,
`failedPhotosTitle` wie bisher, Zähler und Nenner nur `kind==='photo'`; sonst
`failedCompanionsTitle(n)` („1 RAW- oder Bearbeitungsdatei konnte nicht übertragen werden“ /
„{n} …“). Variante bleibt `warning`.

**Zeilen.** `kind≠photo` tragen unter dem Zielnamen eine eigene Zeile `<p className="text-sm
text-text">` mit „RAW-Datei“ bzw. „Bearbeitungsdatei“ (`EXPORT_KIND_LABELS`); Fotozeilen kein
Art-Wort. Kein Symbol, keine Farbe, keine Einrückung, keine Schachtelung. Danach wie bisher Quelle,
„Nicht übertragen“, Fehlertext — auch in der Fehlerliste. Gruppenkopf `{Ordner} · {n} Fotos`
zählt nur Fotos, bei RAW-Zeilen folgt `· {m} RAW-Dateien` (`rawFileCountLabel`). Archiv je Lauf:
`exportRawSummary(run)` als eigene Zeile, nur bei `target_path !== null`.

**Wortlaute (`utils/exportTexts.ts`).** `EXPORT_RAW_TOGGLE_LABEL` „RAW-Dateien samt
Bearbeitungsdateien mitnehmen“; `EXPORT_RAW_PREVIEW_LOADING` „RAW-Dateien werden gezählt…“;
`EXPORT_RAW_PREVIEW_ERROR` „Die RAW-Dateien konnten nicht gezählt werden.“; `rawFileCountLabel(n)`;
`exportRawSummary(run)`; `failedCompanionsTitle(n)`; `EXPORT_KIND_LABELS`. Keine neuen Tokens oder
Symbole; in `0004-design-system.md` ergänzt: „Art einer Begleitzeile als Wort unter dem Namen, nur
außerhalb des Normalfalls; Zähler im Gruppenkopf zählen nur Fotos“.

## Security

Kein Blocker. Vier neue Flächen: fremder Dateiname im Exportplan, erstmaliges Lesen des
API-Prozesses auf OpenCloud, neuer Endpunkt mit Fremdsystem-Fehlern, `PROPFIND`-Zahl je
Auswahlgröße. Anker: `export_plan.py::companions_of` als einzige Übergangsstelle,
`export_source.py::list_parent_folders` als einziger Lister.

- **M1.1** `companions_of` bekommt nur den Fotopfad und die Namen desselben Elternordners; fremde
  Ordner können strukturell kein Partner sein.
- **M1.2** Stamm zeichengenau; Endung nur ASCII-kleingeschrieben (`_ASCII_LOWER`, nicht
  `str.lower()`/`casefold()`). `%2e%2e`, CR/LF, NUL, Bidi, Homoglyphen und `..` matchen nicht.
- **M1.3** `is_collection` schließt aus — sonst kopierte ein Ordner `<Stamm>.CR2` per `COPY`
  (ohne `Depth`-Header) einen ganzen Baum.
- **M1.4** Zielbildung nutzt aus dem Listing nur den gematchten Rest, nie den Namen als Ganzes und
  nie den `href`; der Quellpfad läuft über `join_remote_path`.
- **M1.5** Fotoendung außerhalb `IMAGE_EXTENSIONS` → keine Begleitzeilen.
- **M1.6** Vorschau und Worker rufen dieselbe Funktion und dieselbe Liste; Endungsmengen bleiben
  disjunkt.
- **M2.1–M2.5** Fotoanteil des Ziels aus dem Plan, nie aus dem Listing; Zielname ≤ 236 Byte; nur
  `[A-Za-z0-9_.-]`; `Overwrite: F` bleibt (Kollision = sichtbarer Einzelfehler, keine stille
  Überschreibung); `copied` setzt nur der Erfolgszweig, Foto- und Fehlerzähler bleiben unberührt.
- **M3.1–M3.5** Jeder `OpenCloudError` in der Vorschau → `503` mit einem festen Satz, kein
  `str(exc)`, kein Log; kein Teilzähler (ein gescheiterter Ordner → `503`, nie `200` mit kleinerer
  Zahl); `404` vor dem ersten Netzzugriff; `export_source.py` im No-Logging-Wächter; Antwort trägt
  nur `raw_count`.
- **M4.1–M4.5** Endpunkt im `export.router` (Torwächter, `test_auth_guard.py`), nur Projekt-Id aus
  dem Pfad, `_ensure_project`, Space aus `opencloud_drive_id`, Drive-Abgleich vor dem ersten
  `PROPFIND`, identische Zahl für beide Nutzer.
- **M5.1–M5.6** Ein `PROPFIND` mit `Depth: 1` je verschiedenem Ordner, keine Rekursion, begrenzte
  Parallelität über `opencloud_folder_count_concurrency`; nur Namen zurück; keine offene
  Transaktion während der Netzwartezeit; Frontend pollt nicht; ein Fehler beendet Vorschau (`503`)
  bzw. Lauf (`failed`) statt einer Teilmenge.
- **Ohne Befund:** kein neuer Schreibpfad, kein neues Secret, XMP wird nie geparst, `kind` ist ein
  geschlossener Wert als Textknoten, keine Sichtbarkeitsasymmetrie, `ExportClient` bleibt schmal
  (`resolve_drive`, `list_folder`, `mkcol`, `copy`), keine neue Logzeile,
  `export_source.py` importiert nie `api/`/`worker/`.

**Restrisiko:** Ein gestohlenes JWT füllte den OpenCloud-Speicher schon vorher; RAW vergrößert das
Volumen je Lauf, nicht die Schadensklasse. Eine Obergrenze „RAW je Lauf“ wäre eine
Produktentscheidung und ist nicht vorweggenommen.

## Teststrategie

- **Unit rein** (`test_export_plan.py`): `RAW_EXTENSIONS`, `companions_of`, `plan_companions` als
  Tabellen und Permutationen; feindliche Listing-Namen (`..`, `a/b`, `%2e%2e`, `\`, CR/LF, NUL,
  U+202E, Zero-Width, kyrillisches `С`, `...`, leerer Rest, `.xmp` ohne RAW, `<Stamm>.CR2` als
  Sammlung), Stamm mit Punkt (`a.b.jpg`→`a.b.CR2`, nicht `a.CR2`), Schreibweisen der RAW-Endung,
  `IMG_1.CR2.xmp` nur bei exakt `IMG_1.CR2`, nie `IMG_1.mov`/`.jpeg`/`.tif`/`.CR2.bak`.
- **Zielpfade:** drei Restformen, Restschreibweise bleibt, zwei Fotos mit gleichem Stamm in einem
  Ordner → verschiedene Ziele, gleicher Name in zwei Ordnern → je eigene Partner, Foto direkt in
  der Wurzel, Worst-Case-Länge ≤ 236 Byte, Zeichenvorrat, genau ein `/`.
- **`export_source`** (`test_export_source.py`, neu): Drive-Abgleich mit unveränderter Meldung,
  ein `list_folder` je verschiedenem Ordner, Parallelitätsgrenze, AST-Wächter gegen
  `api`/`worker`-Import.
- **Worker** (`test_worker_export.py`): `RecordingExportClient` zeichnet `list_folder` auf.
  `include_raw=false` → Aufruffolge wie vorher; `true` → Begleitzeilen und `raw_count` committet
  vor dem ersten `MKCOL`; `COPY`-Folge Foto/RAW/Sidecar; Listing scheitert → `failed` ohne
  Schreibzugriff; Begleitdatei scheitert → Fotozähler unverändert, Lauf `success`; Foto scheitert →
  Partner trotzdem kopiert; Abbruch und `CancelledError`/`except` persistieren den RAW-Zähler;
  Commit-Blöcke zählen `COPY`s.
- **API** (`test_api_export.py`, `test_api_operations.py`): Trigger ohne Body/`{}`/Zusatzfeld
  `422`, Wert am `QUEUED`-Lauf; Vorschau leer → `0` ohne Fake-Aufruf, `OpenCloudError` → `503`
  ohne Fehlertext, fremder Space → feste Antwort, ohne Token `401`, unbekannt `404`; `kind` je
  Detailzeile; Summary-Felder in Lauf, Archiv und `last_export_run`.
- **Migration** (`test_migration_export_raw_partner.py`, neu): Kette am Head, vier Spalten NOT NULL
  mit Server-Default, Bestandszeile liest `photo`/`false`/`0`, `downgrade` droppt sie.
- **Frontend:** Query feuert nur bei Schalter an und nicht leerer Auswahl; `triggerExport` sendet
  `include_raw`; Lade-, Fehler- und Nullzustand der Vorschau; Fehlerüberschrift zählt nur Fotos;
  Art je Zeile; Archivlauf ohne RAW; Fremdtext bleibt Textknoten.
- **Manuell vor dem Merge:** echter `PROPFIND`/`COPY` mit CR2 + `.CR2.xmp`, DNG, verwaistem RAW,
  nicht ausgewähltem Foto und `.mov`; Byte-Gleichheit Original↔Kopie; Layout bei 360 px.
- **Testkonzept 0002:** zu „Ein eingefrorener Zielplan“ kommt Punkt 7 — Begleitzeilen als zweite
  Zeilenart, Zähler je Art, zweiter Plan-Commit vor dem ersten Schreibzugriff, Fake zeichnet
  `list_folder` auf, `export_source.py` als einzige Lesestelle mit Importwächter.

## Entscheidungen

- **Zielname:** neuer Zielstamm des Fotos mit ursprünglicher Endung; damit gilt ein Kriterium der
  Story neu gefasst (Z1).
- **Ermittlung beim Export** statt beim Scan: Bestandsprojekte hätten sonst bis zum Neuscan keine
  Partner.
- **Eigener Vorschau-Endpunkt:** die Fotozahl hängt so nie an der Erreichbarkeit von OpenCloud.
- **Fail-closed beim Listing:** `failed` im Worker bzw. `503` in der Vorschau statt `success` mit
  ungeprüfter Vollständigkeit.
- **Partner eines gescheiterten Fotos werden kopiert:** jede Zeile ist für sich, keine versteckte
  Kopplung. Ein Bildpaar zählt ein CR2 zweimal, weil es zweimal übertragen wird.
- **Abbruchprüfung vor jedem `COPY`** statt je Foto: RAW-Kopien sind groß.
- **Pflichtfeld `include_raw`** ohne Server-Vorgabe: kein stiller Default entscheidet für den Client.
- **`check` statt `switch`** für den Schalter, Grundstellung an, nicht gespeichert; Auslöser bleibt
  bei Vorschaufehler bedienbar.
- **Byte-Grenze 236** (228 Worst Case aus Spec 0601 zuzüglich `.dng.xmp`) statt 230.
- **architect konsultiert (Schritt 1):** Datenmodell, Worker, API und OpenCloud-Zugriff betroffen.
- **ux-ui-designer konsultiert (Schritt 2):** Schalter, Zählungen und Fehlerliste sichtbar.
- **test-engineer konsultiert (Schritt 3):** Partnerregel, Commit-Reihenfolge und getrennte Zähler
  sind nicht-triviales Verhalten.
- **security-engineer konsultiert (Schritt 3):** fremder Dateiname im Plan, neuer Lesezugriff des
  API-Prozesses.

## Out of Scope

RAW-Dateien als eigene Fotos in Sichtung, Bewertung oder Auswahl; eine Obergrenze „RAW-Dateien je
Lauf“; Umbenennen/Umsortieren über das in Spec 0601 Festgelegte hinaus; Parsen von XMP-Inhalten.
