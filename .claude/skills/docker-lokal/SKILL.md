---
name: docker-lokal
description: "Regelstelle fuer jeden Docker-Aufruf eines Agenten auf Daniels Rechner — eigener Arbeitsbaum, genau ein Eingang ueber scripts/docker-lokal.sh, eigene Projekt- und Labelgrenzen, sichere Bind-Mounts, Uebersetzung von CI-Schritten und Aufraeumen."
---

# docker-lokal — lokale Docker-Läufe im eigenen Arbeitsbaum

**GitHub-Erlaubnisstufe:** keins — weder lesend noch schreibend, gleich über welchen Weg und gleich mit welchem Werkzeug. Jeder Zugriff auf Issues, Board und Pull Requests dieses Repositories läuft über die Operationen des Skills `github-access` und bleibt den dort lesend bzw. schreibend eingestuften Ablauf-Skills der Hauptsession vorbehalten. Lokales `git` ist davon unberührt.

## Geltung

Diese Regelstelle gilt für **jeden** `docker`-Aufruf eines Agenten auf Daniels Rechner — auch für einen lesenden (etwa `docker ps`, `docker images` oder `docker compose config`).

- Es gibt genau einen Eingang: `scripts/docker-lokal.sh -- <befehl …>`. Ein direkter `docker`-Aufruf daneben ist untersagt.
- Vorbedingung ist ein eigener Arbeitsbaum im Sinne von `git rev-parse --git-dir` ≠ `git rev-parse --git-common-dir`. Im Haupt-Checkout und außerhalb eines Repositoriums gibt es **keinen** Docker-Aufruf — auch keinen lesenden. Das Skript weist mit Exit `30` ab; dann gilt: melden statt ausweichen, nicht das Skript umgehen und nicht direkt `docker` aufrufen.
- Das Skript setzt `COMPOSE_PROJECT_NAME=photosort-wt-<slug>`, `BUILDX_BUILDER=default`, `TMPDIR`, `RUNNER_TEMP`, `SICHERUNG_VERZEICHNIS`, `npm_config_cache` und `PLAYWRIGHT_BROWSERS_PATH` unter `<toplevel>/.docker-lokal/` sowie `CACHE_SCHREIBEN`/`CACHE_BAKE_SCHREIBEN` leer. Es erzwingt den lokalen Standard-Daemon (`DOCKER_CONTEXT=default`, ohne `DOCKER_HOST`/TLS) und entfernt `COMPOSE_PROFILES`/`COMPOSE_FILE`/`COMPOSE_ENV_FILES`. Von außen gesetzte Werte werden überschrieben.
- Exit `30` heißt immer: anhalten und melden. Nichts erneut versuchen, was an einer verletzten Vorbedingung (kein eigener Arbeitsbaum, Symlink, fehlende SELinux-Regel) gescheitert ist.

## Leitplanken

- **Projektgrenze:** Der eigene Projektname ist immer `photosort-wt-<slug>`, nie `photosort` oder `photosort-e2e`. Ressourcen werden ausschließlich mit `--filter label=com.docker.compose.project=<eigener Name>` aufgelistet; entfernt werden ausschließlich die so gefundenen Ids (`docker rm`, `docker network rm`, `docker volume rm` und `docker image rm` kennen keinen `--filter`). Nie über Ressourcennamen ohne dieses Label entfernen.
- **Keine projektübergreifenden Befehle:** kein `prune` (weder Container noch Volumes, Images oder Networks), kein `buildx create|use|rm|prune`, kein `context use`, kein Entfernen fremder Ressourcen.
- **`-p`/Name nur für reines `config`:** `-p` oder das Entfernen des Projektnamens ist ausschließlich bei einem reinen `docker compose config` erlaubt; jeder andere Compose-Aufruf bleibt beim gesetzten eigenen Namen.
- **Arbeitsbaum:** kein `cd` in ein anderes Verzeichnis und kein Pfad außerhalb des eigenen Arbeitsbaums.
- **Bind-Mounts:** nur den engsten Pfad innerhalb des eigenen Arbeitsbaums binden (Datei oder eigenes Unterverzeichnis, nie die Wurzel oder ein Elternverzeichnis), mit `:Z`; `:z` ausschließlich, wenn mehrere Container denselben Pfad gleichzeitig brauchen. Einzelne Dateien bevorzugt per `docker compose cp` in den Container kopieren. Untersagt: `--security-opt label=disable`, `--privileged`, `setenforce`, `semanage permissive` oder permissive Domänen.
- **Fremde Stacks:** nie stoppen, nie verändern, nie „aufräumen“. Ist ein Port belegt, das eigene Port-Overlay unter `.docker-lokal/` schreiben und einen freien Port auf `127.0.0.1` binden.
- **Profil `nicht-im-pruefstack`:** nie starten — es bindet `/var/lib/photosort-e2e-sicherungen` mit festem `:Z` außerhalb des Arbeitsbaums.
- **Secrets:** Für reine Konfigurationsprüfungen gilt `docker compose config` nur mit `-q` oder `--no-interpolate`. Braucht ein nachgespielter CI-Schritt interpolierte Einzelwerte (etwa `docker compose config --format json | jq -r '.services.<dienst>.environment.<FELD>'`), fließt die aufgelöste Ausgabe direkt in eine feldselektierende Pipeline; ausgegeben werden nur die geprüften, nicht-geheimen Felder. Die vollständige aufgelöste Ausgabe gelangt nie in Bericht oder Artefakt, und kein Zugangsdatum erscheint in Ausgabe, Bericht oder Artefakt. Kein `set -x`. `docker inspect`, `docker compose logs` und `docker compose exec` nie gegen fremde Projekte — deren Umgebung trägt Zugangsdaten.

## CI-Schritt nachspielen

Ein CI-Schritt läuft in dieser Form aus der Wurzel des eigenen Arbeitsbaums:

```bash
scripts/docker-lokal.sh -- bash -euo pipefail -c '<Block>'
```

Die Übersetzung in den Block:

| CI-Form | Lokal |
|---|---|
| `uses:`-Schritte (Actions) | entfallen; `bake-action` wird zu `docker compose … build` |
| `ci-cache`-Overlays und `$GITHUB_ENV`-Schritte | entfallen |
| `working-directory` | wird zu `cd` im Arbeitsbaum im Block |
| `${{ … }}` | durch den konkreten Wert ersetzen |
| feste `/tmp/…`-Pfade | zu `$TMPDIR/…` |
| `docker run` außerhalb von Compose | bekommt `--rm` und das eigene Label `com.docker.compose.project=<eigener Name>` |
| Schritte mit `sudo` oder `prune` | nicht nachspielen |
| Projektnamen-Nachweis | mit `env -u COMPOSE_PROJECT_NAME` ausführen |
| Playwright `--with-deps` | entfällt |

## Aufräumen und Grenzen

`scripts/docker-lokal.sh aufraeumen` listet Container, Netze, Volumes und gebaute Images ausschließlich mit `--filter label=com.docker.compose.project=<eigener Name>` und entfernt die gefundenen Ids; es ist idempotent. Root-eigene Reste unter `.docker-lokal/` räumt ein Wegwerf-Container mit `--rm`, eigenem Label und `:Z` je betroffenem Eintrag (alles außer `cache/`) ab; danach bleibt `.docker-lokal/cache/` erhalten. Fehlt `.docker-lokal/`, entfällt der Container.

Die Leitplanken sind Text und Skript-Vorbedingungen, keine Sandbox: Ein direkter `docker`-Aufruf umgeht sie, und das Label ist selbst gesetzt. Gleichzeitig laufende Arbeitsbäume mit gleichem Verzeichnisnamen teilen sich denselben Projektnamen; belegte Ports und Reste sind dann Sichtprüfung, kein Automatismus.
