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

**1. Sicherung anlegen.** Dockhand-Terminal des Containers `postgres`:

<!-- ci:sichern -->
```sh
umask 077
pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f "/tmp/photosort-$(date +%F).dump"
ls -l /tmp/photosort-*.dump
```

Host-Weg:

```sh
docker compose exec -T postgres sh -c 'umask 077
pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f "/tmp/photosort-$(date +%F).dump"
ls -l /tmp/photosort-*.dump'
```

Unter `/tmp` darf danach genau eine Datei `photosort-*.dump` liegen; die folgenden Schritte
beziehen sich auf sie.

**2. Bestandsabfrage in den Container bringen.** Die Abfrage `scripts/db-bestand.sql` aus dem
Repository nach `/tmp/db-bestand.sql` im Container `postgres` kopieren — in Dockhand per
Dateiupload an genau diesen Pfad, auf dem Host im Verzeichnis des Stacks:

<!-- ci:abfrage-kopieren -->
```sh
docker compose cp scripts/db-bestand.sql postgres:/tmp/db-bestand.sql
```

Sie gibt je Tabelle Name, Zeilenzahl und eine Prüfsumme über alle Zeilen aus, dazu den Stand
jeder Sequenz und die Fotozahl je Projekt — mit fester Sitzungseinstellung, damit Hauptversion und
Server-Einstellungen die Ausgabe nicht verändern. Nach jedem Neuanlegen des Containers (etwa nach
dem Ausrollen) ist `/tmp` leer; dann diesen Schritt wiederholen.

**3. Sicherung prüfen.** Die Datei wird in eine Prüfdatenbank `photosort_pruefung` derselben
Instanz eingespielt, die Bestandsabfrage läuft am Original und an der Prüfdatenbank, danach wird
die Prüfdatenbank entfernt. Die letzte Zeile muss `Vergleich leer` lauten; jede andere Ausgabe ist
ein Unterschied, und die Sicherung taugt nicht.

<!-- ci:pruefen -->
```sh
dropdb -U "$POSTGRES_USER" --if-exists photosort_pruefung
createdb -U "$POSTGRES_USER" -O "$POSTGRES_USER" photosort_pruefung
pg_restore --single-transaction --no-owner --no-acl -U "$POSTGRES_USER" -d photosort_pruefung /tmp/photosort-*.dump
psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/db-bestand.sql > /tmp/bestand-original.txt
psql -At -U "$POSTGRES_USER" -d photosort_pruefung -f /tmp/db-bestand.sql > /tmp/bestand-pruefung.txt
dropdb -U "$POSTGRES_USER" photosort_pruefung
diff /tmp/bestand-original.txt /tmp/bestand-pruefung.txt && echo "Vergleich leer"
```

Host-Weg: derselbe Block in `docker compose exec -T postgres sh -c '…'`.

**4. Herunterladen.** Die Datei `photosort-<Datum>.dump` aus `/tmp` des Containers `postgres`
herunterladen (Dockhand: Dateien des Containers) und wie oben beschrieben ablegen. Host-Weg (das
Datum ist das des Anlegens):

```sh
umask 077
mkdir -p ~/photosort-sicherungen
docker compose cp postgres:/tmp/photosort-2026-12-13.dump ~/photosort-sicherungen/
```

**5. Im Container aufräumen.** Sicherung, Bestandsabfrage und Bestandsausgaben aus `/tmp`
entfernen:

<!-- ci:aufraeumen -->
```sh
rm -f /tmp/photosort-*.dump /tmp/bestand-*.txt /tmp/db-bestand.sql
```

## Wiederherstellen

Ein Ablauf für alle Fälle: in eine bestehende Instanz mit Bestand, in eine frisch aufgesetzte, und
aus einer älteren in eine neuere PostgreSQL-Hauptversion.

1. Die Dienste `backend` und `worker` stoppen (Dockhand: Container stoppen; Host-Weg:
   `docker compose stop backend worker`). `postgres` läuft weiter.
2. Die Sicherungsdatei nach `/tmp` des Containers `postgres` hochladen; dort darf genau eine
   Datei `photosort-*.dump` liegen. Host-Weg:
   `docker compose cp ~/photosort-sicherungen/photosort-2026-12-13.dump postgres:/tmp/`.
3. Datenbank leeren und Sicherung einspielen:

<!-- ci:wiederherstellen -->
```sh
dropdb -U "$POSTGRES_USER" --if-exists "$POSTGRES_DB"
createdb -U "$POSTGRES_USER" -O "$POSTGRES_USER" "$POSTGRES_DB"
pg_restore --single-transaction --no-owner --no-acl -U "$POSTGRES_USER" -d "$POSTGRES_DB" /tmp/photosort-*.dump
```

   Host-Weg: derselbe Block in `docker compose exec -T postgres sh -c '…'`.

   `dropdb` bricht ab, solange noch eine Verbindung offen ist — dann läuft noch `backend` oder
   `worker`. `--single-transaction` sorgt dafür, dass eine abgebrochene Wiederherstellung (etwa
   eine unvollständige Datei) keine einzige Tabelle hinterlässt; dann einfach Schritt 3 mit einer
   intakten Datei wiederholen.

4. Vergleichen, wenn die Bestandsausgabe des Originals vorliegt (beim Umzug: die beim Prüfen auf 16
   entstandene `bestand-original.txt`, hochgeladen nach `/tmp`). Zuerst die Bestandsabfrage in den
   Container bringen (Block „Bestandsabfrage in den Container bringen" oben), dann vergleichen. Die
   letzte Zeile muss `Vergleich leer` lauten:

<!-- ci:vergleichen -->
```sh
psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/db-bestand.sql > /tmp/bestand-nachher.txt
diff /tmp/bestand-original.txt /tmp/bestand-nachher.txt && echo "Vergleich leer"
```

5. **Erst nach leerem Vergleich** `backend` und `worker` starten. Das Backend wird ohne weiteren
   Befehl gesund; angemeldet wird mit den Zugangsdaten aus der Sicherung — die
   `AUTH_SEED_USER*`-Werte der `.env` legen nur Konten in einer leeren Datenbank an und ändern
   kein bestehendes.
6. Im Container aufräumen (Block „aufräumen" oben).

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
2. **Auf 16 sichern und prüfen:** Abschnitt „Sicherung anlegen und prüfen", Schritte 1 bis 4. Die
   Prüfung muss `Vergleich leer` liefern. Zusätzlich `/tmp/bestand-original.txt` herunterladen
   (Host-Weg: `docker compose cp postgres:/tmp/bestand-original.txt ~/photosort-sicherungen/`).
   Danach den Block „aufräumen" auf 16 ausführen.
3. **Neuen Stand ausrollen** (Stack aktualisieren). Das Backend hält erwartungsgemäß an der
   Leerstart-Sperre an — die neue Datenbank ist leer, der Bildcache voll. Das ist kein Fehler.
4. **Wiederherstellen** nach dem Abschnitt „Wiederherstellen": `backend` und `worker` stoppen,
   Sicherung **und** `bestand-original.txt` nach `/tmp` des neuen `postgres`-Containers
   hochladen, Schritt 3, dann Schritt 4 samt Kopieren der Bestandsabfrage.
5. **Vergleich leer?** Nur dann weiter. Sonst: Schritt 4 wiederholen oder Rückweg.
6. **Stack starten** (`backend`, `worker`) und im Block „aufräumen" Sicherung und Bestandsausgaben
   aus `/tmp` entfernen. Hauptversion prüfen:
   `psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SHOW server_version"` beginnt mit `18`.
7. **Sichtprobe in der Oberfläche:** ein Projekt mit Bewertungen öffnen, die Endauswahl, einen
   Album-Entwurf und die Personen ansehen — alles wie vorher.
8. Automatisches Ausrollen wieder einschalten.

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
