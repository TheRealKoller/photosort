# 0159 - Automatische Sicherung: eigener Dienst im Stack, Ablage in einem Host-Verzeichnis, Prüfung im selben Schnappschuss

**Status:** Accepted
**Datum:** 2026-12-15
**Bezug:** Issue [#685](https://github.com/TheRealKoller/photosort/issues/685), Spec 0685.

## Kontext

Die Datenbank hält die einzige Kopie nicht reproduzierbarer Arbeit. Sicherung und Prüfung nach
`docs/betrieb.md` (`pg_dump -Fc`, Wiederherstellung in eine Prüfdatenbank, Bestandsabfrage
`scripts/db-bestand.sql` gleich) laufen nur, wenn der Betreiber daran denkt. Die Instanz wird über
Dockhand ausgerollt; dort entfernen „Stack löschen" und „ungenutzte Volumes aufräumen" jedes Named
Volume des Stacks ohne Rückfrage. `pg_dump` verweigert die Arbeit gegen einen Server neuerer
Hauptversion.

## Entscheidung

### 1. Ein eigener Dienst `sicherung` im Stack, gebaut auf dem `postgres`-Image

`docker-compose.yml` erhält den Dienst `sicherung` ohne Profil, mit `restart: unless-stopped`,
`init: true`, `depends_on` auf `postgres` und `backend` (jeweils `service_healthy`), ohne `ports:`.
Sein Image (`backend/Dockerfile.sicherung`, Kontext Repository-Wurzel, Allowlist in der
Wurzel-`.dockerignore`) baut auf genau dem Image des Dienstes `postgres` auf und bringt nur
`python3`, `py3-psycopg` und `tzdata` dazu, außerdem das Paket `photosort.sicherung` und
`scripts/db-bestand.sql`. Der Code liegt im Backend-Paket und importiert ausschließlich
Standardbibliothek, `psycopg` und `photosort.sicherung` selbst; Tests, Typprüfung und
Coverage-Schwelle sind die des Jobs `backend`. Verbunden wird über die libpq-Variablen
(`PGHOST`, `PGUSER`, `PGPASSWORD`, `PGDATABASE`) aus denselben `POSTGRES_*`-Werten wie das Backend.

**Was gilt:** Die Basis von `backend/Dockerfile.sicherung` ist zeichengleich das Image von
`services.postgres` (statisch geprüft). **Bei Verletzung:** Nach einem Hauptversionswechsel des
Servers scheitert jeder Lauf an `pg_dump`, und die Instanz ist ab diesem Tag ungesichert.

**Was gilt:** Der Takt läuft im Dienst selbst; es gibt keinen Eintrag auf dem Host und keinen
Schritt beim Ausrollen. **Bei Verletzung:** Eine neu ausgerollte Instanz sicherte nicht, bis der
Betreiber etwas einrichtet.

### 2. Ablage in einem absoluten Host-Verzeichnis, nie in einem Volume

Der Dienst bindet `${SICHERUNG_VERZEICHNIS:-/var/lib/photosort-sicherungen}` als Bind-Mount nach
`/sicherungen` ein, mit `:Z` (unter SELinux privat umetikettiert, sonst wirkungslos). Kein anderer
Dienst bindet dieses Verzeichnis ein. Docker legt es beim ersten Start an; der Dienst setzt beim
Start `umask 077` und das Verzeichnis auf `0700`, jede Datei entsteht mit `0600`, Besitzer ist der
Root des Containers.

**Was gilt:** Die Ablage ist kein Named Volume und liegt nicht im Verzeichnis eines
Repository-Checkouts. **Wofür:** gegen `down -v`, „Stack löschen" und „ungenutzte Volumes
aufräumen" in Dockhand. **Bei Verletzung:** Die Sicherungen gingen mit genau dem Vorgang verloren,
gegen den sie schützen.

**Was gilt:** Nur Root des Hosts liest die Ablage, und die Oberfläche von PhotoSort hat keinen Weg
dorthin (`backend`, `worker` und `frontend` binden sie nicht ein). **Bei Verletzung:** Kennwort-Hashes,
biometrische Referenzmerkmale und GPS-Daten wären für andere Konten des Servers oder über die
Anwendung lesbar.

Die Ablage übersteht weder den Verlust des Servers noch seiner Platte; dafür bleibt die händische
Kopie außerhalb des Servers zuständig.

### 3. Gültig ist nur eine Sicherung, deren Probe dem Original im selben Schnappschuss gleicht

Ein Lauf öffnet am Original eine Transaktion `REPEATABLE READ, READ ONLY` und exportiert ihren
Schnappschuss (`pg_export_snapshot()`). `pg_dump -Fc --snapshot=…` und die Bestandsabfrage am
Original (`psql`, `SET TRANSACTION SNAPSHOT '…'` vor `scripts/db-bestand.sql`) lesen genau diesen
Stand. Die Datei wird mit `pg_restore --single-transaction --no-owner --no-acl` in die
Prüfdatenbank `photosort_autopruefung` derselben Instanz eingespielt, dort läuft dieselbe Abfrage,
danach wird die Prüfdatenbank entfernt — auch bei Fehlschlag. Gültig ist die Sicherung, wenn beide
Ausgaben bytegleich sind und die Ausgabe am Original eine Zeile `tabelle|alembic_version|n|…` mit
`n ≥ 1` trägt. Erst dann werden Bestandsausgabe und Sicherung per Umbenennung aus dem
Arbeitsverzeichnis in die Ablage gelegt, die Sicherung zuletzt; nur ein vollständiges Paar zählt.

**Wofür:** gleichzeitige Arbeit in PhotoSort während des Laufs, und eine gleichzeitige händische
Sicherung (die eigene Prüfdatenbank heißt `photosort_pruefung`, die Dateien liegen in einem
anderen Container). **Bei Verletzung:** Jede Änderung zwischen Dump und Abfrage ließe eine intakte
Sicherung als ungültig durchfallen; eine Datenbank ohne Schema ergäbe eine „gültige" leere
Sicherung, die ältere verdrängt.

### 4. Aufbewahrung nur nach einer neuen gültigen Sicherung

Behalten werden die 7 neuesten gültigen Sicherungen (höchstens eine je Kalendertag) und von den 4
neuesten ISO-Kalenderwochen, die eine gültige Sicherung tragen, je die neueste. Alles andere in der
Ablage, das dem Namensmuster folgt, wird entfernt; fremde Dateien bleiben unberührt. Entfernt wird
ausschließlich unmittelbar nach dem Ablegen einer neuen gültigen Sicherung.

**Was gilt:** Ein fehlgeschlagener, abgebrochener oder ungeprüfter Lauf entfernt keine Sicherung.
**Bei Verletzung:** Eine Folge von Fehlschlägen leerte die Ablage.

### 5. Nachweis in den bestehenden Jobs

Die Logik (Gültigkeit, Ablage, Aufbewahrung, Takt, Zustand) ist Unit-getestet im Job `backend`; das
echte Zusammenspiel prüft ein funktionaler Schritt in `docker-compose-check`. Kein neuer Job, aus
demselben Grund wie in ADR 0158 Punkt 4.

## Konsequenzen

- Neu: Paket `photosort.sicherung` mit Tests, `backend/Dockerfile.sicherung`, Wurzel-`.dockerignore`.
  Geändert: `docker-compose.yml`, die beiden Cache-Overlays, `docker-compose.e2e.yml` und
  `docker-compose.demo.yml` (Dienst hinter einem Profil), `.github/workflows/ci.yml`,
  `.env.example`, `docs/betrieb.md`, `docs/setup.md`, `docs/architecture.md`.
- Vor einer Wiederherstellung wird `sicherung` mit `backend` und `worker` gestoppt; eine offene
  Verbindung des Dienstes ließe `dropdb` der Anwendungsdatenbank scheitern.
- Ein lokaler Stack sichert ebenfalls, in das voreingestellte Host-Verzeichnis, solange
  `SICHERUNG_VERZEICHNIS` nichts anderes nennt.
- Ein Hauptversionswechsel ändert zwei `FROM`-/`image:`-Stellen gemeinsam.
- Laufzeit ist Alpines `python3` (derzeit 3.14), getestet wird mit dem Python des Backends (3.12);
  die Lücke schließt der funktionale CI-Schritt.
