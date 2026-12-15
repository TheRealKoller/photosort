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

Die automatische Sicherung (Abschnitt „Automatische Sicherung") sichert jeden Tag ohne Zutun auf
dem Server. Zusätzlich händisch nach dem folgenden Abschnitt, und mit einer Kopie außerhalb des
Servers, immer vor:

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

## Automatische Sicherung

Der Dienst `sicherung` des Stacks sichert die Datenbank einmal je Kalendertag, prüft jede Sicherung
wie Schritt 3 oben und bewahrt sie gestaffelt auf. Eingerichtet wird dafür nichts: Ein ausgerollter
Stack sichert ab dem ersten Start.

**Was sie nicht übersteht.** Die Sicherungen liegen auf demselben Server. Sie überstehen das
Löschen von Containern, Volumes und Stacks in Dockhand („Stack löschen", „ungenutzte Volumes
aufräumen") und einen verunglückten Deploy — aber **keinen Ausfall des Servers oder seiner
Platte**. Dafür bleibt die händische Sicherung mit Kopie außerhalb des Servers (Abschnitt
„Sicherung anlegen und prüfen", Schritt 4) nötig.

### Ort und Rechte

Die Sicherungen liegen im Host-Verzeichnis `/var/lib/photosort-sicherungen`, im Container
`sicherung` unter `/sicherungen`. Es ist ein Verzeichnis des Hosts, kein Volume — deshalb übersteht
es das Löschen in Dockhand. Docker legt es beim ersten Start an; der Dienst setzt es auf `0700`,
jede Datei entsteht mit `0600`, Besitzer ist Root. Kein anderer Dienst und keine Oberfläche von
PhotoSort erreicht es.

Ein anderer Ort wird in `.env` über `SICHERUNG_VERZEICHNIS` gesetzt: je Instanz ein **eigenes,
neues, absolutes** Verzeichnis **außerhalb jedes Repository-Checkouts**, nie ein vorhandenes —
der Dienst setzt es auf `0700`, und zwei Instanzen in einer Ablage verdrängen sich gegenseitig die
Sicherungen. Für die Dateien gilt dasselbe wie für jede Sicherungsdatei (Abschnitt „Warum die
Sicherungsdatei schutzwürdig ist").

### Takt und Aufbewahrung

- Täglich um `SICHERUNG_UHRZEIT` (Vorgabe `03:00`) in der Zeitzone `SICHERUNG_ZEITZONE` (Vorgabe
  `Europe/Berlin`). Läuft die Instanz zu dieser Uhrzeit nicht, holt der Dienst den Lauf beim
  nächsten Start desselben Tages nach. Ein Tag mit gültiger Sicherung bekommt keinen weiteren Lauf.
- Gültig ist eine Sicherung erst, wenn ihre Probe-Wiederherstellung in die Prüfdatenbank
  `photosort_autopruefung` dieselbe Bestandsausgabe liefert wie das Original. Dann liegt das Paar
  `photosort-<Datum>.dump` und `photosort-<Datum>.bestand.txt` in der Ablage. Die Prüfdatenbank
  ist nach jedem Lauf entfernt; eine gleichzeitige händische Sicherung stört das nicht.
- Scheitert ein Lauf, versucht der Dienst es frühestens 60 Minuten später erneut, höchstens dreimal
  am Tag.
- Aufbewahrt werden die 7 jüngsten gültigen Sicherungen und je die jüngste der 4 jüngsten
  Kalenderwochen mit einer gültigen Sicherung. Entfernt wird nur nach einer neuen gültigen
  Sicherung; fehlgeschlagene Läufe entfernen nichts. Gelöschtes bleibt deshalb bis zu vier Wochen
  in den Sicherungen.

### Zustand prüfen

Zeigt Name und Entstehungszeit der jüngsten gültigen Sicherung, den letzten Lauf (bei einem
Fehlschlag mit dem gescheiterten Schritt), die Zahl der aufbewahrten Sicherungen und den nächsten
Versuch. Endet mit einem Fehler, wenn der letzte Lauf fehlgeschlagen oder abgebrochen ist.
Dockhand-Terminal des Containers `sicherung`:

<!-- ci:sicherung-status -->
```sh
set -eu
python3 -m photosort.sicherung status
```

Host-Weg:

```sh
docker compose exec -T sicherung python3 -m photosort.sicherung status
```

Die Liste aller Sicherungen: `ls -l /sicherungen` im selben Terminal.

### Nach einem Datenverlust

1. Als Erstes den Dienst `sicherung` stoppen (Dockhand: Container stoppen; Host-Weg:
   `docker compose stop sicherung`) — sonst sichert er den beschädigten Stand, und die
   Aufbewahrung beginnt, ältere Sicherungen zu entfernen.
2. **Das Paar vor dem Verlust bestimmen.** Das jüngste Paar ist nicht automatisch das richtige:
   Wurde der Stack nach dem Verlust neu ausgerollt, hat `sicherung` womöglich schon den neuen,
   leeren Bestand gesichert — noch am selben Tag, wenn dieser bis dahin keine gültige Sicherung
   hatte, sonst am Folgetag. Diese Sicherung ist gültig, enthält aber nur die frisch angelegten
   Konten. Deshalb die Liste mit Entstehungszeiten ansehen und das letzte Paar wählen, das
   **vor** dem Zeitpunkt des Verlusts entstanden ist. Host-Weg (der Dienst bleibt gestoppt):

   ```sh
   docker compose run --rm --no-deps -T --entrypoint ls sicherung -l /sicherungen
   ```

   In Dockhand: die Dateiansicht des Containers `sicherung`.
3. Danach nach dem Abschnitt „Wiederherstellen", Schritt 2 „Aus einer automatischen Sicherung",
   mit dem gewählten Paar.

## Wiederherstellen

Ein Ablauf für alle Fälle: in eine bestehende Instanz mit Bestand, in eine frisch aufgesetzte, und
aus einer älteren in eine neuere PostgreSQL-Hauptversion.

Die Sicherung wird **vor** jedem löschenden Schritt eingespielt: erst in eine neue Datenbank
`photosort_neu`, und erst wenn das gelingt, ersetzt sie den Bestand. Scheitert das Einspielen —
etwa an einer unvollständigen Datei —, bleibt der vorhandene Bestand unberührt.

1. Die Dienste `backend`, `worker` und `sicherung` stoppen (Dockhand: Container stoppen;
   Host-Weg: `docker compose stop backend worker sicherung`). `postgres` läuft weiter. Ein
   laufender Sicherungslauf hielte eine Verbindung offen, an der das Ersetzen des Bestands scheitert.
2. Sicherung und ihre Bestandsausgabe nach `/tmp` des Containers `postgres` hochladen; dort darf
   genau eine Datei `photosort-*.dump` liegen. Den Namen der Bestandsausgabe auf
   `/tmp/bestand-original.txt` ändern, denn diese Datei erwartet der Vergleich. Host-Weg:

   ```sh
   docker compose cp ~/photosort-sicherungen/photosort-2026-12-13.dump postgres:/tmp/
   docker compose cp ~/photosort-sicherungen/photosort-2026-12-13.bestand.txt postgres:/tmp/bestand-original.txt
   ```

   In Dockhand beide Dateien hochladen und die Bestandsausgabe dort auf `bestand-original.txt`
   umbenennen.

   **Aus einer automatischen Sicherung** stattdessen ein Paar der Ablage direkt in den Container
   `postgres` bringen, ohne Kopie auf der Platte des Hosts (Host-Weg, im Verzeichnis des Stacks;
   `sicherung` bleibt dabei gestoppt). Zuerst entscheiden, **welches** Paar: nach einem
   Datenverlust das letzte vor dem Verlust (Abschnitt „Nach einem Datenverlust", Schritt 2), nicht
   blind das jüngste. Der Block unten nimmt das jüngste Paar — richtig nur, wenn es vor dem Verlust
   entstanden ist. Sonst im Block die Zeile `stamm=…` durch den gewählten Namen ohne Endung
   ersetzen, etwa `stamm=photosort-2026-12-10`.

<!-- ci:auto-holen -->
```sh
set -eu
holen() { docker compose run --rm --no-deps -T --entrypoint sh sicherung -c "$1"; }
stamm=$(holen 'ls /sicherungen/photosort-*.dump | tail -n 1 | sed "s|.*/||; s|[.]dump\$||"')
case "$stamm" in
  photosort-[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]) ;;
  *) echo "keine automatische Sicherung gefunden" >&2; exit 1 ;;
esac
holen "cat /sicherungen/$stamm.dump" | docker compose exec -T postgres sh -c "umask 077; cat > /tmp/$stamm.dump"
holen "cat /sicherungen/$stamm.bestand.txt" | docker compose exec -T postgres sh -c 'umask 077; cat > /tmp/bestand-original.txt'
docker compose exec -T postgres sh -c 'ls -l /tmp/photosort-*.dump /tmp/bestand-original.txt'
```

   Der Block gibt am Ende den Namen der geholten Sicherung aus; er muss das gewählte Paar sein.

   In Dockhand: im Container `sicherung` die beiden Dateien des gewählten Tages herunterladen,
   in den Container `postgres` nach `/tmp` hochladen und die Bestandsausgabe dort auf
   `bestand-original.txt` umbenennen. Die heruntergeladenen Dateien sind eine Kopie wie in
   „Warum die Sicherungsdatei schutzwürdig ist" und werden danach gelöscht.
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

6. **Erst nach leerem Vergleich** `backend`, `worker` und `sicherung` starten. Das Backend wird
   ohne weiteren Befehl gesund; angemeldet wird mit den Zugangsdaten aus der Sicherung — die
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
