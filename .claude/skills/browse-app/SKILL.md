---
name: browse-app
description: Startet die PhotoSort-Anwendung lokal mit synthetischen Demo-Daten, macht Screenshots einer beliebigen Route in zwei Viewports, bedient die Oberfläche (klicken, tippen, navigieren) und räumt danach wieder auf. Nutze diesen Skill, wenn tatsächlich hingesehen werden soll statt geraten — z.B. "sieh dir die Statistikseite mal an", "wie sieht das auf dem Handy aus", "mach einen Screenshot von X", "reproduzier den Fehler im Browser", "klick dich mal durch die Pipeline", oder wenn ein Layout-/Darstellungs-/Interaktionsproblem gemeldet wird, das nur im echten Browser sichtbar ist. Nicht nutzen, um den automatisierten Prüfsatz laufen zu lassen (das macht der CI-Job `e2e`), und nicht gegen Daniels echte Instanz oder echte Fotos.
---

# browse-app — die laufende Anwendung ansehen und bedienen

**GitHub-Erlaubnisstufe:** keins — weder lesend noch schreibend, gleich über welchen Weg und gleich mit welchem Werkzeug. Jeder Zugriff auf Issues, Board und Pull Requests dieses Repositories läuft über die Operationen des Skills `github-access` und bleibt den dort lesend bzw. schreibend eingestuften Ablauf-Skills der Hauptsession vorbehalten. Lokales `git` ist davon unberührt.

Ad hoc auf Zuruf, nie automatisch Teil eines anderen Ablaufs. Vier Schritte: **Stack starten → seeden → ansehen/bedienen → aufräumen.**

Vor Schritt 1 gilt der Skill `docker-lokal`: Es gibt genau einen Eingang, `scripts/docker-lokal.sh` im eigenen Arbeitsbaum; jeder Befehl unten läuft aus der Wurzel des Arbeitsbaums über `scripts/docker-lokal.sh -- …`. Ohne eigenen Arbeitsbaum (Haupt-Checkout) endet das mit Exit `30`: anhalten und melden, nicht direkt `docker` aufrufen. Ein eigenes Port-Overlay liegt unter `.docker-lokal/`; aufgeräumt wird mit `scripts/docker-lokal.sh aufraeumen && rm -rf e2e/.auth` (bei Exit `30` bricht die Kette ab).

## Was dieser Stack ist — und was er nicht ist

Der Prüfstack besteht aus `postgres`, `redis`, `backend` und `frontend`. **Kein OpenCloud, kein Worker.** Alle Zustände kommen aus einem deterministischen Seeder, der die Datenbank und den Thumbnail-Cache direkt füllt; die Bilder sind synthetisch erzeugt.

Daraus folgt für die Deutung dessen, was zu sehen ist:

- Der **Ordner-Browser** (`/projects/new`) zeigt hier eine Fehlermeldung. Das ist der korrekte Zustand dieses Stacks, kein Fund. Wer den Normalfall sehen will, braucht das Demo-Overlay `docker-compose.demo.yml` mit echter OpenCloud-Instanz.
- **Nichts läuft im Hintergrund.** Ein Scan, ein Scoring-Lauf oder eine Kategorie-Klassifizierung, die man in der Oberfläche anstößt, wird nie fertig — die dargestellten Lauf-Ergebnisse hat der Seeder geschrieben.
- **Kein Blick auf Daniels lokalen Datenbestand.** Der Prüfstack hat einen eigenen Compose-Projektnamen und damit eigene Volumes; er sieht dessen Datenbank und Cache nicht. Das ist Absicht und wird nicht umgangen.

## 1. Stack starten

```bash
scripts/docker-lokal.sh -- docker compose -f docker-compose.yml -f docker-compose.e2e.yml up -d --build
```

Erreichbar unter `http://localhost:8080`, **nur lokal** gebunden; die API liegt auf demselben Port unter `/api` (der Backend-Container veröffentlicht keinen eigenen Port). Ist der Port durch einen bereits laufenden PhotoSort-Stack belegt, ist das kein Grund, den anderen Stack abzuschießen — stattdessen ein eigenes, temporäres Overlay unter `.docker-lokal/` schreiben, das dem `frontend` einen anderen Host-Port gibt (`ports: !override`, wieder auf `127.0.0.1`); die API zieht über `/api` automatisch mit. Der abweichende Ort wird den Werkzeugen dann über `PHOTOSORT_E2E_BASE_URL=http://localhost:<port>` mitgegeben.

Warten, bis das Backend hinter dem Frontend antwortet (Antwort `{"status":"ok"}`, nicht die HTML-Seite):

```bash
scripts/docker-lokal.sh -- curl -fsS http://localhost:8080/api/health
```

## 2. Demo-Daten seeden

```bash
scripts/docker-lokal.sh -- docker compose -f docker-compose.yml -f docker-compose.e2e.yml exec -T \
  -e PHOTOSORT_DEMO_STATE_CONFIRM=yes-wipe-and-seed-demo-data \
  backend python -m photosort.demo_state
```

Der Seeder ist zielzustands-idempotent: er löscht seine eigenen Demo-Projekte und legt sie neu an. Er **bricht ab**, wenn die Datenbank irgendein Projekt ohne den Präfix `Demo — ` enthält oder eine echte OpenCloud-Adresse konfiguriert ist. Läuft er nicht an, ist das kein Hindernis, das man beiseiteräumt — dann zeigt der Aufruf auf die falsche Datenbank.

Danach existieren sieben Projekte, jedes für einen anderen Zweck:

| Projekt | wofür es da ist |
|---|---|
| `Demo — Leeres Projekt` | Leerzustände |
| `Demo — Große Sammlung` | Scrollen, Grid-Zeilen, Listendichte (~70 Fotos) |
| `Demo — Bewertet` | alle Bewertungsstatus, Kriterien-Lauf, alle Kategorie-Schlüssel |
| `Demo — Fehlerzustand` | fehlgeschlagener Lauf, Foto ohne Cache-Datei, Cloud-Vision-Fehlerzeile |
| `Demo — Duplikate` | zwei offene Duplikat-Gruppen (7 und 3 Aufnahmen) und eine automatisch entschiedene aus 2 Aufnahmen |
| `Demo — Langer Ausschuss` | unbestätigter Ausschuss über mehr als eine Seite (64 Einzelvorschläge, „Mehr laden“) |
| `Demo — Vorgänge` | wartender Scan (Abbrechen-Knopf, „Alle abbrechen“) und abgebrochene Klassifizierung bei 2 von 4 Fotos |

**Die Projekt-IDs sind nicht stabil.** Ein zweiter Seed-Lauf gegen dieselbe Datenbank vergibt neue IDs (Postgres setzt die Sequenz nicht zurück). Die IDs deshalb immer aus der Projektliste (`http://localhost:8080/`) ablesen, statt sie aus einem früheren Lauf zu übernehmen.

## 3. Ansehen und bedienen

**Einmal hinsehen** — Screenshot je Viewport (`mobile` 360 × 740, `desktop` 1280 × 800) plus Protokoll:

```bash
scripts/docker-lokal.sh -- bash -euo pipefail -c 'cd e2e && npm ci'     # nur beim ersten Mal
scripts/docker-lokal.sh -- bash -euo pipefail -c 'cd e2e && npx playwright install chromium'   # nur beim ersten Mal, OHNE --with-deps
scripts/docker-lokal.sh -- bash -euo pipefail -c 'cd e2e && npm run shot -- /projects/2/photos'
scripts/docker-lokal.sh -- bash -euo pipefail -c 'cd e2e && npm run shot -- /projects/2/photos mobile'
```

Die PNG-Dateien landen unter `e2e/artifacts/` und werden anschließend **gelesen** — ein Screenshot, den niemand ansieht, ist keine Prüfung. Daneben liegt je eine `.log.txt` mit Konsolenmeldungen, unbehandelten Seitenfehlern und Netzwerkaufrufen ab Status 400. Diese Mitschrift passiert immer, ohne Zutun des Aufrufers; sie gehört mit in die Beurteilung, auch wenn das Bild unauffällig aussieht.

**Bedienen** (klicken, tippen, navigieren) — für alles, was erst durch Interaktion entsteht: geöffnete Popover, ausgeklappte Bereiche, abgeschickte Formulare, Bestätigungsdialoge. Dafür ein Wegwerf-Skript unter `e2e/scratch/` (gitignoriert) anlegen:

```ts
// e2e/scratch/popover.ts
import type { DriveScript } from '../bin/drive.ts'

const run: DriveScript = async ({ page, shot }) => {
  await page.goto('/projects/3/photos')
  await page.getByRole('button', { name: 'Bewertungsdetails anzeigen' }).first().click()
  await shot('popover-offen')
}

export default run
```

```bash
scripts/docker-lokal.sh -- bash -euo pipefail -c 'cd e2e && npm run drive -- scratch/popover.ts mobile'
```

Die Playwright-API ist damit vollständig verfügbar (`page.getByRole(...)`, `fill`, `click`, `keyboard`, `evaluate` für Messungen im DOM). Lokalisiert wird über Rollen, `aria-*` und die etablierten `data-*`-Attribute, nie über CSS-Klassennamen.

**Wenn sich dabei ein echter Fehler zeigt:** Das Wegwerf-Skript ist der Anfang, nicht das Ergebnis. Der Weg vorwärts ist ein richtiger Spec unter `e2e/tests/` (mit exakter Kardinalität, einer Vorbedingung gegen den trivialen Grün-Fall und einem belegten roten Lauf) oder ein Test auf der billigeren Ebene — nicht ein Skript, das man aufhebt.

**Zwei Zahlengrenzen, die man kennen muss:** `POST /auth/login` ist auf 5 Anfragen pro Minute und IP begrenzt — mehrere Läufe kurz hintereinander laufen in eine 429-Antwort, die sich wie ein kaputter Login anfühlt. Und der gespeicherte Anmeldezustand unter `e2e/.auth/` wird nur einmal erzeugt und danach wiederverwendet.

## 4. Aufräumen

scripts/docker-lokal.sh aufraeumen && rm -rf e2e/.auth
```

`aufraeumen` entfernt die eigenen Container, Netze, Volumes und Images des Prüfstacks über den Projekt-Label-Filter; die Ablage unter `.docker-lokal/` bleibt bis auf `cache/` leer. Schlägt `aufraeumen` mit Exit `30` fehl (etwa im Haupt-Checkout), bricht die `&&`-Kette ab und `rm -rf e2e/.auth` läuft nicht; zuerst die Ursache klären. `e2e/.auth/` enthält ein 30 Tage gültiges, nicht widerrufbares Anmelde-Token und wird deshalb nach dem Blick entfernt, nicht liegen gelassen.

`e2e/artifacts/` und `e2e/scratch/` sind gitignoriert und dürfen liegen bleiben; sie gehören unter keinen Umständen in einen Commit. Unter `e2e/` darf nie eine Bilddatei versioniert werden.

## Grenzen dieses Skills

- **Nie gegen eine echte Instanz oder echte Fotos.** Die Werkzeuge sprechen ausschließlich eine lokale Adresse an, und der Seeder ist gegen fremde Datenbanken gesperrt. Beides wird nicht aufgeweicht, auch nicht „nur für diese Session".
- **`npx playwright install --with-deps` ist hier nicht vorgesehen.** Es installiert als root per `apt-get` eine aus dem npm-Paket stammende Paketliste; das gehört in den CI-Container, nicht auf Daniels Fedora-Rechner (wo es ohnehin nicht greift). Fehlt eine Systembibliothek, wird sie benannt und einzeln nachinstalliert.
- **Kein Ersatz für den automatisierten Prüfsatz.** Was hier ad hoc gesehen wird, ist ein Blick; was dauerhaft gelten soll, gehört als Spec nach `e2e/tests/` und läuft im CI-Job `e2e` mit.
