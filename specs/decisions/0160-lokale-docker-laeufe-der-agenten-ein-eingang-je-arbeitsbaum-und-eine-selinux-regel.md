# 0160 - Lokale Docker-Läufe der Agenten: ein Eingang je Arbeitsbaum, eine SELinux-Regel am Rechner

**Status:** Accepted
**Datum:** 2026-12-16
**Bezug:** Issue [#686](https://github.com/TheRealKoller/photosort/issues/686), Spec 0686.

**Umfang:** knapp über dem Richtwert von rund 100 Zeilen, weil jede Zusage ihre Verletzungsfolge
vollständig trägt.

## Kontext

Daniels Entwicklungsrechner läuft unter Fedora mit SELinux im Modus `enforcing`; der Docker-Daemon
(`moby-engine`) startet mit `--selinux-enabled`, Container laufen als `container_t` mit eigenem
MCS-Kategorienpaar. Die Werkzeug-Shells der Agenten laufen mit gesetztem `no_new_privs`. Der
Docker-Client und seine Plugins (`/usr/bin/docker`, `…/cli-plugins/docker-compose`) tragen
`container_runtime_exec_t`; ihr Start wechselt automatisch von `unconfined_t` nach
`container_runtime_t`. Unter `no_new_privs` verlangt dieser Wechsel die Berechtigung
`process2:nnp_transition`, die die Richtlinie nicht gewährt: Jeder Start protokolliert eine
Ablehnung und läuft im alten Kontext weiter. Dateien aus dem Arbeitsbaum tragen `user_home_t`;
`container_t` liest sie über einen Bind-Mount nicht.

Ohne `-p` heißt ein Compose-Projekt wie das Verzeichnis der ersten Compose-Datei — im
Haupt-Checkout `photosort`, also wie Daniels eigener Stack; das Prüf-Overlay setzt fest
`photosort-e2e`. Die CI-Schritte löschen und schreiben `.env` im Arbeitsverzeichnis, entfernen
Volumes mit `down -v` und `docker volume prune -af` und legen einen Buildx-Builder an.

## Entscheidung

### 1. Ein Eingang: `scripts/docker-lokal.sh`

Jeder `docker`-Aufruf eines Agenten auf Daniels Rechner — auch ein nur lesender — läuft als
`scripts/docker-lokal.sh -- <befehl …>`. Das Skript prüft die Vorbedingungen aus Punkt 2 und 5,
setzt die Umgebung aus Punkt 3 und 4 und führt den Befehl im aktuellen Verzeichnis aus; sein
Exit-Code ist der des Befehls. `scripts/docker-lokal.sh aufraeumen` entfernt die eigenen
Ressourcen (Punkt 3). Verletzte Vorbedingung: Exit `30`, nichts ausgeführt, Begründung auf stderr.

Die Regeln dazu stehen ausschließlich im Skill `docker-lokal`; `CLAUDE.md` nennt ihn als
Konvention, `browse-app` und `developer` verweisen funktional darauf.

### 2. Nur im eigenen Arbeitsbaum

**Was gilt:** Das Skript läuft nur, wenn `git rev-parse --path-format=absolute --git-dir` und
`… --git-common-dir` verschieden sind (verbundener Arbeitsbaum). Im Haupt-Checkout und außerhalb
eines Repositoriums: Exit `30`. **Wofür:** jeden lokalen Docker-Lauf, gleich welcher Art.
**Bei Verletzung:** Ein nachgespielter CI-Schritt löschte oder überschriebe die `.env` mit Daniels
Zugangsdaten, und Compose lüde sie in den Stack.

### 3. Eigener Projektname, Aufräumen nur über ihn

Das Skript setzt `COMPOSE_PROJECT_NAME=photosort-wt-<name>`; `<name>` ist der Verzeichnisname des
Arbeitsbaums, kleingeschrieben, jedes Zeichen außerhalb `[a-z0-9-]` als `-`. Die Variable schlägt
`name:` aus `docker-compose.e2e.yml`; die Trennung des Prüfstacks vom Produktivstack (ADR 0058
Punkt 6d) bleibt erhalten und gilt zusätzlich gegenüber Daniels eigenem Prüfstack. Das Präfix
`photosort-wt-` ist den Agenten vorbehalten. Dazu `BUILDX_BUILDER=default`.

**Was gilt:** Ein Agent entfernt oder stoppt ausschließlich Ressourcen mit dem Label
`com.docker.compose.project=<eigener Name>`; `aufraeumen` wählt Container, Netze, Volumes und
gebaute Images genau über dieses Label. Untersagt sind Befehle, die über Projektgrenzen wirken
(`… prune`, `buildx create|use|rm|prune`, `context use`), und Compose ohne den gesetzten Namen;
einzige Ausnahme sind reine `config`-Aufrufe. **Bei Verletzung:** `down -v` oder `prune` träfe
Datenbank und Bildcache von Daniels Stacks; ein `buildx use` stellte seinen Standard-Builder um.

### 4. Was der Lauf anlegt, liegt in `<Arbeitsbaum>/.docker-lokal/`

Das Skript setzt `TMPDIR`, `RUNNER_TEMP`, `SICHERUNG_VERZEICHNIS`, `npm_config_cache` und
`PLAYWRIGHT_BROWSERS_PATH` auf Verzeichnisse unter `.docker-lokal/` (gitignoriert) und
`CACHE_SCHREIBEN`/`CACHE_BAKE_SCHREIBEN` auf leer. Docker legt Images und Volumes in seiner eigenen
Ablage an; dafür gilt Punkt 3.

Für diese Wegwerf-Stacks liegt die Sicherungsablage damit im Arbeitsbaum. Das ergänzt ADR 0159
Punkt 2, dessen Zusage die Ablage einer Instanz mit echten Daten betrifft. **Bei Verletzung**
(Ablage auf der Vorgabe): `:Z` etikettierte `/var/lib/photosort-sicherungen` auf die Kategorien
des Wegwerf-Containers um, und eine echte Instanz auf demselben Rechner verlöre den Zugriff auf
ihre Ablage. `aufraeumen` entfernt root-eigene Reste unter `.docker-lokal/` über einen
Wegwerf-Container mit dem eigenen Label, weil die Agenten-Shell kein `sudo` ausführen kann.

### 5. Kennzeichnung eingebundener Dateien

**Was gilt:** Ein Bind-Mount bindet nur einen Pfad innerhalb des eigenen Arbeitsbaums ein, den
engsten (Datei oder eigenes Unterverzeichnis, nie die Wurzel des Arbeitsbaums oder ein
Elternverzeichnis), und trägt `:Z` — `:z` nur, wenn mehrere Container ihn gleichzeitig einbinden.
Einzelne Dateien gehen bevorzugt per `docker compose cp` in den Container. Untersagt:
`--security-opt label=disable`, `--privileged`, `setenforce`, `semanage permissive`.
**Bei Verletzung:** ohne Kennzeichnung bricht der Container mit einer Ablehnung ab; mit
Kennzeichnung außerhalb des Arbeitsbaums etikettiert Docker rekursiv Daniels Dateien um.

### 6. Eine SELinux-Regel am Rechner, einmalig von Daniel

Ein lokales Richtlinienmodul `photosort-docker-nnp` mit genau einer Regel:
`(allow unconfined_t container_runtime_t (process2 (nnp_transition)))`. Es gibt den
Agenten-Shells denselben Wechsel, den ein Terminal ohne `no_new_privs` ohnehin bekommt; beide
Typen sind uneingeschränkte Domänen, der Zugriff auf den Docker-Socket hängt weiter an der Gruppe
`docker`. Einrichtung, Prüfung und Rückweg (`semodule -r photosort-docker-nnp`) stehen in
`docs/setup.md`. SELinux bleibt `enforcing`, auch für Docker.

**Was gilt:** Das Skript prüft vor jedem Befehl mit `selinux_check_access` (ohne Root, ohne
Protokolleintrag), ob die Richtlinie diese Berechtigung gewährt, sofern SELinux aktiv ist; sonst
Exit `30` mit Verweis auf `docs/setup.md`. **Bei Verletzung:** jeder Docker-Aufruf eines Agenten
schriebe wieder Ablehnungen ins Systemprotokoll.

### 7. CI unverändert

`.github/workflows/ci.yml` und die Compose-Dateien bleiben unverändert. Wie ein CI-Schritt lokal
nachgespielt wird (Aktionen, Cache-Overlays, `${{ … }}`, feste `/tmp`-Pfade), regelt der Skill.
Ein Schritt mit `sudo` wird lokal nicht nachgespielt.

## Konsequenzen

- Bis Daniel das Modul einmal eingerichtet hat, startet kein Agent einen Docker-Lauf.
- Ein Agent im Haupt-Checkout ruft kein Docker auf, auch nicht lesend.
- Jeder Arbeitsbaum lädt Playwright-Browser und npm-Pakete einmal in die eigene Ablage.
- Gleichzeitig laufende Agenten sind gegeneinander nicht abgeschirmt (belegte Ports,
  gleichnamige Arbeitsbaumverzeichnisse).
