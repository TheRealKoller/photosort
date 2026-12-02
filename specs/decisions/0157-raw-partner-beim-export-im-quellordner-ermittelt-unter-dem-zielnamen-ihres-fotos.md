# 0157 - RAW-Partner: beim Export im Quellordner ermittelt, unter dem Zielnamen ihres Fotos

**Status:** Accepted
**Datum:** 2026-12-01
**Bezug:** Issue [#600](https://github.com/TheRealKoller/photosort/issues/600), Spec 0600. Ergänzt
ADR [`0156`](./0156-export-zielname-aus-tag-nummer-und-event-vor-der-uebertragung-eingefroren.md)
um Begleitdateien, ohne ihre Regeln für Fotozeilen zu ändern.

## Kontext

Kameras legen neben dem Foto eine RAW-Datei gleichen Namens ab, manchmal mit einer XMP-Datei.
Der Scan nimmt nur `IMAGE_EXTENSIONS` auf, deshalb kennt die Datenbank weder RAW- noch XMP-Dateien.
Der Export soll sie auf Wunsch neben ihr Foto legen. Seit ADR 0156 trägt das Foto im Ziel einen
neuen Namen.

## Entscheidung

### 1. Ermittelt wird beim Export im Quellordner, nicht beim Scan

Für jeden Elternordner eines Fotos der Endauswahl liest PhotoSort den Inhalt einmal per `PROPFIND`
mit `Depth: 1`. Eine reine Funktion ordnet die gelisteten Dateinamen den Fotos zu. Es gibt keine
Index-Tabelle, und der Scan bleibt unverändert. Grund: Der Scan schreibt nur für veränderte Fotos.
Bestehende Projekte hätten bis zum nächsten vollständigen Neuscan keine Partner, und eine später
abgelegte RAW-Datei fehlte, ohne dass es jemand merkt.

Ein Eintrag ist Begleitdatei eines Fotos, wenn er keine Sammlung ist und im selben Ordner liegt.
Außerdem muss sein Name aus `<Stamm des Fotos><Rest>` bestehen, wobei der Stamm exakt
übereinstimmt (Name ohne letzte Endung). Für den Rest gibt es genau drei Formen:

- `.<R>`: RAW-Partner, `<R>` stammt aus der geschlossenen Menge `RAW_EXTENSIONS`.
- `.<R>.xmp`: Bearbeitungsdatei, wenn `<Stamm>.<R>` ein RAW-Partner dieses Fotos ist.
- `.xmp`: Bearbeitungsdatei, wenn das Foto mindestens einen RAW-Partner hat.

Bei den Endungen spielt Groß- und Kleinschreibung keine Rolle, beim Stamm schon. `RAW_EXTENSIONS`
und `IMAGE_EXTENSIONS` haben keine gemeinsame Endung. Ein Foto, dessen eigene Endung außerhalb von
`IMAGE_EXTENSIONS` liegt, bekommt keine Begleitdateien.

**Was gilt:** Ob eine Datei Begleitdatei ist, entscheidet ausschließlich
`export_plan.py::companions_of`. Den Space prüft ausschließlich `export_source.py`, und nur dieses
Modul listet. Die Vorschau und der Worker rufen beide Stellen auf. **Bei Verletzung:** Die Zahl vor
dem Export und die Zeilen danach widersprechen sich, obwohl die Quelle unverändert ist. Oder die
Vorschau liest einen fremden Space.

### 2. Die Begleitdatei trägt den Zielnamen ihres Fotos mit ihrem eigenen Rest

Das Ziel ist `<Zielpfad des Fotos ohne seine Endung><Rest>`. Aus `IMG_1.jpg`, `IMG_1.CR2` und
`IMG_1.CR2.xmp` werden zum Beispiel `2026-07-20/2026-07-20_004_Split.jpg`, `…_004_Split.CR2` und
`…_004_Split.CR2.xmp`. Der Rest bleibt in der Schreibweise der Quelle erhalten, so wie es die Story
mit „ursprünglicher Endung“ verlangt. Die Kleinschreibung aus ADR 0156 gilt nur für Fotozeilen.

**Was gilt:** Jeder Zielpfad ist innerhalb eines Laufs eindeutig, ohne dass dafür ein eigener
Fehlerzweig nötig ist. Dafür sorgen drei Eigenschaften: Der Zielstamm ist je Foto eindeutig, der
Rest ist je Quellordner und Stamm eindeutig, und die Restformen überschneiden sich nicht mit den
Fotoendungen. Der Rest besteht nur aus Zeichen der geschlossenen Endungsmengen, deshalb bleibt der
Zielpfad bei `[A-Za-z0-9_.-]` und genau einem `/`. Ein Zielname ist höchstens 230 Byte lang. **Bei
Verletzung:** Das zweite `COPY` scheitert an `Overwrite: F`, und eine Datei fehlt im Ziel.

Haben zwei Fotos der Endauswahl im selben Ordner denselben Stamm (`IMG_1.jpg`, `IMG_1.heic`), bekommt
jedes Foto eine eigene Kopie der Begleitdateien unter seinem Namen.

### 3. Der Schnappschuss kennt die Art jeder Zeile, der Lauf kennt die Wahl

- `export_photos.kind` ∈ {`photo`, `raw`, `sidecar`}, NOT NULL, Vorgabe `photo`. Eine
  Begleitzeile trägt die `photo_id` ihres Fotos und dieselben Felder wie eine Fotozeile.
- `export_runs.include_raw` (NOT NULL, Vorgabe `false`), `raw_count` und `raw_exported_count`
  (NOT NULL, Vorgabe `0`). `photo_count`, `exported_count` und `failed_count` zählen weiterhin nur
  Fotozeilen.

**Was gilt:** Die Wahl wird an der Laufzeile gespeichert, die die API beim Auslösen anlegt. Der
Worker liest sie von dort und bekommt kein Job-Argument dafür. **Bei Verletzung:** Ein Lauf weist
nicht mehr selbst nach, ob RAW-Dateien gewählt waren, und Warteschlange und Zeile können sich
widersprechen.

### 4. Zwei Commits, beide vor dem ersten Schreibzugriff

Die Fotozeilen werden wie bisher vor jedem Netzzugriff geplant und committet. Ist `include_raw`
gesetzt, folgen nach dem Space-Abgleich das Listen, das Anlegen der Begleitzeilen und ein zweiter
Commit. Erst danach laufen `MKCOL` und `COPY`. Kopiert wird Foto für Foto: zuerst das Foto, dann
seine RAW-Partner, dann seine Bearbeitungsdateien. Jede Zeile hat ihr eigenes `COPY`. Scheitert
eine Zeile, schreibt sie nur ihren eigenen Fehler.

Kann ein Quellordner nicht gelistet werden, endet der Lauf `failed`, bevor geschrieben wurde.
**Wofür:** Ohne Listing ist nicht bekannt, welche Partner fehlen. Ein Lauf mit `success` würde
also eine Vollständigkeit behaupten, die niemand geprüft hat.

### 5. Die Vorschau zählt live und getrennt von der Fotozahl

`GET /projects/{id}/export-preview/raw` listet dieselben Ordner mit denselben Funktionen und
liefert `raw_count`. Bearbeitungsdateien zählt die Vorschau nicht mit, wie in der Story
festgelegt. `export-preview` bleibt ohne Netzzugriff, damit die Fotozahl nicht davon abhängt, ob
OpenCloud erreichbar ist. Bei einem Fehler auf OpenCloud oder einem abweichenden Space antwortet
der neue Endpunkt mit `503` und einem festen Satz.

## Konsequenzen

- Der API-Prozess liest für den Export erstmals auf OpenCloud. Dabei liest er nur, und nur die
  Elternordner der Endauswahl.
- Eine Migration fügt vier Spalten mit Vorgabewerten hinzu. Datenwanderung und neue Tabelle gibt es
  nicht, und `project_deletion.py` bleibt unverändert.
- `docs/architecture.md` beschreibt im Umsetzungs-PR die Begleitzeilen und den neuen Endpunkt.
