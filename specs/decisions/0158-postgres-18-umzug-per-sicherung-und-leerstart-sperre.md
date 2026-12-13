# 0158 - PostgreSQL 18: Umzug per Sicherung und Wiederherstellung, neues Volume, Leerstart-Sperre

**Status:** Accepted
**Datum:** 2026-12-13
**Bezug:** Issue [#684](https://github.com/TheRealKoller/photosort/issues/684), Spec 0684.

## Kontext

Die Datenbank der selbst gehosteten Instanz hält die einzige Kopie nicht reproduzierbarer Arbeit.
Sie zieht von `postgres:16-alpine` auf 18 um — einmalig, vom Betreiber angeleitet, über Dockhand
(Git-Stacks, Web-Terminal in Containern, Dateiübertragung, optional automatisches Ausrollen per
Webhook oder Sync-Intervall). Ab 18 erwartet das offizielle Image das Volume unter
`/var/lib/postgresql` (`PGDATA=/var/lib/postgresql/18/docker`) und verweigert die Initialisierung,
wenn unter `/var/lib/postgresql/data` ein Bestand oder ein Mount liegt. Der `backend`-Dienst führt
beim Start `alembic upgrade head` aus und legt auf einer leeren Datenbank Schema und Konten an.

## Entscheidung

### 1. Umzug und Sicherung sind dasselbe Verfahren: `pg_dump -Fc` der einen Datenbank

Gesichert wird ausschließlich die Anwendungsdatenbank (`pg_dump -Fc`, Datei außerhalb des Servers
aufbewahrt), wiederhergestellt mit `pg_restore --single-transaction --no-owner --no-acl` in eine
**leere** Datenbank. Der Umzug 16 → 18 ist eine Sicherung auf 16 und eine Wiederherstellung auf 18.
Kein `pg_upgrade`, kein `pg_dumpall`.

Grund: Die Datenbank trägt nur Metadaten und ist klein; ein Verfahren statt zweier hält Anleitung,
Nachweis und künftige automatische Sicherung auf einem Weg. Rolle und Passwort der Datenbank kommen
aus `POSTGRES_*`, die Anmeldekonten der Anwendung stehen in der Datenbank selbst.

**Was gilt:** Die Sicherung wird zuerst in eine neue Datenbank (`photosort_neu`) eingespielt, bei
gestopptem `backend` und `worker`. Erst wenn das gelingt, wird die Anwendungsdatenbank gelöscht und
die neue umbenannt; scheitert das Einspielen, bleibt der vorhandene Bestand unberührt.
`--single-transaction` macht das Einspielen zu ganz oder gar nicht. **Bei Verletzung:** Eine
unvollständige Sicherung löschte einen Bestand, der vorher noch intakt war, oder ein abgebrochener
Lauf hinterließe einen halben Bestand.

**Was gilt:** Vor jedem löschenden Schritt ist die Sicherung bewiesen — wiederhergestellt in eine
Prüfdatenbank derselben Instanz, und die Bestandsabfrage `scripts/db-bestand.sql` liefert dort
dieselbe Ausgabe wie am Original. Die Abfrage setzt die Sitzung fest (Zeitzone, Datums- und
Zahlformate), gibt je Tabelle Zeilenzahl und eine Prüfsumme über alle Zeilen aus (Sortierung unter
`COLLATE "C"`, damit eine andere Standardsortierung der neuen Version keinen Unterschied
vortäuscht), je Sequenz den Stand sowie die Fotozahl je Projekt. Sie wird für jeden Lauf in den
`postgres`-Container kopiert (`docker compose cp` bzw. Dateiupload), nicht per Bind-Mount
eingebunden, damit Anleitung und Nachweis dieselbe Datei auf demselben Weg ausführen. **Bei
Verletzung:** Eine unbrauchbare Sicherung fiele erst nach dem Löschen des Bestands auf.

### 2. Jede Hauptversion bekommt ein eigenes Volume; das alte bleibt unberührt

`docker-compose.yml` führt `postgres:18-alpine` mit `postgres18_data:/var/lib/postgresql`. Das
Volume `postgres_data` wird in `docker-compose.yml` nicht mehr deklariert und von keinem Dienst
mehr eingebunden. Der Tag folgt der bisherigen Form: Hauptversion fest, Nebenversionen beim Pull.

Die frühere Definition des Datenbankdienstes steht als Overlay `docker-compose.pg16.yml`
(`postgres:16-alpine`, `postgres_data:/var/lib/postgresql/data`, `volumes: !override`). Sie ist der
Rückweg und die Quelle des Nachweises (Punkt 4) und entfällt, wenn der alte Bestand entfernt ist
und keine 16er-Sicherung mehr eingespielt werden muss.

**Was gilt:** Kein Schritt des Umzugs schreibt in `postgres_data`. Weder `up` noch `down -v`
entfernen ein Volume, das die Compose-Datei nicht deklariert; das alte Volume verschwindet nur durch
ausdrückliches Entfernen. Der Rückweg ist das Overlay: der alte Stand unverändert, ohne die
Änderungen, die nach dem Umzug in 18 entstanden. **Bei Verletzung:** Es gäbe keinen Rückweg auf den
Stand vor dem Umzug.

### 3. Leerstart-Sperre: das Backend legt keine Datenbank neu an, wenn die Instanz schon Arbeit kennt

`backend` führt vor `alembic upgrade head` das Modul `photosort.empty_db_guard` aus. Es bricht mit
Exit-Code 1 und einer deutschen Meldung auf stderr ab, wenn die Datenbank **keine** Tabelle
`alembic_version` hat **und** das Verzeichnis `photo_cache_dir` mindestens einen Eintrag trägt, der
`thumbnails.CACHE_FILE_PATTERN` vollständig erfüllt. Ist das Schema vorhanden, endet es mit 0, ohne
den Cache zu lesen; fehlt es und trägt der Cache keine solche Bildkopie oder fehlt das Verzeichnis,
ebenfalls mit 0. Kann es nicht entscheiden — Datenbank nicht erreichbar, oder Cache bei fehlendem
Schema nicht lesbar —, endet es mit Exit-Code 2: Ein Abbruch ohne Entscheidung darf `alembic` nicht
gegen eine kurz danach erreichbare, leere Datenbank laufen lassen. Die Meldung nennt beide
Auswege: Sicherung wiederherstellen, oder für einen bewusst leeren Neubeginn das Volume
`photo_cache` leeren.

**Wofür:** jeden Start gegen eine Datenbank ohne Schema — den Umzug vor der Wiederherstellung, eine
gescheiterte Wiederherstellung, ein automatisches Ausrollen vor der Sicherung und den Verlust des
Datenbank-Volumes. Eine wirklich frische Instanz (leerer Cache) startet unverändert; eine
Wiederherstellung in ein laufendes Ziel braucht keinen Sonderweg, weil die Sperre die noch nicht
festgeschriebene Transaktion nicht sieht. **Bei Verletzung:** Das Backend legte Schema und Konten
aus der Umgebung neu an; die Anmeldung gelänge, die Instanz liefe leer weiter, und neue Arbeit
entstünde neben dem nicht übernommenen Bestand.

Grund für den Cache als Merkmal: Er liegt auf einem eigenen Volume, überlebt den Wechsel des
Datenbank-Volumes und ist leer, solange eine Instanz nie ein Foto verarbeitet hat. Eine Sperre über
eine Umgebungsvariable würde den ersten Deploy einer frischen Instanz ändern.

### 4. Nachweis im bestehenden Job `docker-compose-check`, kein neuer Job

Ein funktionaler Schritt spielt den Umzug am gefüllten Bestand durch: Stack mit
`docker-compose.pg16.yml` starten, Demo-Bestand seeden (`photosort.demo_state`), Bestandsabfrage
und Sicherung; Wechsel auf die Basisdatei; `backend` muss an der Sperre scheitern, ohne Schema
anzulegen; Wiederherstellung mit den Befehlen der Anleitung; Bestandsabfrage identisch,
Serverversion 18, `backend` gesund, Anmeldung mit dem Seed-Konto; zurück auf das Overlay liefert den
alten Bestand unverändert. Der bestehende Schritt gegen eine frische Datenbank prüft zusätzlich die
Serverversion 18.

Grund: Ein neuer Job-Name wäre erst nach händischem Eintrag in die Required-Kontexte blockierend.

## Konsequenzen

- Neu: `backend/src/photosort/empty_db_guard.py` mit Tests, `scripts/db-bestand.sql`,
  `docker-compose.pg16.yml`, `docs/betrieb.md`. Geändert: `docker-compose.yml` (Image, Volume,
  `backend`-`command`), `.github/workflows/ci.yml`, `docs/architecture.md`, `docs/setup.md`,
  `README.md`, Wegweiser in `CLAUDE.md`.
- Ein lokaler Stack mit Bildkopien im Cache und ohne wiederhergestellte Datenbank startet nach dem
  Wechsel nicht mehr von selbst; Auswege wie in der Meldung (für Prüf- und Entwicklungsstacks:
  `down -v`).
- Der Job `docker-compose-check` wird länger (geschätzt 60–90 s); er bleibt unter der Grenze aus
  ADR 0151 nur, wenn die Messung das bestätigt.
- Ein späterer Wechsel auf 19 folgt demselben Muster: neues Volume, Overlay mit der 18er-Definition,
  derselbe Nachweis.
