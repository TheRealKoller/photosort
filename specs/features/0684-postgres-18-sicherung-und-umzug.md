# 0684 - Datenbank sichern, wiederherstellen und auf PostgreSQL 18 umziehen

**Status:** Implemented ([PR #687](https://github.com/TheRealKoller/photosort/pull/687))
**Erstellt:** 2026-12-13
**Bezug:** [Issue #684](https://github.com/TheRealKoller/photosort/issues/684), ADR
[`0158`](../decisions/0158-postgres-18-umzug-per-sicherung-und-leerstart-sperre.md)

**Umfang:** über dem Richtwert von rund 200 Zeilen, weil Anleitung, Sperre und CI-Nachweis je
eigene prüfbare Zusicherungen tragen.

## Ziel

Die Datenbank der selbst gehosteten Instanz hält die einzige Kopie nicht reproduzierbarer Arbeit:
Projekte, Bewertungen, Auswahl- und Ausschussentscheidungen, Album-Entwürfe, Personen-Festlegungen.
Es gibt keine Anleitung, wie der Betreiber sie sichert und wiederherstellt, und die eingesetzte
Hauptversion 16 bekommt nur bis Ende 2028 Updates. Die Instanz zieht jetzt, bei kleinem Bestand,
auf PostgreSQL 18 um — einmalig, vom Betreiber nach Anleitung über Dockhand, nicht automatisch beim
Deploy. Der Umzug ist dieselbe Wiederherstellung, die die Sicherungsanleitung beschreibt. Eine
Stunde Ausfallzeit ist akzeptabel.

## User Story

Als Betreiber meiner selbst gehosteten PhotoSort-Instanz möchte ich eine Anleitung, mit der ich die
Datenbank sichern und wiederherstellen kann, und damit meine Instanz einmalig auf PostgreSQL 18
umziehen, damit meine Instanz auf einer lange unterstützten Version läuft und ich weder beim Umzug
noch bei einem späteren Zwischenfall meine Projekte und Auswahlentscheidungen verliere.

## Akzeptanzkriterien

Nachweis: **Unit** = pytest der Sperre · **CI** = funktionaler Schritt in `docker-compose-check` ·
**CI-statisch** = Prüfung der gerenderten Compose-Konfiguration · **Review** = Inhalt der
Anleitung · **Daniel** = Lauf an der echten Instanz.

**Sicherung und Wiederherstellung**

- [ ] **AK 1 Sicherung anlegen und prüfen.** `docs/betrieb.md` (verlinkt aus README und Wegweiser
  in `CLAUDE.md`) beschreibt, wie eine Sicherungsdatei entsteht und wie sie geprüft wird:
  Einspielen in eine Prüfdatenbank derselben Instanz, Bestandsabfrage dort gleich der am Original,
  Prüfdatenbank danach entfernt. — *CI* (Anleitungsblöcke auf 16, Vergleich leer, Prüfdatenbank
  danach nicht mehr in `psql -l`), *Review* (Verlinkung).
- [ ] **AK 2 Wiederherstellung** in eine bestehende Instanz mit Bestand und in eine frisch
  aufgesetzte. Danach wird das Backend ohne weiteren Befehl gesund; die Anmeldung gelingt mit den
  Zugangsdaten aus der Sicherung, auch wenn die Zielumgebung andere Seed-Zugangsdaten trägt. —
  *CI* (frisch = neues 18er-Volume; bestehend = zweite Wiederherstellung über den übernommenen
  Bestand; Seed-Kennwort zwischen den Phasen geändert: altes liefert `200`, neues nicht).
- [ ] **AK 3 Einmal durchgespielt.** Nach „sichern → Bestand entfernen → wiederherstellen" liefert
  die Bestandsabfrage dieselbe Ausgabe wie vorher. — *CI* am Demo-Bestand, *Daniel* am echten
  Bestand beim Umzug.
- [ ] **AK 4 Ältere in neuere Hauptversion:** derselbe Ablauf wie AK 2. — *CI* (`pg_dump` aus 16,
  `pg_restore` aus 18), *Review*.
- [ ] **AK 5 Was nicht enthalten ist:** Originalfotos (OpenCloud), `photo_cache`, `place_dataset`,
  `eye_model`, `.env`/Geheimnisse, die Datenbankrolle; dazu, warum die Datei schutzwürdig ist
  (Abschnitt Security). — *Review*.
- [ ] **AK 6 Anlässe zum Sichern:** Hauptversionswechsel; Löschen oder Neuanlegen von Containern,
  Volumes oder Stacks in Dockhand, einschließlich Aufräumen ungenutzter Volumes. — *Review*.

**Umzug auf PostgreSQL 18**

- [ ] **AK 7 Schritt-für-Schritt-Umzug über Dockhand.** — *Review*; ob er in Dockhand ausführbar
  ist, zeigt nur *Daniels* Lauf.
- [ ] **AK 8 Alles unverändert da.** Bestandsabfrage nach dem Umzug gleich der davor; die Anleitung
  nennt sie und eine Sichtprobe in der Oberfläche (ein Projekt mit Bewertungen, Endauswahl,
  Album-Entwurf, Personen). — *CI* mit Untergrenze (`projects`, `photos`, `users`, `ratings`,
  `events`, `persons`, `final_selection_decisions` je > 0 Zeilen) und Empfindlichkeitsprobe;
  *Daniel*.
- [ ] **AK 9 Alter Bestand bleibt.** Kein Schritt schreibt in `postgres_data`; weder Ausrollen noch
  `down -v` der neuen Fassung entfernen es. Der Rückweg über `docker-compose.pg16.yml` liefert auf
  16 dieselbe Bestandsausgabe wie vor dem Umzug. Die Anleitung beschreibt Rückweg und
  ausdrückliches Entfernen des alten Volumes. — *CI*, *CI-statisch* (genau ein Volume im Overlay),
  *Review*.
- [ ] **AK 10 Nie unbemerkt leer oder halb übernommen.** (a) Startet das Backend gegen eine
  Datenbank ohne Schema, während der Cache Bildkopien der Instanz enthält, legt es weder Schema
  noch Konten an, wird nicht gesund und nennt im Log beide Auswege. (b) Kann die Prüfung nicht
  entscheiden (Datenbank nicht erreichbar, Cache nicht lesbar bei fehlendem Schema), startet es
  ebenfalls nicht. (c) Eine abgebrochene Wiederherstellung hinterlässt keine Tabellen. (d) Die
  Anleitung startet den Stack erst nach leerem Bestandsvergleich. — *Unit* (a, b), *CI* (a, c),
  *CI-statisch* (`empty_db_guard && alembic`), *Review* (d).
- [ ] **AK 11 Am gefüllten Bestand nachgewiesen:** CI-Nachweis auf 16 am Demo-Bestand mit
  Untergrenze, grün vor dem Merge; zusätzlich prüft Daniel seine echte Sicherung auf 16 in einer
  Prüfdatenbank, bevor er umstellt. — *CI*, *Daniel*.
- [ ] **AK 12 Frische Instanz:** Ein Stack ohne Volumes startet auf 18, legt Schema und Konten an,
  wird gesund, die Anmeldung gelingt. — *CI* (Schritt aus Spec 0013, ergänzt um Hauptversion 18).
- [ ] **AK 13 Gleiche Hauptversion:** Basis, `e2e`-Prüfstack und Demo-Overlay rendern dasselbe
  `postgres`-Image, beginnend mit `postgres:18`. Ausgenommen sind nur das Rückweg-Overlay und der
  Umzugsnachweis; die pytest-Suite bleibt auf SQLite. — *CI-statisch*.

## Datenmodell-Bezug

Keine Änderung an Entitäten oder Migrationen. Neu ist eine Startinvariante des `backend` (Sperre
unten) und ein neues Volume für die Datenbankdateien.

## Architektur / Umsetzung

**Verfahren.** Sicherung = `pg_dump -Fc` der einen Anwendungsdatenbank. Wiederherstellung =
`pg_restore --single-transaction --no-owner --no-acl` in eine neue Datenbank `photosort_neu`
(`dropdb --if-exists`, `createdb -O "$POSTGRES_USER"`, ohne `--force`) bei gestopptem
`backend`/`worker`; erst bei erfolgreichem Einspielen wird die Anwendungsdatenbank gelöscht und
`photosort_neu` per `ALTER DATABASE … RENAME TO` umbenannt. Umzug 16 → 18 = Sicherung auf 16,
Wiederherstellung auf 18. Kein `pg_upgrade`, kein `pg_dumpall`.

**Compose.**
- `docker-compose.yml`, `postgres`: `image: postgres:18-alpine`,
  `postgres18_data:/var/lib/postgresql` (das 18er-Image verweigert die Initialisierung bei Mount
  unter `/var/lib/postgresql/data`). `postgres_data` wird nicht mehr deklariert und nicht mehr
  eingebunden. Kein Bind-Mount: Ein Bind-Mount aus dem Checkout ist unter SELinux ohne
  Umetikettierung nicht lesbar, und ob Dockhand relative Pfade auflöst, ist ungeprüft.
- `backend.command`: `python -m photosort.empty_db_guard && alembic upgrade head && uvicorn …`.
- Neu `docker-compose.pg16.yml`: `postgres` mit `postgres:16-alpine`, `volumes: !override` auf
  `postgres_data:/var/lib/postgresql/data`, Volume `postgres_data`
  deklariert, kein `ports:`, keine eigenen Zugangsdaten. Rückweg und Quelle des CI-Nachweises.
- `docker-compose.e2e.yml`/`docker-compose.demo.yml` erben Image und Volume; nur der Kommentar zum
  Volume-Namen in `docker-compose.e2e.yml` wird angepasst.

**Leerstart-Sperre** `backend/src/photosort/empty_db_guard.py` (`main(database_url, cache_dir)`
mit `__main__`, Werte aus `settings`):
1. Datenbank prüfen: Tabelle `alembic_version` vorhanden (über `make_engine`,
   `inspect(...).has_table`) → Exit 0, der Cache wird dann nicht gelesen.
2. Datenbank nicht erreichbar/Fehler → Exit 2, Meldung nur mit Fehlertyp, ohne URL und Pfad.
3. Schema fehlt: `os.scandir(cache_dir)`, Abbruch beim ersten Namen, auf den
   `thumbnails.CACHE_FILE_PATTERN.fullmatch` passt; kein Öffnen, kein `stat`, kein Folgen von
   Symlinks. Treffer → Exit 1 mit Meldung, die mit `Leerstart-Sperre:` beginnt und beide Auswege
   nennt (Sicherung nach `docs/betrieb.md` wiederherstellen, oder für bewusst leeren Neubeginn das
   Volume `photo_cache` leeren). Kein Treffer oder Verzeichnis fehlt → Exit 0. Lesefehler am
   Verzeichnis (`PermissionError`, sonstiger `OSError`) → Exit 2.
   `thumbnails.collect_cache_entries` ist dafür ungeeignet, weil es bei `OSError` leer liefert.

**Bestandsabfrage** `scripts/db-bestand.sql`, Ausgabe über `psql -At -f`. In den Container kommt
sie per `docker compose cp scripts/db-bestand.sql postgres:/tmp/db-bestand.sql` (Host-Weg und CI)
bzw. per Dateiupload in Dockhand, an denselben Zielpfad:
- setzt die Sitzung fest (`TimeZone='UTC'`, `DateStyle`, `IntervalStyle`, `extra_float_digits`,
  `bytea_output`);
- je Tabelle in Schema `'public'` (Literal), sortiert unter `COLLATE "C"`: Name, Zeilenzahl,
  `md5(string_agg(t::text, '|' ORDER BY t::text COLLATE "C"))`, über
  `query_to_xml(format('… %I …'))` — Tabellennamen nur über `%I`;
- je Sequenz in `public` der Stand aus `pg_sequences`;
- Fotozahl je Projekt (`id`, `name`), sortiert nach `id`.

**Anleitung `docs/betrieb.md`** („Betrieb: Sicherung, Wiederherstellung, Umzug"). Jeder Befehl in
der Form für das Dockhand-Terminal des `postgres`-Containers (Unix-Socket,
`-U "$POSTGRES_USER" -d "$POSTGRES_DB"`) und als Host-Gegenstück
`docker compose exec -T postgres sh -c '…'` in einfachen Anführungszeichen. Abschnitte: was
gesichert wird und was nicht; wann; Sicherung anlegen und prüfen; wiederherstellen (ein Ablauf für
bestehend/frisch/ältere Version); Bedeutung der Leerstart-Sperre; Umzug 16 → 18 (automatisches
Ausrollen abschalten, auf 16 sichern und prüfen, neuen Stand ausrollen — Sperre greift erwartet —,
wiederherstellen, Vergleich leer, Stack starten, Sichtprobe; Rückweg über das Overlay; alten
Bestand erst bewusst entfernen). Blöcke, die CI ausführt, tragen eine Markierung (z.B.
`<!-- ci:sichern -->`) und keine Platzhalter: Dateiname mit `$(date +%F)`, fester Name der
Prüfdatenbank.

**CI** (alles im Job `docker-compose-check`, kein neuer Job):
- Neuer Schritt „Sicherung, Wiederherstellung und Umzug 16 → 18 (spec 0684)" **nach** dem
  0013-Schritt; `rm -f .env`, Zugangsdaten per `$RANDOM`, `trap` mit `down -v` über **beide**
  Dateien. Ablauf: Overlay-Stack, Hauptversion 16 prüfen, `photosort.demo_state` seeden;
  `vorher.txt` + Untergrenze; markierte Anleitungsblöcke „sichern" und „prüfen" (aus
  `docs/betrieb.md` extrahiert, fehlender Block → Schritt rot); Übergabe per `docker compose cp`;
  Wechsel auf 18 mit geändertem Seed-Kennwort; `backend` starten, begrenzt auf die Kennzeichnung im
  Log warten, `backend` stoppen, dann `public` ohne Tabellen prüfen; gekürzte Sicherung
  (`pg_restore -l` liest das Inhaltsverzeichnis noch) → Exit ≠ 0, `public` leer; Wiederherstellung
  per Anleitungsblock → Vergleich leer, Hauptversion 18, Backend gesund, altes Kennwort `200`, neues
  nicht; Vergleichsblock ohne kopierte Bestandsabfrage → Exit ≠ 0 und kein „Vergleich leer";
  zweite Wiederherstellung → Vergleich leer, und eine gekürzte Sicherung ändert den vorhandenen
  Bestand nicht; `down` ohne `-v`, `up postgres` → Vergleich
  leer; Empfindlichkeit (eine Zeile ändern → Prüfsumme der `tabelle|projects|`-Zeile weicht ab,
  Zeilenzahl gleich); `down -v` mit Basisdatei →
  `<projekt>_postgres_data` existiert noch; Overlay starten → Ausgabe gleich `vorher.txt`,
  Hauptversion 16.
- 0013-Schritt: zusätzlich Hauptversion 18.
- Statisch: gleiches `postgres`-Image in Basis, `e2e`, Demo, beginnend mit `postgres:18`;
  `backend`-Kommando enthält `empty_db_guard && alembic upgrade head`; Overlay rendert für
  `postgres` genau ein Volume; `services.postgres.ports` ist in Basis+Overlay `null`.
- Begrenzte Warteschleifen statt `sleep`; kein `set -x`, kein `upload-artifact` für Sicherung oder
  Bestandsausgabe. Die gemessene Dauer des Schritts steht im Pull Request; überschreitet der Job
  die Grenze aus ADR 0151, wird das gemeldet, nicht der Nachweis gekürzt.

**Weitere Dateien.** `.gitignore` (`*.dump`); `README.md` (Link, Docs-Tabelle); `CLAUDE.md`
(Wegweiser-Zeile „Wie wird die Instanz betrieben, gesichert, umgezogen? → `docs/betrieb.md`");
`docs/architecture.md` (PostgreSQL 18, `postgres18_data`, Leerstart-Sperre als Startinvariante);
`docs/setup.md` (lokaler Stack mit gefülltem Cache hält nach dem Wechsel an der Sperre; Ausweg
Wiederherstellen oder `docker compose down -v`).

**Reihenfolge:** Sperre mit Tests (TDD) → `scripts/db-bestand.sql` → CI-Schritte (zuerst rot) →
Compose → Doku.

## UI/UX

nicht relevant — keine sichtbare Oberfläche; die Story ändert Betrieb, Compose und eine
Startprüfung des Backends.

## Teststrategie

Unit `backend/tests/test_empty_db_guard.py`, SQLite-Datei in `tmp_path` (nicht In-Memory),
Prüfung auf die Kennzeichnung statt nur auf den Exit-Code:

| # | Datenbank | Cache | Erwartung |
|---|---|---|---|
| G1 | ohne `alembic_version` | eine `<64hex>_thumbnail.jpg` | Exit 1; stderr mit Kennzeichnung, `docs/betrieb.md`, `photo_cache` |
| G2 | ohne Schema | leer | Exit 0, ohne Kennzeichnung |
| G3 | ohne Schema | Verzeichnis fehlt | Exit 0 |
| G4 | `alembic_version` vorhanden | Bildkopien | Exit 0 |
| G5 | ohne Schema | nur fremde Einträge (`lost+found/`, `README`, `…_thumbnail.jpg.bak`, Hex in Großbuchstaben, Name mit `\n`) | Exit 0 |
| G6 | nicht öffnbar | voll | Exit 2; stderr ohne URL und Pfad |
| G7 | ohne Schema | `os.scandir` wirft `PermissionError` (`monkeypatch`) | Exit 2 |
| G8 | Schema da | Cache unlesbar | Exit 0 |

„`alembic_version` vorhanden, aber leer" ergibt Exit 0 (benannte Grenze, kein eigener Test). Die
Sperre erkennt keinen halb übernommenen Bestand; davor schützt `--single-transaction`. CI wie oben;
das Vergleichsinstrument wird selbst geprüft (Untergrenze, Empfindlichkeit, feste Sitzung,
Sequenzen). Der Demo-Bestand lässt 13 Tabellen leer; dort vergleicht CI Leere mit Leere, Daniels
Lauf deckt sie ab. Ergänzt in `specs/architecture/0002-testkonzept.md`.

## Security

Sicherheitsrelevant: Es entsteht eine Vollkopie aller Datenbank-Assets, und Wiederherstellen führt
SQL als Superuser aus. Keine neuen Endpunkte, Ports oder Eingaben von außen. Ergänzt in
`specs/architecture/0003-securitykonzept.md`.

**Bedrohungen:** (1) Die Sicherung enthält Argon2-Hashes, Personennamen, biometrische
Referenzmerkmale (`person_references.embedding`) mit Gesichtsboxen, GPS-Koordinaten, Ortsnamen,
Bewertungen. (2) Eine präparierte Sicherung kann als Superuser beliebiges SQL ausführen, auch
`COPY … PROGRAM`; `--no-owner --no-acl` hilft dagegen nicht. (3) Zugangsdaten als Literal in
Anleitung, CI oder Shell-Verlauf. (4) Eine Sicherungsdatei gerät in einen Commit des öffentlichen
Repositorys. (5) Das alte Volume bleibt als zweite Vollkopie liegen.

**Gegenmaßnahmen (Muss):**
- Anleitung nennt alle Klassen aus (1) als Grund der Schutzwürdigkeit.
- Ablage nur unter `/tmp` im `postgres`-Container, `umask 077` vor `pg_dump`; nach Download bzw.
  leerem Vergleich `rm`, auf 16 und auf 18; Prüfdatenbank wird gelöscht. Host-Weg: `umask 077`,
  Ziel außerhalb jedes Repository-Checkouts; `.gitignore` trägt `*.dump`.
- Aufbewahrung außerhalb des Servers wie die Fotos (eigene OpenCloud oder verschlüsselter
  Datenträger), nie unverschlüsselt bei fremdem Cloud-Speicher.
- Keine Zugangsdaten in Befehlen: Unix-Socket, kein `PGPASSWORD`, kein `-h`, kein Literal;
  Host-Weg in einfachen Anführungszeichen, damit Variablen im Container aufgelöst werden.
- Fester Satz in der Anleitung: nur selbst angelegte Sicherungen dieser Instanz einspielen, nie
  zugeschickte oder heruntergeladene.
- Die Bestandsausgabe der echten Instanz trägt Projektnamen und kommt in kein Issue und keinen Pull
  Request; dort steht nur „Vergleich leer".
- Sperre: kein breites `except` mit Exit 0; Meldung ohne `DATABASE_URL` und Pfade.
- `postgres` ohne `ports:` in Basis und Overlay (statisch geprüft).
- CI: nur Demo-Bestand, keine Repository-Secrets, kein `set -x`, kein Artefakt-Upload.
- Anleitung zum alten Volume: Vollkopie aller Daten, nach bewusstem Aufgeben des Rückwegs entfernen;
  „ungenutzte Volumes aufräumen" in Dockhand entfernt den Rückweg ohne Rückfrage.

## Entscheidungen

- Umzug angeleitet statt automatisch.
- Sicherung und Umzug über `pg_dump`/`pg_restore` statt `pg_upgrade` (ADR 0158).
- Leerstart-Sperre im Code: wirkt auch bei Verlust des Datenbank-Volumes außerhalb des Umzugs; eine
  Sperre über Umgebungsvariable änderte den ersten Deploy (AK 12).
- Sperre fällt geschlossen aus: nicht entscheidbar → Exit 2 statt 0.
- Bestandsabfrage wird per `docker compose cp` bzw. Dockhand-Upload nach
  `/tmp/db-bestand.sql` im `postgres`-Container kopiert, kein Bind-Mount.
- Anleitung in eigener Datei `docs/betrieb.md`, weil `docs/setup.md` lokales Entwickeln beschreibt.
- Keine Pflicht zur Verschlüsselung der Sicherungsdatei; Regel „aufbewahren wie die Fotos".
- CI führt die markierten Anleitungsblöcke aus, statt sie zu kopieren.
- Demo-Bestand bleibt ohne Zusatzdaten für die 13 leeren Tabellen.
- ux-ui-designer nicht konsultiert (Schritt 2): keine sichtbare Oberfläche, kein Frontend-Bezug.

## Offene Fragen

- Dockhand am echten System ungeprüft: Hochladen in einen Container, Bearbeiten eines Git-Stacks
  vor Ort, und ob „Stack samt Volumes
  löschen" nach Projekt-Label löscht und damit das alte Volume mitnimmt. Klärt Daniels Lauf; die
  Anleitung führt für jeden Schritt den Host-Weg mit.
- Läuft automatisches Ausrollen für den Stack, löst schon der Merge den Wechsel aus; die Sperre hält
  die Instanz dann an. Daniel sichert vor dem Merge oder schaltet das Ausrollen ab (steht im PR).

## Out of Scope

- Regelmäßige automatische Sicherungen (Issue #685).
- Automatischer Umzug beim Deploy.
- Sicherung der Fotos und anderer Volumes.
- Nutzung neuer Merkmale von PostgreSQL 18.
- Versionswechsel anderer Dienste.
