# Betrieb: Sicherung, Wiederherstellung, Umzug

Diese Anleitung richtet sich an den Betreiber der selbst gehosteten Instanz. Sie beschreibt, wie
die Datenbank gesichert, geprüft und wiederhergestellt wird, und wie die Instanz damit einmalig
von PostgreSQL 16 auf 18 umzieht (Spec
[`0684`](../specs/features/0684-postgres-18-sicherung-und-umzug.md), ADR
[`0158`](../specs/decisions/0158-postgres-18-umzug-per-sicherung-und-leerstart-sperre.md)).

Jeder Befehl steht in zwei Formen:

- **Dockhand-Terminal** des Containers `postgres` (Shell `sh`). Die Befehle verbinden sich über
  den Unix-Socket des Containers mit `-U "$POSTGRES_USER"`; Kennwort, Host oder Port stehen nie
  im Befehl.
- **Host-Weg** im Verzeichnis des Stacks: derselbe Befehl in
  `docker compose exec -T postgres sh -c '…'`. Die einfachen Anführungszeichen sind wichtig — nur so
  werden `$POSTGRES_USER` und `$POSTGRES_DB` im Container aufgelöst und landen nicht im
  Shell-Verlauf des Hosts.

Blöcke mit einer Markierung `<!-- ci:… -->` führt die CI genau so aus (Job
`docker-compose-check`); sie enthalten deshalb keine Platzhalter.

## Was gesichert wird — und was nicht

Gesichert wird die eine Anwendungsdatenbank: Projekte, Fotos-Einträge, Bewertungen, Auswahl- und
Ausschussentscheidungen, Album-Entwürfe, Personen-Festlegungen, Konten. Diese Arbeit ist nicht
reproduzierbar — die Datenbank hält ihre einzige Kopie.

**Nicht** in der Sicherung:

- die Originalfotos (liegen in OpenCloud),
- die Volumes `photo_cache` (Bildkopien, werden neu erzeugt), `place_dataset` (GeoNames-Auszug,
  neu beziehbar) und `eye_model` (Modellgewichte, neu beziehbar),
- `.env` und alle Geheimnisse — die sichert der Betreiber getrennt,
- die Datenbankrolle selbst: Sie entsteht beim Start des `postgres`-Containers aus `.env`.

### Warum die Sicherungsdatei schutzwürdig ist

Die Datei ist eine Vollkopie aller Datenbankinhalte. Sie enthält die Kennwort-Hashes (Argon2) der
Konten, Personennamen, biometrische Referenzmerkmale (Gesichtsmerkmale der Personen samt
Gesichtsboxen), GPS-Koordinaten und Ortsnamen der Fotos sowie alle Bewertungen. Deshalb:

- Sie entsteht nur unter `/tmp` im `postgres`-Container, mit `umask 077`, und wird nach dem
  Herunterladen bzw. nach leerem Vergleich dort gelöscht.
- Auf dem Host: vorher `umask 077`, Ziel **außerhalb** jedes Repository-Checkouts (das Repository
  ist öffentlich; `.gitignore` deckt `*.dump` nur als zweite Linie ab).
- Aufbewahren wie die Fotos: in der eigenen OpenCloud oder auf einem verschlüsselten Datenträger,
  nie unverschlüsselt bei einem fremden Cloud-Speicher.
- Die Bestandsausgabe (siehe unten) trägt Projektnamen. Sie gehört in kein Issue und keinen Pull
  Request; dort steht höchstens „Vergleich leer".

**Nur selbst angelegte Sicherungen dieser Instanz einspielen, nie zugeschickte oder
heruntergeladene.** Eine Wiederherstellung führt den Inhalt der Datei als Superuser der Datenbank
aus; eine präparierte Datei kann damit beliebige Befehle ausführen.

## Wann sichern

Immer vor:

- einem Wechsel der PostgreSQL-Hauptversion,
- dem Löschen oder Neuanlegen von Containern, Volumes oder Stacks in Dockhand — ausdrücklich auch
  vor „ungenutzte Volumes aufräumen", das Volumes ohne Rückfrage entfernt.

## Sicherung anlegen und prüfen

Alle markierten Blöcke beginnen mit `set -eu`: Ein fehlschlagender Befehl bricht den Block ab,
statt einen späteren Vergleich über leere Dateien „leer" ausfallen zu lassen.

**1. Sicherung anlegen.** Dockhand-Terminal des Containers `postgres`:

<!-- ci:sichern -->
```sh
set -eu
umask 077
pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f "/tmp/photosort-$(date +%F).dump"
ls -l /tmp/photosort-*.dump
```

Host-Weg:

```sh
docker compose exec -T postgres sh -c 'set -eu
umask 077
pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f "/tmp/photosort-$(date +%F).dump"
ls -l /tmp/photosort-*.dump'
```

Unter `/tmp` darf danach genau eine Datei `photosort-*.dump` liegen; die folgenden Schritte
beziehen sich auf sie. `pg_dump` liefert einen konsistenten Schnappschuss, Änderungen **nach** dem
Dump enthält die Sicherung aber nicht: Vor einem Schritt, der den Bestand löscht, `backend` und
`worker` deshalb vorher stoppen. Für die laufende Routinesicherung genügt der Schnappschuss.

**2. Bestandsabfrage in den Container bringen.** Die Abfrage `scripts/db-bestand.sql` aus dem
Repository nach `/tmp/db-bestand.sql` im Container `postgres` kopieren — in Dockhand per
Dateiupload an genau diesen Pfad, auf dem Host im Verzeichnis des Stacks:

<!-- ci:abfrage-kopieren -->
```sh
set -eu
docker compose cp scripts/db-bestand.sql postgres:/tmp/db-bestand.sql
```

Sie gibt je Tabelle Name, Zeilenzahl und eine Prüfsumme über alle Zeilen aus, dazu den Stand
jeder Sequenz und die Fotozahl je Projekt — mit fester Sitzungseinstellung, damit Hauptversion und
Server-Einstellungen die Ausgabe nicht verändern. Nach jedem Neuanlegen des Containers (etwa nach
dem Ausrollen) ist `/tmp` leer; dann diesen Schritt wiederholen.

**3. Sicherung prüfen.** Die Datei wird in eine Prüfdatenbank `photosort_pruefung` derselben
Instanz eingespielt, die Bestandsabfrage läuft am Original und an der Prüfdatenbank, danach wird
die Prüfdatenbank entfernt. Die letzte Zeile muss `Vergleich leer` lauten; jede andere Ausgabe ist
ein Unterschied, und die Sicherung taugt nicht. Die Ausgabe am Original wird als
`/tmp/photosort-<Datum>.bestand.txt` (gleicher Name-Stamm wie die Sicherung) aufbewahrt — sie ist
der Vergleichsmaßstab jeder späteren Wiederherstellung.

<!-- ci:pruefen -->
```sh
set -eu
ziel=/tmp/$(basename /tmp/photosort-*.dump .dump).bestand.txt
dropdb -U "$POSTGRES_USER" --if-exists photosort_pruefung
createdb -U "$POSTGRES_USER" -O "$POSTGRES_USER" photosort_pruefung
pg_restore --single-transaction --no-owner --no-acl -U "$POSTGRES_USER" -d photosort_pruefung /tmp/photosort-*.dump
psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/db-bestand.sql > "$ziel"
psql -At -U "$POSTGRES_USER" -d photosort_pruefung -f /tmp/db-bestand.sql > /tmp/bestand-pruefung.txt
dropdb -U "$POSTGRES_USER" photosort_pruefung
diff "$ziel" /tmp/bestand-pruefung.txt && echo "Vergleich leer"
```

Host-Weg: derselbe Block in `docker compose exec -T postgres sh -c '…'`.

**4. Beides herunterladen und aufbewahren.** Sicherung **und** Bestandsausgabe aus `/tmp` des
Containers `postgres` herunterladen (Dockhand: Dateien des Containers), auf dem Host mit
eingeschränkten Rechten, außerhalb jedes Repository-Checkouts. Host-Weg (das Datum ist das des
Anlegens):

```sh
umask 077
mkdir -p ~/photosort-sicherungen
docker compose cp postgres:/tmp/photosort-2026-12-13.dump ~/photosort-sicherungen/
docker compose cp postgres:/tmp/photosort-2026-12-13.bestand.txt ~/photosort-sicherungen/
```

Die beiden Dateien gehören zusammen: Die Sicherung ohne ihre Bestandsausgabe lässt sich
wiederherstellen, aber nicht mehr gegen den Stand von damals vergleichen.

**5. Im Container aufräumen.** Sicherung, Bestandsabfrage und Bestandsausgaben aus `/tmp`
entfernen:

<!-- ci:aufraeumen -->
```sh
set -eu
rm -f /tmp/photosort-*.dump /tmp/photosort-*.bestand.txt /tmp/bestand-*.txt /tmp/db-bestand.sql
```

## Wiederherstellen

Ein Ablauf für alle Fälle: in eine bestehende Instanz mit Bestand, in eine frisch aufgesetzte, und
aus einer älteren in eine neuere PostgreSQL-Hauptversion.

Die Sicherung wird **vor** jedem löschenden Schritt eingespielt: erst in eine neue Datenbank
`photosort_neu`, und erst wenn das gelingt, ersetzt sie den Bestand. Scheitert das Einspielen —
etwa an einer unvollständigen Datei —, bleibt der vorhandene Bestand unberührt.

1. Die Dienste `backend` und `worker` stoppen (Dockhand: Container stoppen; Host-Weg:
   `docker compose stop backend worker`). `postgres` läuft weiter.
2. Sicherung und ihre Bestandsausgabe nach `/tmp` des Containers `postgres` hochladen; dort darf
   genau eine Datei `photosort-*.dump` liegen. Den Namen der Bestandsausgabe auf
   `/tmp/bestand-original.txt` ändern, denn diese Datei erwartet der Vergleich. Host-Weg:

   ```sh
   docker compose cp ~/photosort-sicherungen/photosort-2026-12-13.dump postgres:/tmp/
   docker compose cp ~/photosort-sicherungen/photosort-2026-12-13.bestand.txt postgres:/tmp/bestand-original.txt
   ```

   In Dockhand beide Dateien hochladen und die Bestandsausgabe dort auf `bestand-original.txt`
   umbenennen.
3. Die Bestandsabfrage in den Container bringen (Block „Bestandsabfrage in den Container bringen"
   oben).
4. Sicherung einspielen und erst nach erfolgreichem Einspielen den Bestand ersetzen:

<!-- ci:wiederherstellen -->
```sh
set -eu
dropdb -U "$POSTGRES_USER" --if-exists photosort_neu
createdb -U "$POSTGRES_USER" -O "$POSTGRES_USER" photosort_neu
pg_restore --single-transaction --no-owner --no-acl -U "$POSTGRES_USER" -d photosort_neu /tmp/photosort-*.dump
dropdb -U "$POSTGRES_USER" --if-exists "$POSTGRES_DB"
psql -U "$POSTGRES_USER" -d postgres -c "ALTER DATABASE photosort_neu RENAME TO \"$POSTGRES_DB\""
```

   Host-Weg: derselbe Block in `docker compose exec -T postgres sh -c '…'`.

   `--single-transaction` macht das Einspielen in `photosort_neu` zu ganz oder gar nicht: Eine
   unvollständige Datei hinterlässt dort keine Tabelle, und die beiden letzten Befehle laufen gar
   nicht erst. `dropdb` bricht ab, solange noch eine Verbindung offen ist — dann läuft noch
   `backend` oder `worker`. Bleibt eine leere `photosort_neu` liegen, räumt der nächste Lauf sie
   selbst ab.
5. Vergleichen — gegen die Bestandsausgabe, die zur Sicherung gehört. Die letzte Zeile muss
   `Vergleich leer` lauten:

<!-- ci:vergleichen -->
```sh
set -eu
psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/db-bestand.sql > /tmp/bestand-nachher.txt
diff /tmp/bestand-original.txt /tmp/bestand-nachher.txt && echo "Vergleich leer"
```

6. **Erst nach leerem Vergleich** `backend` und `worker` starten. Das Backend wird ohne weiteren
   Befehl gesund; angemeldet wird mit den Zugangsdaten aus der Sicherung — die
   `AUTH_SEED_USER*`-Werte der `.env` legen nur Konten in einer leeren Datenbank an und ändern
   kein bestehendes.
7. Im Container aufräumen (Block „aufräumen" oben).

## Die Leerstart-Sperre

Vor jeder Migration prüft das Backend (`python -m photosort.empty_db_guard`): Hat die Datenbank
kein Schema, während das Volume `photo_cache` Bildkopien dieser Instanz enthält, ist die Datenbank
verloren oder noch nicht wiederhergestellt. Das Backend legt dann **weder Schema noch Konten an**,
wird nicht gesund und schreibt eine Meldung mit `Leerstart-Sperre:` ins Log. Auswege:

- die Sicherung nach dem Abschnitt „Wiederherstellen" einspielen, oder
- für einen bewusst leeren Neubeginn das Volume `photo_cache` leeren (die Bildkopien entstehen neu).

Kann die Sperre nicht entscheiden — Datenbank nicht erreichbar, Cache nicht lesbar —, startet das
Backend ebenfalls nicht (Meldung mit `Leerstart-Sperre:` und dem Fehlertyp). Eine frische Instanz
ohne Bildkopien startet normal.

## Umzug von PostgreSQL 16 auf 18

Einmalig, bei kleinem Bestand; rund eine Stunde Ausfallzeit einplanen. Die neue Fassung der
`docker-compose.yml` startet PostgreSQL 18 auf einem **neuen** Volume `postgres18_data`; das alte
Volume `postgres_data` wird von keinem Schritt beschrieben und bleibt der Rückweg.

1. **Automatisches Ausrollen abschalten** (Dockhand: Auto-Update/Git-Sync des Stacks aus), damit
   der neue Stand nicht vor der Sicherung läuft.
2. **`backend` und `worker` stoppen** (`docker compose stop backend worker`) und bis zum Ausrollen
   gestoppt lassen. Sonst gingen Änderungen, die nach dem Dump entstehen, beim Umzug unbemerkt
   verloren — auf 18 käme nur der Stand des Dumps an. `postgres` läuft weiter.
3. **Auf 16 sichern und prüfen:** Abschnitt „Sicherung anlegen und prüfen", Schritte 1 bis 4. Die
   Prüfung muss `Vergleich leer` liefern, und Sicherung **und** Bestandsausgabe werden
   aufbewahrt (`photosort-<Datum>.dump` und `photosort-<Datum>.bestand.txt`). Danach den Block
   „aufräumen" auf 16 ausführen.
4. **Neuen Stand ausrollen** (Stack aktualisieren). Das Backend hält erwartungsgemäß an der
   Leerstart-Sperre an — die neue Datenbank ist leer, der Bildcache voll. Das ist kein Fehler.
5. **Wiederherstellen** nach dem Abschnitt „Wiederherstellen": Sicherung und Bestandsausgabe nach
   `/tmp` des neuen `postgres`-Containers hochladen, Bestandsabfrage kopieren, Sicherung
   einspielen, vergleichen.
6. **Vergleich leer?** Nur dann weiter. Sonst: Schritt 5 wiederholen oder Rückweg.
7. **Stack starten** (`backend`, `worker`) und im Block „aufräumen" Sicherung und Bestandsausgaben
   aus `/tmp` entfernen. Hauptversion prüfen:
   `psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SHOW server_version"` beginnt mit `18`.
8. **Sichtprobe in der Oberfläche:** ein Projekt mit Bewertungen öffnen, die Endauswahl, einen
   Album-Entwurf und die Personen ansehen — alles wie vorher.
9. Automatisches Ausrollen wieder einschalten.

### Rückweg auf 16

Solange das alte Volume existiert, startet die Instanz wieder auf dem Stand vor dem Umzug:

```sh
docker compose down
docker compose -f docker-compose.yml -f docker-compose.pg16.yml up -d
```

In Dockhand: die Datei `docker-compose.pg16.yml` als zusätzliche Compose-Datei des Stacks
einbinden. Die Bestandsabfrage liefert dort dieselbe Ausgabe wie vor dem Umzug. Änderungen, die
nach dem Umzug auf 18 entstanden sind, enthält der Rückweg nicht.

### Altes Volume bewusst entfernen

Das Volume `postgres_data` ist eine zweite Vollkopie aller Daten (siehe „Warum die
Sicherungsdatei schutzwürdig ist"). Weder Ausrollen noch `docker compose down -v` der neuen
Fassung entfernen es. Wenn der Rückweg nicht mehr gebraucht wird (einige Tage Betrieb auf 18 ohne
Auffälligkeiten, aktuelle Sicherung vorhanden), ausdrücklich entfernen:

```sh
docker volume ls | grep postgres_data
docker volume rm <stackname>_postgres_data
```

Achtung: „ungenutzte Volumes aufräumen" in Dockhand entfernt dieses Volume ohne Rückfrage — und
damit den Rückweg.
