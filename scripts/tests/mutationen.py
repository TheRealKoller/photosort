"""Die Mutationsliste: je tragender Invariante ein herbeigefuehrter Verstoss.

Ein Waechter ohne Mutation fuer eine seiner Invarianten ist nicht belegt - er koennte
bedingungslos gruen sein. Diese Datei ist der einzige Ort, an dem ein Verstoss gegen eine
Invariante beschrieben steht; die Pruefung selbst wendet die Eintraege an, statt Negativtests zu
pflegen.

Zwei Listen, zwei Aussagen:

- `MUTATIONEN` bricht genau eine Invariante und muss einen Befund mit genau dieser Kennung
  erzeugen.
- `UMFORMIERUNGEN` schreibt denselben Inhalt anders - anderer Wortlaut, andere Form, dieselbe
  Aussage - und muss gruen bleiben. Das ist die Gegenprobe gegen einen Waechter, der nur seinen
  eigenen Wortlaut wiedererkennt.

Jeder Eintrag nennt `datei`, `alt` und `neu`; `alt` muss im Bestand genau einmal vorkommen, sonst
ist der Eintrag unanwendbar und die Pruefung scheitert laut.
"""

from __future__ import annotations

from dataclasses import dataclass

OPERATIONEN = ".claude/skills/github-access/operationen"
ISSUE_ANLEGEN = f"{OPERATIONEN}/issue-anlegen.md"
ISSUE_LESEN = f"{OPERATIONEN}/issue-lesen.md"
ISSUE_LISTE_LESEN = f"{OPERATIONEN}/issue-liste-lesen.md"
ISSUE_KOMMENTIEREN = f"{OPERATIONEN}/issue-kommentieren.md"
ISSUE_VERWERFEN = f"{OPERATIONEN}/issue-verwerfen.md"
PR_PRUEFSTAND_ABWARTEN = f"{OPERATIONEN}/pr-pruefstand-abwarten.md"
PR_PRUEFSTAND_LESEN = f"{OPERATIONEN}/pr-pruefstand-lesen.md"
PR_REVIEWBEFUNDE = f"{OPERATIONEN}/pr-reviewbefunde-lesen.md"
PR_SCANBEFUNDE = f"{OPERATIONEN}/pr-scanbefunde-lesen.md"
PR_REVIEWSTAND = f"{OPERATIONEN}/pr-reviewstand-lesen.md"
BOARD_AUFNAHME = f"{OPERATIONEN}/board-aufnahme.md"
BOARD_STATUS_SETZEN = f"{OPERATIONEN}/board-status-setzen.md"
KATALOG_UEBERSICHT = ".claude/skills/github-access/SKILL.md"
REFINEMENT = ".claude/skills/refinement/SKILL.md"
SKILLER = ".claude/skills/skiller/SKILL.md"

CI = ".github/workflows/ci.yml"
CI_PYTEST_BEFEHL = (
    "pytest -n auto --cov=photosort --cov-report= "
    "--splits ${{ strategy.job-total }} --group ${{ matrix.shard }} "
    "--splitting-algorithm=least_duration"
)
CI_TEST_SCHRITT = (
    "      - name: Test (pytest, Shard ${{ matrix.shard }} von ${{ strategy.job-total }})\n"
    "        env:\n"
    "          COVERAGE_FILE: .coverage.shard-${{ matrix.shard }}\n"
    f"        run: {CI_PYTEST_BEFEHL}"
)
CI_GATE_BEFEHL = (
    "python -m coverage combine && python -m coverage report --show-missing --fail-under=80"
)
DOCKERIGNORE = "backend/.dockerignore"
DOCKERFILE = "backend/Dockerfile"
DEVELOPER = ".claude/agents/developer.md"
SHIP_FEATURE = ".claude/skills/ship-feature/SKILL.md"
SHIP_ENTWURF = ".claude/skills/ship-entwurf/SKILL.md"
COPILOT_ERGEBNISZEILE = (
    "**Ergebnis:** <liegt vor | nicht angekommen | angekommen, kein Review bis Wartezeitende | "
    "Stand nicht feststellbar | übersprungen>"
)

TYPES_TS = "frontend/src/api/types.ts"
SCHEMA_DTS = "frontend/src/api/generated/schema.d.ts"
PACKAGE_JSON = "frontend/package.json"
MOTIFS_TS = "frontend/src/api/motifs.ts"


@dataclass(frozen=True)
class Mutation:
    """Ein herbeigefuehrter Verstoss: eine Ersetzung und die Invariante, die er brechen muss."""

    name: str
    waechter: str
    datei: str
    alt: str
    neu: str
    invariante: str


@dataclass(frozen=True)
class Umformulierung:
    """Derselbe Inhalt in anderer Form - die Ersetzungen zusammen muessen gruen bleiben."""

    name: str
    waechter: str
    aenderungen: tuple[tuple[str, str, str], ...]


MUTATIONEN: tuple[Mutation, ...] = (
    Mutation(
        name="neue-operation-definiert",
        waechter="katalog",
        datei=ISSUE_VERWERFEN,
        alt="## `issue-verwerfen` — Issue ohne Umsetzung schließen",
        neu=(
            "## `issue-verwerfen` — Issue ohne Umsetzung schließen\n"
            "\n"
            "## `issue-archivieren` — ein Issue archivieren"
        ),
        invariante="katalog-geschlossen",
    ),
    Mutation(
        name="uebersicht-zeile-zeigt-auf-fremde-datei",
        waechter="katalog",
        datei=KATALOG_UEBERSICHT,
        alt=(
            "| `issue-anlegen` | ein Story-Issue anlegen | "
            "[`operationen/issue-anlegen.md`](operationen/issue-anlegen.md) |"
        ),
        neu=(
            "| `issue-anlegen` | ein Story-Issue anlegen | "
            "[`operationen/issue-lesen.md`](operationen/issue-lesen.md) |"
        ),
        invariante="uebersicht-vollstaendig",
    ),
    Mutation(
        name="weg-ausserhalb-des-vokabulars",
        waechter="katalog",
        datei=ISSUE_ANLEGEN,
        alt="## `issue-anlegen` — ein Story-Issue anlegen\n\n**Wege:** `mcp`, `gh`",
        neu="## `issue-anlegen` — ein Story-Issue anlegen\n\n**Wege:** `mcp`, `ssh`",
        invariante="wege-geschlossen",
    ),
    Mutation(
        name="weg-ohne-beleg",
        waechter="katalog",
        datei=PR_PRUEFSTAND_LESEN,
        alt="## `pr-pruefstand-lesen` — den Stand der Checks einmal lesen\n\n**Wege:** `gh`",
        neu="## `pr-pruefstand-lesen` — den Stand der Checks einmal lesen\n\n**Wege:** `mcp`, `gh`",
        invariante="wege-belegt",
    ),
    Mutation(
        name="board-weg-mit-mcp",
        waechter="katalog",
        datei=BOARD_AUFNAHME,
        alt="## `board-aufnahme` — ein Issue ins Projekt aufnehmen\n\n**Wege:** `gh`",
        neu="## `board-aufnahme` — ein Issue ins Projekt aufnehmen\n\n**Wege:** `gh`, `mcp`",
        invariante="wege-board",
    ),
    Mutation(
        name="ziel-nicht-als-literal",
        waechter="katalog",
        datei=ISSUE_VERWERFEN,
        alt="## `issue-verwerfen` — Issue ohne Umsetzung schließen",
        neu=(
            "## `issue-verwerfen` — Issue ohne Umsetzung schließen\n"
            "\n"
            "## `issue-archivieren` — ein Issue archivieren\n"
            "\n"
            "**Wege:** `mcp`, `gh`\n"
            "**Ziel (auf jedem Weg als Literal):** `owner` = `TheRealKoller`, `repo` = `fotos`"
        ),
        invariante="ziel-literal",
    ),
    Mutation(
        name="feld-zuviel-in-der-grenze",
        waechter="katalog",
        datei=ISSUE_LISTE_LESEN,
        alt="**Auswertungsgrenze:** `number`, `labels`, `state`, `author` — und nichts sonst.",
        neu=(
            "**Auswertungsgrenze:** `number`, `labels`, `state`, `author`, `title` — und nichts "
            "sonst."
        ),
        invariante="lesende-grenze",
    ),
    Mutation(
        name="zitat-ohne-abschnitt",
        waechter="katalog",
        datei=REFINEMENT,
        alt="Abschnitt „Ein Fehlschlag bleibt sichtbar",
        neu="Abschnitt „Ein Fehlschlag bleibt bestehen",
        invariante="verweis-abschnitt",
    ),
    Mutation(
        name="unbekannte-operations-id",
        waechter="katalog",
        datei=REFINEMENT,
        alt="(`board-prioritaet-setzen`, `board-status-setzen`)",
        neu="(`board-prioritaet-setzen`, `board-status-setze`)",
        invariante="id-verwendung",
    ),
    Mutation(
        name="gh-ausserhalb-des-katalogs",
        waechter="katalog",
        datei=SKILLER,
        alt="# Skiller — schneller Skill-Ersteller",
        neu=(
            "# Skiller — schneller Skill-Ersteller\n\ngh issue list --repo TheRealKoller/photosort"
        ),
        invariante="zugriff-nur-im-katalog",
    ),
    Mutation(
        name="messbegriff-im-anweisungsraum",
        waechter="katalog",
        datei=SKILLER,
        alt="# Skiller — schneller Skill-Ersteller",
        neu="# Skiller — schneller Skill-Ersteller\n\nEin Lauf erbt `GH_TOKEN`.",
        invariante="messbegriffe",
    ),
    Mutation(
        name="erlaubnisstufe-anders-als-entschieden",
        waechter="katalog",
        datei=DEVELOPER,
        alt="**GitHub-Erlaubnisstufe:** keins",
        neu="**GitHub-Erlaubnisstufe:** lesend",
        invariante="erlaubnisstufe",
    ),
    Mutation(
        name="kommentarfeld-in-der-grenze",
        waechter="katalog",
        datei=ISSUE_LESEN,
        alt="**Auswertungsgrenze:** `body`, `title`, `labels`, `state`, `author` — und nichts sonst.",
        neu=(
            "**Auswertungsgrenze:** `body`, `title`, `labels`, `state`, `author`, `comments` — "
            "und nichts sonst."
        ),
        invariante="kommentar-pfad",
    ),
    Mutation(
        name="reviewbefund-ohne-kurztext",
        waechter="katalog",
        datei=PR_REVIEWBEFUNDE,
        alt="`url`, `author`, `bodyText`,",
        neu="`url`, `author`,",
        invariante="lesende-grenze",
    ),
    Mutation(
        name="scanbefund-ohne-herkunft",
        waechter="katalog",
        datei=PR_SCANBEFUNDE,
        alt="`state`, `tool`, `rule.description`,",
        neu="`state`, `rule.description`,",
        invariante="lesende-grenze",
    ),
    Mutation(
        name="scanbefund-liest-kommentarpfad",
        waechter="katalog",
        datei=PR_SCANBEFUNDE,
        alt="**Diese Operation trägt keine Nachhol-Zeile**",
        neu=(
            "**Diese Operation trägt keine Nachhol-Zeile**\n"
            "\n"
            "Nachzulesen wäre das über `repos/TheRealKoller/photosort/pulls/<MMM>/comments`."
        ),
        invariante="kommentar-pfad",
    ),
    Mutation(
        name="graphql-kommentar-im-issue-lesen",
        waechter="katalog",
        datei=ISSUE_LESEN,
        alt=(
            "**Auswertungsgrenze:** `body`, `title`, `labels`, `state`, `author` — und nichts "
            "sonst."
        ),
        neu=(
            "**Auswertungsgrenze:** `body`, `title`, `labels`, `state`, `author` — und nichts "
            "sonst.\n"
            "\n"
            "Geholt wird zusätzlich der Knoten `comments(first: 100)` am Issue."
        ),
        invariante="graphql-kommentarabruf",
    ),
    Mutation(
        name="coverage-schwelle-gesenkt",
        waechter="ci",
        datei=CI,
        alt=CI_GATE_BEFEHL,
        neu=(
            "python -m coverage combine && python -m coverage report --show-missing --fail-under=70"
        ),
        invariante="coverage-schwelle",
    ),
    Mutation(
        name="schwelle-am-shard",
        waechter="ci",
        datei=CI,
        alt=f"        run: {CI_PYTEST_BEFEHL}",
        neu=f"        run: {CI_PYTEST_BEFEHL} --cov-fail-under=80",
        invariante="coverage-schwelle",
    ),
    Mutation(
        name="aggregator-ohne-always",
        waechter="ci",
        datei=CI,
        alt="  backend:\n    needs: [backend-test]\n    if: always()\n",
        neu="  backend:\n    needs: [backend-test]\n",
        invariante="coverage-schwelle",
    ),
    Mutation(
        name="shard-nicht-in-needs",
        waechter="ci",
        datei=CI,
        alt="  backend:\n    needs: [backend-test]\n",
        neu="  backend:\n    needs: []\n",
        invariante="coverage-schwelle",
    ),
    Mutation(
        name="splits-fest",
        waechter="ci",
        datei=CI,
        alt="--splits ${{ strategy.job-total }}",
        neu="--splits 8",
        invariante="testmenge-vollstaendig",
    ),
    Mutation(
        name="matrix-luecke",
        waechter="ci",
        datei=CI,
        alt="        shard: [1, 2, 3, 4, 5, 6, 7, 8]",
        neu="        shard: [1, 2, 3, 5, 6, 7, 8]",
        invariante="testmenge-vollstaendig",
    ),
    Mutation(
        name="auswahl-per-k",
        waechter="ci",
        datei=CI,
        alt="--splitting-algorithm=least_duration",
        neu='--splitting-algorithm=least_duration -k "not slow"',
        invariante="testmenge-vollstaendig",
    ),
    Mutation(
        name="playwright-shard-fest",
        waechter="ci",
        datei=CI,
        alt="--shard=${{ matrix.shard }}/${{ strategy.job-total }}",
        neu="--shard=1/1",
        invariante="testmenge-vollstaendig",
    ),
    Mutation(
        name="required-kontext-umbenannt",
        waechter="ci",
        datei=CI,
        alt="  backend:\n",
        neu="  backend-ci:\n",
        invariante="required-kontext-stabil",
    ),
    Mutation(
        name="cache-schreibpfad-ohne-fork",
        waechter="ci",
        datei=CI,
        alt="      - name: Image-Cache-Schreibpfad bestimmen\n        run: |\n",
        neu=(
            "      - name: Image-Cache-Schreibpfad bestimmen\n"
            "        with:\n"
            "          cache_to: type=gha\n"
            "        run: |\n"
        ),
        invariante="cache-und-artefakte",
    ),
    Mutation(
        name="cache-schreibliteral-am-build",
        waechter="ci",
        datei=CI,
        alt=(
            "          set: |\n"
            "            *.cache-from=type=gha,scope=photosort-images\n"
            "            ${{ env.CACHE_BAKE_SCHREIBEN }}\n"
        ),
        neu=(
            "          set: |\n"
            "            *.cache-from=type=gha,scope=photosort-images\n"
            "            *.cache-to=type=gha,scope=photosort-images,mode=min\n"
            "            ${{ env.CACHE_BAKE_SCHREIBEN }}\n"
        ),
        invariante="cache-und-artefakte",
    ),
    Mutation(
        name="download-mit-run-id",
        waechter="ci",
        datei=CI,
        alt="          pattern: coverage-shard-*\n",
        neu="          run-id: 123\n          pattern: coverage-shard-*\n",
        invariante="cache-und-artefakte",
    ),
    Mutation(
        name="modell-asset-im-kontext",
        waechter="ci",
        datei=DOCKERIGNORE,
        alt="src/photosort/assets/label_embedder.onnx\n",
        neu="# src/photosort/assets/label_embedder.onnx\n",
        invariante="modell-assets-geprueft",
    ),
    Mutation(
        name="download-nach-dem-projekt-install",
        waechter="ci",
        datei=DOCKERFILE,
        alt="RUN pip install --no-cache-dir --no-deps .\n",
        neu=(
            "RUN pip install --no-cache-dir --no-deps .\nRUN python scripts/fetch_model_assets.py\n"
        ),
        invariante="modell-assets-geprueft",
    ),
    Mutation(
        name="qualitaet-nicht-ausgefuehrt",
        waechter="ci",
        datei=CI,
        alt="      - name: Type check (mypy)\n        run: mypy src",
        neu="      - name: Type check (mypy)\n        run: echo mypy src",
        invariante="qualitaet-laeuft",
    ),
    Mutation(
        name="tests-nicht-ausgefuehrt",
        waechter="ci",
        datei=CI,
        alt=f"        run: {CI_PYTEST_BEFEHL}",
        neu="        run: echo pytest",
        invariante="tests-je-baum",
    ),
    Mutation(
        name="schritt-ueberspringbar",
        waechter="ci",
        datei=CI,
        alt=CI_TEST_SCHRITT,
        neu=(
            "      - name: Test (pytest, Shard ${{ matrix.shard }} von ${{ strategy.job-total }})\n"
            "        continue-on-error: true\n"
            "        env:\n"
            "          COVERAGE_FILE: .coverage.shard-${{ matrix.shard }}\n"
            f"        run: {CI_PYTEST_BEFEHL}"
        ),
        invariante="nicht-ueberspringbar",
    ),
    Mutation(
        name="pr-ausloeser-entfernt",
        waechter="ci",
        datei=CI,
        alt="on:\n  push:\n    branches: [main]\n  pull_request:",
        neu="on:\n  push:\n    branches: [main]",
        invariante="pr-ausloeser",
    ),
    Mutation(
        name="inline-freitext-statt-datei",
        waechter="befehle",
        datei=ISSUE_ANLEGEN,
        alt=(
            'gh issue create --repo TheRealKoller/photosort --title "$(cat <titel-datei>)" '
            "--body-file <body-datei> <label-schalter>"
        ),
        neu=(
            'gh issue create --repo TheRealKoller/photosort --title "$(cat <titel-datei>)" '
            '--body "Inline-Text" <label-schalter>'
        ),
        invariante="freitext-nur-als-datei",
    ),
    Mutation(
        name="fremdes-ziel",
        waechter="befehle",
        datei=ISSUE_KOMMENTIEREN,
        alt="gh issue comment <NNN> --repo TheRealKoller/photosort --body-file <pfad>",
        neu="gh issue comment <NNN> --repo Fremder/photosort --body-file <pfad>",
        invariante="ziel-geschlossen",
    ),
    Mutation(
        name="ready-wert-verloren",
        waechter="befehle",
        datei=REFINEMENT,
        alt="- `board-status-setzen` mit Wert `Ready`",
        neu="- `board-status-setzen` mit Wert `Done`",
        invariante="reihenfolge-ausfuehrung",
    ),
    Mutation(
        name="board-wert-nicht-in-der-optionsmenge",
        waechter="board",
        datei=BOARD_STATUS_SETZEN,
        alt='--field "Status" --value "<Wert>"\n```',
        neu='--field "Status" --value "In progress"\n```',
        invariante="board-werte",
    ),
    Mutation(
        name="wartepunkt-ohne-zeitgrenze",
        waechter="warten",
        datei=PR_PRUEFSTAND_ABWARTEN,
        alt="timeout 540 gh pr checks <MMM>",
        neu="gh pr checks <MMM>",
        invariante="pruefstand-blockierend",
    ),
    Mutation(
        name="anker-umbenannt",
        waechter="warten",
        datei=DEVELOPER,
        alt="## Blockiert: CI-Fehlschlag außerhalb der zulässigen Klasse",
        neu="## Blockiert: CI-Fehlschlag außerhalb der bekannten Klasse",
        invariante="anker-protokoll",
    ),
    Mutation(
        name="zweiter-wartepunkt",
        waechter="warten",
        datei=PR_PRUEFSTAND_LESEN,
        alt="gh pr checks <MMM> --repo TheRealKoller/photosort --json bucket,name,state,workflow",
        neu=(
            "gh pr checks <MMM> --repo TheRealKoller/photosort --json bucket,name,state,workflow\n"
            "timeout 60 gh pr checks <MMM> --repo TheRealKoller/photosort --watch --fail-fast"
        ),
        invariante="pruefstand-blockierend",
    ),
    Mutation(
        name="ergebniswert-fuenftiger",
        waechter="warten",
        datei=PR_PRUEFSTAND_ABWARTEN,
        alt="| `unbestimmt` | alles andere | der Ablauf hält an und meldet |",
        neu=(
            "| `unbestimmt` | alles andere | der Ablauf hält an und meldet |\n"
            "| `teilweise` | irgendetwas | nichts |"
        ),
        invariante="pruefstand-blockierend",
    ),
    Mutation(
        name="befundlesung-in-der-runde",
        waechter="warten",
        datei=SHIP_FEATURE,
        alt="Liegt er vor: per `SendMessage`",
        neu="Liegt er vor: erst `pr-reviewbefunde-lesen`, dann per `SendMessage`",
        invariante="befundlesung-einmal-je-pfad",
    ),
    Mutation(
        name="befundlesung-fehlt-im-entwurf",
        waechter="warten",
        datei=SHIP_ENTWURF,
        alt=(
            "**Befunde am Pull Request lesen — einmal, nach dem Endstand.** Steht das Ergebnis "
            "dieses Schritts\n"
            "fest — `gruen` wie ein Halt (`unbestimmt`, erschöpfte Nachbesserungsrunden) —, führ "
            "genau einmal\n"
            "`pr-reviewbefunde-lesen` und `pr-scanbefunde-lesen` aus, beide mit der Nummer des in "
            "Schritt 6"
        ),
        neu=(
            "**Befunde am Pull Request lesen — einmal, nach dem Endstand.** Steht das Ergebnis "
            "dieses Schritts\n"
            "fest — `gruen` wie ein Halt (`unbestimmt`, erschöpfte Nachbesserungsrunden) —, führ "
            "genau einmal\n"
            "die beiden Befundlesungen aus, beide mit der Nummer des in Schritt 6"
        ),
        invariante="befundlesung-einmal-je-pfad",
    ),
    Mutation(
        name="befund-jq-entfernt",
        waechter="warten",
        datei=PR_SCANBEFUNDE,
        alt="--paginate --jq '",
        neu="--paginate '",
        invariante="befundbefehle-verengt",
    ),
    Mutation(
        name="befund-herkunft-gefiltert",
        waechter="warten",
        datei=PR_SCANBEFUNDE,
        alt='| select(.state == "open")',
        neu='| select(.state == "open")\n  | select(.tool.name != "CodeQL")',
        invariante="befundbefehle-verengt",
    ),
    Mutation(
        name="befund-exit-maskiert",
        waechter="warten",
        datei=PR_SCANBEFUNDE,
        alt="  printf 'nicht festgestellt\\n'",
        neu="  printf 'nicht festgestellt\\n' || true",
        invariante="befundbefehle-verengt",
    ),
    Mutation(
        name="befund-mengenbegrenzt",
        waechter="warten",
        datei=PR_REVIEWBEFUNDE,
        alt="     | .[0:200]) as $t",
        neu="     | .[0:200]) as $t | [0:3]",
        invariante="befundbefehle-verengt",
    ),
    Mutation(
        name="scanbefund-state-all",
        waechter="warten",
        datei=PR_SCANBEFUNDE,
        alt="alerts?pr=<MMM>&state=open",
        neu="alerts?pr=<MMM>&state=all",
        invariante="befundbefehle-verengt",
    ),
    Mutation(
        name="befund-schreibt-datei",
        waechter="warten",
        datei=PR_REVIEWBEFUNDE,
        alt="  printf '%s\\n' \"$out\"",
        neu="  printf '%s\\n' \"$out\" > /tmp/befunde.json",
        invariante="befund-kein-schreibweg",
    ),
    Mutation(
        name="befund-methode-gesetzt",
        waechter="warten",
        datei=PR_SCANBEFUNDE,
        alt="--paginate --jq '",
        neu="-X PATCH --paginate --jq '",
        invariante="befund-kein-schreibweg",
    ),
    Mutation(
        name="befundblock-zweite-definition",
        waechter="warten",
        datei=SHIP_FEATURE,
        alt="## Recovery: `SendMessage` schlägt fehl",
        neu=(
            "## Recovery: `SendMessage` schlägt fehl\n"
            "\n"
            "```markdown\n"
            "## Befunde am Pull Request\n"
            "\n"
            "**Befundstand:** <keine offen | offen | nicht festgestellt>\n"
            "```"
        ),
        invariante="berichtblock-einmal",
    ),
    Mutation(
        name="befundstand-als-gruen",
        waechter="warten",
        datei=KATALOG_UEBERSICHT,
        alt="**Befundstand:** <keine offen | offen | nicht festgestellt>",
        neu="**Befundstand:** <gruen>",
        invariante="berichtblock-einmal",
    ),
    Mutation(
        name="grenze-nicht-leer",
        waechter="katalog",
        datei=PR_PRUEFSTAND_ABWARTEN,
        alt=(
            "**Auswertungsgrenze:** keine Felder — ausgewertet wird ausschließlich der "
            "Ergebniswert aus der"
        ),
        neu=(
            "**Auswertungsgrenze:** `bucket` — ausgewertet wird ausschließlich der Ergebniswert "
            "aus der"
        ),
        invariante="lesende-grenze",
    ),
    Mutation(
        name="reviewstand-liest-reviewrequests",
        waechter="warten",
        datei=PR_REVIEWSTAND,
        alt="        reviews(first: 100) {",
        neu="        reviewRequests(first: 10) { totalCount }\n        reviews(first: 100) {",
        invariante="reviewstand-verengt",
    ),
    Mutation(
        name="reviewstand-liest-reviewtext",
        waechter="warten",
        datei=PR_REVIEWSTAND,
        alt="          nodes { author { __typename login } }",
        neu="          nodes { author { __typename login } body }",
        invariante="reviewstand-verengt",
    ),
    Mutation(
        name="reviewstand-ohne-bot-typ",
        waechter="warten",
        datei=PR_REVIEWSTAND,
        alt='.__typename == "Bot" and ',
        neu="",
        invariante="reviewstand-verengt",
    ),
    Mutation(
        name="reviewstand-vollstaendig-lose",
        waechter="warten",
        datei=PR_REVIEWSTAND,
        alt="$pr.timelineItems.pageInfo.hasNextPage == false",
        neu="$pr.timelineItems.pageInfo.hasNextPage != true",
        invariante="reviewstand-verengt",
    ),
    Mutation(
        name="reviewstand-schreibt-datei",
        waechter="warten",
        datei=PR_REVIEWSTAND,
        alt="  printf '%s\\n' \"$out\"",
        neu="  printf '%s\\n' \"$out\" > /tmp/reviewstand.json",
        invariante="befund-kein-schreibweg",
    ),
    Mutation(
        name="copilot-ergebnis-doppelt",
        waechter="warten",
        datei=SHIP_FEATURE,
        alt=COPILOT_ERGEBNISZEILE,
        neu=COPILOT_ERGEBNISZEILE.replace("übersprungen>", "übersprungen | liegt vor>"),
        invariante="copilot-ergebnis-geschlossen",
    ),
    Mutation(
        name="copilot-block-zweite-definition",
        waechter="warten",
        datei=SHIP_FEATURE,
        alt="## Recovery: `SendMessage` schlägt fehl",
        neu=(
            "## Recovery: `SendMessage` schlägt fehl\n"
            "\n"
            "```markdown\n"
            "## Copilot-Review\n"
            "\n"
            f"{COPILOT_ERGEBNISZEILE}\n"
            "```"
        ),
        invariante="copilot-ergebnis-geschlossen",
    ),
    Mutation(
        name="ausgangsstand-nach-anforderung",
        waechter="warten",
        datei=SHIP_FEATURE,
        alt="1. **Ausgangsstand:** einmal `pr-reviewstand-lesen`",
        neu=(
            "1. **Anfordern:** `copilot-review-anfordern`, danach **Ausgangsstand:** einmal "
            "`pr-reviewstand-lesen`"
        ),
        invariante="ausgangsstand-vor-anforderung",
    ),
    Mutation(
        name="copilot-warten-unbegrenzt",
        waechter="warten",
        datei=SHIP_FEATURE,
        alt="15 Minuten",
        neu="bis das Review vorliegt",
        invariante="copilot-warten-endlich",
    ),
    Mutation(
        name="interface-statt-alias",
        waechter="frontend-typen",
        datei=TYPES_TS,
        alt="export type ListPhotosParams = {",
        neu="export interface ListPhotosParams {",
        invariante="keine-interface-deklaration",
    ),
    Mutation(
        name="marker-zweimal",
        waechter="frontend-typen",
        datei=TYPES_TS,
        alt="/* ===== Erzeugt ===== */",
        neu="/* ===== Erzeugt ===== */\n/* ===== Erzeugt ===== */",
        invariante="marken-einmalig",
    ),
    Mutation(
        name="erzeugt-marker-verloren",
        waechter="frontend-typen",
        datei=TYPES_TS,
        alt="/* ===== Erzeugt ===== */",
        neu="/* ===== Oberflächen-eigen ===== */",
        invariante="marken-in-reihenfolge",
    ),
    Mutation(
        name="schemabezug-erfunden",
        waechter="frontend-typen",
        datei=TYPES_TS,
        alt="components['schemas']['ReviewVerdictOut']",
        neu="components['schemas']['ReviewVerdictOutX']",
        invariante="schemabezug-belegt",
    ),
    Mutation(
        name="zweite-fassung-im-modul",
        waechter="frontend-typen",
        datei=MOTIFS_TS,
        alt="import { apiFetch } from './client'",
        neu="import { apiFetch } from './client'\n\ntype MotifsAlias = string",
        invariante="keine-zweite-fassung",
    ),
    Mutation(
        name="antworttyp-als-typargument",
        waechter="frontend-typen",
        datei=MOTIFS_TS,
        alt="return apiFetch('/motifs')",
        neu="return apiFetch<MotifSetOut>('/motifs')",
        invariante="aufruf-ohne-typargument",
    ),
    Mutation(
        name="beschreibung-am-typ-entfernt",
        waechter="frontend-typen",
        datei=SCHEMA_DTS,
        alt=(
            "            /**\n"
            "             * Price Per Image Usd\n"
            "             * @description `null` heisst fuer dieses Modell ist kein Preis "
            "hinterlegt, nie `0`.\n"
            "             */"
        ),
        neu="            /** Price Per Image Usd */",
        invariante="beschreibung-am-typ",
    ),
    Mutation(
        name="nachfuehrung-nicht-verdrahtet",
        waechter="frontend-typen",
        datei=PACKAGE_JSON,
        alt='"typecheck": "npm run api:check && tsc -b --noEmit",',
        neu='"typecheck": "tsc -b --noEmit",',
        invariante="nachfuehrung-verdrahtet",
    ),
)


UMFORMIERUNGEN: tuple[Umformulierung, ...] = (
    Umformulierung(
        name="erlaubnisstufe-in-langform",
        waechter="katalog",
        aenderungen=(
            (
                REFINEMENT,
                "**GitHub-Erlaubnisstufe:** schreibend",
                "**GitHub-Erlaubnisstufe:** schreibend — jeder GitHub-Zugriff läuft über die "
                "Operationen des Skills `github-access`.",
            ),
        ),
    ),
    Umformulierung(
        name="kein-mcp-begruendung-umformuliert",
        waechter="katalog",
        aenderungen=(
            (
                BOARD_AUFNAHME,
                "**Kein `mcp`-Weg:** Die MCP-Werkzeuge bieten für Projects (V2) keine Operation "
                "an —\ngemessen, nicht vermutet: Projects V2 spricht ausschließlich GraphQL, und "
                "im\nWerkzeugkasten liegt nichts, was diese Operation ausführen könnte.\n"
                "**Diese Operation ist remote auf keinem Weg erreichbar** — Eigenschaft der "
                "Umgebung, keine offene",
                "**Kein `mcp`-Weg:** Für Projects (V2) gibt es kein MCP-Werkzeug — gemessen: die "
                "Schnittstelle spricht ausschließlich GraphQL, und im Werkzeugkasten liegt dazu "
                "nichts.\n**Diese Operation ist remote auf keinem Weg erreichbar** — Eigenschaft "
                "der Umgebung, keine offene",
            ),
        ),
    ),
    Umformulierung(
        name="ci-testschritt-anders-benannt",
        waechter="ci",
        aenderungen=(
            (
                CI,
                "      - name: Test (pytest, Shard ${{ matrix.shard }} von ${{ strategy.job-total }})\n",
                "      - name: Backend-Tests fuer Shard ${{ matrix.shard }}\n",
            ),
        ),
    ),
    Umformulierung(
        name="ci-always-als-ausdruck",
        waechter="ci",
        aenderungen=(
            (
                CI,
                "  backend:\n    needs: [backend-test]\n    if: always()\n",
                "  backend:\n    needs: [backend-test]\n    if: ${{ always() }}\n",
            ),
        ),
    ),
    Umformulierung(
        name="ci-needs-als-blockliste",
        waechter="ci",
        aenderungen=(
            (
                CI,
                "  backend:\n    needs: [backend-test]\n",
                "  backend:\n    needs:\n      - backend-test\n",
            ),
        ),
    ),
    Umformulierung(
        name="ci-splits-ohne-leerzeichen",
        waechter="ci",
        aenderungen=(
            (
                CI,
                "--splits ${{ strategy.job-total }} --group ${{ matrix.shard }}",
                "--splits=${{strategy.job-total}} --group=${{matrix.shard}}",
            ),
        ),
    ),
    Umformulierung(
        name="board-wert-ohne-anfuehrungszeichen",
        waechter="board",
        aenderungen=(
            (
                BOARD_STATUS_SETZEN,
                '--field "Status" --value "<Wert>"\n```',
                "--field Status --value <Wert>\n```",
            ),
        ),
    ),
    Umformulierung(
        name="wartepunkt-mit-anderen-zahlen",
        waechter="warten",
        aenderungen=(
            (
                PR_PRUEFSTAND_ABWARTEN,
                "timeout 540 gh pr checks <MMM> --repo TheRealKoller/photosort --watch "
                "--fail-fast --interval 30 >/dev/null 2>&1",
                "timeout 300 gh pr checks <MMM> --repo TheRealKoller/photosort --watch "
                "--fail-fast --interval 60 >/dev/null 2>&1",
            ),
        ),
    ),
    Umformulierung(
        name="titelzeile-andere-satzstellung",
        waechter="befehle",
        aenderungen=(
            (
                REFINEMENT,
                "- `issue-titel-schreiben`",
                "- `issue-titel-schreiben` — den geschärften Titel am Issue setzen",
            ),
        ),
    ),
    Umformulierung(
        name="ci-zusatzjob-und-umbenannt",
        waechter="ci",
        aenderungen=(
            (
                CI,
                "  frontend:\n",
                "  zusatz:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo zusatz\n\n"
                "  frontend:\n",
            ),
            (
                CI,
                "      - name: Test (pytest, Shard ${{ matrix.shard }} von ${{ strategy.job-total }})\n",
                "      - name: Backend-Tests\n",
            ),
        ),
    ),
    Umformulierung(
        name="frontend-marker-andere-verzierung",
        waechter="frontend-typen",
        aenderungen=(
            (TYPES_TS, "/* ===== Erzeugt ===== */", "/* --- Erzeugt --- */"),
            (
                TYPES_TS,
                "/* ===== Oberflächen-eigen ===== */",
                "/* --- Oberflächen-eigen --- */",
            ),
        ),
    ),
    Umformulierung(
        name="frontend-schemabezug-doppelte-anfuehrung",
        waechter="frontend-typen",
        aenderungen=(
            (
                TYPES_TS,
                "export type ScanStatus = components['schemas']['ScanStatus']",
                'export type ScanStatus = components["schemas"]["ScanStatus"]',
            ),
        ),
    ),
    Umformulierung(
        name="frontend-typecheck-mit-doppeltem-leerzeichen",
        waechter="frontend-typen",
        aenderungen=(
            (
                PACKAGE_JSON,
                '"typecheck": "npm run api:check && tsc -b --noEmit",',
                '"typecheck": "npm run api:check  &&  tsc -b --noEmit",',
            ),
        ),
    ),
    Umformulierung(
        name="befundlesung-andere-satzstellung",
        waechter="warten",
        aenderungen=(
            (
                SHIP_FEATURE,
                "In den Nachbesserungsrunden wird **nicht** gelesen; das ist keine zweite "
                "Wartestelle — kein Fenster, keine Schonfrist, keine Wiederholung.",
                "Gelesen wird in keiner Nachbesserungsrunde; es gibt kein Fenster, keine "
                "Schonfrist und keine Wiederholung.",
            ),
        ),
    ),
    Umformulierung(
        name="befundbefehle-andere-einrueckung",
        waechter="warten",
        aenderungen=(
            (
                PR_SCANBEFUNDE,
                "      state: .state,\n      tool: (.tool.name | bezeichner),",
                "      state: .state, tool: (.tool.name | bezeichner),",
            ),
        ),
    ),
    Umformulierung(
        name="befundstand-andere-reihenfolge",
        waechter="warten",
        aenderungen=(
            (
                KATALOG_UEBERSICHT,
                "**Befundstand:** <keine offen | offen | nicht festgestellt>",
                "**Befundstand:** <offen | keine offen | nicht festgestellt>",
            ),
        ),
    ),
    Umformulierung(
        name="reviewstand-andere-feldreihenfolge",
        waechter="warten",
        aenderungen=(
            (
                PR_REVIEWSTAND,
                "          pageInfo { hasNextPage }\n"
                "          nodes { author { __typename login } }",
                "          nodes { author { login __typename } }\n"
                "          pageInfo { hasNextPage }",
            ),
        ),
    ),
    Umformulierung(
        name="copilot-ergebnis-andere-reihenfolge",
        waechter="warten",
        aenderungen=(
            (
                SHIP_FEATURE,
                COPILOT_ERGEBNISZEILE,
                "**Ergebnis:** <übersprungen | liegt vor | Stand nicht feststellbar | "
                "nicht angekommen | angekommen, kein Review bis Wartezeitende>",
            ),
        ),
    ),
)
