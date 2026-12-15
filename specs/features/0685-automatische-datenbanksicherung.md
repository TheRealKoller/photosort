# 0685 - Regelmäßige automatische Sicherung der Datenbank

**Status:** Implemented ([PR #692](https://github.com/TheRealKoller/photosort/pull/692))
**Erstellt:** 2026-12-15
**Bezug:** [Issue #685](https://github.com/TheRealKoller/photosort/issues/685), ADR
[`0159`](../decisions/0159-automatische-sicherung-eigener-dienst-host-verzeichnis-pruefung-im-schnappschuss.md)

**Umfang:** über dem Richtwert von rund 200 Zeilen, weil Takt, Prüfung, Aufbewahrung, Ablage und
CI-Nachweis je eigene prüfbare Zusicherungen tragen.

## Ziel

Die Datenbank der selbst gehosteten PhotoSort-Instanz hält die einzige Kopie aller Arbeit, die sich
nicht neu erzeugen lässt: Projekte, Bewertungen, Auswahl- und Ausschussentscheidungen,
Album-Entwürfe, Personen-Festlegungen, Konten. Die Anleitung aus Spec 0684 schützt nur, wenn der
Betreiber sie vorher befolgt. Vor einem versehentlichen Löschen von Container, Volume oder Stack in
Dockhand und vor einem verunglückten Deploy schützt erst eine regelmäßige, automatische Sicherung.

Geschützt wird gegen das Löschen in Dockhand und verunglückte Deploys — nicht gegen den Ausfall des
ganzen Servers oder seiner Platte. Dafür bleibt die händische Kopie außerhalb des Servers nach der
bestehenden Anleitung zuständig.

## User Story

Als Betreiber meiner selbst gehosteten PhotoSort-Instanz möchte ich, dass die Datenbank jeden Tag
ohne mein Zutun auf dem Server gesichert wird — außerhalb dessen, was beim Löschen von Containern,
Volumes oder Stacks in Dockhand mit verloren geht —, dass jede Sicherung auf Wiederherstellbarkeit
geprüft und gestaffelt aufbewahrt wird, damit ich nach einem versehentlichen Löschen oder einem
verunglückten Deploy höchstens die Arbeit eines Tages verliere, auch wenn ich vorher nicht an eine
händische Sicherung gedacht habe.

## Akzeptanzkriterien

Nachweis: **Unit** = pytest von `photosort.sicherung` · **CI** = funktionaler Schritt „Automatische
Sicherung (spec 0685)" in `docker-compose-check` · **CI-statisch** = Prüfung der gerenderten
Compose-Konfiguration und von `backend/Dockerfile.sicherung` · **Review** = Inhalt der Anleitung ·
**Daniel** = Lauf an der echten Instanz.

**Sicherung und Prüfung**

- [ ] **AK 1 Täglich ohne Zutun.** Läuft die Instanz an einem Kalendertag zur eingestellten Uhrzeit,
  beginnt ohne Handlung des Betreibers ein Sicherungslauf. Startet sie erst später am Tag, wird der
  Lauf nachgeholt. Kalendertag und Uhrzeit gelten in der eingestellten Zeitzone; Vorgabe sind 03:00
  und Europe/Berlin. Ein Tag, der schon eine gültige Sicherung hat, bekommt keinen weiteren Lauf, auch
  nicht nach einem Neustart. Das gilt auch an den Tagen der Zeitumstellung und über den Jahreswechsel.
  — *Unit* (Takt über jeden Tag zweier Jahre; nach einem Fehlschlag frühestens 60 min später ein neuer
  Versuch, höchstens 3 je Tag; Zählung beginnt um Mitternacht neu), *CI* (Lauf ohne Auslösung),
  *Daniel* (am Morgen nach dem Ausrollen liegt am Server eine Sicherung des Tages).
- [ ] **AK 2 Ohne Einrichtung.** Ein frisch aufgesetzter oder neu ausgerollter Stack aus dem
  Repository sichert. Der Betreiber setzt dafür keine Variable, legt kein Verzeichnis an, schaltet
  kein Profil ein und richtet auf dem Host nichts ein. — *CI-statisch* (Dienst ohne `profiles`,
  `restart: unless-stopped`, Vorgabe des Ablagepfads bei nicht gesetzter Variable), *Unit*
  (Vorgaben bei leerer Umgebung), *CI* (Ablage existiert vor dem Start nicht und wird angelegt),
  *Daniel* (Ausrollen über Dockhand).
- [ ] **AK 3 Jede Sicherung wird geprüft.** Jede Sicherung wird automatisch probeweise in eine
  eigene Prüfdatenbank derselben Instanz eingespielt. Dort liefert die Bestandsabfrage der Anleitung
  (`scripts/db-bestand.sql`, unverändert) bytegleich dieselbe Ausgabe wie am Original zum
  Sicherungszeitpunkt. Nur eine Sicherung mit bestandener Prüfung erscheint als gültige Sicherung in
  der Ablage. Die Sicherung einer Datenbank ohne Schema besteht die Prüfung nie. Die Prüfdatenbank ist
  nach jedem Lauf entfernt, auch nach einem Fehlschlag. — *Unit* (Lauf mit Fake: gleich, um ein Byte
  abweichend, ohne `alembic_version`, Ausnahme in jedem Schritt; Prüfdatenbank immer entfernt),
  *CI* (bei ruhiger Datenbank ist die Bestandsausgabe der automatischen Sicherung gleich der der
  händischen; `photosort_autopruefung` fehlt danach in `psql -l`), *Review* (keine zweite Abfrage).
- [ ] **AK 4 Mit der bestehenden Anleitung wiederherstellbar.** Aus jeder gültigen automatischen
  Sicherung lässt sich die Instanz nach `docs/betrieb.md` wiederherstellen. Danach ist der Vergleich
  leer, das Backend wird ohne weiteren Befehl gesund, und die Anmeldung gelingt mit den Konten aus
  der Sicherung, auch wenn die Zielumgebung andere Seed-Zugangsdaten trägt. — *CI* (`ci:auto-holen`
  + `ci:abfrage-kopieren` + `ci:wiederherstellen` + `ci:vergleichen`; von zwei inhaltlich
  verschiedenen Paaren wird das jüngere wiederhergestellt; altes Seed-Kennwort `200`, neues nicht),
  *Review* (wie man eine ältere Sicherung wählt), *Daniel*.
- [ ] **AK 5 Übersteht das Löschen in Dockhand.** Danach liegen alle Sicherungen unverändert auf dem
  Server, und die Instanz lässt sich aus ihnen wie in AK 4 wiederherstellen. Das gilt, wenn der Stack
  samt Containern und Volumes entfernt oder neu angelegt wird, auch über „ungenutzte Volumes
  aufräumen". — *CI-statisch* (Ablage ist ein Bind-Mount mit absoluter Quelle, kein Named Volume, mit
  `:Z`), *CI* (`down -v` und `docker volume prune -af`, danach dieselben Prüfsummen des Paares und
  eine Wiederherstellung in einem frischen Stack), *Daniel* („Stack löschen" und „ungenutzte Volumes
  aufräumen" in Dockhand, SELinux am Server).
- [ ] **AK 6 Gestaffelte Aufbewahrung.** Im täglichen Betrieb bleiben die gültigen Sicherungen der
  letzten 7 Tage und je die jüngste der letzten 4 ISO-Kalenderwochen; die laufende Woche zählt mit.
  Ältere werden entfernt. Fehlen Tage, zählen statt Kalendertagen die vorhandenen gültigen
  Sicherungen. Es bleiben dann die 7 jüngsten und je die jüngste der 4 jüngsten Wochen, die eine
  gültige Sicherung haben, also nie weniger als im täglichen Betrieb. Entfernt wird nur unmittelbar
  nach dem Ablegen einer neuen gültigen Sicherung. Ein fehlgeschlagener, abgebrochener oder
  übersprungener Lauf entfernt nichts. Reste eines abgebrochenen Laufs zählen nie als Sicherung und
  werden beim nächsten Lauf geräumt. Dateien, die dem Namensmuster nicht folgen, bleiben unberührt.
  — *Unit*.

**Betrieb**

- [ ] **AK 7 Zustand nachprüfbar.** Ein in `docs/betrieb.md` beschriebener Schritt zeigt Name und
  Entstehungszeit der jüngsten gültigen Sicherung. Er zeigt auch, ob der letzte Lauf fehlgeschlagen
  ist, und nennt dann den gescheiterten Schritt. Der Schritt steht für das Dockhand-Terminal und als
  Host-Weg in der Anleitung. Ein durch Neustart unterbrochener Lauf erscheint als fehlgeschlagen, nie
  als „läuft". — *Unit* (Bericht, Exit 1 bei fehlgeschlagenem oder abgebrochenem letzten Lauf, sonst
  0; fehlende und unlesbare Zustandsdatei), *CI* (markierter Block `ci:sicherung-status`: Exit 0,
  nennt das Paar des Tages), *Review*.
- [ ] **AK 8 Arbeit läuft ungestört weiter.** Während Sicherung und Prüfung bleibt PhotoSort
  erreichbar. Schreibzugriffe gelingen ohne Fehler und sind danach alle vorhanden. Die Sicherung gibt
  einen einzigen Zeitpunkt wieder. Eine gleichzeitig nach der Anleitung angelegte und geprüfte
  händische Sicherung endet mit „Vergleich leer". Jede Seite entfernt nur ihre eigene Prüfdatenbank
  und ihre eigenen Dateien. — *CI* (gleichzeitiger Start mit `ci:sichern`/`ci:pruefen`;
  `UPDATE`-Schleife ohne Sequenzverbrauch während des Laufs, die Zahl der erfolgreichen `UPDATE`s
  ist danach am Datensatz ablesbar; `/api/health` liefert während des Laufs `200`), *Unit*
  (Prüfdatenbank nur `photosort_autopruefung`; dieselbe Schnappschuss-Kennung an Dump und Abfrage;
  Schnappschuss vor dem Einspielen geschlossen).
- [ ] **AK 9 Schutzwürdigkeit bleibt gewahrt.** Ablage und Dateien liest nur Root des Hosts
  (Verzeichnis `0700`, Dateien `0600`). Die Vorgabe der Ablage liegt außerhalb jedes
  Repository-Checkouts. Kein anderer Dienst bindet sie ein, `sicherung` veröffentlicht keinen Port,
  und PhotoSort bekommt keinen Endpunkt dazu. Zustand und Statusausgabe enthalten weder
  Bestandsausgabe noch Projektnamen noch Zugangsdaten. — *CI* (Rechte und Besitzer per `sudo stat`),
  *CI-statisch* (Bind-Mount nur an `sicherung`, kein `ports`, Vorgabepfad absolut und nicht unter
  dem Checkout), *Unit* (Rechte in `tmp_path`; Grund ohne Inhalte), *Review* (`backend/openapi.json`
  unverändert).
- [ ] **AK 10 Anleitung.** `docs/betrieb.md` beschreibt, wo die automatischen Sicherungen liegen,
  wie man ihren Zustand prüft und wie man aus ihnen wiederherstellt. Die Anleitung sagt ausdrücklich,
  dass die Sicherungen einen Ausfall des Servers oder seiner Platte nicht überstehen und dafür die
  händische Kopie außerhalb des Servers nötig bleibt. — *Review*, *CI* (Blöcke `ci:sicherung-status`
  und `ci:auto-holen` werden ausgeführt; fehlt ein Block, wird der Schritt rot), *Daniel*
  (Dockhand-Weg: Terminal `sicherung`, Herunterladen).

## Datenmodell-Bezug

Kein Schema-Eingriff, keine Migration. Der Dienst liest den gesamten Bestand per `pg_dump` und legt
je Lauf vorübergehend die Prüfdatenbank `photosort_autopruefung` derselben Instanz an.

## Architektur / Umsetzung

Grundlage: ADR [`0159`](../decisions/0159-automatische-sicherung-eigener-dienst-host-verzeichnis-pruefung-im-schnappschuss.md).
Verfahren, Prüfdatenbank-Prinzip und Bestandsabfrage kommen unverändert aus Spec 0684 / ADR 0158.
`scripts/db-bestand.sql` bleibt die einzige Abfrage und wird nicht verändert.

**Dienst `sicherung`** in `docker-compose.yml`: ohne Profil, `restart: unless-stopped`, `init: true`,
`depends_on` `postgres` und `backend` (`service_healthy`), kein `ports:`.
- `build: {context: ., dockerfile: backend/Dockerfile.sicherung}`. Das Image steht auf
  `FROM postgres:18-alpine`, also zeichengleich mit `services.postgres.image`; dazu kommen
  `apk add --no-cache python3 py3-psycopg tzdata`, `COPY` von `backend/src/photosort/__init__.py`,
  `backend/src/photosort/sicherung/` und `scripts/db-bestand.sql` nach `/opt/sicherung/`,
  `ENV PYTHONPATH=/opt/sicherung`, `ENTRYPOINT ["python3","-m","photosort.sicherung"]` und
  `CMD ["dienst"]`. Neu ist eine Wurzel-`.dockerignore` als Allowlist (`*`, dazu genau diese drei
  Pfade freigegeben, `**/__pycache__` ausgeschlossen). Andere Builds mit der Wurzel als Kontext gibt
  es nicht.
- `environment`: `PGHOST: postgres` sowie `PGUSER`, `PGPASSWORD` und `PGDATABASE` aus
  `${POSTGRES_*:-photosort}` wie beim Backend, `SICHERUNG_UHRZEIT: ${SICHERUNG_UHRZEIT:-03:00}`,
  `TZ: ${SICHERUNG_ZEITZONE:-Europe/Berlin}`. Kein Kennwort steht in einem Befehl.
- `volumes`: genau `${SICHERUNG_VERZEICHNIS:-/var/lib/photosort-sicherungen}:/sicherungen:Z`. Das
  ist ein Bind-Mount, kein Volume. Docker legt das Verzeichnis beim ersten Start an. Kein anderer
  Dienst bindet es ein.
- `docker-compose.e2e.yml` setzt für den Dienst `profiles: ["nicht-im-pruefstack"]` (Muster des
  `worker`), `docker-compose.demo.yml` setzt `profiles: ["nicht-im-demostack"]`. Die beiden
  Cache-Overlays nehmen `sicherung` wie `backend` auf.

**Paket `backend/src/photosort/sicherung/`.** Es importiert nur die Standardbibliothek, `psycopg`
und sich selbst, weil das Image nichts anderes aus `photosort` enthält. Die Laufzeit ist Alpines
`python3`; der Code bleibt deshalb 3.12-kompatibel.
- `aufbewahrung.py` (reine Funktion `zu_behalten(daten) -> set[date]`): behalten werden die 7
  neuesten gültigen Tage, dazu je der neueste Tag der 4 neuesten ISO-Wochen, die eine gültige
  Sicherung haben.
- `zeitplan.py` (rein, `naechster_lauf(jetzt, uhrzeit, gueltig_heute, fehlversuche_heute,
  letzter_fehlversuch) -> datetime | None`):
  - Fällig ist ein Lauf, wenn heute keine gültige Sicherung existiert, die Uhrzeit erreicht ist und
    weniger als 3 Fehlversuche vorliegen.
  - Nach einem Fehlversuch wird frühestens 60 min später erneut versucht.
  - Beim Start wird nachgeholt.
  - Die Schleife schläft höchstens 5 min am Stück und rechnet danach neu.
- `ablage.py`, Dateien in `/sicherungen`:
  - Namen sind `photosort-YYYY-MM-DD.dump` und `photosort-YYYY-MM-DD.bestand.txt`, wie in der
    Anleitung.
  - Gültig ist nur ein vollständiges Paar.
  - Das Arbeitsverzeichnis ist `/sicherungen/.arbeit/` (dasselbe Dateisystem, damit `rename` atomar
    ist). Übernommen wird erst die Bestandsdatei, die Sicherung zuletzt.
  - Ein Paarrest und `.arbeit/` werden beim nächsten Lauf geräumt.
  - Fremde Dateien bleiben unberührt.
  - Beim Start setzt der Dienst `umask 077` und `chmod 0700` auf `/sicherungen`; Dateien entstehen
    mit `0600`.
- `zustand.py`:
  - `/sicherungen/zustand.json` wird atomar geschrieben (tmp + rename) und enthält den letzten Lauf
    (`beginn`, `ende`, `ergebnis` = `laeuft`/`gueltig`/`fehlgeschlagen`, `schritt`, `grund`) sowie
    die Fehlversuche des Tages.
  - Steht beim Dienststart noch `laeuft` darin, wird der Lauf als `fehlgeschlagen` (abgebrochen)
    eingetragen.
  - `bericht(...)` liefert die jüngste gültige Sicherung (Name und Entstehungszeit aus der `mtime`
    der `.dump`), den letzten Lauf mit Ergebnis und Schritt, Zahl und älteste der aufbewahrten
    Sicherungen sowie den nächsten Versuch.
  - Der Grund enthält nie Bestandsausgabe, Diff, Projektnamen oder Zugangsdaten.
- `lauf.py`, ein Lauf gegen das Protokoll `Datenbank`, unter `fcntl.flock` auf
  `/sicherungen/.lauf.lock` (belegt → überspringen). Ablauf:
  1. Zustand auf `laeuft` setzen, Reste räumen.
  2. Schnappschuss öffnen.
  3. `dump(snapshot, .arbeit/…dump)` ausführen.
  4. `bestand(snapshot)` am Original abfragen.
  5. Schnappschuss schließen.
  6. `probe_einspielen` ausführen.
  7. `bestand_probe()` abfragen.
  8. `probe_entfernen()` aufrufen, immer im `finally`.

  Gültig ist der Lauf, wenn beide Ausgaben bytegleich sind und das Original eine Zeile
  `tabelle|alembic_version|n|…` mit n ≥ 1 trägt. Dann wird das Paar übernommen, danach räumt
  `aufbewahrung` auf, danach wird der Zustand `gueltig` geschrieben. Jeder andere Ausgang schreibt
  `fehlgeschlagen` mit dem Schritt, es wird nichts übernommen und nichts entfernt.
- `postgres.py`, der echte Adapter:
  - Der Schnappschuss ist eine psycopg-Verbindung mit `REPEATABLE READ`, `read_only` und
    `SELECT pg_export_snapshot()`; sie bleibt offen, bis der Dump und die Abfrage am Original
    fertig sind.
  - `pg_dump -Fc --snapshot=<id> -f …`.
  - Abfrage: `psql -X -At -q -v ON_ERROR_STOP=1 [-c "BEGIN ISOLATION LEVEL REPEATABLE READ"
    -c "SET TRANSACTION SNAPSHOT '<id>'"] -f db-bestand.sql [-c COMMIT]`. Dieselbe Funktion läuft
    ohne Schnappschuss gegen `-d photosort_autopruefung`, damit beide Ausgaben gleich formatiert
    sind.
  - Probe: `dropdb --if-exists photosort_autopruefung`, `createdb -O "$PGUSER"`,
    `pg_restore --single-transaction --no-owner --no-acl`.
  - Der stderr der Werkzeuge geht ins Container-Log, das nur der Betreiber sieht; der Zustand
    enthält nur Schritt und Exit-Code.
- `__main__.py`:
  - `dienst` ist die Schleife. Ist `SICHERUNG_UHRZEIT` ungültig (nicht `HH:MM`), endet er mit
    Exit 2 und einer Meldung.
  - `status` gibt `bericht` aus und endet mit Exit 1, wenn der letzte Lauf fehlgeschlagen ist,
    sonst mit 0.

**Datenfluss:** `postgres` → (exportierter Schnappschuss) → `pg_dump` + Abfrage am Original →
`.arbeit/` → Probe in `photosort_autopruefung` → Vergleich → `rename` in `/sicherungen` →
Aufbewahrung → `zustand.json`. Lesend erreichbar ist das nur über den Host (root) und den
Container `sicherung`; die Oberfläche hat keinen Weg dorthin.

**Gleichzeitigkeit:**
- Die App schreibt ungehindert weiter; `pg_dump` hält nur `ACCESS SHARE`. Eine Migration während
  des Dumps wartet Sekunden.
- Eine händische Sicherung benutzt `photosort_pruefung` und `/tmp` des `postgres`-Containers. Beide
  Namen fasst der Dienst nie an.
- Sequenzstände sind nicht transaktional: Ein `nextval` zwischen Dump und Abfrage kann einen Lauf
  fälschlich durchfallen lassen. Er wird dann als ungültig gewertet und nach 60 min wiederholt. Ein
  falsch „gültiger" Lauf ist damit ausgeschlossen.

**`docs/betrieb.md`**, neuer Abschnitt „Automatische Sicherung":
- Ort und `SICHERUNG_VERZEICHNIS`, Rechte, eigenes Verzeichnis je Instanz.
- Takt und Nachholen.
- Zustand prüfen: Dockhand-Terminal `sicherung`: `python3 -m photosort.sicherung status`;
  Host-Weg `docker compose exec -T sicherung …`; der Block trägt `<!-- ci:sicherung-status -->`.
- Wiederherstellen aus einer automatischen Sicherung: das neueste Paar ohne Kopie auf der
  Host-Platte nach `/tmp/<name>.dump` bzw. `/tmp/bestand-original.txt` des `postgres`-Containers
  bringen. Möglich ist `docker compose cp sicherung:… - | docker compose cp - postgres:/tmp/`; in
  Dockhand über Herunterladen und Hochladen. Der Block trägt `<!-- ci:auto-holen -->` und hat keine
  Platzhalter (neuestes Paar per Glob).
- „Wiederherstellen" Schritt 1 stoppt `backend worker sicherung`, Schritt 6 startet alle drei.
  `sicherung` muss vor `ci:wiederherstellen` gestoppt sein.
- Ausdrücklicher Satz: Die Ablage übersteht keinen Ausfall des Servers oder seiner Platte, die
  händische Kopie außerhalb bleibt nötig.
- Die Schutzwürdigkeit gilt wie für jede Sicherungsdatei.

`.env.example`: `SICHERUNG_VERZEICHNIS`, `SICHERUNG_UHRZEIT`, `SICHERUNG_ZEITZONE` als
auskommentierte Vorgaben.

**CI** (kein neuer Job):
- Unit-Tests der Logik laufen in `backend`.
- `docker-compose-check` setzt jobweit `SICHERUNG_VERZEICHNIS: ${{ runner.temp }}/…`. Die
  Schritte 0013 und 0684 behandeln `sicherung` wie die Anleitung (stoppen vor
  `ci:wiederherstellen`).
- Statisch:
  - Das `FROM` in `backend/Dockerfile.sicherung` ist gleich `services.postgres.image`.
  - `services.sicherung` hat kein `ports`, genau ein Volume vom Typ `bind`, Ziel `/sicherungen`,
    absolute Quelle; kein anderer Dienst bindet Quelle oder Ziel ein.
  - Kein `profiles` in der Basis.
  - Mit dem e2e- bzw. Demo-Overlay listet `config --services` `sicherung` nicht.
- Neuer funktionaler Schritt „Automatische Sicherung (spec 0685)" nach dem 0684-Schritt:
  - Vorbereitung: `rm -f .env`, `$RANDOM`-Zugangsdaten, `SICHERUNG_UHRZEIT=00:00`, `trap` mit
    `down -v` und Löschen des Verzeichnisses; Demo-Bestand seeden.
  - (a) Bei ruhiger Datenbank `sicherung` starten und **gleichzeitig** die Anleitungsblöcke
    `ci:sichern`/`ci:abfrage-kopieren`/`ci:pruefen` ausführen. Erwartet: beide gültig bzw.
    „Vergleich leer".
  - (b) Das heutige Paar löschen und `restart sicherung` mit einer laufenden `UPDATE`-Schleife ohne
    Sequenzverbrauch. Erwartet: gültig (belegt den gemeinsamen Schnappschuss).
  - Prüfungen: der Status-Block, Rechte `0700`/`0600`, `photosort_autopruefung` fehlt in `psql -l`.
  - (c) `down -v`. Erwartet: das Paar existiert noch. Dann frischer Stack mit geändertem
    Seed-Kennwort, `ci:auto-holen` + `ci:abfrage-kopieren` + `ci:wiederherstellen` +
    `ci:vergleichen`. Erwartet: Vergleich leer, Backend gesund, altes Kennwort `200`, neues nicht.
  - Begrenzte Warteschleifen auf `status`, kein `set -x`, kein Artefakt-Upload.

**Reihenfolge für `developer`** (TDD je Schritt):
1. `aufbewahrung`
2. `zeitplan`
3. `ablage` + `zustand` (tmp_path)
4. `lauf` mit Fake-`Datenbank`: gültig; Probe weicht ab; Original ohne Schema; Ausnahme je
   Schritt; Probe immer entfernt; Aufbewahrung nur nach gültig; Lock belegt; `laeuft` →
   abgebrochen
5. `__main__` (Konfiguration, Exit-Codes von `status`) und `postgres.py`
6. Dockerfile + `.dockerignore`
7. CI-Schritte rot
8. Compose + Overlays + `.env.example`
9. `docs/betrieb.md`

`docs/architecture.md` und `docs/setup.md` hat `architect` bereits ergänzt; nur bei Abweichung
nachziehen.

**Ergänzungen aus Security- und Test-Konsultation** (gelten vor dem Text oben, wo sie abweichen):
- `.gitignore` führt zusätzlich `*.bestand.txt`.
- `__main__`: Gleicht `PGDATABASE` `photosort_autopruefung` oder `photosort_pruefung`, endet
  `dienst` mit Exit 2.
- `postgres.py`: alle Werkzeuge als Argumentliste ohne Shell; die Schnappschuss-Kennung geht nur nach
  `fullmatch(r"[0-9A-F]+-[0-9A-F]+-[0-9]+")` in einen Befehl.
- `zustand.py`: `schritt` und `grund` nur aus einer geschlossenen Wertemenge plus Exit-Code, nie aus
  `str(exc)`.
- Ein abgebrochener Lauf (`laeuft` beim Start) zählt als Fehlversuch. Scheitert `probe_entfernen`,
  ist der Lauf ungültig. Bei unlesbarer Zustandsdatei endet `status` mit Exit 1.
- Zwei zusätzliche statische Prüfungen: Form von `backend/Dockerfile.sicherung` (genau drei `COPY`
  mit festen Quellen, kein `COPY .`/`ADD`/`ARG`, `ENV` nur `PYTHONPATH`, kein `pip`) und die
  Allowlist der Wurzel-`.dockerignore`.
- CI: Die Ablage des Jobs wird in einem Schritt per `$GITHUB_ENV` gesetzt (`runner.temp` ist auf
  Job-Ebene nicht verfügbar); der Schritt 0685 bekommt eine eigene, vorher nicht existierende
  Ablage; Lesen, Rechteprüfung und Aufräumen über `sudo`; Name und Datum des Paares kommen aus
  `status`, nie von der Runner-Uhr. In (b) wird das Paar aus (a) auf den Vortag umbenannt statt
  gelöscht, in (c) wird das jüngere Paar wiederhergestellt; (c) räumt zusätzlich mit
  `docker volume prune -af`.
- `docs/betrieb.md` zusätzlich: nach einem Datenverlust `sicherung` als Erstes stoppen; Gelöschtes
  bleibt bis zu vier Wochen in den Sicherungen; je Instanz ein eigenes, neues, absolutes Verzeichnis
  außerhalb jedes Checkouts, nie ein vorhandenes.

## UI/UX

Nicht relevant: Die Story hat keine sichtbare Oberfläche; Hinweis, Anzeige und Wiederherstellen über
die Oberfläche sind ausdrücklich Out of Scope.

## Security

Sicherheitsrelevant: Auf dem Server liegen bis zu elf Vollkopien aller Datenbank-Assets
(Argon2-Hashes, Personennamen, biometrische Referenzmerkmale samt Gesichtsboxen, GPS, Ortsnamen,
Bewertungen), und ein Dauerdienst hält die Superuser-Zugangsdaten. Keine neuen Endpunkte, Ports
oder Eingaben von außen. Die Auflagen aus Spec 0684 gelten weiter; neuer Grundsatz „Leserkreis
einer Kopie" in `specs/architecture/0003-securitykonzept.md`.

**Bedrohungen:** (1) Ablage für weitere Host-Konten lesbar (UID-Abbildung, Modus, offener
Elternpfad). (2) Zeileninhalt (Bestandsausgabe, Diff, Datenbank-Fehlertext) in Log, `zustand.json`
oder `status`. (3) Kennwort in Prozessargumenten (`ps` auf dem Host zeigt jeden Containerprozess)
oder im Image. (4) Der Kontext Repository-Wurzel trägt `.env`, `photo-cache/`, `e2e/.auth/` ins
Image. (5) Ablage im Checkout oder über die Oberfläche erreichbar. (6) Probe oder Aufbewahrung
greift auf fremde bzw. liegengebliebene Dateien. (7) Nach einem Totalverlust verdrängen gültige
Sicherungen der leer neu gestarteten Instanz die echten.

**Gegenmaßnahmen (Muss):**
- Container-Root, kein `USER`/`user:`; beim Start `umask 077`, `chmod 0700` auf `/sicherungen`;
  jede Datei, auch `zustand.json`, entsteht mit `0600` (CI prüft die Modi).
- Zugangsdaten nur über die libpq-Umgebung, nie in Argumenten, Verbindungs-URL, Log oder Zustand;
  Werkzeuge als Argumentliste ohne Shell. Die Schnappschuss-Kennung geht nur nach
  `fullmatch(r"[0-9A-F]+-[0-9A-F]+-[0-9]+")` in den Befehl. Gleicht `PGDATABASE` dem
  Probennamen oder `photosort_pruefung`, endet `dienst` mit Exit 2.
- Bestandsausgaben und ihr Vergleich erscheinen nie in Log, Zustand oder `status`; `schritt` und
  `grund` stammen aus einer geschlossenen Menge plus Exit-Code, nie aus `str(exc)`. Test: Ein
  Markertext aus der Fake-`Datenbank` (Ausgabe und Ausnahme) fehlt in `zustand.json`, `status`
  und Log. Der stderr der Postgres-Werkzeuge darf ins Container-Log.
- `Dockerfile.sicherung`: genau drei `COPY` mit festen Quellpfaden, kein `COPY .`/`ADD`, kein
  `ARG`, `ENV` nur `PYTHONPATH`, Pakete nur per `apk`, kein `pip`. Die Wurzel-`.dockerignore`
  beginnt mit `*` und gibt genau die drei Pfade frei. Beides statisch geprüft.
- Kein `ports:`, kein anderer Dienst bindet Quelle oder Ziel ein (statisch), kein Endpunkt und
  keine nginx-Route zur Ablage.
- `.gitignore` führt zusätzlich `*.bestand.txt`. Anleitung: je Instanz ein eigenes, neues,
  absolutes Verzeichnis außerhalb jedes Checkouts, nie ein vorhandenes (es wird auf 0700 gesetzt).
- Die Probe spielt nur die Datei ein, die der Lauf eben selbst geschrieben hat. Reste in
  `.arbeit/` werden gelöscht, nie geprüft oder übernommen. Gelöscht wird nur in `.arbeit/` und
  per `fullmatch` des Namensmusters, ohne Symlinks zu folgen.
- `ci:auto-holen` streamt direkt nach `/tmp` des `postgres`-Containers, ohne Kopie auf der
  Host-Platte; danach gilt das `rm` aus 0684. Ein Download über Dockhand ist eine Kopie nach den
  0684-Regeln.
- Anleitung: Nach einem Datenverlust wird `sicherung` als Erstes gestoppt. Gelöschtes bleibt bis
  zu vier Wochen in den Sicherungen.
- CI wie 0684 (Demo-Bestand, `$RANDOM`, kein `set -x`, kein Artefakt-Upload); die Ablage liegt
  unter `runner.temp` und wird im `trap` gelöscht.

**Getragen (kein neuer Leserkreis):** Superuser-Zugangsdaten wie bei `backend`/`worker`; eine
eigene Rolle brächte ein neues Geheimnis und einen Einrichtungsschritt ohne Schutzgewinn.
`apk`-Pakete ungepinnt wie die Basis `postgres:18-alpine`. Bei rootless Docker liest das
ausführende Konto, wie beim Datenbank-Volume. Einen Ausfall des Servers übersteht die Ablage nicht.

## Teststrategie

**Unit** (Job `backend`, Python 3.12, `mypy --strict`, Coverage über das ganze Paket, keine echte
Datenbank). Je Modul `backend/tests/test_sicherung_<modul>.py`; `FakeDatenbank` (Aufrufprotokoll,
Fehler je Schritt) liegt in `backend/tests/support/`.
- `aufbewahrung`: ≤ 7 Tage; 8 und 35 Folgetage mit genauer Erwartungsmenge; Woche 53 am
  Jahreswechsel (2026-12-31 und 2027-01-02 in derselben Woche); Lücken (jeder dritte Tag, 5 Wochen
  Pause) behalten nie weniger; leere Menge.
- `zeitplan`, `jetzt` mit `ZoneInfo`: jeder Tag 2026–2027 genau ein Lauf am selben Ortsdatum;
  Uhrzeit in der übersprungenen (02:30 am 2027-03-28) und der doppelten Stunde (2027-10-31);
  Nachholen und Warten; heute gültig → kein Lauf; Fehlversuch → +60 min, nach dem dritten nichts
  mehr am selben Tag, am Folgetag wieder fällig; Wiederholung über Mitternacht; Schlafdauer ≤ 5 min.
  Dateiname und „heute" stammen aus derselben Datumsfunktion.
- `ablage`/`zustand`: nur vollständige Paare zählen; Reste und `.arbeit/` werden geräumt; fremde
  Namen (`.bak`, `2026-13-45`, Großschreibung, Verzeichnis, Symlink) bleiben unberührt und
  ungezählt; `0700`/`0600` (`umask` im `finally` zurücksetzen); atomares Schreiben; `laeuft` →
  abgebrochen und als Fehlversuch gezählt; fehlende und unlesbare Zustandsdatei; Bericht aus der
  Ablage; Grund ohne Kennwort, Projektname oder Bestandszeile.
- `lauf`: gültig → erst Bestand, dann Sicherung umbenannt, dann Aufbewahrung, dann `gueltig`; eine
  Abweichung um ein Byte, `alembic_version` fehlt, `n=0` oder nur `alembic_version_alt` → ungültig;
  Ausnahme in jedem Schritt → `fehlgeschlagen` mit Schritt, bei 10 vorhandenen Paaren sind Namen und
  Inodes danach gleich; `probe_entfernen` genau einmal, scheitert es → ungültig; `os.replace`
  scheitert zwischen beiden Umbenennungen → kein gültiges Paar; Lock belegt (echtes `flock`) → kein
  Aufruf, Zustand unverändert.
- `postgres`: `run`/`connect` injiziert; `dropdb`/`createdb`/`pg_restore`/Probeabfrage zielen nur
  auf `photosort_autopruefung`; kein Kennwort in den Argumenten; Exit ≠ 0 → Ausnahme mit Schritt und
  Exit-Code, ohne stderr; Schnappschuss-Kennung gegen ein festes Muster geprüft.
- `__main__`: Vorgaben; `SICHERUNG_UHRZEIT` `24:00`, `3:00`, `03:60` oder leer → Exit 2; `status`
  0/1; `dienst` mit injiziertem `schlafen`. Importwächter (AST) über das Paket und
  `photosort/__init__.py`.

**CI-statisch** (mit `env -u SICHERUNG_VERZEICHNIS`): wie im Abschnitt Architektur, dazu `:Z`,
`restart`, Vorgabepfad absolut und nicht unter `$GITHUB_WORKSPACE`, jede `FROM`-Zeile.
**CI funktional:** Abläufe (a)–(c) wie im Abschnitt Architektur. Jeder Schritt hat eine eigene,
vorher nicht existierende Ablage; Name und Datum kommen aus `status`; Lesen, Rechte und Aufräumen
über `sudo`. In (b) wird das Paar aus (a) auf den Vortag umbenannt, statt es zu löschen. In (c) wird
das jüngere Paar wiederhergestellt; Bestand und Prüfsummen bleiben über `down -v` und
`volume prune -af` gleich. **Daniel:** Dockhand, SELinux, erste Sicherung am Server. Testmuster und
Lücken stehen in `specs/architecture/0002-testkonzept.md`.

## Entscheidungen

- `architect` konsultiert (Schritt 1): eigener Dienst `sicherung` im Stack, Ablage als
  Host-Bind-Mount, Prüfung im exportierten Schnappschuss (ADR 0159).
- ux-ui-designer nicht konsultiert (Schritt 2): kein konkreter Bezug zu einer sichtbaren Oberfläche;
  die Story schließt Hinweis und Wiederherstellen über die Oberfläche aus.
- `test-engineer` konsultiert (Schritt 3): Akzeptanzkriterien geschärft, Testkonzept ergänzt.
- `security-engineer` konsultiert (Schritt 3): sicherheitsrelevant, Grundsatz „Leserkreis einer
  Kopie" im Securitykonzept ergänzt.
- Aufbewahrung bei Lücken zählt vorhandene gültige Sicherungen statt Kalendertage (AK 6): im
  täglichen Betrieb identisch mit „7 Tage / 4 Wochen", bei Lücken bleibt mehr, nie weniger.
- Vorgaben: 03:00, Europe/Berlin, `/var/lib/photosort-sicherungen`; je über Umgebungsvariable
  änderbar, keine davon ist zu setzen.
- Kein Healthcheck für `sicherung`: ein „unhealthy" wäre ein Hinweis auf eine fehlgeschlagene
  Sicherung, und Hinweise sind Out of Scope.

## Offene Fragen

- Keine an den Stakeholder. Am Server zu bestätigen (Daniel): Bind-Mount mit `:Z` unter Dockhand,
  „Stack löschen" lässt den Bind-Pfad unberührt, Herunterladen aus dem Container `sicherung`.

## Out of Scope

- Schutz gegen den Ausfall des ganzen Servers oder seiner Platte (automatische Kopie außerhalb des
  Servers; die eigene OpenCloud läuft auf demselben Server und zählt nicht).
- Ein Hinweis in PhotoSort, wenn eine Sicherung fehlschlägt oder ausbleibt.
- Rücknahme von Fehlbedienungen innerhalb der App.
- Wiederherstellen über die Oberfläche.
- Sicherung der Fotos und der übrigen Volumes.
- Weitere Auslöser, etwa eine Sicherung vor jedem Deploy.
