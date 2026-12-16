# Setup

Anleitung zum lokalen Entwickeln und Ausprobieren von PhotoSort.

**Umfang:** über dem Richtwert von rund 300 Zeilen, weil der Setup-Script-Block für die
Cloud-Umgebung hier als Referenztext mitsteht — er lebt sonst nur in einer Weboberfläche.

## Quick Start (Entwicklung)

```bash
cp .env.example .env
docker compose up --build
```

- Anwendung: http://localhost:8080 — der nginx des `frontend`-Containers liefert die statisch
  gebaute Oberfläche aus und leitet alles unter `/api/` intern über das Docker-Netzwerk an den
  `backend`-Service weiter (der Präfix wird dabei abgeschnitten: `/api/health` → Backend
  `/health`). Der `backend`-Service veröffentlicht **keinen** Host-Port; `localhost:8000` ist im
  `docker compose up`-Betrieb nicht erreichbar.

**Nach dem Wechsel auf PostgreSQL 18** (Spec
[`0684`](../specs/features/0684-postgres-18-sicherung-und-umzug.md)) startet die Datenbank auf dem
neuen Volume `postgres18_data`, also leer. Enthält das Volume `photo_cache` eines bestehenden
lokalen Stacks noch Bildkopien, hält das Backend an der Leerstart-Sperre an (`Leerstart-Sperre:`
im Log von `docker compose logs backend`). Auswege: die Sicherung nach
[`betrieb.md`](./betrieb.md) wiederherstellen, oder für einen leeren Neubeginn
`docker compose down -v` und neu starten.

**Automatische Sicherung im lokalen Stack** (Spec 0685): `docker compose up` startet auch den
Dienst `sicherung`. Er sichert die lokale Datenbank einmal täglich in das Host-Verzeichnis
`/var/lib/photosort-sicherungen` (Besitzer root, Rechte `0700`). Jede Instanz braucht ein eigenes
Verzeichnis — zwei Stacks in einer Ablage verdrängen sich gegenseitig die Sicherungen. Betreibt
derselbe Rechner auch die echte Instanz, oder soll lokal woanders gesichert werden, nennt
`SICHERUNG_VERZEICHNIS` in `.env` einen anderen absoluten Pfad, nie einen im Repository-Checkout
(einzige Ausnahme sind die Wegwerf-Stacks der Agenten: Für sie setzt `scripts/docker-lokal.sh`
`SICHERUNG_VERZEICHNIS` auf `<Arbeitsbaum>/.docker-lokal/sicherungen`); wer lokal nicht sichern
will, stoppt den Dienst (`docker compose stop sicherung`). Prüf- und
Demo-Stack (`docker-compose.e2e.yml`, `docker-compose.demo.yml`) starten ihn nicht.

Bis auf `/health` und `POST /auth/login` verlangt die API ein gültiges Login (siehe [`specs/decisions/0005-auth-implementation.md`](../specs/decisions/0005-auth-implementation.md)). Die beiden Konten werden beim ersten Start per Alembic-Seed-Migration aus `AUTH_SEED_USER1_*`/`AUTH_SEED_USER2_*` (siehe `.env.example`) angelegt.

Oberfläche und API teilen sich damit eine Origin: `VITE_API_BASE_URL` (wird zur Build-Zeit ins Frontend-Bundle eingebacken) steht auf `/api`, relativ und ohne Host. Das gilt unverändert für `localhost:8080` wie für einen Deploy hinter einem eigenen Reverse-Proxy (TLS-Terminierung liegt außerhalb dieses Repos, siehe [`architecture.md`](./architecture.md)) — dort genügt **eine** Route auf den `frontend`-Container. `CORS_ALLOWED_ORIGINS` wird dafür nicht gebraucht; es bleibt für Frontends auf einer anderen Origin bestehen, etwa den Vite-Dev-Server.

### `npm run dev` gegen den dockerisierten Backend

Der Vite-Dev-Server (`npm run dev` in `frontend/`, http://localhost:5173) läuft auf einer eigenen
Origin und braucht einen direkt erreichbaren Backend-Port. Den veröffentlicht nur ein
persönliches, nicht eingechecktes `docker-compose.override.yml` im Repo-Wurzelverzeichnis (steht in
`.gitignore`; Docker Compose liest es automatisch zusätzlich zu `docker-compose.yml`):

```yaml
services:
  backend:
    ports:
      - "127.0.0.1:8000:8000"
```

```bash
docker compose up -d --build
(cd frontend && VITE_API_BASE_URL=http://localhost:8000 npm run dev)
```

`http://localhost:5173` steht im Default von `CORS_ALLOWED_ORIGINS` bereits drin. Die Bindung auf
`127.0.0.1` hält den Port vom übrigen Netz fern.

### Tests

```bash
(cd backend && pytest)
(cd frontend && npm test)
(cd scripts && pytest)
```

Die Klammern sind hier aus demselben Grund gesetzt wie weiter unten beim Installieren: Ohne sie
stünde man nach der ersten Zeile in `backend/`, und die beiden folgenden lösten
`backend/frontend` und `backend/scripts` auf und schlügen fehl.

Die Typen der Oberfläche entstehen aus der OpenAPI-Beschreibung des Backends. Nach einer Änderung
an einer Antwortstruktur wird sie in zwei Schritten nachgeführt und beides committet:

```bash
(cd backend && .venv/bin/python scripts/export_openapi.py)
(cd frontend && npm run api:generate)
```

`npm run typecheck` (Teil von `./scripts/check.sh`) prüft, ob der erzeugte Stand nachgeführt ist;
`backend/tests/test_openapi_vertrag.py` prüft dasselbe für `backend/openapi.json`.

Der Backend-Testlauf lässt sich lokal über alle Kerne parallelisieren (`pytest-xdist`, liegt in
den dev-Dependencies) — derselbe Aufruf, den der CI-Job `backend` fährt:

```bash
(cd backend && pytest -n auto --cov=photosort --cov-report=term-missing --cov-fail-under=80)
```

Der dritte Lauf ist der kleinste und betrifft am ehesten, wer nur Doku oder Specs geändert hat:
Unter `scripts/tests/` liegen die Repo-Konsistenzprüfungen, die Texte und Dateinamen dieses
Repositoriums gegeneinander halten (etwa Verweisnummern, die Eindeutigkeit der Dokumentnummern
und die Wirkung der Repo-Wächter über `.claude/**`, `CLAUDE.md` und `.github/workflows/**`). Die
Wächter sind reine Funktionen `Bestand → Befunde` mit deklarierten Invarianten; Verletzungsfälle
belegt `scripts/tests/mutationen.py` je Invariante einmal, die gefallenen Prüfungen bilanziert
`scripts/tests/waechter_aussagen.json` (ADR [`0148`](../specs/decisions/0148-der-rote-waechtertest-traegt-eine-aussage-oder-eine-form.md)).
Sie laufen in CI im Job `demo-scripts`, nicht mit den Backend-Tests.

### Formatierung

Die Formatierung ist maschinell hergestellt und wird in CI geprüft. Ein Aufruf formatiert alle
vier Bäume (`backend/`, `scripts/` mit `ruff format`, `frontend/`, `e2e/` mit Prettier):

```bash
./scripts/format.sh
```

Das Skript ist der einzige Handgriff — es gibt **keinen** Git-Hook und keinen Editor-Automatismus,
der beim Speichern oder Committen formatiert (das ist Absicht, siehe
[`specs/decisions/0080-maschinelle-formatierung-ruff-format-und-prettier.md`](../specs/decisions/0080-maschinelle-formatierung-ruff-format-und-prettier.md)).

**Wird die CI-Prüfung `Formatierung pruefen` rot:** `./scripts/format.sh` laufen lassen und das
Ergebnis committen. Mehr ist nicht zu tun — die Prüfung vergleicht nur gegen die Ausgabe derselben
Werkzeuge in denselben Versionen.

Zwei Vorbedingungen prüft das Skript selbst und bricht sonst mit einem Hinweis ab:

- **`node_modules` fehlt** in `frontend/` oder `e2e/` → dort `npm ci` (nie `npm install` — das
  Lockfile ist die Fixierung).
- **Die `ruff`-Version passt nicht zum Pin** der `pyproject.toml` des jeweiligen Baums. Beide
  Python-Bäume haben eine eigene `.venv`, und beide müssen den gepinnten Stand tragen; sonst
  entsteht ein Diff, den CI nicht bestätigt. Nach einer Änderung des Pins — oder bei einer älteren
  `.venv` — je Baum neu installieren:

  ```bash
  (cd backend && uv sync --locked --extra dev)
  (cd scripts && uv pip install -e ".[dev]")
  ```

  Die Klammern sind kein Zierrat: Ohne sie stünde man nach der ersten Zeile in `backend/`, und
  die zweite löste `backend/scripts` auf und schlüge fehl — ausgerechnet beim naheliegendsten
  Gebrauch, dem Kopieren des ganzen Blocks.

**Backend-Abhängigkeiten kommen aus `backend/uv.lock`.** Die Datei hält die Auflösung von
`backend/pyproject.toml` fest; `uv sync --locked --extra dev` installiert lokal genau diese Menge,
und der CI-Job `backend` liest denselben Lock (`uv export --locked` → `uv pip install --no-deps`).
`--locked` bricht ab, wenn Manifest und Lock auseinanderlaufen. Deshalb gehört nach **jeder**
Änderung an `backend/pyproject.toml` ein `(cd backend && uv lock)` dazu, und `backend/uv.lock`
in denselben Commit; den Lock-Diff vor dem Commit lesen und paketweise statt pauschal
(`uv lock --upgrade`) aktualisieren. Der Lock fixiert Versionen, nicht Bytes: Geprüft wird kein
Integritäts-Hash, und `backend/Dockerfile` löst weiterhin frisch aus `pyproject.toml` auf.
`scripts/` führt bewusst keinen Lock.

Nach `alembic revision --autogenerate` ist die erzeugte Migration unformatiert; der Formatierlauf
gehört dort zum Anlegen dazu.

### Prüfen (Formatierung, Lint, Typen)

Ein Aufruf prüft alle vier Bäume mit denselben zehn Befehlen, die auch in CI stehen — und
schreibt dabei nichts:

```bash
./scripts/check.sh
```

Vorbedingungen sind dieselben wie beim Formatierbefehl oben (`node_modules`, passende
`ruff`-Version je Baum), dazu ein aufrufbares `mypy` und die aufgerufenen npm-Skriptnamen. Auch
hier läuft nichts von selbst: kein Git-Hook, kein Editor-Automatismus, keine Prüfung, die nach
einer Dateiänderung feuert (das ist Absicht, siehe
[`specs/decisions/0084-frueheres-qualitaets-feedback-ein-pruefbefehl-und-ein-pruefpunkt-je-tdd-einheit.md`](../specs/decisions/0084-frueheres-qualitaets-feedback-ein-pruefbefehl-und-ein-pruefpunkt-je-tdd-einheit.md)).
Der Befehl hat deshalb nichts, was sich abschalten ließe — er tut nichts, bis ihn jemand aufruft.

Je Ausgang ein Handgriff:

- **`0`** — alle zehn Prüfungen gelaufen, Format, Lint und Typen sauber. Das ist **keine** Zusage
  über die CI: Tests, Coverage-Gate, Frontend-Build, `docker compose`-Prüfungen und der e2e-Lauf
  gehören nicht dazu.
- **`1`** — kein Befund, aber mindestens ein Baum blieb ungeprüft. Die Bilanz nennt Baum und
  Handgriff (meist `npm ci` im jeweiligen Baum oder eine Neuinstallation der
  Entwicklungsabhängigkeiten, siehe oben). **Im verbundenen Arbeitsbaum
  (`.claude/worktrees/…`) ist das der Normalfall**, weil dort weder `node_modules` noch `.venv`
  liegen — kein Störfall, sondern die ehrliche Auskunft, dass dort weniger geprüft wurde.
- **`2`** — mindestens ein Befund. Die Bilanz nennt jedes rote (Baum, Prüfung)-Paar. Beheben und
  erneut laufen lassen; bei Formatbefunden reicht `./scripts/format.sh`. Ein `2` gewinnt gegen
  ein `1`: Ein Befund verlangt eine Änderung am Arbeitsstand, ein ungeprüfter Baum nur eine an
  der Umgebung.

## Lokale Docker-Läufe von Agenten auf Fedora

Agenten starten lokale Docker-Läufe ausschließlich über `scripts/docker-lokal.sh` im eigenen
Arbeitsbaum; die verbindlichen Regeln stehen im Skill `docker-lokal`. Die Werkzeug-Shells der
Agenten laufen mit `no_new_privs`. Ohne die folgende Regel verweigert SELinux den Domänenwechsel
von `unconfined_t` nach `container_runtime_t` und protokolliert für jeden Docker-Start eine
`avc: denied`-Zeile (`process2 nnp_transition`).

**Einmalig von Daniel einrichten:** Ein lokales Richtlinienmodul `photosort-docker-nnp` mit genau
einer Regel anlegen und einspielen:

```bash
cat > photosort-docker-nnp.cil <<'EOF'
(allow unconfined_t container_runtime_t (process2 (nnp_transition)))
EOF
sudo semodule -i photosort-docker-nnp.cil
rm photosort-docker-nnp.cil
```

**Prüfen:** Das Modul muss gelistet sein, SELinux muss `Enforcing` liefern, kein permissiver
Eintrag für Docker/`container_runtime_t` bestehen und die Berechtigung gewährt sein:

```bash
semodule -l | grep '^photosort-docker-nnp'
getenforce
sudo semanage permissive -l
selinux_check_access \
  unconfined_u:unconfined_r:unconfined_t:s0 \
  unconfined_u:unconfined_r:container_runtime_t:s0 \
  process2 nnp_transition && echo "nnp_transition gewährt"
```

`scripts/docker-lokal.sh` prüft die letzte Bedingung vor jedem Lauf und bricht mit Exit `30` und
Verweis auf diese Stelle ab, wenn sie fehlt; fehlen `selinuxenabled` oder
`selinux_check_access`, gilt dasselbe. Der Rückweg entfernt das Modul wieder:

```bash
sudo semodule -r photosort-docker-nnp
```

Die Regel ist eine einzige `allow`-Regel: kein permissives Modul, kein `dontaudit`, SELinux
bleibt `enforcing`.

## GitHub-CLI (`gh`)

Der Story-Lebenszyklus des Projekts — Story-Issue anlegen, Issue-Body schreiben, Board-Status
setzen und lesen, Pull Request eröffnen und verknüpfen, eine Feature-Spec abschließen — greift an
vielen Stellen auf GitHub zu. Seit
[ADR 0057](../specs/decisions/0057-board-lebenszyklus-nativ-statt-eigenbau.md) gibt es dafür kein
eigenes Werkzeug mehr, und seit
[ADR 0061](../specs/decisions/0061-ein-ort-fuer-jeden-github-zugriff-wege-in-fester-reihenfolge.md)
steht jeder dieser Zugriffe an **genau einer Stelle**: dem Skill
`.claude/skills/github-access/`. Seine `SKILL.md` trägt Übersicht, Wegleiter und gemeinsame
Regeln; die Einzelheiten jeder Operation liegen unter `operationen/<ID>.md`. Jede Operation nennt
ihre **Zugangswege in fester Reihenfolge**, und es gibt zwei davon — die GitHub-MCP-Werkzeuge
einer Session (`mcp`) und die CLI `gh`.

Für `gh` heißt das zweierlei: Für die vier **Board**-Operationen ist es der einzige Weg und damit
unverzichtbar; für die Issue- und Pull-Request-Operationen ist es der zweite Weg, der greift,
wenn kein MCP-Werkzeug vorliegt. Lokal, wo keine MCP-Anbindung eingerichtet sein muss, ist `gh`
damit weiterhin die praktische Voraussetzung des gesamten Entwicklungsablaufs (siehe
[`ai-workflow.md`](./ai-workflow.md)) — die MCP-Anbindung setzt das Repository ausdrücklich
**nicht** voraus.

**Mindestversion:** gh 2.97.0

Das ist die autoritative Angabe des Projekts; ein Test in CI hält den weiter unten
dokumentierten Setup-Script-Block daran fest. Erst ab dieser Version kennt
`gh project item-edit` die namensbasierte Form (`--field "Status" --value "In Progress"` statt
vier Knoten-IDs), an der seit ADR 0057 jede schreibende Board-Operation hängt — eingeführt mit
`cli/cli#13807`, veröffentlicht Ende Juli 2026. Die ältere Untergrenze aus
[ADR 0046](../specs/decisions/0046-pr-issue-verknuepfung-closing-keyword.md)
(`closingIssuesReferences` in `gh pr view --json`, für die Prüfung der PR↔Issue-Verknüpfung) ist
darin enthalten.

**Warum die Distributions-Paketquelle nicht genügt:** Ubuntu liefert `gh` 2.45.x — weit unterhalb
der Mindestversion. `apt install gh` verdeckt das Problem deshalb, statt es zu lösen: `gh` ist
vorhanden, der Board-Aufruf scheitert trotzdem, und zwar an einem unbekannten Flag statt an einer
sprechenden Meldung. Zu beziehen ist `gh` daher immer als Release-Artefakt des Herausgebers,
nicht aus der Paketquelle der Distribution.

**Lokale Installation:** über die offizielle Bezugsquelle des Herausgebers —
[Installationswege](https://github.com/cli/cli#installation) bzw. direkt die
[Releases](https://github.com/cli/cli/releases). Danach einmalig `gh auth login`; `gh --version`
zeigt die installierte Version. Nötig sind die Scopes `repo` (Issues, Pull Requests) und
`project` (Projects V2) — beide trägt das übliche `gh auth login`-Profil dieses Projekts bereits.

**Remote-/Cloud-Umgebungen:** die Bereitstellung liegt bewusst **nicht** im Repository, sondern
im **Setup-Script der Cloud-Umgebung**. Einzutragen ist es auf
[claude.ai/code](https://claude.ai/code): über dem Nachrichtenfeld sitzt der Cloud-Button mit dem
Namen der aktiven Umgebung (etwa `Default`); im geöffneten Menü über die Umgebung fahren und das
Zahnrad-Symbol rechts wählen. Der Dialog enthält neben Name, Netzwerkzugriff und
Umgebungsvariablen das Feld **Setup script**. Der Block unten ist der Wortlaut, der dort
hineingehört; **danach die Umgebung neu aufbauen**, damit der zwischengespeicherte Zustand ihn
aufnimmt. Begründung und Abwägung in
[ADR 0053](../specs/decisions/0053-gh-bereitstellung-per-umgebungs-setup-script.md), die
Korrekturen an dieser Beschreibung in
[ADR 0054](../specs/decisions/0054-setup-script-fehlerregime-und-korrigierte-umgebungsannahmen.md).

**Wann das Script läuft:** nicht nur einmalig beim Einrichten. Es läuft immer dann, wenn kein
zwischengespeicherter Zustand vorliegt — also nach jeder Änderung am Script selbst oder an den
erlaubten Netzwerkzielen, und automatisch nach etwa sieben Tagen, wenn der Zwischenspeicher
abläuft. Das Wiederaufnehmen einer bestehenden Session löst nie einen Neulauf aus. Der
zwischengespeicherte Zustand ist ein Filesystem-Snapshot: Was das Script auf die Platte schreibt,
bleibt erhalten; was es nur gestartet hat, nicht.

**Warum der Block so umständlich aussieht:** Endet ein Setup-Script mit einem Fehler, **startet
die Session nicht**. Ein Fehlschlag der Installation würde also nicht bloß `gh` kosten, sondern
den Zugang zur Arbeitsumgebung — wiederkehrend, weil das Script regelmäßig neu läuft. Deshalb
bricht der Installationsteil in einer eigenen Subshell hart ab, während das Script als Ganzes
immer mit `exit 0` endet und den Fehlschlag nur meldet. Die Form der Subshell ist dabei nicht
frei wählbar: In `if ! ( … )` und in `( … ) || …` unterdrückt `bash` das `set -e` ihres Rumpfes,
sodass nach einer fehlgeschlagenen Prüfsummenprüfung **trotzdem entpackt und installiert würde**.
Die Subshell steht deshalb allein, und ihr Ergebnis wird danach über `$?` ausgewertet. Wer den
Block überarbeitet, darf diese Form nicht „vereinfachen" — ein Test in CI hält sie fest.

**Zur Vorinstallation:** Ob eine frisch angelegte Cloud-Umgebung `gh` bereits mitbringt, ist
offen — die Dokumentation sagt ja, zwei Messungen sagten `command not found`. Der Block trägt
beide Fälle: Liegt bereits eine ausreichende Version vor, lädt er nichts und sagt das.

An lokalen Arbeitsplätzen ändert sich durch all das nichts — es gibt keine eingecheckte Datei,
die Sessionverhalten steuert, und keinen Eingriff in eine vorhandene Installation.

> **Referenztext — wird nicht ausgeführt.** Dieser Block ist die dokumentierte Fassung eines
> Artefakts, das ausschließlich in der Weboberfläche der Cloud-Umgebung lebt. Er wird von
> niemandem aus dem Repository heraus ausgeführt: nicht von einem Skript, nicht von der Umgebung
> beim Provisionieren und auch nicht von einem Agenten, der diese Datei liest. Er ist hier
> festgehalten, damit eine neu angelegte Umgebung ohne Rekonstruktion aus dem Gedächtnis wieder
> einzurichten ist.

```bash
# Bewusst KEIN "set -e" auf oberster Ebene: Endet ein Setup-Script mit einem Fehler,
# startet die Session nicht. Der Installationsteil laeuft deshalb in einer eigenen
# Subshell, die fuer sich hart abbricht, ohne das Script zu beenden.
set -uo pipefail

# Muss zur dokumentierten Mindestversion in docs/setup.md passen.
GH_VERSION="2.97.0"

SUDO=""; [ "$(id -u)" -eq 0 ] || SUDO="sudo"

need_install=1
if command -v gh >/dev/null 2>&1; then
  have="$(gh --version | head -n1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n1)"
  # sort -V vergleicht numerisch: 2.9.0 ist aelter als 2.97.0, ein String-Vergleich sagt das Gegenteil.
  if [ -n "$have" ] && [ "$(printf '%s\n%s\n' "$GH_VERSION" "$have" | sort -V | head -n1)" = "$GH_VERSION" ]; then
    need_install=0
    echo "gh $have liegt bereits vor (>= $GH_VERSION), keine Installation."
  fi
fi

if [ "$need_install" -eq 1 ]; then
  # Die Subshell steht bewusst allein und NICHT in "if ! (...)" oder "(...) || ...":
  # In beiden Formen unterdrueckt bash das "set -e" ihres Rumpfes, und ein
  # fehlgeschlagener Pruefsummenvergleich liefe weiter bis zur Installation.
  (
    set -eo pipefail

    case "$(uname -m)" in
      x86_64) arch=amd64 ;;
      aarch64|arm64) arch=arm64 ;;
      *) echo "Nicht unterstuetzte Architektur: $(uname -m)" >&2; exit 1 ;;
    esac

    asset="gh_${GH_VERSION}_linux_${arch}.tar.gz"
    base="https://github.com/cli/cli/releases/download/v${GH_VERSION}"
    tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT

    curl -fsSL --proto '=https' --proto-redir '=https' --tlsv1.2 --max-time 180 -o "$tmp/$asset" "$base/$asset"
    curl -fsSL --proto '=https' --proto-redir '=https' --tlsv1.2 --max-time 60 -o "$tmp/checksums.txt" \
      "$base/gh_${GH_VERSION}_checksums.txt"
    ( cd "$tmp" && awk -v a="$asset" '$2 == a' checksums.txt | sha256sum -c - )

    tar -xzf "$tmp/$asset" -C "$tmp" "gh_${GH_VERSION}_linux_${arch}/bin/gh"
    $SUDO install -m 0755 "$tmp/gh_${GH_VERSION}_linux_${arch}/bin/gh" /usr/local/bin/gh
  )
  status=$?

  # Nur Version und Status-Code, nie die Fremdmeldung verbatim: das Provisionierungs-
  # Protokoll ist einsehbar.
  if [ "$status" -ne 0 ]; then
    echo "WARNUNG: gh $GH_VERSION konnte nicht bereitgestellt werden (Status $status)." >&2
    echo "Die Session startet trotzdem. Die Board- und Issue-Befehle des Story-" >&2
    echo "Lebenszyklus sind bis zur naechsten erfolgreichen Bereitstellung nicht" >&2
    echo "ausfuehrbar." >&2
  fi
fi

# Darf selbst nicht scheitern: fehlt gh, waere der Exit-Code 127 und die Session
# startete nicht.
command -v gh >/dev/null 2>&1 && gh --version || echo "gh ist nicht verfuegbar."

exit 0
```

**Pflichtschritt bei jeder Anhebung der Mindestversion:** die Angabe oben, den Block hier **und**
das Setup-Script in der Weboberfläche nachziehen. Die Zielversion existiert zwangsläufig an zwei
Orten — als dokumentierte Angabe im Repository und als `GH_VERSION` in der
Umgebungs-Konfiguration —, weil das Setup-Script in sich abgeschlossen ist und keine Datei dieses
Repositories lesen kann. **Maßgeblich ist die Angabe bei `**Mindestversion:**` weiter oben in
diesem Dokument.** Den Übergang
Angabe → Block sichert ein Test in CI (`scripts/tests/test_setup_docs.py`): Er liest beide Werte
aus dieser Datei, stellt sie gegeneinander und prüft zusätzlich, dass die Angabe nicht unter
2.97.0 fällt; der Lauf wird bei Abweichung sofort rot. Ungesichert bleibt allein der letzte
Schritt, die Übertragung Doku → Weboberfläche.

**Woran ein Auseinanderlaufen auffällt,** wenn dieser letzte Schritt einmal vergessen wird: Ein
zu altes `gh` kennt die namensbasierte `item-edit`-Form nicht und beendet sich mit einer Meldung
über ein unbekanntes Flag. Der Ablauf bricht deswegen nicht ab, führt den Schritt aber im
Abschnitt `## Lokal nachzuholen` seines Berichts auf (ADR 0057, Abschnitt 6). Weil beide
verbliebenen Session-Schreibzugriffe **vor** der Arbeit stehen, die sie ankündigen, bleibt die
Story dabei auf ihrem früheren Wert stehen — es ist nichts zurückzunehmen. Eine Vorab-Diagnose
gibt es seit ADR 0057 bewusst nicht mehr: Für zwei Einzeiler wäre sie größer als ihr Gegenstand.

### Was der Story-Lebenszyklus remote trägt — und was nicht

`gh` liegt in einer Cloud-Session vor — die Grenze liegt woanders, gemessen in einer echten
Remote-Session:

- **Board-Zugriffe aus einer Session tragen dort auf keinem Weg.** Die Zwischenschicht der
  Session bedient GraphQL nur für einen fest verdrahteten Satz von Pull-Request-Operationen und
  antwortet auf alles andere mit `HTTP 403`. GitHub Projects (V2) spricht ausschließlich
  GraphQL, eine REST-Entsprechung existiert nicht, und die MCP-Werkzeuge bieten für Projects V2
  keine Operation an. Vier gemessene Sackgassen — hier hilft kein Wechsel des Zugangswegs.
- **Betroffen sind genau die vier Board-Operationen:** `board-status-setzen` (`Ready` aus
  `refinement`, `In Progress` aus `spec-writer`), `board-prioritaet-setzen`,
  `board-status-und-prioritaet-lesen` und `board-aufnahme` beim Anlegen eines neuen Issues —
  letzteres zieht `Unrefined` mit, weil ohne Item auch kein „Item added" feuert.
- **Die drei GitHub-seitigen Übergänge sind von der Sperre gar nicht berührt**, weil sie auf
  GitHubs Servern laufen: `Unrefined` (Item ins Projekt aufgenommen), `Review` (Pull Request
  verweist per Closing-Keyword auf das Issue) und `Done` (Merge schließt das Issue). Eine remote
  begonnene Story landet damit von selbst korrekt auf `Review` und `Done` — genau die beiden
  Schritte, deren Ausfall bisher am teuersten war, weil sie am Ende einer langen Arbeit standen.
- **Für `gh` ist auch der REST-Weg zu.** Die GraphQL-Meldung benennt REST
  (`gh api repos/{owner}/{repo}/…`) ausdrücklich als gangbaren Weg. Die Messung zeigt: Auch REST
  ist für `gh` gesperrt, mit einer **anderslautenden** 403 (`GitHub access is not enabled for
  this session`). Lesen und Schreiben wurden getrennt gemessen, beide scheitern. Der
  REST-Verweis der GraphQL-Meldung ist in dieser Umgebung irreführend.
- **Die Grenze verläuft am Client, nicht am Transport — und genau daraus ist die Wegleiter
  entstanden.** Dieselbe Session liest und schreibt Issues und Pull Requests problemlos: über die
  GitHub-MCP-Werkzeuge, angemeldet als Repository-Eigentümer. Seit ADR 0061 kennt deshalb jede
  Operation beide Wege und probiert sie der Reihe nach (`mcp` vor `gh`). **Alle Issue- und alle
  Pull-Request-Operationen tragen remote damit.** Eine Story kommt in einer Cloud-Session von der
  Erfassung bis zum eröffneten, verknüpften, von Copilot reviewten Pull Request. Nachzuholen
  bleiben zwei Etiketten und eine Board-Aufnahme.
- **Die Anmeldung ist in Ordnung.** Der Lauf meldet einen ungültigen Token; das ist ein Artefakt
  der Sperre, denn die Anmelde-Diagnose von `gh` läuft über denselben gesperrten Endpunkt.
  Beheben lässt es sich nicht, als Aussage über den Token ist die Meldung wertlos.

**Was der Ablauf daraus macht:** Es wird nicht vorab gemessen (kein Urteil vor dem Versuch), und
es wird aus keinem Umgebungsmerkmal auf eine „Session-Art" geschlossen. Jede Operation beginnt
oben an ihrer Wegleiter; ein Weg, dessen Werkzeug in dieser Session gar nicht existiert, wird
übersprungen, ohne dass daraus etwas gefolgert wird. Erst wenn **alle** Wege gescheitert sind,
gilt die Operation als fehlgeschlagen — und dann bricht der Ablauf **nicht** ab, sondern führt
den Schritt im Abschlussbericht unter `## Lokal nachzuholen` mit dem unverändert wiederholbaren
Befehl aus dem Katalogeintrag auf. Der Abschnitt ist dort der **Normalfall** einer Cloud-Session,
nicht ihre Ausnahme: Er beschreibt, was in dieser Umgebung über keinen Weg zu erreichen ist, kein
Versäumnis, für das eine Behebung zu suchen wäre. Es entsteht keine Zustandsdatei: `gh project item-edit`
setzt einen Zustand und führt keinen Übergang aus, der Aufruf ist deshalb beliebig oft
wiederholbar.

**Woran auffällt, dass dieser Abschnitt überholt ist:** Ein
`gh project item-edit 8 --owner TheRealKoller --url <issue-url> --field "Status" --value "Ready"`
läuft in einer Remote-Session durch, statt mit `HTTP 403` zu scheitern. Trifft das zu, ist allein
noch dieser Abschnitt nachzuziehen.

**Die Gegenrichtung, seit ADR 0057 die wichtigere:** Drei Übergänge hängen an nativen
Projects-Workflows, deren Aktivierungszustand per API nicht überwachbar ist. Ein versehentlich
deaktivierter Workflow schreibt **gar nichts** — und eine Karte, die auf `In Progress` liegen
bleibt, sieht aus wie eine, an der gerade gearbeitet wird. Deshalb liest `ship-feature` nach dem
Eröffnen eines Pull Requests den Board-Wert einmal zurück und meldet ein ausgebliebenes `Review`
unter `## Lokal nachzuholen`.

## Cloud-Bilderkennung (optional)

Zwei Kriterien/Funktionen verlassen den Homeserver — beide über denselben, projektweiten
Einwilligungs-Schalter gegated (`Project.cloud_vision_detection_enabled`, Settings-Seite
`/projects/:id/settings`): das Kriterium "Sehenswürdigkeit" (`landmark`, siehe
[`specs/features/0047-sehenswuerdigkeit-erkennung-cloud-vision-api.md`](../specs/features/0047-sehenswuerdigkeit-erkennung-cloud-vision-api.md),
[`specs/decisions/0025-cloud-landmark-erkennung.md`](../specs/decisions/0025-cloud-landmark-erkennung.md))
und die optionale Remote-Kategorie-Klassifizierung (offene Schlagworte statt eines festen
Kategorie-Enums, siehe [`specs/features/0055-remote-kategorie-klassifizierung-mit-kostenschaetzung.md`](../specs/features/0055-remote-kategorie-klassifizierung-mit-kostenschaetzung.md),
[`specs/decisions/0032-remote-kategorie-klassifizierung-mit-kostenschaetzung.md`](../specs/decisions/0032-remote-kategorie-klassifizierung-mit-kostenschaetzung.md)).
Beide sind ein direkter `httpx`-Aufruf gegen die Anthropic Messages API (Default) oder wahlweise
gegen die Mistral Chat Completions API ([`specs/features/0054-mistral-provider-option-cloud-landmark.md`](../specs/features/0054-mistral-provider-option-cloud-landmark.md),
[`specs/decisions/0031-mistral-provider-option-cloud-landmark.md`](../specs/decisions/0031-mistral-provider-option-cloud-landmark.md)).
Für den Quick-Start/Demo-Stack **nicht nötig**: der Schalter ist projektweit per Default
deaktiviert (`PUT /projects/{id}/cloud-vision-consent`), ohne aktivierte Einwilligung wird kein
API-Key verwendet und kein Netzwerkaufruf ausgeführt (die Env-Variablen selbst werden wie jede
andere `Settings`-Konfiguration bereits beim Prozessstart eingelesen, das ist unabhängig von
Einwilligung/Provider). Die Remote-Kategorie-Klassifizierung braucht zusätzlich ein lokales,
gepinntes Text-Embedding-Modell (`onnxruntime`+`tokenizers`). Es braucht zur Laufzeit keine
Cloud; die Telemetrie, die offizielle `onnxruntime`-Builds standardmäßig an Microsoft senden,
schaltet `label_embedding.py` vor dem Laden ab (`ORT_DISABLE_TELEMETRY=1`, ADR 0126 Punkt 2).
Das ONNX-Modell-Asset selbst ist **nicht** im Repository eingecheckt — wie alle Assets
im Manifest `backend/src/photosort/model_assets.py` (ADR
[`0126`](../specs/decisions/0126-personen-lokal-erkennen-global-festlegen-korrektur-getrennt.md)
Punkt 2) lädt `docker compose up --build` es beim Image-Build und prüft den SHA256. Nur für ein
Bare-Metal-Dev-Setup ohne Docker (`uv sync --locked --extra dev` direkt im `backend/`-Ordner) einmalig manuell
nötig, im Ordner `backend/`:

```bash
python scripts/fetch_model_assets.py
```

Um beide Funktionen tatsächlich zu nutzen, in `.env`:

- `LANDMARK_PROVIDER` wählt den Cloud-Provider — `anthropic` (Default, USA, DPA-/Datenschutzlage
  geklärt siehe ADR 0025) oder `mistral` (EU-hosted Alternative, Sitz Frankreich; DPA-/Zero-Data-
  Retention-Lage für Privatkonten laut Recherche unklar, bewusst akzeptiertes Restrisiko siehe
  ADR 0031). Seit Spec [`0383`](../specs/features/0383-modellwahl-je-projekt.md) (ADR
  [`0143`](../specs/decisions/0143-modellwahl-je-projekt-und-taetigkeit.md)) ist das die
  **Installationsvorgabe**: sie gilt für Projekte, die in ihren Einstellungen keine eigene Wahl
  getroffen haben (Datenbankwert `NULL`), und für beide Tätigkeiten gemeinsam. Ein Projekt kann
  in **Projekteinstellungen → Modellwahl** für die Kategorisierung und die
  Sehenswürdigkeits-Erkennung je ein eigenes Modell wählen; diese Wahl hat Vorrang.
- `LANDMARK_MODEL` wählt das **Modell** des eingestellten Providers (Spec
  [`0304`](../specs/features/0304-cloud-modell-je-anbieter-waehlbar.md), ADR
  [`0059`](../specs/decisions/0059-modellwahl-je-anbieter-und-modellgebundene-kostenschaetzung.md)).
  Seit Spec [`0383`](../specs/features/0383-modellwahl-je-projekt.md) ist der Wert die
  **Installationsvorgabe** für Projekte ohne eigene Wahl und damit nur noch der Ausgangspunkt:
  eine in den Projekteinstellungen gespeicherte Wahl (je Tätigkeit ein Modell) hat Vorrang.
  **Leer lassen = Voreinstellung des Providers**, also unverändertes Verhalten für alle Projekte
  mit `NULL`:

  | `LANDMARK_PROVIDER` | wählbare `LANDMARK_MODEL`-Werte | Voreinstellung (leer) | Schätzung je Bild |
  |---|---|---|---|
  | `anthropic` | `claude-haiku-4-5`, `claude-sonnet-5` | `claude-haiku-4-5` | ~$0,0058 / ~$0,0117 |
  | `mistral` | `ministral-3b-2512`, `mistral-small-2603` | `ministral-3b-2512` | ~$0,0003 / ~$0,0006 |

  Ein Wert außerhalb dieser Auswahl — auch ein für den *anderen* Provider gültiges Modell —
  lässt den Prozess beim Start mit einem Validierungsfehler abbrechen, kein stiller Fallback.
  Die Kostenschätzung am Auslöser rechnet mit dem eingestellten Modell; ein stärkeres Modell
  hebt die Kosten je Bild, und die Fotozahl eines Laufs ist nicht gedeckelt. Ein Wechsel wirkt
  nur auf künftige Läufe und ist durch Zurücksetzen jederzeit ohne Datenverlust rücknehmbar.
  Ein Modell, das noch nicht in der Auswahl steht, wird über eine Code-Änderung aufgenommen
  (`cloud_vision.py::VISION_MODELS_BY_PROVIDER` samt verifiziertem Preis in `pricing.py`), nicht
  über diese Variable. Seit Spec [`0383`](../specs/features/0383-modellwahl-je-projekt.md) steht
  der Katalog samt Preisen, Token-Preisen, Anfragelimit und Verfügbarkeit zusätzlich in
  **Projekteinstellungen → Modellwahl** — ein Projekt wählt dort aus genau dieser Liste.

  **Zurück auf die Installationsvorgabe** geht jederzeit, auch in einer Installation ohne
  Cloud-Schlüssel: die Vorgabe wird als `NULL` gespeichert und braucht weder Schlüssel noch
  Registry-Eintrag. Ein eigenes Cloud-Modell zu wählen verlangt dagegen einen hinterlegten
  Schlüssel des Anbieters (`422` sonst) — die Eye-Kategorisierung und der Rückweg auf die Vorgabe
  bleiben davon unberührt.

  **Modell verschwindet aus der Registry:** Projekte mit eigener Wahl bekommen beim Start einer
  Klassifizierung `409` mit dem Hinweis, in den Projekteinstellungen ein anderes Modell zu wählen;
  es gibt **keinen** stillen Rückfall auf `LANDMARK_MODEL`. Nur die Modellwahl dieser Projekte
  muss angepasst werden — eine neue Betriebseinstellung hier repariert sie nicht. Projekte mit
  `NULL` folgen weiterhin dieser Vorgabe und damit dem Startfehler oben.

  **Umstellung 2026-09-09 (Spec [`0369`](../specs/features/0369-mistral-small-loest-ministral-8b-ab.md)):**
  Der bis dahin an zweiter Stelle stehende `mistral`-Wert ist **nicht mehr wählbar**; an seine
  Stelle ist `mistral-small-2603` getreten (die zurückgenommene Modell-ID steht in der Spec, damit
  diese Betriebsdoku nur noch tatsächlich einstellbare Werte nennt). Eine bestehende Konfiguration
  mit dem alten Wert lässt Backend **und** Worker beim Start scheitern —
  das ist beabsichtigt und kein Defekt; der Wert ist neu zu wählen. Es gibt bewusst keinen stillen
  Rückfall auf die Voreinstellung und keine Alias-Zuordnung auf das Nachfolgemodell, weil das den
  abgerechneten vom konfigurierten Wert entkoppeln würde. Bereits durchgeführte Klassifizierungen
  behalten ihre gespeicherte Modellangabe und ihre eingefrorenen Ist-Kosten unverändert; in der
  Lauf-Bilanz steht bei einem solchen Altlauf ab jetzt allerdings kein Anbieter mehr, sondern nur
  noch die Modell-ID (ein Anbieter würde sonst aus der heutigen Betriebseinstellung geraten).

  **Erstmaliges Umstellen auf ein nicht voreingestelltes Modell:** zuerst einen kleinen Probelauf
  machen und einige Ergebnisse ansehen, bevor der gesamte Bestand klassifiziert wird. Für
  `mistral-small-2603` ist die Bildeingabe durch zwei erstparteiliche Quellen des Anbieters belegt
  (Ankündigung und offizielle Modellkarte), das Modell steht zum Stand 2026-09-09 aber nicht auf
  dessen — erkennbar einen Release-Zyklus veralteter — Vision-Fähigkeitsübersicht. Ein Modell ohne
  Bildunterstützung lehnt den Aufruf sichtbar mit einem Fehler ab (der Lauf weist ihn als
  fehlgeschlagenen Aufruf aus); der stille Fall, in dem das Bild angenommen, aber nicht bewertet
  wird, ist nur durch die Sichtprüfung zu erkennen.
- Je nach gewähltem Provider `ANTHROPIC_API_KEY` bzw. `MISTRAL_API_KEY` auf einen echten API-Key
  setzen (leer = beide Funktionen bleiben für alle Projekte unbenutzbar, auch bei aktivierter
  Einwilligung schlägt der Aufruf dann fehl).
- Optional `LANDMARK_API_CONCURRENCY` (Default `2`) anpassen — Obergrenze der parallelen Anfragen
  für `landmark`.
- Optional `REMOTE_CATEGORY_CLASSIFICATION_CONCURRENCY` (Default `2`) anpassen — eigenständige
  Obergrenze für die Remote-Kategorie-Klassifizierung (unabhängig von `LANDMARK_API_CONCURRENCY`,
  da dieser Job auf einem größeren, ungefilterten Kandidatenpool läuft).
- Optional `CLOUD_VISION_REQUESTS_PER_MINUTE` anpassen (Spec
  [`0382`](../specs/features/0382-cloud-rate-limits-aussitzen.md), ADR
  [`0074`](../specs/decisions/0074-cloud-vision-schrittmacher-je-anbieter-und-wiederholung-nur-bei-429.md))
  — die **Anfragerate** an den Anbieter, für beide Cloud-Teilschritte gemeinsam. PhotoSort hält
  zwischen zwei Anfragen an denselben Anbieter mindestens `60 ÷ Wert` Sekunden Abstand, damit
  dessen Grenze gar nicht erst erreicht wird; wird sie trotzdem erreicht (HTTP `429`), wartet
  PhotoSort und stellt dieselbe Anfrage erneut, statt das Foto zu überspringen. Ein Lauf dauert
  dadurch länger und lässt dafür keine Fotos wegen der Drosselung ohne Ergebnis zurück. **`0`
  (Default) = Voreinstellung des eingestellten Anbieters**; die Variable darf nicht *leer* gesetzt
  werden (Zahlenfeld, ein leerer Wert ist ein Startfehler).

  | `LANDMARK_PROVIDER` | Voreinstellung (`0`) | entspricht |
  |---|---|---|
  | `anthropic` | 60 Anfragen/Minute | 1 Anfrage pro Sekunde |
  | `mistral` | 40 Anfragen/Minute | 1 Anfrage alle 1,5 Sekunden |

  **Die eigene tatsächliche Grenze steht nur im Konto beim Anbieter** (Anthropic: Console →
  Limits; Mistral: Admin-Panel → API → Limits). Mistral veröffentlicht seit dem Recherchestand
  2026-09-10 keine Zahlen je Tarif mehr; die Voreinstellung oben ist deshalb eine bewusst
  vorsichtige Setzung, keine belegte Grenze. **Höher** setzen, wenn die eigene Kontostufe mehr
  erlaubt — der Lauf wird dann schneller. **Niedriger**, wenn im Lauf-Protokoll trotz der
  Verteilung noch Wiederholungen wegen `429` auftauchen.

  Diese Grenze und die beiden `*_CONCURRENCY`-Werte darüber gelten **nebeneinander**: Letztere
  begrenzen die Zahl *gleichzeitig offener* Anfragen, `CLOUD_VISION_REQUESTS_PER_MINUTE` die
  *Rate*. Ein sehr kleiner Ratenwert zusammen mit einer erhöhten Nebenläufigkeit kann die
  Einreihung eines Anfrage-Blocks über die 15-Minuten-Schwelle des Fortschritts-Watchdogs heben —
  der Lauf gilt dann als hängend, obwohl er nur wartet. Für die Voreinstellungen ist das
  ausgeschlossen.

  **Woran man sieht, dass die Verteilung greift:** Das Lauf-Protokoll (`docker compose logs`)
  enthält je Cloud-Teilschritt höchstens eine Zusammenfassungszeile mit der summierten Wartezeit
  und je Wiederholung eine eigene Zeile — beides nur, wenn tatsächlich gewartet wurde. Eine
  ungewöhnlich lange Laufzeit ist damit dort erklärbar.

Danach die Einwilligung für das jeweilige Projekt einmalig über die Settings-Seite
(`/projects/:id/settings`) aktivieren.

## Eye: dritte Laufwahl, lokal auf dem Heimserver (optional)

Eye (Desert Ant Labs) ist das lokale Bildmodell, das Motivstärken, Dokumentausschluss,
Albumtauglichkeit und Feinlabels ohne Cloud-Anbieter liefert. Es ist als **dritter Weg neben
„Cloud" und „nur lokal"** wählbar, ersetzt keines der beiden Ergebnisse, sondern tritt daneben
(ADR [`0138`](../specs/decisions/0138-eye-als-dritte-grundlage-sidecar-schattentabellen.md)).
Die Lizenz ist für die private Nutzung zu zweit geklärt; Auflagen sind eine nicht abschaltbare
Lizenzmeldung mit Zählkennung, aber **ohne Bildinhalte**, und die sichtbare Namensnennung.

Eye läuft als **eigener Dienst `eye`** (Node, Port `8090`, kein veröffentlichter Port) im
Compose-Netz. Er steht hinter dem Compose-Profil `eye` — ein normales `docker compose up -d`
startet ihn nicht, und ohne ihn antwortet der Klassifizierungs-Auslöser für `mode=eye` mit `503`
(kein stiller Rückfall). Zwei Dinge gehören deshalb zusammen:

1. **Modellgewichte einmalig holen** (nicht im Repository, nicht im Image):

   ```bash
   docker compose --profile eye-setup run --rm eye-model
   ```

   Der Befehl prüft Revision, Commit-SHA und die beiden SHA256-Werte aus `eye/src/pins.json`
   und bricht bei Abweichung ab. Die Dateien liegen danach im Volume `eye_model`. Ein
   Modellwechsel ist ein neuer Pin im Baum, kein Schalter.

2. **Dienst starten und Laufwahl freischalten**:

   ```bash
   docker compose --profile eye up -d eye
   ```

   In `.env` zusätzlich:

   - `EYE_ENABLED=true` — schaltet die dritte Laufwahl in der Oberfläche frei. `false` (Default)
     blendet sie aus und lässt die API `mode=eye` mit `403` ablehnen.
   - `EYE_SERVICE_URL` — Vorgabe `http://eye:8090` (nur innerhalb des Compose-Netzes gültig).

**Health und Pins:** `GET /health` antwortet erst mit `200`, wenn beide Modelldateien gegen die
Pins geprüft und geladen sind. Ein Pin-Fehler heißt „Eye nicht verfügbar", nicht „Modell neu
laden". `DAL_APP_ID=photosort` steht fest im Image; `DAL_LICENSE_ENDPOINT` oder `HF_TOKEN` im
Environment brechen den Start ab. Die Install-ID liegt auf dem Volume `eye_home`, damit die
Zählkennung Neustarts übersteht.

**Bewusst nicht zugesichert:** Der Container erzwingt **keinen** Egress-Filter. Das SDK
kontaktiert ausschließlich `events.desertant.com` (Metadaten, keine Bilder); wer das hart
beschränken will, setzt es auf dem Host durch (eigene Bridge ohne Default-Route bzw.
Firewall-Regel, die nur diese Namensauflösung und TCP 443 zu dieser Adresse zulässt, während
`postgres`/`redis` aus dem Compose-Netz erreichbar bleiben). Die Durchsetzung ist
Betreiberpflicht (Spec 0606, S21). Eye v1.0.0 ist Beta.

**Vergleich mit anderen Verfahren:** Eye gegen Cloud oder lokal wird in der App unter
„Klassifizierung prüfen“ (Projektnavigation, `/projects/<id>/klassifizierung-pruefen`) geprüft.

**Rückbau:** Die Migration des Ausbaus stellt für jedes Foto mit Eye-Grundlage dessen lokales
Ergebnis wieder her (oder lässt es „noch nicht klassifiziert"), danach fallen Dienst, Profil,
Baum `eye/` und die beiden Variablen. Cloud-Ergebnisse, lokale Ergebnisse und Korrekturen bleiben
unangetastet.

## Ortsnamen für Event-Überschriften: der Ortsdatensatz

Ein Event ohne erkannte Sehenswürdigkeit heißt nach seinem Ort, sobald sich einer auflösen lässt
(Spec [`0434`](../specs/features/0434-ortsnamen-fuer-events.md), ADR
[`0102`](../specs/decisions/0102-ortsauskunft-je-zelle-projektgebunden-eventname-als-laufartefakt.md),
ADR [`0105`](../specs/decisions/0105-ortsnamen-aus-dem-lokalen-datensatz-als-auszug-auf-einem-volume.md)).
Die Auflösung entsteht **vollständig innerhalb des Systems**: aus einem lokal abgelegten Auszug des
GeoNames-Datensatzes. Es gibt keinen externen Ortsdienst und keinen Schalter, der einen aufmachen
könnte.

### Die Auszüge einmal je Volume erzeugen

```bash
docker compose exec backend python -m photosort.place_dataset
```

Das Kommando bezieht `allCountries.zip` (rund 400 MB), bildet daraus in **einem** Durchgang **zwei**
Auszüge, löscht das Archiv wieder und legt neben jeden Auszug seinen SHA256. Beide liegen auf dem
Volume `place_dataset` — im Backend-Dienst schreibbar, im Worker **nur lesend** —, gehören weder ins
Repository noch ins Docker-Image und messen gepackt zusammen rund 273 MB:

| Datei | wofür | Größe (gepackt) |
|---|---|---|
| `geonames-auszug.txt.gz` | Ortsnamen je Zelle (Events ohne erkannte Sehenswürdigkeit) | ~69 MB |
| `sehenswuerdigkeits-auszug.txt.gz` | Fundorte je Sehenswürdigkeitsname (Spec [`0529`](../specs/features/0529-sehenswuerdigkeitsname-ortsplausibel.md), ADR [`0123`](../specs/decisions/0123-der-sehenswuerdigkeitsname-wird-lokal-verortet-und-am-event-geprueft.md)) | ~204 MB |

Der zweite Auszug ist deshalb so viel größer, weil er neben dem Hauptnamen auch die
`alternatenames` jeder Zeile behält — ein Name wird dort **gesucht**, nicht ausgegeben, und ein
Treffer nur über einen Alternativnamen ist genauso gültig wie einer über den Hauptnamen.

Gelesen wird er **lokal und ohne externen Dienst**: Ein erkannter Sehenswürdigkeitsname benennt ein
Event nur noch, wenn ein Fundort seines Namens im Umkreis des Aufnahmeorts liegt (Spec
[`0529`](../specs/features/0529-sehenswuerdigkeitsname-ortsplausibel.md)). Jeder nachgeschlagene
Name wird projektgebunden in der Tabelle `landmark_place_lookups` abgelegt und in späteren Läufen
wiederverwendet, statt den Auszug erneut zu durchlaufen.

Der Pfad des **Ortsauszugs** steht in `PLACE_DATASET_PATH`; der Sehenswürdigkeitsauszug liegt als
**Geschwisterdatei daneben** und hat bewusst **keine** eigene Betriebseinstellung — zwei Pfade, die
auseinanderlaufen können, wären zwei Gelegenheiten, den falschen zu setzen. Für einen Sonderfall
beim Erzeugen nimmt das Kommando `--sehenswuerdigkeits-pfad <pfad>`.

**Es gibt bewusst kein Shellskript dafür:** Auf dem Server steht keine Shell zur Verfügung, nur
eine Oberfläche für Docker Compose und eine Container-Konsole. Eine zweite Fassung desselben
Ablaufs driftete, und die dort unbrauchbare wäre die schlechtere.

**Bis die Auszüge liegen, heißen Events wie bisher** nach Nummer und Zeitspanne. Das ist ein
arbeitsfähiger Zustand, kein Fehler — und die beiden Auszüge fallen **getrennt** aus, mit je eigenem
Grund-Token: „der Ortsauszug fehlt" ist von „der Sehenswürdigkeitsauszug fehlt" unterscheidbar.

- Fehlt der **Ortsauszug** oder weicht er von seinem Hash ab, wird **kein Auflöser gebaut**, es
  entsteht **kein Ersatzweg**, und jeder Lauf schreibt eine laute Zeile.
- Fehlt der **Sehenswürdigkeitsauszug** oder weicht er ab, ist die Ausfallrichtung **fail-closed**:
  der Lauf bleibt `SUCCESS`, aber kein Event trägt einen Sehenswürdigkeitsnamen, für den noch keine
  Auskunftszeile abgelegt ist — die Events heißen dann nach Ort bzw. Zeit. Ein Name, der sich nicht
  über den Aufnahmeort bestätigen lässt, entfällt, statt falsch angezeigt zu werden; liegt der
  Auszug wieder, schlägt der nächste Lauf die fehlenden Namen nach.

Der Pfad des Ortsauszugs lässt sich über `PLACE_DATASET_PATH` verlegen (Vorgabe: der Pfad auf dem
Volume); der Sehenswürdigkeitsauszug folgt ihm als Geschwisterdatei.

**Ein Neubezug geschieht auf Anlass, nicht nach Kalender** (ein falscher oder fehlender Name fällt
auf). Bereits abgelegte Orts- und Sehenswürdigkeitsauskünfte berührt ein neuerer Datensatz ohnehin
nicht rückwirkend — ein einmal nachgeschlagener Name wird nicht erneut gesucht.

**Geprüft wird jeder Auszug selbst**, also genau die Datei, die gelesen wird — vor jedem Gebrauch
gegen den beim Bezug gebildeten Hash, **jeder gegen seinen eigenen**. Ein Auszug ohne seine
Hash-Datei gilt als unbenutzbar, damit die beiden Dateien nicht unbemerkt auseinanderlaufen.
GeoNames erzeugt die Quelldatei nächtlich neu und veröffentlicht **keine Prüfsummen**; ein fest
eingetragener Hash wie bei den Modell-Assets (`model_assets.py`) ist deshalb nicht möglich. Der
**Erstbezug** bleibt damit ungeschützt — dort tragen allein HTTPS und das Vertrauen in GeoNames.

**Namensnennung:** GeoNames steht unter CC BY 4.0. Die Anwendung erfüllt die Pflicht sichtbar mit
einer Zeile am Fuß der Projektliste; sie ist nicht zu entfernen.

### Was der Datensatz hergibt, an einem echten Projekt messen

```bash
docker compose exec -T backend python -m photosort.place_probe --project-id <N>
```

Das Messkommando ist **rein lesend**: kein Lauf von ihm hinterlässt eine geänderte, gelöschte oder
neue Zeile. Es liest denselben Auszug, benutzt denselben Auflöser und dieselbe Vergabelogik wie ein
Kriterien-Lauf — es misst damit, was der Lauf tatsächlich täte, nicht eine Nachbildung davon. Ohne
`--ortsdatensatz <pfad>` gilt `PLACE_DATASET_PATH`.

Die Ausgabe ist Markdown auf stdout und trägt in der Vorgabe **nur Kennzahlen**: keine Koordinate,
keinen aufgelösten Ortsnamen und keinen OpenCloud-Pfad. Damit sind die Zahlen als Ganzes
weitergebbar, ohne jede Zeile einzeln prüfen zu müssen. Aufgelöste Namen hängt `--namen` an —
dieser Abschnitt gehört dann **nicht** in eine Weitergabe der Zahlen: ein Ortsname *ist* die
Ortsangabe, ihn wegzugeben ist dasselbe wie die Zelle wegzugeben.

Fehlt der Auszug oder weicht er von seinem Hash ab, sagt die Ausgabe das ausdrücklich („NICHT
GEMESSEN"), statt eine leere Spalte zu zeigen, die als schlechtes Messergebnis gelesen würde.

**Zu messen ist an einem Reiseprojekt**, nicht am Alltagsbestand: Die Zellen des Wohnorts tragen
zur Messung nichts bei.

### Wie die Event-Bildung heute gliedert, an einem echten Projekt messen

```bash
docker compose exec -T backend python -m photosort.event_probe --project-id <N>
```

Auch dieses Messkommando ist **rein lesend**: kein Lauf von ihm hinterlässt eine geänderte,
gelöschte oder neue Zeile. Gemessen wird der letzte erfolgreiche Kriterien-Lauf eines Projekts, und
zwar mit den Mitteln des Laufs — dieselbe Kandidatenmenge, derselbe Durchlauf, derselbe Auflöser.
Ohne `--ortsdatensatz <pfad>` gilt `PLACE_DATASET_PATH`.

Die Ausgabe ist Markdown auf stdout und trägt **nur Kennzahlen und die Projekt-Id**: keine
Koordinate, keinen Orts- oder Sehenswürdigkeitsnamen, keinen OpenCloud-Pfad, keinen Projektnamen
und keinen Zeitstempel. Einen Schalter, der Namen anhängt, gibt es hier bewusst nicht. Zeiten und
Entfernungen stehen ausschließlich in festen Klassen, Eventdauern als Dauer statt als Anfang oder
Ende — damit sind die Zahlen als Ganzes weitergebbar, ohne jede Zeile einzeln prüfen zu müssen.

Ausgewiesen werden die Verteilung der Events nach Fotozahl (Block A), die Trennursachen je Grenze
(Block B) und die Ortszuordnung je Mechanismus getrennt (Block C). Fehlt der Ortsauszug oder weicht
er von seinem Hash ab, sagt Block C das ausdrücklich („NICHT GEMESSEN"), statt eine Null zu zeigen,
die als gutes Messergebnis gelesen würde.

Block A trägt zusätzlich den **Album-Richtwert** des Projekts und die Eventzahl gegen ihn. Der
Richtwert kommt aus derselben Stelle, aus der ihn auch die Albumauswahl nimmt
(`selection.py::effective_target`), und rechnet auf jedem Foto des Projekts; fällt diese Menge mit
der gemessenen Kandidatenmenge auseinander, sagt der Bericht es. Der Block schreibt als Satz aus,
was daraus folgt: Sind es mindestens so viele Events wie Plätze, vergibt „Abdeckung zuerst" jeden
Platz, bevor die Gewichtung nach Größe überhaupt beginnt — jedes Event bekommt dann genau einen,
und die Gewichtung bleibt wirkungslos.

Block B trägt zusätzlich die **Gegenanzeige** des Zusammenlegens: wie viele Grenzen die dritte
Stufe der Event-Bildung wieder aufgelöst hat und wie viele Fotos dadurch ihr Event gewechselt
haben. Beides gehört zur Beurteilung dazu — der Anteil der Ein-Bild-Cluster und die Eventzahl
würden von einer zu aggressiven Verschmelzung *besser* aussehen.

Mit `--motiv` misst dasselbe Kommando stattdessen, wie empfindlich die Gliederung auf den
Motivwechsel reagiert (Block E):

```bash
docker compose exec -T backend python -m photosort.event_probe --project-id <N> --motiv
```

Dieselbe Kandidatenmenge wird dafür unter mehreren Kombinationen aus der Zahl der bestätigenden
Fotos und der Motivstärke-Grenze durchgerechnet; je Kombination stehen Eventzahl, Anteil der
Ein-Bild-Cluster, Zahl der Grenzen mit `motivwechsel` als alleiniger Ursache sowie — als
Gegenanzeige gegen zu grobes Zusammenfassen — größtes Event und längste Dauer. **Beide Konstanten
bleiben dabei unverändert:** Der Modus rechnet nur variiert durch und ist wie die Blöcke A–C rein
lesend. Den Ortsauszug fragt er gar nicht.

Neben dem Betriebswert trägt die Tabelle eine zweite Bezugszeile, beschriftet mit **`aus`**: den
Motivwechsel ganz ohne Wirkung. Sie entsteht über ein Bestätigungsfenster, das größer ist als die
Zahl der Kandidatenfotos und deshalb nie bestätigt werden kann — **einen Abschalter im
Produktivcode gibt es dafür nicht und soll es nicht geben.** Die Zeile zeigt, wie die Gliederung
ohne den Motivwechsel aussähe; aus keiner Rasterzeile ließe sich das erschließen.

Mit `--riegel` weist dasselbe Kommando stattdessen aus, woran eine Zusammenlegung scheitert
(Block F):

```bash
docker compose exec -T backend python -m photosort.event_probe --project-id <N> --riegel
```

Je zu kleinem Segment, das die dritte Stufe **nicht** zuschlagen konnte, stehen die Gründe an
seinen Kanten — `unantastbar`, `zeitluecke`, `dauer`, `ausdehnung` oder `kein_nachbar`. Ein Segment
hat so viele Kanten, wie es Nachbarn hat, und an einer Kante dürfen **mehrere** Gründe gleichzeitig
stehen; ausgewiesen werden alle. `kein_nachbar` greift nur, wenn es überhaupt keinen Nachbarn gibt.

Gezählt wird zweifach wie in Block B: „an einer Kante beteiligt" und „an allen Kanten der Grund".
**Nur die zweite Spalte ist handlungsleitend** — sie zählt die Segmente, an deren *jeder* Kante
dieser Grund stand und sonst keiner; allein dort löst seine Behebung die Zusammenlegung aus. Steht
daneben ein zweiter Grund, bleibt die Kante auch ohne diesen gesperrt.

Der Modus rechnet dieselbe Gliederung wie die Blöcke A und B, beobachtet dabei nur — an Riegeln,
Schwellen und Gliederung ändert er nichts — und fragt den Ortsauszug so wenig wie `--motiv`.

Mit `--kohaerenz` misst dasselbe Kommando stattdessen, ob die größten Events jeweils einem Anlass
entsprechen:

```bash
docker compose exec -T backend python -m photosort.event_probe --project-id <N> --kohaerenz
```

Der Bericht stellt **zwei Gliederungen nebeneinander**: den Betriebswert und den Motivwechsel
`aus`. Je Gliederung stehen höchstens die acht größten Events nach Fotozahl mit **fünf Anzahlen** —
Fotozahl, davon mit gemessener Koordinate, Dauer, Zahl der verschiedenen Ortszellen und Zahl der
verschiedenen getragenen Motive —, darüber die Verteilung der Zell- und Motivzahlen über *alle*
Events.

**Nur Anzahlen, keine Zelle und kein Name:** Die Aussage entsteht aus den Zahlen selbst. Ein Event
über fünf Stunden mit *zwei* Ortszellen ist ein Ausflug, eines mit *sechs* sind mehrere
verschmolzene Anlässe. Die Tabelle ist bewusst ein **Ausschnitt** und sagt das auch — eine Zeile je
Event wäre über die Zellzahlen eine Bewegungsspur. Sortiert wird nach den gemessenen Werten, nie
nach der Position im Lauf; eine Position oder Kennung des Events steht nirgends.

**Diese Lesart gilt nur, soweit die Fotos des Events gemessen sind.** In die Ortszellen gehen
ausschließlich Fotos mit eigener Koordinate ein — ein übernommener Ort speist sie nie. Liegt die
Spalte „davon gemessen" weit unter der Fotozahl, ist eine kleine Zellzahl keine Aussage über den
Anlass, sondern eine Lücke in der Messung, und sie sieht genauso aus wie ein Befund. Wie groß der
Anteil insgesamt ist, steht in Block C1 des Hauptberichts.

Die zweite Gliederung entsteht über dasselbe unerreichbare Bestätigungsfenster wie die Zeile `aus`
bei `--motiv` — **einen Abschalter im Produktivcode gibt es dafür nicht.** Wie `--motiv` und
`--riegel` rechnet der Modus nur, ändert an Gliederung und Schwellen nichts und fragt den
Ortsauszug gar nicht.

`--motiv`, `--riegel` und `--kohaerenz` schließen einander paarweise aus; zwei davon zusammen
brechen mit einer Meldung ab.

### Wie die Duplikaterkennung gruppiert, an einem echten Projekt messen

```bash
docker compose exec -T backend python -m photosort.duplicate_probe --project-id <N>
```

Das Messkommando ist **rein lesend** und liest den letzten erfolgreichen Scoring-Lauf eines
Projekts. Es rechnet drei Läufe über **dieselbe** Teilmenge: die abgelöste transitive Gruppierung
über dHash-Abstand `<= 6`, die heutige dreistufige Gruppierung und einen Gegenlauf, der die
Herkunft der Aufnahmezeit ignoriert. Der Gegenlauf zeigt, wie viele Gruppen entstünden, wenn eine
aus dem Dateidatum abgeleitete Zeit wie eine Messung behandelt würde.

Die Ausgabe ist Markdown auf stdout und trägt **nur Projekt-Id, Lauf-Id, Anzahlen,
Größenverteilungen und Zeitspannen als Dauer** — keinen Pfad, keinen Dateinamen, keinen
Projektnamen und keinen Einzelzeitpunkt; damit sind die Zahlen als Ganzes weitergebbar. Fehlt für
ein Foto die lokale `display`-Variante oder ist sie nicht dekodierbar, zählt es als
„übersprungen" und wird aus **allen** Läufen entfernt, nie als Null gewertet. Liegt für kein Foto
eine lesbare Variante vor, sagt der Bericht ausdrücklich „NICHT GEMESSEN".

## Personen erkennen (lokal)

Die beiden Nutzer werden ausschließlich auf dem eigenen Server erkannt (Spec 0292, ADR
[`0126`](../specs/decisions/0126-personen-lokal-erkennen-global-festlegen-korrektur-getrennt.md)),
mit YuNet und SFace über das ohnehin installierte OpenCV — kein API-Key, keine Einwilligung,
kein Netzwerkaufruf zur Laufzeit. Die beiden Modelldateien stehen im Manifest und kommen mit dem
Image-Build bzw. mit `python scripts/fetch_model_assets.py` (siehe oben).

Eine Person entsteht in der Detailansicht eines Fotos: Gesicht wählen, Namen geben; weitere Fotos
mit ihr machen die Erkennung verlässlicher. Namen erscheinen auf den Fotos eines Projekts mit dem
nächsten Klassifizierungslauf (Teilschritt „Personen-Erkennung"), auch in bestehenden Projekten.

### Die Erkennung im laufenden Betrieb prüfen

Abgenommen wird an einem echten Projekt, gerade mit Verwandten und Kindern: nach einem
Klassifizierungslauf je Person die Filteransicht des Bildbestands durchsehen und jeden falschen
Namen am Foto entfernen, übersehene Fotos gern ergänzen. Musste kein erkannter Name entfernt werden,
ist die Prüfung bestanden. Sonst werden die festen Schwellen in `person_matching.py` verschärft,
der Lauf wiederholt und erneut geprüft. Danach zählt:

```bash
docker compose exec -T backend python -m photosort.person_probe --project-id <N>
```

Das Messkommando ist **rein lesend**, braucht kein Modell und liest nur die gespeicherten
Erkennungen und Korrekturen. Die Ausgabe ist Markdown auf stdout und trägt **nur Anzahlen**, die
Personen als „Person 1/2" — keinen Pfad, keinen Namen, keine Zeile je Foto; so ist sie als Ganzes
weitergebbar. Je Person stehen dort: erkannt, davon von Hand entfernt (falsch), von Hand ergänzt
(übersehen), entfernt und nicht mehr erkannt, und die Erkennungsquote als **Obergrenze** —
übersehene Fotos, die niemand ergänzt hat, fehlen im Nenner, die wahre Quote ist höchstens so hoch.

## Lokal ausprobieren ohne echten OpenCloud-Server

Für einen ersten Eindruck (Ordner-Browsing, Foto-Scan, automatische Bewertung) braucht es keinen
echten OpenCloud-Server und keine echten Zugangsdaten — ein optionales Compose-Overlay startet
zusätzlich einen echten [OpenCloud](https://opencloud.eu)-Single-Container
(`opencloudeu/opencloud-rolling`) mit fertigen Demo-Nutzern und befüllt ihn mit ein paar
mitgelieferten Beispielfotos (siehe [`specs/features/0009-local-opencloud-demo-stack.md`](../specs/features/0009-local-opencloud-demo-stack.md),
[`specs/decisions/0009-local-opencloud-demo-stack.md`](../specs/decisions/0009-local-opencloud-demo-stack.md)).
Reine Entwicklungs-/Ausprobier-Infrastruktur — kein selbstgebauter Mock, sondern derselbe
Server/Codepfad (Graph-API + WebDAV) wie im echten Betrieb, nur mit `OPENCLOUD_*`-Werten, die auf
den lokalen Container statt auf eine echte Instanz zeigen.

**Nur lokal starten:** Der Demo-Container ist bewusst schwach abgesichert (Basic-Auth mit
öffentlich bekannten Demo-Zugangsdaten, kein TLS) — niemals auf einem gemeinsam genutzten oder
öffentlich erreichbaren Host verwenden.

```bash
cp .env.demo.example .env
docker compose -f docker-compose.yml -f docker-compose.demo.yml up --build -d
docker compose -f docker-compose.yml -f docker-compose.demo.yml --profile seed run --rm seed
```

- Der erste Befehl startet den kompletten Stack (Postgres, Redis, Backend, Worker, Frontend) plus
  den `opencloud-demo`-Container, dessen Port explizit auf `127.0.0.1` gebunden ist.
- Der zweite Befehl seedet den Demo-Space mit Beispielfotos: `scripts/seed-opencloud-demo.py`
  wartet aktiv, bis der Container bereit ist, legt einen Ordner an und lädt die Fotos per WebDAV
  hoch — idempotent, ein erneuter Lauf erzeugt keine Duplikate. Läuft als eigener, einmaliger
  Compose-Service im selben Docker-Netzwerk wie `opencloud-demo` (siehe
  [`specs/decisions/0010-demo-seed-script-as-compose-service.md`](../specs/decisions/0010-demo-seed-script-as-compose-service.md)),
  braucht also kein lokales Python.
- Danach: Frontend unter http://localhost:8080 öffnen, mit den `AUTH_SEED_USER1_*`-Werten aus
  `.env.demo.example` einloggen (Standard: `demo`/`demo-password-1`), ein Projekt gegen den
  Demo-Space anlegen und Scan/Bewertung ausprobieren — ohne Codeänderung, nur die andere `.env`.

## Prüfstack und browsergestützte Oberflächenprüfung (`e2e/`)

Ein zweites, kleineres Overlay startet den **Prüfstack**: `postgres`, `redis`, `backend`,
`frontend` — bewusst **ohne** OpenCloud und **ohne** Worker. Alle Zustände kommen aus einem
deterministischen Seeder, der Datenbank und Thumbnail-Cache direkt füllt; die Fotos sind
synthetisch erzeugt. Gegen diesen Stack laufen die Playwright-Prüfungen aus `e2e/` — lokal
dieselben wie im blockierenden CI-Job `e2e`. Fachliche Grundlage:
[`specs/features/0174-browser-zugang-fuer-claude.md`](../specs/features/0174-browser-zugang-fuer-claude.md)
und [`specs/decisions/0058-browsergestuetzte-oberflaechenpruefung.md`](../specs/decisions/0058-browsergestuetzte-oberflaechenpruefung.md).

**Agenten** rufen die Befehle dieses Abschnitts ausschließlich über `scripts/docker-lokal.sh` im
eigenen Arbeitsbaum auf (Skill `docker-lokal`); dort heißt das Projekt `photosort-wt-<slug>`,
Ablage und Caches liegen unter `.docker-lokal/`, aufgeräumt wird mit
`scripts/docker-lokal.sh aufraeumen`.

**Nur lokal starten:** Die Zugangsdaten in `docker-compose.e2e.yml` stehen im Klartext in einem
öffentlichen Repository. Genau deshalb ist jede veröffentlichte Portbindung dieses Overlays auf
`127.0.0.1` gebunden — ein CI-Schritt prüft das bei jedem Lauf nach.

```bash
docker compose -f docker-compose.yml -f docker-compose.e2e.yml up --build -d
docker compose -f docker-compose.yml -f docker-compose.e2e.yml exec -T \
  -e PHOTOSORT_DEMO_STATE_CONFIRM=yes-wipe-and-seed-demo-data \
  backend python -m photosort.demo_state
```

Der Seeder legt sieben Projekte mit dem Präfix `Demo — ` an (leer / große Sammlung / bewertet /
Fehlerzustand / Duplikate / langer Ausschuss / Vorgänge) und ist zielzustands-idempotent: er löscht seine
eigenen Projekte und legt sie neu an. Dazu kommen zwei frei erfundene Personen mit synthetischen
Referenzen (Spec 0292), eine davon
mit einem Namen von 40 Zeichen; im bewerteten Projekt sind Fotos erkannt, von Hand zugeordnet und
von Hand entfernt, und es trägt eine abgeschlossene Klassifizierungsprüfung (Eye gegen Cloud) mit
teils beurteilten Fällen. Personen und Prüfung entstehen nur, wenn ein Konto existiert, und beim
Neuaufbau entfernt er ausschließlich die Personen mit den Demo-Namen. Er **bricht ab**, wenn die
Freigabe-Variable
fehlt, die Datenbank irgendein Projekt ohne diesen Präfix enthält oder eine echte OpenCloud-Adresse
konfiguriert ist — die drei Bedingungen werden vollständig vor dem ersten Schreibzugriff
ausgewertet. Belegt eine fremde Person einen der beiden Plätze, bricht er ebenfalls ab, ohne etwas
festzuschreiben. Anmelden danach mit `e2e-daniel` / `e2e-only-password-1` (aus dem Overlay, kein
Geheimnis).

Prüfungen und Ad-hoc-Blick:

```bash
cd e2e
npm ci                             # nur beim ersten Mal
npx playwright install chromium    # nur beim ersten Mal, siehe Hinweis unten
npm test                           # der vollständige Prüfsatz
npm run shot -- /projects/2/photos # eine beliebige Route abfotografieren (beide Viewports)
npm run drive -- scratch/mein-skript.ts   # eine freie Interaktionsfolge
```

Ausgaben (PNG plus Protokoll mit Konsolenmeldungen, Seitenfehlern und Netzwerkaufrufen ab Status
400) landen unter `e2e/artifacts/`, Wegwerf-Skripte unter `e2e/scratch/`, der gespeicherte
Anmeldezustand unter `e2e/.auth/` — alle drei sind gitignoriert. Unter `e2e/` darf nie eine
Bilddatei versioniert werden; auch das prüft CI.

- **`npx playwright install --with-deps` ist für den lokalen Rechner nicht vorgesehen** (nur im
  CI-Container): Es installiert als root per `apt-get` eine aus dem npm-Paket stammende
  Paketliste und greift auf Fedora ohnehin nicht. Fehlt eine Systembibliothek, wird sie einzeln
  nachinstalliert.
- **Node ≥ 22.18** ist Voraussetzung: die Werkzeuge unter `e2e/bin/` laufen ohne Build-Schritt
  direkt in Node (TypeScript-Type-Stripping).
- Läuft bereits ein anderer PhotoSort-Stack auf 8080, braucht der Prüfstack ein eigenes
  Port-Overlay für `frontend` (`ports: !override`, auf `127.0.0.1`); die Werkzeuge nehmen den
  abweichenden Ort dann über `PHOTOSORT_E2E_BASE_URL=http://localhost:<port>` entgegen (nur
  `localhost`/`127.0.0.1` sind zulässig). Die API zieht über `/api` auf demselben Port mit.

Aufräumen:

```bash
docker compose -f docker-compose.yml -f docker-compose.e2e.yml down -v
rm -rf e2e/.auth
```
