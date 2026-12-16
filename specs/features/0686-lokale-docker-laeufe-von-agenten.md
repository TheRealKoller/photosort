# 0686 - Lokale Docker-Läufe von Agenten bleiben ruhig und im eigenen Arbeitsverzeichnis

**Status:** Implemented ([PR #694](https://github.com/TheRealKoller/photosort/pull/694))
**Erstellt:** 2026-12-16
**Bezug:** Issue [#686](https://github.com/TheRealKoller/photosort/issues/686)

## Ziel

Agenten sollen auf Daniels Entwicklungsrechner (Fedora, SELinux erzwingend) lokal Docker-Prüfläufe
ausführen können — etwa um einen CI-Schritt nachzuvollziehen oder die Anwendung im Browser
anzusehen —, ohne dass dabei das Systemprotokoll mit SELinux-Ablehnungen vollläuft, ohne an der
Kennzeichnung eingebundener Dateien zu scheitern und ohne außerhalb ihres eigenen
Arbeitsverzeichnisses etwas anzurichten.

Am Rechner ändert sich dafür einmalig eine kleine, dokumentierte und rückbaubare SELinux-Regel;
sonst nichts. Nicht Teil: die gegenseitige Abschirmung gleichzeitig laufender Agenten
untereinander und eine technische Durchsetzung der Leitplanken über eine eingecheckte
Konfiguration — die Leitplanken gelten als verbindliche Regel für die Agenten.

## User Story

Als Daniel, der den Entwicklungsrechner betreibt, möchte ich, dass Agenten lokale Docker-Prüfläufe
nur in ihrem eigenen Arbeitsverzeichnis und nach festen Leitplanken ausführen und dabei keine Flut
von Sicherheitsablehnungen erzeugen, damit mein Systemprotokoll aussagekräftig bleibt, mein
Hauptarbeitsverzeichnis samt Zugangsdaten und lokalen Daten unangetastet bleibt und lokale
Prüfungen verlässlich laufen.

## Akzeptanzkriterien

- [ ] **Keine Meldungsflut:** Nach einmaligem Einspielen des Moduls (AK 2) erzeugt ein typischer
  lokaler Prüflauf über `scripts/docker-lokal.sh` — Umgebung starten, ein CI-Schritt nachgespielt,
  `aufraeumen` — im Zeitfenster des Laufs **null** neue `avc: denied`-Einträge, die auf einen
  Prozess des Laufs zurückgehen, insbesondere keine `nnp_transition`-Ablehnung von `unconfined_t`
  nach `container_runtime_t` (`process2`). Orakel: `journalctl _TRANSPORT=audit` vor und nach dem
  Lauf. Automatisiert abgesichert ist die Vorbedingung: Das Skript startet nichts (Exit `30`, kein
  `docker`-Aufruf), solange `selinux_check_access … nnp_transition` nicht `0` liefert.
- [ ] **Anpassung am Rechner nur klein, dokumentiert und rückbaubar:** Genau ein lokales
  SELinux-Modul `photosort-docker-nnp` mit genau einer Regel
  `(allow unconfined_t container_runtime_t (process2 (nnp_transition)))`, einmal von Daniel
  eingespielt; Einspielen, Prüfung und Rückweg (`sudo semodule -r photosort-docker-nnp`) stehen an
  einer Stelle in `docs/setup.md`. Nachweis: `semodule -l` führt das Modul, der CIL-Wortlaut
  entspricht `docs/setup.md`, `getenforce` liefert `Enforcing`, `semanage permissive -l` enthält
  keinen Eintrag für Docker/`container_runtime_t`; nach dem Rückweg ist das Modul entfernt.
- [ ] **Eingebundene Dateien sind lesbar, nichts außerhalb umgekennzeichnet:** Ein Bind-Mount aus
  dem eigenen Arbeitsbaum (engster Pfad, mit `:Z`; `:z` nur bei Mehrfachnutzung) ist im Container
  lesbar (Exit `0`, identischer Inhalt). Die SELinux-Kontexte aller Pfade außerhalb des
  Arbeitsbaums sind vor und nach dem Lauf unverändert. Der Skill hält `:Z`/`:z` und den Vorzug von
  `docker compose cp` fest; weder Skript noch Skill verwenden `label=disable`, `--privileged` oder
  `setenforce`.
- [ ] **Nur im eigenen Arbeitsverzeichnis:** Alle vom Skript gesetzten Ablagepfade (`TMPDIR`,
  `RUNNER_TEMP`, `SICHERUNG_VERZEICHNIS`, `npm_config_cache`, `PLAYWRIGHT_BROWSERS_PATH`) liegen
  absolut unter `<toplevel>/.docker-lokal/`. Ein Lauf inklusive `aufraeumen` lässt den
  Haupt-Checkout unverändert: `git status --porcelain` vor/nach gleich, dessen `.env` (falls
  vorhanden) mit identischer sha256, keine Datei außerhalb des Arbeitsbaums neu/geändert/gelöscht.
  Docker-eigene Ablage ist ausgenommen; dafür gilt AK 5.
- [ ] **Daniels Bestand bleibt unberührt:** Der Projektname ist immer `photosort-wt-<slug>`, nie
  `photosort` oder `photosort-e2e`; jeder entfernende oder auflistende Aufruf trägt
  `--filter label=com.docker.compose.project=<eigener Name>`; nie `prune`, nie
  `buildx create|use|rm|prune`, nie `context use`, nie Entfernen über Ressourcennamen ohne dieses
  Label. `aufraeumen` ist idempotent. Vor/nach einem echten Lauf sind `docker compose ls -a`,
  `docker volume ls` und `docker ps` für Daniels Stacks unverändert, kein `photosort-wt-*` bleibt
  zurück, eine laufende eigene Umgebung läuft weiter.
- [ ] **Kein Lauf ohne eigenes Arbeitsverzeichnis:** Im Haupt-Checkout (`--git-dir` gleich
  `--git-common-dir`) und außerhalb eines Repositoriums endet jeder Aufruf beider Formen
  (`-- <befehl …>` und `aufraeumen`) mit Exit `30` und Begründung auf stderr, bevor etwas
  ausgeführt oder angelegt wird: kein Eintrag im Docker-Aufrufprotokoll, kein `.docker-lokal/`.
- [ ] **Leitplanken verbindlich festgeschrieben:** Genau eine Regelstelle
  (`.claude/skills/docker-lokal/SKILL.md`, GitHub-Erlaubnisstufe `keins`). Sie gilt für jeden
  `docker`-Aufruf eines Agenten, auch für lesende, und enthält Vorbedingung, Ein-Eingang-Regel,
  Label-/Projektgrenzen, Arbeitsbaum- und Bind-Mount-Regeln sowie die Verbote aus AK 3 und 5.
  `CLAUDE.md` nennt den Skill als Konvention, `browse-app` und `developer.md` verweisen funktional
  darauf; `.gitignore` führt `.docker-lokal/`. Statisch geprüft werden Existenz, Einstufung,
  Verweise und Verbotsliste; die Befolgung ist Sichtprüfung im Review.
- [ ] **CI unverändert streng:** `.github/workflows/ci.yml` und `docker-compose*.yml` bleiben
  unverändert; der neue Test läuft im bestehenden Job `demo-scripts`, ohne neuen CI-Job und ohne
  Änderung am Coverage-Gate.

## Datenmodell-Bezug

Keiner.

## Architektur / Umsetzung

Grundlage: ADR [`0160`](../decisions/0160-lokale-docker-laeufe-der-agenten-ein-eingang-je-arbeitsbaum-und-eine-selinux-regel.md).
Ein Eingang je Arbeitsbaum (`scripts/docker-lokal.sh`), eine Regelstelle (Skill `docker-lokal`),
eine einmalige SELinux-Regel am Rechner. CI und Compose-Dateien bleiben unverändert.

**Ursache der Meldungsflut:** Die Werkzeug-Shells der Agenten laufen mit `no_new_privs`. Jeder
Start von Docker-Client oder Compose-Plugin (`container_runtime_exec_t`) verlangt dann
`process2:nnp_transition` von `unconfined_t` nach `container_runtime_t`. Fedora gewährt das nicht:
eine Ablehnung je Start, der Befehl läuft trotzdem. Die Container verursachen die Flut nicht. Nur
ein Bind-Mount ohne Kennzeichnung scheitert, weil `container_t` keine `user_home_t`-Dateien liest.

### Neue Dateien

- `scripts/docker-lokal.sh` — Bash, ausführbar. Kein `cd $(dirname "$0")`: das Ziel ist immer der
  Arbeitsbaum des aktuellen Verzeichnisses.
  - Aufrufformen: `scripts/docker-lokal.sh -- <befehl …>` und `scripts/docker-lokal.sh aufraeumen`.
    Alles andere: Exit `30`.
  - Vorbedingungen, jede mit Exit `30`, Begründung auf stderr, nichts ausgeführt:
    (a) verbundener Arbeitsbaum, d.h. `git rev-parse --path-format=absolute --git-dir` ≠
    `… --git-common-dir`; im Haupt-Checkout und außerhalb eines Repositoriums wird abgewiesen.
    (b) Arbeitsbaumwurzel und jeder `.docker-lokal`-Pfad sind real aufgelöst keine Symlinks und
    zeigen nicht aus dem Arbeitsbaum heraus; sonst wäre `:Z`, Sicherungsablage und der
    Root-Aufräumcontainer über einen Symlink herauslenkbar.
    (c) Liefert `selinuxenabled` 0, muss `selinux_check_access unconfined_u:unconfined_r:unconfined_t:s0
    unconfined_u:unconfined_r:container_runtime_t:s0 process2 nnp_transition` 0 liefern; fehlen
    die Werkzeuge oder liefert die Prüfung ≠ 0, Exit `30` mit Verweis auf `docs/setup.md`.
    Liefert `selinuxenabled` 1, entfällt die Prüfung.
  - Umgebung, alle Pfade absolut unter `<toplevel>/.docker-lokal/`, von außen gesetzte Werte
    werden überschrieben:
    `COMPOSE_PROJECT_NAME=photosort-wt-<slug>` (slug = Verzeichnisname des Arbeitsbaum-Toplevels,
    kleingeschrieben, jedes Zeichen außerhalb `[a-z0-9-]` → `-`, führende `-` entfernt; leer → `30`),
    `BUILDX_BUILDER=default`, `TMPDIR=…/tmp`, `RUNNER_TEMP=…/runner-temp`,
    `SICHERUNG_VERZEICHNIS=…/sicherungen` (wird nicht vorab angelegt), `npm_config_cache=…/cache/npm`,
    `PLAYWRIGHT_BROWSERS_PATH=…/cache/playwright`, `CACHE_SCHREIBEN=` und `CACHE_BAKE_SCHREIBEN=`
    leer.
  - Danach `exec` des Befehls im aktuellen Verzeichnis; der Exit-Code wird durchgereicht, bei
    Erfolg keine eigene Ausgabe.
  - `aufraeumen` (gleiche Vorbedingungen, idempotent, Exit `0` auch ohne Fund): Container, Netze,
    Volumes und gebaute Images ausschließlich über `--filter label=com.docker.compose.project=<eigener Name>`
    auflisten und gefundene Ids entfernen. Root-eigene Reste unter `.docker-lokal/` über einen
    Wegwerf-Container (`--rm`, eigenes Label, `:Z` nur auf das betroffene Unterverzeichnis, Image =
    `services.postgres.image` der Basisdatei, kein `--privileged`, kein Docker-Socket, kein
    Host-Netz, keine Zugangsdaten in der Umgebung, Löschen ohne Symlink-Verfolgung). Danach ist
    `.docker-lokal/` bis auf `cache/` leer; fehlt `.docker-lokal/`, entfällt der Container. Nie
    `prune`, nie ein Name ohne das eigene Label.
- `scripts/tests/test_docker_lokal.py` — Verhaltenstests nach dem Muster von
  `test_merge_main_into_branch.py`: echte temporäre Repositorien mit Haupt-Checkout und verbundenem
  Arbeitsbaum, isolierte Git-Umgebung. `docker`, `selinuxenabled` und `selinux_check_access` sind
  Attrappen, die ihre Argumente protokollieren und vorn im `PATH` stehen; die Auflösung wird vor
  jedem Lauf geprüft (auf dem Rechner liegt ein echtes `/usr/bin/docker`). Abgedeckt: beide
  Abweisungen, SELinux aus/an/fehlend, Slug- und Pfadbildung inkl. Leerzeichen/Umlaut und Aufruf
  aus einem Unterverzeichnis, Exit-Code-Durchreichung, Überschreiben geerbter Variablen,
  `aufraeumen` ohne Fund und idempotent, Label-Filter (Gegenprobe mit reservierter Fremd-ID), kein
  `prune`/`buildx`/`context`, Wegwerf-Container mit `--rm`/Label/`:Z` nur am Unterverzeichnis,
  ungültige Aufrufe. Dazu statische Prüfungen: Existenz/Ausführbarkeit, Einstufung `keins`,
  Verweise, `.gitignore`-Eintrag, Modulname und Rückweg in `docs/setup.md`.
- `.claude/skills/docker-lokal/SKILL.md` — die einzige Regelstelle (GitHub-Erlaubnisstufe `keins`,
  `description:` in Anführungszeichen). Inhalt:
  - Geltung: jeder `docker`-Aufruf eines Agenten, auch ein lesender; Vorbedingung eigener
    Arbeitsbaum, sonst kein Docker-Aufruf und Meldung statt Ausweichen. Exit `30` heißt: anhalten
    und melden. Ein Eingang über das Skript.
  - Leitplanken (ADR 0160 Punkte 3–5): Ressourcen nur mit eigenem Label anfassen; keine über
    Projektgrenzen wirkenden Befehle; `-p` oder Entfernen des Namens nur bei reinem `config`; kein
    `cd` und kein Pfad außerhalb des Arbeitsbaums; Bind-Mount nur auf den engsten Pfad im
    Arbeitsbaum, mit `:Z` (`:z` bei gleichzeitiger Nutzung durch mehrere Container), einzelne
    Dateien bevorzugt per `docker compose cp`; nie `label=disable`, `--privileged`, `setenforce`
    oder permissive Domänen; einen fremden Stack nie stoppen, belegter Port → eigener Port; das
    Profil `nicht-im-pruefstack` nie starten.
  - Secrets: `docker compose config` nur mit `-q` oder `--no-interpolate`; die aufgelöste Ausgabe
    nie in Bericht oder Artefakt; `docker inspect`/`logs`/`exec` nie gegen fremde Projekte; kein
    `set -x`.
  - Übersetzungstabelle „CI-Schritt nachspielen“ (Form:
    `scripts/docker-lokal.sh -- bash -euo pipefail -c '<Block>'` aus der Wurzel des Arbeitsbaums):
    `uses:`-Schritte entfallen, aus `bake-action` wird `docker compose … build`; die
    `ci-cache`-Overlays und `$GITHUB_ENV`-Schritte entfallen; `working-directory` wird zu `cd` im
    Arbeitsbaum; `${{ … }}` wird durch den Wert ersetzt; feste `/tmp/…`-Pfade werden zu
    `$TMPDIR/…`; ein `docker run` außerhalb von Compose bekommt `--rm` und das eigene Label;
    Schritte mit `sudo` oder `prune` werden nicht nachgespielt; der Projektnamen-Nachweis läuft mit
    `env -u COMPOSE_PROJECT_NAME`; `--with-deps` entfällt.
  - Aufräumen und Grenzen.

### Geänderte Dateien

- `CLAUDE.md`, `## Konventionen`: neuer Punkt „Lokale Docker-Läufe“ — jeder Docker-Aufruf eines
  Agenten folgt dem Skill `docker-lokal`; ohne eigenen Arbeitsbaum kein Docker-Aufruf.
- `.claude/skills/browse-app/SKILL.md`: vor Schritt 1 der Verweis auf `docker-lokal`; jeder Befehl
  läuft über das Skript, das Port-Overlay liegt unter `.docker-lokal/`, Aufräumen =
  `scripts/docker-lokal.sh aufraeumen` plus `rm -rf e2e/.auth`.
- `.claude/agents/developer.md`: Schritt 4 (Config-Validierung) und Folgeauftrag „CI-Fehlschlag“
  Punkt 1 verweisen funktional auf `docker-lokal`.
- `docs/setup.md`: Abschnitt zur einmaligen Rechner-Anpassung (Modul `photosort-docker-nnp`,
  CIL-Wortlaut, `sudo semodule -i`, Prüfung mit `selinux_check_access`, Rückweg
  `sudo semodule -r photosort-docker-nnp`); Hinweis im Prüfstack-Abschnitt; Hinweis bei
  `SICHERUNG_VERZEICHNIS` zur Ausnahme für Wegwerf-Stacks.
- `.gitignore`: `.docker-lokal/`.
- `scripts/tests/test_github_zugriff_an_einer_stelle.py`: `ERWARTETE_STUFEN` bekommt
  `.claude/skills/docker-lokal/SKILL.md: keins`; in der Stufentabelle von
  `.claude/skills/github-access/SKILL.md` wird `docker-lokal` in der Zeile „kein GitHub-Zugriff“
  ergänzt.

Unverändert: `.github/workflows/ci.yml`, `docker-compose*.yml`, `docs/architecture.md`,
`docs/betrieb.md`.

### Reihenfolge

1. Testgetrieben `.gitignore` und `scripts/docker-lokal.sh`.
2. Skill `docker-lokal` samt Einstufung in Test und Tabelle.
3. `CLAUDE.md`, `browse-app`, `developer.md`.
4. `docs/setup.md`.
5. Einmaliger Handnachweis am Rechner, nachdem Daniel das Modul eingespielt hat (siehe
   Teststrategie).

## UI/UX

Nicht relevant: keine sichtbare Oberfläche; die Story regelt lokale Docker-Läufe und Agentenregeln.

## Security

Sicherheitsrelevant, ohne Anwendungscode, Endpunkt oder Port. Die Angriffsfläche liegt auf Daniels
Entwicklungsrechner und im KI-Entwicklungsablauf: Agenten dürfen Docker gegen eigene Arbeitsbäume
starten; der Docker-Socket ist dafür root-äquivalent. Realistischer Fehlerpfad ist das Versehen
oder eine fehlgeleitete Anweisung, kein Netzwerk-Angreifer. Das Sicherheitskonzept
(`specs/architecture/0003-securitykonzept.md`) ist entsprechend ergänzt.

- **SELinux-Regel nicht aufweichend:** genau ein Modul mit einer `allow`-Regel, SELinux bleibt
  `enforcing`, kein permissives Modul, kein `dontaudit` (blendet nur aus und belässt den Prozess
  im breiteren `unconfined_t`). Ohne die Regel verweigerte der Kernel den Wechsel; die Regel stellt
  den für den Docker-Client vorgesehenen Typ her. Das Skript prüft die Gewährung vor jedem Befehl
  mit `selinux_check_access` (ohne Root, ohne Protokolleintrag).
- **Haupt-Checkout und `.env`:** im Haupt-Checkout und außerhalb eines Repositoriums für jeden
  Docker-Aufruf gesperrt, auch lesend. Ein `.env` im Arbeitsbaum entsteht nur aus
  `.env.demo.example` oder CI-Zufallswerten, nie als Kopie aus dem Haupt-Checkout; `aufraeumen`
  fasst weder `.env` noch etwas außerhalb `.docker-lokal/` an.
- **Pfad- und Symlink-Schutz:** Arbeitsbaumwurzel und `.docker-lokal`-Pfade real auflösen und
  Symlinks oder Ausbrüche abweisen.
- **Secrets-Ausgabe:** `docker compose config` gibt Zugangsdaten im Klartext aus; daher nur `-q`
  oder `--no-interpolate`, aufgelöste Ausgabe nie in Bericht oder Artefakt, kein `set -x`,
  `inspect`/`logs`/`exec` nie gegen fremde Projekte. `docker-compose.e2e.yml` setzt alle Variablen
  des Produktivstacks auf Wegwerfwerte.
- **`:Z`/`:z`:** nur engster Pfad im eigenen Arbeitsbaum; `:Z` privat, `:z` nur bei
  Mehrfachnutzung; nie Wurzel, Elternverzeichnis oder außerhalb; Profil `nicht-im-pruefstack` mit
  festem Host-Mount nie starten.
- **Root-Aufräumcontainer:** nur für root-eigene Reste unter `.docker-lokal/`, `--rm`, eigenes
  Label, ohne Privilegien, Socket, Host-Netz oder Zugangsdaten, Mount `:Z` nur auf das betroffene
  Unterverzeichnis, Löschen ohne Symlink-Verfolgung.
- **Label-Filter als einzige Löschgrenze:** nur `--filter label=com.docker.compose.project=<eigener
  Name>`, nie per Name, nie `prune`; ungelabelte Reste bleiben liegen.
- **Restrisiko:** Leitplanken sind Text im Skill plus Skript-Vorbedingungen, keine Sandbox; ein
  direkter `docker`-Aufruf umgeht sie, das Projekt-Label ist selbst gesetzt, gleichnamige
  Arbeitsbaumverzeichnisse teilen sich einen Projektnamen. Durchsetzung über Berechtigungsregeln
  ist ausdrücklich nicht Teil der Story.

## Offene Fragen

Keine. Bewusst getragen: Jeder Arbeitsbaum lädt Playwright-Browser (rund 170 MB) und npm-Pakete
einmal in die eigene Ablage unter `.docker-lokal/cache/`; die gemeinsame Ablage unter `~/.cache`
wäre ein Schreibzugriff außerhalb des Arbeitsbaums und widerspräche AK 4.

## Teststrategie

- **Automatisiert (`scripts/tests/test_docker_lokal.py`, Job `demo-scripts`):**
  `scripts/docker-lokal.sh` mit PATH-Attrappen für `docker`, `selinuxenabled` und
  `selinux_check_access` und positivem Aufrufprotokoll; echte temporäre Repositorien mit
  Haupt-Checkout und verbundenem Arbeitsbaum, isolierte Git-Umgebung. Edge Cases siehe Umsetzung;
  die Attrappen-Auflösung wird geprüft, das echte `docker` nie erreicht. Dazu statische Prüfungen
  für Einstufung, Verweise, `.gitignore`, Verbotsliste und `docs/setup.md`.
- **Diff/Review:** AK 8 über leeren Diff auf `ci.yml` und Compose-Dateien; Befolgung der Leitplanken
  als Sichtprüfung.
- **Einmaliger Handnachweis am Rechner (nach Daniels Einspielen des Moduls), nicht Teil der
  Suite:** ein `browse-app`-Durchgang und ein nachgespielter CI-Schritt über das Skript mit
  `journalctl`-Vergleich (AK 1), Prüfsumme der `.env` und `git status` im Haupt-Checkout (AK 4),
  Lesbarkeit des Bind-Mounts und unveränderte SELinux-Kontexte außerhalb des Arbeitsbaums (AK 3),
  `docker compose ls -a`/`docker volume ls`/`docker ps` vor/nach (AK 5), `getenforce`,
  `semodule -l`, `semanage permissive -l` und einmaliger Rückweg (AK 2).

## Out of Scope

- Gegenseitige Abschirmung gleichzeitig laufender Agenten.
- Technische Durchsetzung der Leitplanken über eingecheckte Konfiguration oder Berechtigungsregeln.
- Änderungen an CI oder Compose-Dateien.
