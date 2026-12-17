"""Der CI-Wartepunkt: blockierend, endlich, ohne Filter, ohne Pipe - Zahlen tragen nichts.

`timeout 540` ist eine Betriebszahl und darf sich aendern; `--watch`, ein endliches `timeout`,
das Fehlen von `--required` und der Verzicht auf eine Pipe tragen die Aussage. Gelesen wird der
Befehl selbst, nicht sein Satz daneben: Ein umformulierter Abschnitt bleibt gruen, ein
entfernter Wartepunkt wird rot.

Seit Spec 0505 traegt derselbe Waechter vier weitere Aussagen. Der Wartepunkt ist der eine Ort,
an dem ein Lauf den Endstand feststellt; seit dieser Spec liest er dort zusaetzlich die offenen
Nicht-Check-Befunde am Pull Request - einmal je Lauf, hinter dem Rundenblock, als eigener
Berichtsblock, rein lesend und ohne dass ein Befund etwas ausloest.

- `befundlesung-einmal-je-pfad`: beide Auslieferpfade nennen beide Operations-IDs je genau
  einmal, hinter dem Block, der in die naechste Nachbesserungsrunde zurueckfuehrt, und vor dem
  Bericht; beide Berichte nennen den Block.
- `befundbefehle-verengt`: je Operation genau ein `gh`-Aufruf mit `--jq`, beide in der Fangform,
  die Query als Literal in einfachen Anfuehrungszeichen, die Nummer nur als typisierte Variable,
  `first: 100`/`totalCount` bzw. `pr=`, `state=open` und `--paginate`; herkunftsoffen, in der
  Befundzahl ungekuerzt und mit unmaskiertem Exit-Code.
- `befund-kein-schreibweg`: kein Schreibverb, keine Methode, keine Body- oder Dateiausgabe.
- `berichtblock-einmal`: beide Berichtsbloecke je genau einmal definiert; der Befundstand ist der
  geschlossene Dreiklang und traegt keinen Wert aus dem CI-Ergebnis.

Dazu die Wirkungspruefung: Der `--jq`-Ausdruck ist ein ausfuehrbares Literal und wird mit `jq`
gegen Fixtures ausgefuehrt, nicht auf die Zeichen `200`, `Cc` und `Cf` durchsucht. Fehlt `jq`,
wird der Pruefer rot statt uebersprungen.

Seit Spec 0366 (ADR 0162) traegt der Waechter vier weitere Aussagen ueber die Copilot-Lesung in
`ship-feature` Schritt 7. Sie laeuft nicht am Wartepunkt, sondern davor, und zaehlt bewusst nach
der Herkunft - deshalb steht sie nicht unter den Befundlesungen, sondern als eigene Operation.

- `reviewstand-verengt`: `pr-reviewstand-lesen` in der Fangform, genau ein `gh api graphql` mit
  der Query als Literal und der Nummer nur als `-F number=<MMM>`; die Blattfelder der Query sind
  gleich der Auswertungsgrenze (strenger Leser: Alias, Direktive und benanntes Fragment sind
  Befunde); im `--jq` das Copilot-Literal genau einmal, `"Bot"` ueber dieselbe `def` an beiden
  Zaehlstellen und `hasNextPage == false` streng an beiden Verbindungen.
- `copilot-ergebnis-geschlossen`: der Block `## Copilot-Review` ist genau einmal umzaeunt
  definiert, und sein Ergebnis traegt genau die fuenf Werte.
- `ausgangsstand-vor-anforderung`: in Schritt 7 steht die erste Lesung vor der ersten Anforderung.
- `copilot-warten-endlich`: die Phasentabelle steht genau einmal, Ankunft und Review tragen je
  eine endliche Dauer.

Dazu die Wirkungspruefung des `--jq`-Literals gegen Fixtures in der Form der gemessenen Antworten.

Jeder Befund nennt die Stelle, an der er entsteht, in Dateikoordinaten - nicht die Zeile im
ausgeschnittenen Befehlsblock. Sonst zeigte ein Befund neben die Aenderung, und die Mutation, die
ihn ausloest, liesse sich nicht belegen.
"""

from __future__ import annotations

import json
import re
import subprocess

import pytest
from waechter import Befund, Bestand, Invariante, befund, codebloecke, zeile_an

KATALOG = ".claude/skills/github-access"
WARTEN_PFAD = f"{KATALOG}/operationen/pr-pruefstand-abwarten.md"
LESEN_PFAD = f"{KATALOG}/operationen/pr-pruefstand-lesen.md"
WARTEN = "pr-pruefstand-abwarten"
LESEN = "pr-pruefstand-lesen"
FELDAUSWAHL = "bucket,name,state,workflow"
ENTWICKLER = ".claude/agents/developer.md"
ANKER = (
    "## Abschlussbericht (Folgeauftrag: CI-Fehlschlag behoben)",
    "## Blockiert: CI-Fehlschlag außerhalb der zulässigen Klasse",
)

# Die beiden Befundlesungen und die Pfade, die sie einmal je Lauf aufrufen.
BEFUND_OPERATIONEN = ("pr-reviewbefunde-lesen", "pr-scanbefunde-lesen")
BEFUND_PFADE = {ident: f"{KATALOG}/operationen/{ident}.md" for ident in BEFUND_OPERATIONEN}

# Die Copilot-Lesung aus `ship-feature` Schritt 7 - bewusst nicht in `BEFUND_PFADE`: Sie filtert
# nach der Herkunft, und ihr Ort ist Schritt 7, nicht der Wartepunkt.
REVIEWSTAND = "pr-reviewstand-lesen"
REVIEWSTAND_PFAD = f"{KATALOG}/operationen/{REVIEWSTAND}.md"
LESE_PFADE = {**BEFUND_PFADE, REVIEWSTAND: REVIEWSTAND_PFAD}
COPILOT_LOGIN = "copilot-pull-request-reviewer"
GRENZE = "**Auswertungsgrenze:**"
VERBOTENE_FORMEN = ("--paginate", "-X", "--method", "--input", "mutation")
SHIP_FEATURE = ".claude/skills/ship-feature/SKILL.md"
SCHRITT_SIEBEN = "## Schritt 7"
ANFORDERN = "copilot-review-anfordern"
COPILOTBLOCK = "## Copilot-Review"
COPILOT_ERGEBNISSE = (
    "liegt vor",
    "nicht angekommen",
    "angekommen, kein Review bis Wartezeitende",
    "Stand nicht feststellbar",
    "übersprungen",
)
PHASENKOPF = "| Phase |"
PHASEN = ("Ankunft", "Review")

# Je Auslieferpfad: die Lesemarke (erste Zeile des Absatzes, der die beiden Aufrufe traegt), die
# letzte Zeile des Blocks, der in die naechste Nachbesserungsrunde zurueckfuehrt, und die
# Ueberschrift des Berichts. Alle drei sind Teil der Zusage - die Lesung gehoert hinter den
# Rundenblock (in der Runde wird nicht gelesen) und vor den Bericht (der sie traegt).
LESEMARKE = "**Befunde am Pull Request lesen — einmal, nach dem Endstand.**"
AUSLIEFERPFADE: dict[str, tuple[str, str]] = {
    ".claude/skills/ship-feature/SKILL.md": (
        "ist das kein Fall für den Subagenten",
        "## Abschlussbericht an den Nutzer",
    ),
    ".claude/skills/ship-entwurf/SKILL.md": (
        "nie weiterversuchen",
        "## Bericht an Daniel",
    ),
}

BEFUNDBLOCK = "## Befunde am Pull Request"
CIBLOCK = "## CI-Ergebnis"
BEFUNDSTAENDE = ("keine offen", "offen", "nicht festgestellt")
ERGEBNISWERTE = ("gruen", "rot", "laeuft-noch", "unbestimmt")

# Gelesen wird der Anweisungsraum. `specs/` zitiert dieselben Bloecke als Beleg und ist keine
# zweite Definitionsstelle - eine Zaehlung ueber den ganzen Bestand faende dort das Zitat und
# meldete eine Drift, die es nicht gibt.
ANWEISUNGSRAUM = (".claude", "docs", "CLAUDE.md")

INVARIANTEN = (
    Invariante(
        "pruefstand-blockierend",
        "Der Wartepunkt wartet blockierend (`--watch`), ist endlich begrenzt, filtert nicht auf "
        "erforderliche Checks, laeuft nicht durch eine Pipe und liest die Feldauswahl als ganzen "
        "Optionswert. Im Katalog gibt es genau einen blockierenden Wartebefehl, und die "
        "Ergebnistabelle fuehrt genau die vier Ergebniswerte.",
    ),
    Invariante(
        "anker-protokoll",
        "Beide CI-Anker sind als Ueberschrift genau einmal definiert - ein Ablauf liest sie.",
    ),
    Invariante(
        "befundlesung-einmal-je-pfad",
        "Beide Auslieferpfade nennen beide Befundlesungen je genau einmal, hinter dem "
        "Rundenblock und vor dem Bericht; beide Berichte nennen den Block.",
    ),
    Invariante(
        "befundbefehle-verengt",
        "Je Befundlesung genau ein `gh`-Aufruf mit `--jq` in der Fangform, die Query als Literal "
        "in einfachen Anfuehrungszeichen, die Nummer nur als typisierte Variable; `first: 100` "
        "und `totalCount` bzw. `pr=`, `state=open` und `--paginate`; herkunftsoffen, in der "
        "Befundzahl ungekuerzt, mit unmaskiertem Exit-Code.",
    ),
    Invariante(
        "befund-kein-schreibweg",
        "Alle drei Lesungen - beide Befundlesungen und `pr-reviewstand-lesen` - sind rein "
        "lesend: kein Schreibverb, keine Methode, keine Body- oder Dateiausgabe, kein `tee` und "
        "keine Umleitung.",
    ),
    Invariante(
        "berichtblock-einmal",
        "Beide Berichtsbloecke sind je genau einmal definiert, und der Befundstand ist genau der "
        "geschlossene Dreiklang - kein Wert aus dem CI-Ergebnis.",
    ),
    Invariante(
        "reviewstand-verengt",
        "`pr-reviewstand-lesen` steht in der Fangform: genau ein `gh api graphql`, die Query als "
        "Literal vom Typ `query` mit `$number: Int!` als einziger Variable, die Nummer nur als "
        "`-F number=<MMM>`, keine verbotene Form; die Blattfelder der Query sind gleich der "
        "Auswertungsgrenze, ohne Alias, Direktive oder benanntes Fragment; das `--jq` zaehlt ueber "
        "Typ `Bot` und das Literal und prueft `hasNextPage == false` streng.",
    ),
    Invariante(
        "copilot-ergebnis-geschlossen",
        "Der Block `## Copilot-Review` ist genau einmal umzaeunt definiert, und sein Ergebnis "
        "fuehrt genau die fuenf festen Werte.",
    ),
    Invariante(
        "ausgangsstand-vor-anforderung",
        "In `ship-feature` Schritt 7 steht die erste `pr-reviewstand-lesen` vor dem ersten "
        "`copilot-review-anfordern` - der Ausgangsstand wird vor dem Ausloeser gelesen.",
    ),
    Invariante(
        "copilot-warten-endlich",
        "Die Phasentabelle steht genau einmal; Ankunft und Review tragen je eine endliche Dauer "
        "und einen endlichen Leseabstand.",
    ),
)
INVARIANTEN_IDS = frozenset(invariante.id for invariante in INVARIANTEN)

_ENDLICH = re.compile(r"^timeout\s+\d+\s+\S")
_JSON = re.compile(r"--json\s+(?P<wert>\S+)")
_SLICE = re.compile(r"\[\s*\d+\s*:\s*\d+\s*\]")
_SELECT = re.compile(r"select\((?P<body>[^)]*)\)")
_HERKUNFTSFELD = re.compile(r"\b(?:author|tool|login)\b")
_ZAUN = "```"
_JQ_ANFANG = "--jq '"
_QUERY_ANFANG = "-f query='"
_DAUER = re.compile(r"\b\d+ (?:Sekunden|Minuten)\b")
# Ein GraphQL-Token: Leerraum, Komma und Kommentar sind bedeutungslos; alles, was hier nicht
# passt, ist ein Zeichen, das der strenge Leser nicht kennt.
_GQL_TOKEN = re.compile(
    r'(?P<leer>[\s,]+|#[^\n]*)|(?P<tok>"(?:[^"\\]|\\.)*"|\.\.\.|[{}()\[\]:!$@=]'
    r"|[A-Za-z_][A-Za-z0-9_]*|-?\d+)"
)
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _zeile(text: str, ausschnitt: str) -> int:
    """Zeile des Ausschnitts, sonst 1 - der Befund soll auf die Stelle zeigen, nicht ins Leere."""
    position = text.find(ausschnitt) if ausschnitt else -1
    return 1 if position < 0 else text.count("\n", 0, position) + 1


def _abschnitt(text: str, kennung: str) -> str:
    """Der Abschnitt `## \\`<kennung>\\`` bis zur naechsten Ueberschrift derselben Ebene."""
    beginn = text.find(f"## `{kennung}`")
    if beginn == -1:
        return ""
    rest = text[beginn:]
    ende = rest.find("\n## ", 1)
    return rest if ende == -1 else rest[:ende]


def _befehle(abschnitt: str) -> list[str]:
    return [
        zeile.strip()
        for block in codebloecke(abschnitt)
        for zeile in block.split("\n")
        if "gh pr checks" in zeile
    ]


def _katalogdateien(bestand: Bestand) -> list[str]:
    """Jede Datei des Katalogs - Uebersicht wie Operationsdatei."""
    return sorted(
        pfad for pfad in bestand if pfad == f"{KATALOG}/SKILL.md" or pfad.startswith(f"{KATALOG}/")
    )


def _fangeform(abschnitt: str) -> str | None:
    """Der umzaeunte Befehlsblock einer Befundlesung - erkennbar an der Zuweisung."""
    for block in codebloecke(abschnitt):
        if "if out=$(" in block:
            return block
    return None


def _jq_programm(form: str) -> str | None:
    """Der `--jq`-Ausdruck als Literal; `None`, wenn er fehlt oder nicht schliesst."""
    beginn = form.find(_JQ_ANFANG)
    if beginn == -1:
        return None
    rest = form[beginn + len(_JQ_ANFANG) :]
    ende = rest.find("'")
    return None if ende == -1 else rest[:ende]


def _formzeile(form: str, basis: int, ausschnitt: str) -> int:
    """Die Zeile eines Ausschnitts im Befehlsblock, in Dateikoordinaten."""
    treffer = form.find(ausschnitt)
    return basis if treffer < 0 else basis + form.count("\n", 0, treffer)


def _ergebniswerte(text: str) -> list[tuple[int, str]] | None:
    """Die erste Spalte der Ergebnistabelle des Wartepunkts, mit Zeilennummer."""
    zeilen = text.split("\n")
    beginn = next((i for i, z in enumerate(zeilen) if z.startswith("| Ergebniswert |")), None)
    if beginn is None:
        return None
    werte: list[tuple[int, str]] = []
    for nummer, zeile in enumerate(zeilen[beginn + 2 :], start=beginn + 3):
        if not zeile.startswith("|"):
            break
        zelle = zeile.split("|")[1].strip()
        treffer = re.fullmatch(r"`([^`]+)`", zelle)
        werte.append((nummer, treffer.group(1) if treffer else zelle))
    return werte


def _warten(bestand: Bestand) -> list[Befund]:
    fehlend = [pfad for pfad in (WARTEN_PFAD, LESEN_PFAD) if pfad not in bestand]
    if fehlend:
        return [
            Befund(
                ort="Bestand",
                invariante="pruefstand-blockierend",
                text=f"{', '.join(fehlend)} fehlt - der Wartepunkt waere nicht pruefbar.",
            )
        ]
    warten_text = bestand[WARTEN_PFAD]
    lese_text = bestand[LESEN_PFAD]
    befunde: list[Befund] = []
    block = _abschnitt(warten_text, WARTEN)
    zeilen = [zeile for zeile in _befehle(block) if "--watch" in zeile]
    if len(zeilen) != 1:
        return [
            befund(
                WARTEN_PFAD,
                _zeile(warten_text, block),
                "pruefstand-blockierend",
                f"{len(zeilen)} blockierende Wartebefehle in `{WARTEN}` - erwartet genau einer.",
            )
        ]
    wartezeile = zeilen[0]
    ort = _zeile(warten_text, wartezeile)
    if not _ENDLICH.match(wartezeile):
        befunde.append(
            befund(
                WARTEN_PFAD,
                ort,
                "pruefstand-blockierend",
                f"kein endliches `timeout` vor dem Wartebefehl: {wartezeile!r}.",
            )
        )
    if "--required" in wartezeile:
        befunde.append(
            befund(
                WARTEN_PFAD,
                ort,
                "pruefstand-blockierend",
                "`--required` filtert auf erforderliche Checks, solange keine eingetragen sind.",
            )
        )
    if "|" in wartezeile:
        befunde.append(
            befund(
                WARTEN_PFAD,
                ort,
                "pruefstand-blockierend",
                f"der Wartebefehl laeuft durch eine Pipe: {wartezeile!r}.",
            )
        )

    # Genau ein blockierender Wartebefehl im **Katalog** - geprueft ueber alle Katalogdateien,
    # nicht nur ueber diese eine: Ein zweiter `--watch` waere der zweite Wartepunkt, den diese
    # Spec ausschliesst, und stuende in einer Datei, die dieser Waechter sonst nicht liest.
    wachen = [
        (datei, nummer)
        for datei in _katalogdateien(bestand)
        for nummer, zeile in enumerate(bestand[datei].split("\n"), start=1)
        if "--watch" in zeile
    ]
    for datei, nummer in wachen:
        if (datei, nummer) == (WARTEN_PFAD, ort):
            continue
        befunde.append(
            befund(
                datei,
                nummer,
                "pruefstand-blockierend",
                f"zweiter blockierender Wartebefehl im Katalog - `{WARTEN}` ist der eine "
                "Wartepunkt.",
            )
        )
    if not wachen:
        befunde.append(
            befund(
                WARTEN_PFAD,
                ort,
                "pruefstand-blockierend",
                f"keine Stelle im Katalog traegt `--watch` - `{WARTEN}` wartet nicht mehr.",
            )
        )

    werte = _ergebniswerte(warten_text)
    if werte is None:
        befunde.append(
            befund(
                WARTEN_PFAD,
                _zeile(warten_text, f"## `{WARTEN}`"),
                "pruefstand-blockierend",
                "die Ergebnistabelle des Wartepunkts fehlt.",
            )
        )
    else:
        for nummer, wert in werte:
            if wert in ERGEBNISWERTE:
                continue
            befunde.append(
                befund(
                    WARTEN_PFAD,
                    nummer,
                    "pruefstand-blockierend",
                    f"die Ergebnistabelle fuehrt den Wert {wert!r} - erlaubt sind genau "
                    f"{list(ERGEBNISWERTE)}.",
                )
            )
        fehlende = sorted(set(ERGEBNISWERTE) - {wert for _, wert in werte})
        if fehlende:
            befunde.append(
                befund(
                    WARTEN_PFAD,
                    werte[0][0] if werte else _zeile(warten_text, "| Ergebniswert |"),
                    "pruefstand-blockierend",
                    f"die Ergebnistabelle fuehrt {fehlende} nicht.",
                )
            )

    lesezeilen = _befehle(_abschnitt(lese_text, LESEN))
    if len(lesezeilen) != 1:
        befunde.append(
            befund(
                LESEN_PFAD,
                _zeile(lese_text, f"## `{LESEN}`"),
                "pruefstand-blockierend",
                f"{len(lesezeilen)} lesende Befehle in `{LESEN}` - erwartet genau einer.",
            )
        )
        return befunde
    leseort = _zeile(lese_text, lesezeilen[0])
    treffer = _JSON.search(lesezeilen[0])
    wert = treffer.group("wert") if treffer else ""
    if wert != FELDAUSWAHL:
        befunde.append(
            befund(
                LESEN_PFAD,
                leseort,
                "pruefstand-blockierend",
                f"die Feldauswahl der Lesezeile ist {wert!r} statt {FELDAUSWAHL!r}.",
            )
        )
    if "|" in lesezeilen[0]:
        befunde.append(
            befund(
                LESEN_PFAD,
                leseort,
                "pruefstand-blockierend",
                f"der lesende Befehl laeuft durch eine Pipe: {lesezeilen[0]!r}.",
            )
        )
    return befunde


def _anker(bestand: Bestand) -> list[Befund]:
    if ENTWICKLER not in bestand:
        return [
            Befund(
                ort="Bestand",
                invariante="anker-protokoll",
                text=f"{ENTWICKLER} fehlt - die Anker waeren nicht pruefbar.",
            )
        ]
    text = bestand[ENTWICKLER]
    zeilen = [zeile.strip() for zeile in text.split("\n")]
    befunde: list[Befund] = []
    for anker in ANKER:
        if zeilen.count(anker) == 1:
            continue
        kern = re.split(r" \(| außerhalb", anker)[0]
        befunde.append(
            befund(
                ENTWICKLER,
                _zeile(text, kern),
                "anker-protokoll",
                f"Anker {anker!r} ist {zeilen.count(anker)}-mal als Ueberschrift definiert - "
                "erwartet genau einmal.",
            )
        )
    return befunde


def _befundlesung(bestand: Bestand) -> list[Befund]:
    """Je Auslieferpfad: beide IDs je genau einmal, hinter dem Rundenblock, vor dem Bericht."""
    befunde: list[Befund] = []
    for pfad, (rundenmarke, bericht) in AUSLIEFERPFADE.items():
        if pfad not in bestand:
            befunde.append(
                Befund(
                    ort="Bestand",
                    invariante="befundlesung-einmal-je-pfad",
                    text=f"{pfad} fehlt - der Befundpfad waere nicht pruefbar.",
                )
            )
            continue
        text = bestand[pfad]
        lesemarke = _zeile(text, LESEMARKE)
        if LESEMARKE not in text:
            befunde.append(
                befund(
                    pfad,
                    1,
                    "befundlesung-einmal-je-pfad",
                    f"die Lesemarke {LESEMARKE!r} fehlt - ohne sie ist der Ort der Lesung nicht "
                    "messbar.",
                )
            )
            continue
        if text.count(rundenmarke) != 1:
            befunde.append(
                befund(
                    pfad,
                    lesemarke,
                    "befundlesung-einmal-je-pfad",
                    f"die Marke {rundenmarke!r} steht {text.count(rundenmarke)}-mal - erwartet "
                    "genau einmal; ohne sie ist der Rundenblock nicht abgrenzbar.",
                )
            )
            continue
        rundenblock = text.find(rundenmarke)
        bericht_start = text.find(bericht)
        if bericht_start == -1:
            befunde.append(
                befund(
                    pfad,
                    lesemarke,
                    "befundlesung-einmal-je-pfad",
                    f"die Berichtsueberschrift {bericht!r} fehlt.",
                )
            )
            continue
        for ident in BEFUND_OPERATIONEN:
            stellen = [treffer.start() for treffer in re.finditer(rf"`{ident}`", text)]
            if not stellen:
                befunde.append(
                    befund(
                        pfad,
                        lesemarke,
                        "befundlesung-einmal-je-pfad",
                        f"`{ident}` wird in diesem Pfad nicht aufgerufen.",
                    )
                )
                continue
            for stelle in stellen:
                if len(stellen) == 1 and rundenblock < stelle < bericht_start:
                    continue
                befunde.append(
                    befund(
                        pfad,
                        zeile_an(text, stelle),
                        "befundlesung-einmal-je-pfad",
                        f"`{ident}` steht hier zum {stellen.index(stelle) + 1}. von "
                        f"{len(stellen)} Mal - genau einmal je Lauf, hinter dem Rundenblock und "
                        "vor dem Bericht.",
                    )
                )
        berichtsabschnitt = text[bericht_start:]
        ende = berichtsabschnitt.find("\n## ")
        if ende != -1:
            berichtsabschnitt = berichtsabschnitt[:ende]
        if berichtsabschnitt.count(BEFUNDBLOCK) != 1:
            befunde.append(
                befund(
                    pfad,
                    zeile_an(text, bericht_start),
                    "befundlesung-einmal-je-pfad",
                    f"der Bericht nennt den Block {BEFUNDBLOCK!r} "
                    f"{berichtsabschnitt.count(BEFUNDBLOCK)}-mal - erwartet genau einmal.",
                )
            )
    return befunde


def _fangform_befunde(
    ident: str, pfad: str, basis: int, form: str, invariante: str
) -> list[Befund]:
    """Die Form, die jede gefangene Lesung traegt - die Fangform."""
    befunde: list[Befund] = []
    for teil, satz in (
        ("if out=$(", "stdout wird nicht gefangen, bevor es ausgegeben wird."),
        ("2>/dev/null); then", "stderr geht nicht nach `/dev/null` bzw. `then` fehlt."),
        ("printf '%s\\n' \"$out\"", "die Ausgabe geht nicht an eine feste Formatzeichenkette."),
        ("printf 'nicht festgestellt\\n'", "der Fehlerfall lautet nicht `nicht festgestellt`."),
    ):
        if teil not in form:
            befunde.append(befund(pfad, basis, invariante, f"{ident}: {satz}"))
    for maske in ("|| true", "|| :"):
        if maske in form:
            befunde.append(
                befund(
                    pfad,
                    _formzeile(form, basis, maske),
                    invariante,
                    f"{ident}: der Exit-Code wird maskiert ({maske!r}) - `nicht festgestellt` "
                    "entstuende nie.",
                )
            )
    return befunde


def _jq_befunde(ident: str, pfad: str, basis: int, form: str, programm: str) -> list[Befund]:
    """Die Verengung selbst: Herkunft offen, Menge ungekuerzt, Text gekuerzt und entschaerft."""
    befunde: list[Befund] = []
    anfang = _formzeile(form, basis, "def kurztext")
    if "[0:200]" not in programm:
        befunde.append(
            befund(
                pfad,
                anfang,
                "befundbefehle-verengt",
                f"{ident}: die Verengung kuerzt den Kurztext nicht auf 200 Codepoints.",
            )
        )
    for zeichen in ("\\p{Cc}", "\\p{Cf}"):
        if zeichen not in programm:
            befunde.append(
                befund(
                    pfad,
                    anfang,
                    "befundbefehle-verengt",
                    f"{ident}: die Verengung entfernt die Zeichenklasse {zeichen!r} nicht.",
                )
            )
    for treffer in _SLICE.finditer(programm):
        if treffer.group(0) == "[0:200]":
            continue
        befunde.append(
            befund(
                pfad,
                _formzeile(form, basis, treffer.group(0)),
                "befundbefehle-verengt",
                f"{ident}: die Verengung schneidet die Befundmenge ab ({treffer.group(0)}) - "
                "gefiltert wird ausschliesslich nach dem offenen Zustand.",
            )
        )
    for treffer in _SELECT.finditer(programm):
        if not _HERKUNFTSFELD.search(treffer.group("body")):
            continue
        befunde.append(
            befund(
                pfad,
                _formzeile(form, basis, treffer.group(0)),
                "befundbefehle-verengt",
                f"{ident}: die Auswahl filtert nach der Herkunft ({treffer.group(0)}) - kein "
                "Autor- und kein Werkzeugfilter.",
            )
        )
    return befunde


def _befundbefehle(bestand: Bestand) -> list[Befund]:
    """Je Befundlesung genau ein `gh`-Aufruf in der Fangform, verengt und herkunftsoffen."""
    befunde: list[Befund] = []
    for ident, pfad in BEFUND_PFADE.items():
        if pfad not in bestand:
            befunde.append(
                Befund(
                    ort="Bestand",
                    invariante="befundbefehle-verengt",
                    text=f"{pfad} fehlt - die Befundlesung waere nicht pruefbar.",
                )
            )
            continue
        text = bestand[pfad]
        block = _abschnitt(text, ident)
        form = _fangeform(block)
        if form is None:
            befunde.append(
                befund(
                    pfad,
                    _zeile(text, f"## `{ident}`"),
                    "befundbefehle-verengt",
                    f"{ident}: keine Fangform - der Fehlerfall ginge ungefiltert in den Kontext.",
                )
            )
            continue
        basis = _zeile(text, form)
        befunde.extend(_fangform_befunde(ident, pfad, basis, form, "befundbefehle-verengt"))
        aufrufe = [zeile for zeile in form.split("\n") if "gh api" in zeile]
        if len(aufrufe) != 1:
            befunde.append(
                befund(
                    pfad,
                    basis,
                    "befundbefehle-verengt",
                    f"{ident}: {len(aufrufe)} `gh api`-Aufrufe im Befehlsblock - erwartet genau "
                    "einer.",
                )
            )
        programm = _jq_programm(form)
        if programm is None:
            befunde.append(
                befund(
                    pfad,
                    basis,
                    "befundbefehle-verengt",
                    f"{ident}: kein `--jq`-Ausdruck - der Freitext erreichte den Kontext "
                    "ungekuerzt.",
                )
            )
            continue
        befunde.extend(_jq_befunde(ident, pfad, basis, form, programm))
        if ident == "pr-reviewbefunde-lesen":
            if "gh api graphql" not in form:
                befunde.append(
                    befund(
                        pfad,
                        basis,
                        "befundbefehle-verengt",
                        f"{ident}: der Aufruf lautet nicht exakt `gh api graphql`.",
                    )
                )
            if "-f query='" not in form:
                befunde.append(
                    befund(
                        pfad,
                        basis,
                        "befundbefehle-verengt",
                        f"{ident}: die Query steht nicht als Literal in einfachen "
                        "Anfuehrungszeichen.",
                    )
                )
            if form.count("-F ") != 1 or "-F number=<MMM>" not in form:
                befunde.append(
                    befund(
                        pfad,
                        basis,
                        "befundbefehle-verengt",
                        f"{ident}: die Nummer geht nicht ausschliesslich als typisierte Variable "
                        "`-F number=` hinein.",
                    )
                )
            for marke in ("first: 100", "totalCount"):
                if form.count(marke) < 2:
                    befunde.append(
                        befund(
                            pfad,
                            basis,
                            "befundbefehle-verengt",
                            f"{ident}: {marke!r} steht nicht in beiden Verbindungen - die "
                            "Vollstaendigkeit waere nicht entscheidbar.",
                        )
                    )
        else:
            for marke in ("--paginate", "pr=<MMM>", "state=open"):
                if marke not in form:
                    befunde.append(
                        befund(
                            pfad,
                            basis,
                            "befundbefehle-verengt",
                            f"{ident}: {marke!r} fehlt im Aufruf.",
                        )
                    )
    return befunde


def _schreibwege(bestand: Bestand) -> list[Befund]:
    """Rein lesend: keine Methode, kein Body, keine Datei- oder Pipe-Ausgabe."""
    befunde: list[Befund] = []
    for ident, pfad in LESE_PFADE.items():
        if pfad not in bestand:
            continue
        text = bestand[pfad]
        form = _fangeform(_abschnitt(text, ident)) or ""
        basis = _zeile(text, form)
        # Platzhalter wie `<MMM>` tragen spitze Klammern und sind keine Umleitung; die beiden
        # gewollten Umleitungen nach `/dev/null` sind Teil der Fangform.
        ohne_platzhalter = re.sub(r"<[^>]*>", "", form)
        for muster in ("-X ", "--method", "--input", "--body", "--field", "tee ", ">>"):
            if muster in ohne_platzhalter:
                befunde.append(
                    befund(
                        pfad,
                        _formzeile(ohne_platzhalter, basis, muster),
                        "befund-kein-schreibweg",
                        f"{ident}: Schreibform {muster!r} im lesenden Aufruf.",
                    )
                )
        reste = ohne_platzhalter.replace("2>/dev/null", "").replace(">/dev/null", "")
        if ">" in reste:
            befunde.append(
                befund(
                    pfad,
                    _formzeile(reste, basis, ">"),
                    "befund-kein-schreibweg",
                    f"{ident}: die Ausgabe wird in eine Datei umgeleitet - der Befund gehoert "
                    "nirgends dauerhaft abgelegt.",
                )
            )
    return befunde


def _definitionen(bestand: Bestand, kopf: str) -> list[tuple[str, int]]:
    """Die Zeilen, an denen `kopf` **in einem umzaeunten Block** steht."""
    stellen: list[tuple[str, int]] = []
    for datei in sorted(bestand):
        if not any(datei == ort or datei.startswith(f"{ort}/") for ort in ANWEISUNGSRAUM):
            continue
        im_zaun = False
        for nummer, zeile in enumerate(bestand[datei].split("\n"), start=1):
            if zeile.startswith(_ZAUN):
                im_zaun = not im_zaun
            elif im_zaun and zeile.strip() == kopf:
                stellen.append((datei, nummer))
    return stellen


def _blockinhalt(text: str, kopfzeile: int) -> str:
    """Der Inhalt des Zaunblocks um die Kopfzeile, ohne die Zaeune."""
    zeilen = text.split("\n")
    oben = kopfzeile - 1
    while oben >= 1 and not zeilen[oben - 1].startswith(_ZAUN):
        oben -= 1
    unten = kopfzeile
    while unten < len(zeilen) and not zeilen[unten].startswith(_ZAUN):
        unten += 1
    return "\n".join(zeilen[oben:unten])


def _berichtbloecke(bestand: Bestand) -> list[Befund]:
    """Beide Berichtsbloecke je genau einmal; der Befundstand ein geschlossener Dreiklang."""
    befunde: list[Befund] = []
    for kopf, was in ((CIBLOCK, "CI-Ergebnis"), (BEFUNDBLOCK, "Befundblock")):
        stellen = _definitionen(bestand, kopf)
        if not stellen:
            befunde.append(
                Befund(
                    ort="Bestand",
                    invariante="berichtblock-einmal",
                    text=f"der {was} {kopf!r} ist nirgends definiert.",
                )
            )
            continue
        for datei, nummer in stellen:
            if len(stellen) == 1:
                continue
            befunde.append(
                befund(
                    datei,
                    nummer,
                    "berichtblock-einmal",
                    f"der {was} {kopf!r} ist {len(stellen)}-mal definiert - erwartet genau einmal.",
                )
            )
    befundbloecke = _definitionen(bestand, BEFUNDBLOCK)
    if len(befundbloecke) != 1:
        return befunde
    datei, nummer = befundbloecke[0]
    inhalt = _blockinhalt(bestand[datei], nummer)
    zeilen = inhalt.split("\n")
    stand = [i for i, zeile in enumerate(zeilen) if zeile.startswith("**Befundstand:**")]
    if len(stand) != 1:
        befunde.append(
            befund(
                datei,
                nummer,
                "berichtblock-einmal",
                f"der Befundblock fuehrt {len(stand)} Befundstand-Zeilen - erwartet genau eine.",
            )
        )
    else:
        klammer = re.search(r"<([^>]*)>", zeilen[stand[0]])
        werte = [teil.strip() for teil in klammer.group(1).split("|")] if klammer else []
        if sorted(werte) != sorted(BEFUNDSTAENDE):
            befunde.append(
                befund(
                    datei,
                    nummer + stand[0],
                    "berichtblock-einmal",
                    f"der Befundstand fuehrt {werte}, erwartet genau {list(BEFUNDSTAENDE)}.",
                )
            )
    for wert in ERGEBNISWERTE:
        for i, zeile in enumerate(zeilen):
            if not re.search(rf"\b{wert}\b", zeile):
                continue
            befunde.append(
                befund(
                    datei,
                    nummer + i,
                    "berichtblock-einmal",
                    f"der Befundblock traegt den Check-Ergebniswert {wert!r}.",
                )
            )
    return befunde


def _im_anweisungsraum(datei: str) -> bool:
    return any(datei == ort or datei.startswith(f"{ort}/") for ort in ANWEISUNGSRAUM)


def _grenzfelder(text: str) -> tuple[int, tuple[str, ...]] | None:
    """Zeile und Felder der Auswertungsgrenze - die Backtick-Token vor dem Gedankenstrich."""
    zeilen = text.split("\n")
    for index, zeile in enumerate(zeilen):
        if not zeile.startswith(GRENZE):
            continue
        rest = zeile[len(GRENZE) :]
        folge = index + 1
        while "—" not in rest and folge < len(zeilen):
            if not zeilen[folge].strip() or zeilen[folge].startswith("**"):
                break
            rest += " " + zeilen[folge]
            folge += 1
        return index + 1, tuple(re.findall(r"`([^`\n]+)`", rest.split("—", 1)[0]))
    return None


def _hinter_klammer(tokens: list[tuple[int, str]], index: int) -> int:
    """Der Index hinter der Klammer, die bei `index` oeffnet - Argumente sind keine Felder."""
    tiefe = 0
    for folge in range(index, len(tokens)):
        if tokens[folge][1] == "(":
            tiefe += 1
        elif tokens[folge][1] == ")":
            tiefe -= 1
            if tiefe == 0:
                return folge + 1
    return len(tokens)


def _query_lesen(query: str) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    """Blattfelder und Formbefunde eines Query-Literals, je mit dem Offset im Literal.

    Streng: Ein Alias, eine Direktive, ein benanntes Fragment und jedes unbekannte Zeichen sind
    Befunde, keine Lesart - sonst stuende ein Feld unter anderem Namen ausserhalb der Grenze.
    """
    tokens: list[tuple[int, str]] = []
    fehler: list[tuple[int, str]] = []
    position = 0
    while position < len(query):
        treffer = _GQL_TOKEN.match(query, position)
        if treffer is None:
            fehler.append((position, f"unbekanntes Zeichen {query[position]!r}"))
            position += 1
            continue
        if treffer.group("tok"):
            tokens.append((position, treffer.group("tok")))
        position = treffer.end()
    blaetter: list[tuple[int, str]] = []
    tiefe = 0
    index = 0
    while index < len(tokens):
        ort, tok = tokens[index]
        folge = tokens[index + 1][1] if index + 1 < len(tokens) else ""
        if tok == "(":
            index = _hinter_klammer(tokens, index)
            continue
        if tok == "{":
            tiefe += 1
        elif tok == "}":
            tiefe -= 1
        elif tok == "@":
            fehler.append((ort, "Direktive"))
        elif tok == "...":
            if folge == "on":
                index += 3
                continue
            if folge != "{":
                fehler.append((ort, f"benanntes Fragment {folge!r}"))
                index += 2
                continue
        elif _NAME.fullmatch(tok):
            if tiefe == 0:
                if tok == "fragment":
                    fehler.append((ort, "Fragmentdefinition"))
            elif folge == ":":
                fehler.append((ort, f"Alias {tok!r}"))
            else:
                naechstes = _hinter_klammer(tokens, index + 1) if folge == "(" else index + 1
                if naechstes >= len(tokens) or tokens[naechstes][1] != "{":
                    blaetter.append((ort, tok))
        index += 1
    return blaetter, fehler


def _query_befunde(text: str, form: str, basis: int, beginn: int, query: str) -> list[Befund]:
    """Die Query: Typ `query`, eine Variable, das Ziel als Literal, Blattfelder gleich Grenze."""
    inv = "reviewstand-verengt"
    befunde: list[Befund] = []

    def an(offset: int, satz: str) -> None:
        zeile = basis + form.count("\n", 0, beginn + offset)
        befunde.append(befund(REVIEWSTAND_PFAD, zeile, inv, f"{REVIEWSTAND}: {satz}"))

    if not re.match(r"\s*query\s*\(\s*\$number\s*:\s*Int!\s*\)\s*\{", query):
        an(0, "die Query ist nicht vom Typ `query` mit `$number: Int!` als einziger Variable.")
    if set(re.findall(r"\$(\w+)", query)) != {"number"}:
        an(0, "die Query traegt eine andere Variable als `$number`.")
    for marke in (
        'repository(owner: "TheRealKoller", name: "photosort")',
        "itemTypes: [REVIEW_REQUESTED_EVENT]",
    ):
        if marke not in query:
            an(0, f"{marke!r} fehlt in der Query.")
    for marke in ("first: 100", "hasNextPage"):
        if query.count(marke) != 2:
            an(0, f"{marke!r} steht nicht genau zweimal - je Verbindung einmal.")
    blaetter, fehler = _query_lesen(query)
    for offset, satz in fehler:
        an(offset, f"der strenge Leser lehnt die Query ab: {satz}.")
    grenze = _grenzfelder(text)
    if grenze is None:
        befunde.append(
            befund(
                REVIEWSTAND_PFAD,
                _zeile(text, f"## `{REVIEWSTAND}`"),
                inv,
                f"{REVIEWSTAND}: keine {GRENZE}-Zeile - die Blattfelder haetten kein Gegenstueck.",
            )
        )
        return befunde
    grenzzeile, felder = grenze
    for offset, name in blaetter:
        if name not in felder:
            an(offset, f"das Blattfeld `{name}` liegt ausserhalb der Auswertungsgrenze {felder}.")
    for feld in sorted(set(felder) - {name for _, name in blaetter}):
        befunde.append(
            befund(
                REVIEWSTAND_PFAD,
                grenzzeile,
                inv,
                f"{REVIEWSTAND}: die Grenze nennt `{feld}`, die Query fordert es nicht an.",
            )
        )
    return befunde


def _reviewstand_jq(form: str, basis: int, programm: str) -> list[Befund]:
    """Copilot nur ueber Typ und Literal; vollstaendig nur bei `hasNextPage == false`."""
    inv = "reviewstand-verengt"
    befunde: list[Befund] = []
    jq_beginn = form.find(_JQ_ANFANG) + len(_JQ_ANFANG)

    def an(offset: int, satz: str) -> None:
        zeile = basis + form.count("\n", 0, jq_beginn + offset)
        befunde.append(befund(REVIEWSTAND_PFAD, zeile, inv, f"{REVIEWSTAND}: {satz}"))

    if programm.count(COPILOT_LOGIN) != 1:
        an(max(programm.find(COPILOT_LOGIN), 0), "das Copilot-Literal steht nicht genau einmal.")
    definition = next(
        (
            treffer
            for treffer in re.finditer(r"def\s+(?P<name>\w+)\s*:(?P<rumpf>[^;]*);", programm)
            if COPILOT_LOGIN in treffer.group("rumpf")
        ),
        None,
    )
    if definition is None:
        an(0, "das Literal steht in keiner `def` - die Zaehlstellen pruefen nicht dasselbe.")
    else:
        if not re.search(r'\.__typename\s*==\s*"Bot"', definition.group("rumpf")):
            an(definition.start(), 'die `def` prueft den Typ `"Bot"` nicht.')
        anzahl = programm.count(f"select({definition.group('name')})")
        if anzahl != 2:
            an(definition.start(), f"die `def` zaehlt an {anzahl} statt an beiden Stellen.")
    streng = list(re.finditer(r"hasNextPage\s*==\s*false", programm))
    if len(streng) != 2:
        an(
            max(programm.find("hasNextPage"), 0),
            f"`hasNextPage == false` steht {len(streng)}-mal - je Verbindung einmal, streng.",
        )
    for lose in (re.compile(r"!="), re.compile(r"\bnot\b")):
        for treffer in lose.finditer(programm):
            an(treffer.start(), f"lose Pruefung {treffer.group(0)!r} - verglichen wird streng.")
    return befunde


def _reviewstand_befunde(bestand: Bestand) -> list[Befund]:
    """Die Copilot-Lesung: Fangform, Query gleich Grenze, Zaehlung ueber Typ und Literal."""
    inv = "reviewstand-verengt"
    if REVIEWSTAND_PFAD not in bestand:
        return [
            Befund(
                ort="Bestand",
                invariante=inv,
                text=f"{REVIEWSTAND_PFAD} fehlt - die Copilot-Lesung waere nicht pruefbar.",
            )
        ]
    text = bestand[REVIEWSTAND_PFAD]
    form = _fangeform(_abschnitt(text, REVIEWSTAND))
    if form is None:
        return [
            befund(
                REVIEWSTAND_PFAD,
                _zeile(text, f"## `{REVIEWSTAND}`"),
                inv,
                f"{REVIEWSTAND}: keine Fangform - der Fehlerfall ginge ungefiltert in den Kontext.",
            )
        ]
    basis = _zeile(text, form)
    befunde = _fangform_befunde(REVIEWSTAND, REVIEWSTAND_PFAD, basis, form, inv)

    def an(ausschnitt: str, satz: str) -> None:
        zeile = _formzeile(form, basis, ausschnitt)
        befunde.append(befund(REVIEWSTAND_PFAD, zeile, inv, f"{REVIEWSTAND}: {satz}"))

    if form.count("gh api") != 1 or "gh api graphql" not in form:
        an("gh api", "der Aufruf ist nicht genau ein `gh api graphql`.")
    if form.count("-f ") != 1 or _QUERY_ANFANG not in form:
        an("-f ", "die Query steht nicht als einziges Literal in einfachen Anfuehrungszeichen.")
    if form.count("-F ") != 1 or "-F number=<MMM>" not in form:
        an("-F ", "die Nummer geht nicht ausschliesslich als `-F number=<MMM>` hinein.")
    for verboten in VERBOTENE_FORMEN:
        if verboten in form:
            an(verboten, f"verbotene Form {verboten!r} im Aufruf.")
    beginn = form.find(_QUERY_ANFANG)
    if beginn != -1:
        beginn += len(_QUERY_ANFANG)
        ende = form.find("'", beginn)
        query = form[beginn:] if ende == -1 else form[beginn:ende]
        befunde.extend(_query_befunde(text, form, basis, beginn, query))
    programm = _jq_programm(form)
    if programm is None:
        an(_JQ_ANFANG, "kein `--jq`-Ausdruck - die Antwort erreichte den Kontext ungezaehlt.")
    else:
        befunde.extend(_reviewstand_jq(form, basis, programm))
    return befunde


def _copilot_ergebnis(bestand: Bestand) -> list[Befund]:
    """Der Berichtsblock genau einmal umzaeunt; sein Ergebnis genau die fuenf festen Werte."""
    inv = "copilot-ergebnis-geschlossen"
    stellen = _definitionen(bestand, COPILOTBLOCK)
    if not stellen:
        return [
            Befund(
                ort="Bestand",
                invariante=inv,
                text=f"der Block {COPILOTBLOCK!r} ist nirgends umzaeunt definiert.",
            )
        ]
    if len(stellen) > 1:
        return [
            befund(
                datei,
                nummer,
                inv,
                f"der Block {COPILOTBLOCK!r} ist {len(stellen)}-mal definiert - erwartet genau "
                "einmal.",
            )
            for datei, nummer in stellen
        ]
    datei, nummer = stellen[0]
    zeilen = _blockinhalt(bestand[datei], nummer).split("\n")
    kopf = next(i for i, zeile in enumerate(zeilen) if zeile.strip() == COPILOTBLOCK)
    ergebnis = [i for i, zeile in enumerate(zeilen) if zeile.startswith("**Ergebnis:**")]
    if len(ergebnis) != 1:
        return [
            befund(
                datei,
                nummer,
                inv,
                f"der Block fuehrt {len(ergebnis)} Ergebnis-Zeilen - erwartet genau eine.",
            )
        ]
    klammer = re.search(r"<([^>]*)>", zeilen[ergebnis[0]])
    werte = [teil.strip() for teil in klammer.group(1).split("|")] if klammer else []
    if sorted(werte) == sorted(COPILOT_ERGEBNISSE):
        return []
    return [
        befund(
            datei,
            nummer + ergebnis[0] - kopf,
            inv,
            f"das Ergebnis fuehrt {werte}, erwartet genau {list(COPILOT_ERGEBNISSE)}.",
        )
    ]


def _ausgangsstand(bestand: Bestand) -> list[Befund]:
    """In Schritt 7 liegt die erste Lesung vor der ersten Anforderung - ueber Zeichenoffsets."""
    inv = "ausgangsstand-vor-anforderung"
    if SHIP_FEATURE not in bestand:
        return [Befund(ort="Bestand", invariante=inv, text=f"{SHIP_FEATURE} fehlt.")]
    text = bestand[SHIP_FEATURE]
    beginn = text.find(SCHRITT_SIEBEN)
    if beginn == -1:
        return [befund(SHIP_FEATURE, 1, inv, f"{SCHRITT_SIEBEN!r} fehlt.")]
    ende = text.find("\n## ", beginn + 1)
    abschnitt = text[beginn:] if ende == -1 else text[beginn:ende]
    lesung = abschnitt.find(f"`{REVIEWSTAND}`")
    anforderung = abschnitt.find(f"`{ANFORDERN}`")
    if lesung == -1 or anforderung == -1:
        return [
            befund(
                SHIP_FEATURE,
                zeile_an(text, beginn),
                inv,
                f"Schritt 7 nennt `{REVIEWSTAND}` oder `{ANFORDERN}` nicht.",
            )
        ]
    if anforderung < lesung:
        return [
            befund(
                SHIP_FEATURE,
                zeile_an(text, beginn + anforderung),
                inv,
                f"`{ANFORDERN}` steht in Schritt 7 vor dem Ausgangsstand `{REVIEWSTAND}`.",
            )
        ]
    return []


def _copilot_warten(bestand: Bestand) -> list[Befund]:
    """Die Phasentabelle genau einmal; Ankunft und Review mit endlicher Dauer und Abstand."""
    inv = "copilot-warten-endlich"
    tabellen = [
        (datei, nummer)
        for datei in sorted(bestand)
        if _im_anweisungsraum(datei)
        for nummer, zeile in enumerate(bestand[datei].split("\n"), start=1)
        if zeile.startswith(PHASENKOPF)
    ]
    if not tabellen:
        return [Befund(ort="Bestand", invariante=inv, text="die Phasentabelle fehlt.")]
    if len(tabellen) > 1:
        return [
            befund(datei, nummer, inv, f"die Phasentabelle steht {len(tabellen)}-mal.")
            for datei, nummer in tabellen
        ]
    datei, kopf = tabellen[0]
    zeilen = bestand[datei].split("\n")
    reihen: dict[str, tuple[int, list[str]]] = {}
    for nummer in range(kopf + 2, len(zeilen) + 1):
        zeile = zeilen[nummer - 1]
        if not zeile.startswith("|"):
            break
        zellen = [zelle.strip() for zelle in zeile.split("|")[1:-1]]
        if zellen:
            reihen[zellen[0]] = (nummer, zellen)
    befunde: list[Befund] = []
    for phase in PHASEN:
        if phase not in reihen:
            befunde.append(befund(datei, kopf, inv, f"die Phase {phase!r} fehlt in der Tabelle."))
            continue
        nummer, zellen = reihen[phase]
        if len(zellen) < 3 or not all(_DAUER.search(zelle) for zelle in zellen[1:3]):
            befunde.append(
                befund(
                    datei,
                    nummer,
                    inv,
                    f"die Phase {phase!r} traegt keine endliche Dauer und keinen endlichen "
                    f"Leseabstand: {zellen[1:]}.",
                )
            )
    return befunde


def pruefe(bestand: Bestand) -> list[Befund]:
    """Alle Aussagen des Wartepunkts ueber einem Bestand."""
    return (
        _warten(bestand)
        + _anker(bestand)
        + _befundlesung(bestand)
        + _befundbefehle(bestand)
        + _schreibwege(bestand)
        + _berichtbloecke(bestand)
        + _reviewstand_befunde(bestand)
        + _copilot_ergebnis(bestand)
        + _ausgangsstand(bestand)
        + _copilot_warten(bestand)
    )


def test_der_bestand_wartet_blockierend_und_endlich() -> None:
    """Der lebende Bestand haelt alle Invarianten; Verletzungen belegt `mutationen.py`."""
    befunde = pruefe(Bestand.aus_arbeitsbaum())

    assert not befunde, "Wartepunkt-Befunde: " + "; ".join(f.meldung for f in befunde)


# --- Der ausfuehrende Pruefer: das `--jq`-Literale gegen Fixtures ---------------------------


def _programm(ident: str) -> str:
    """Der `--jq`-Ausdruck der Operation - gelesen aus der Datei, nie im Test nachgebaut."""
    pfad = LESE_PFADE[ident]
    form = _fangeform(_abschnitt(Bestand.aus_arbeitsbaum()[pfad], ident))
    assert form is not None, f"{pfad}: keine Fangform gefunden."
    programm = _jq_programm(form)
    assert programm is not None, f"{pfad}: kein `--jq`-Ausdruck gefunden."
    return programm


def _ausfuehren(programm: str, dokument: object) -> list[dict[str, object]]:
    """Das Literal gegen ein Dokument; fehlt `jq`, scheitert der Test laut statt zu skippen."""
    ergebnis = subprocess.run(
        ["jq", "-r", programm],
        input=json.dumps(dokument),
        capture_output=True,
        text=True,
        check=True,
    )
    return [json.loads(zeile) for zeile in ergebnis.stdout.split("\n") if zeile.strip()]


def _review(threads: list[dict[str, object]], reviews: list[dict[str, object]]) -> dict:
    return {
        "data": {
            "repository": {
                "pullRequest": {
                    "reviewThreads": {"totalCount": len(threads), "nodes": threads},
                    "latestOpinionatedReviews": {"totalCount": len(reviews), "nodes": reviews},
                }
            }
        }
    }


def _thread(
    *,
    path: str = "backend/src/a.py",
    line: int | None = 12,
    autor: str = "copilot-pull-request-reviewer",
    text: str = "ein Befund",
    aufgeloest: bool = False,
    veraltet: bool = False,
) -> dict[str, object]:
    return {
        "isResolved": aufgeloest,
        "isOutdated": veraltet,
        "comments": {
            "nodes": [
                {
                    "path": path,
                    "line": line,
                    "url": "https://example.invalid/thread",
                    "author": {"login": autor},
                    "bodyText": text,
                }
            ]
        },
    }


def _reviewstand(
    *, autor: str = "copilot-pull-request-reviewer", zustand: str = "CHANGES_REQUESTED"
) -> dict[str, object]:
    return {
        "state": zustand,
        "url": "https://example.invalid/review",
        "author": {"login": autor},
        "bodyText": "bitte ändern",
    }


def _review_ausgabe(dokument: object) -> tuple[list[dict[str, object]], dict[str, object]]:
    ausgabe = _ausfuehren(_programm("pr-reviewbefunde-lesen"), dokument)
    return ausgabe[:-1], ausgabe[-1]


def _scan_ausgabe(dokument: object) -> list[dict[str, object]]:
    return _ausfuehren(_programm("pr-scanbefunde-lesen"), dokument)


def _alert(
    *,
    nummer: int = 7,
    zustand: str = "open",
    werkzeug: str = "CodeQL",
    stufe: str | None = "medium",
    regel: str = "Uncontrolled data used in path expression",
    meldung: str | None = "Path injection",
    pfad: str | None = "backend/src/x.py",
    zeile: int | None = 42,
) -> dict[str, object]:
    """Ein Code-Scanning-Alert in der Form des REST-Endpunkts."""
    instance: dict[str, object] = {"location": {"path": pfad, "start_line": zeile}}
    if meldung is not None:
        instance["message"] = {"text": meldung}
    return {
        "number": nummer,
        "state": zustand,
        "tool": {"name": werkzeug},
        "rule": {"description": regel, "security_severity_level": stufe},
        "most_recent_instance": instance,
        "html_url": f"https://example.invalid/alert/{nummer}",
    }


def test_der_kurztext_entsteht_mechanisch_im_jq() -> None:
    """200 Codepoints, Zeilentrenner als Leerzeichen, `Cf` entfernt, Leerraum gefaltet."""
    grenze = "x" * 199 + "😀" + "y"
    befunde, _ = _review_ausgabe(
        _review(
            [
                _thread(text="Zeile1\nZeile2\u0007\u200e  ok"),
                _thread(text=grenze),
                _thread(text="\u0007\u0000"),
            ],
            [],
        )
    )

    assert [befund["text"] for befund in befunde] == [
        "Zeile1 Zeile2 ok",
        "x" * 199 + "😀",
        "Befund ohne darstellbaren Text",
    ]


def test_nur_offene_befunde_erscheinen() -> None:
    """Aufgeloester Thread und `APPROVED`/`DISMISSED` fehlen; `CHANGES_REQUESTED` erscheint."""
    befunde, summe = _review_ausgabe(
        _review(
            [
                _thread(aufgeloest=True, text="erledigt"),
                _thread(veraltet=True, autor="github-advanced-security[bot]"),
                _thread(autor="TheRealKoller", text="eigener Befund"),
            ],
            [
                _reviewstand(),
                _reviewstand(autor="zweitgutachter"),
                _reviewstand(zustand="APPROVED"),
                _reviewstand(zustand="DISMISSED"),
            ],
        )
    )

    assert sorted({befund["herkunft"] for befund in befunde}) == [
        "TheRealKoller",
        "copilot-pull-request-reviewer",
        "github-advanced-security[bot]",
        "zweitgutachter",
    ]
    veraltet = [befund for befund in befunde if befund["veraltet"]]
    assert [befund["herkunft"] for befund in veraltet] == ["github-advanced-security[bot]"]
    assert summe == {
        "threads": 2,
        "threadsGelesen": 3,
        "threadsGesamt": 3,
        "reviews": 2,
        "reviewsGelesen": 4,
        "reviewsGesamt": 4,
    }


def test_eine_fehlende_zeilennummer_bleibt_ein_befund() -> None:
    befunde, _ = _review_ausgabe(_review([_thread(line=None)], []))

    assert len(befunde) == 1
    assert befunde[0]["zeile"] is None
    assert befunde[0]["pfad"] == "backend/src/a.py"


def test_hundert_knoten_bei_totalcount_101_erscheinen_vollstaendig() -> None:
    """Das `--jq` schneidet die Menge nicht ab; die Vollstaendigkeit entscheidet `totalCount`."""
    threads = [_thread(path=f"datei-{nummer}.py") for nummer in range(100)]
    dokument = _review(threads, [])
    dokument["data"]["repository"]["pullRequest"]["reviewThreads"]["totalCount"] = 101

    befunde, summe = _review_ausgabe(dokument)

    assert len(befunde) == 100
    assert summe == {
        "threads": 100,
        "threadsGelesen": 100,
        "threadsGesamt": 101,
        "reviews": 0,
        "reviewsGelesen": 0,
        "reviewsGesamt": 0,
    }


def test_ein_aufgeloester_thread_haelt_den_totalcount_hoch_und_bleibt_vollstaendig() -> None:
    """Der Ausgangsfall: `totalCount` zaehlt auch, was die Verengung zu Recht verwirft."""
    befunde, summe = _review_ausgabe(
        _review(
            [_thread(text="offen"), _thread(aufgeloest=True, text="erledigt")],
            [_reviewstand(zustand="APPROVED")],
        )
    )

    assert [befund["text"] for befund in befunde] == ["offen"]
    assert summe["threads"] == 1
    assert summe["threadsGelesen"] == summe["threadsGesamt"] == 2
    assert summe["reviews"] == 0
    assert summe["reviewsGelesen"] == summe["reviewsGesamt"] == 1


def test_scanbefunde_offen_stufe_und_fallbackkette() -> None:
    befunde = _scan_ausgabe(
        [
            _alert(),
            _alert(nummer=8, zustand="fixed", meldung="weg"),
            _alert(nummer=9, werkzeug="Semgrep", stufe=None, meldung=None, regel="Nur Regeltext"),
        ]
    )

    assert [befund["number"] for befund in befunde] == [7, 9]
    assert [befund["tool"] for befund in befunde] == ["CodeQL", "Semgrep"]
    assert [befund["stufe"] for befund in befunde] == ["medium", None]
    assert [befund["text"] for befund in befunde] == ["Path injection", "Nur Regeltext"]


def test_scanbefunde_mit_unterdrueckter_meldung_bleiben_sichtbar() -> None:
    """Ein Befund ohne darstellbaren Text erscheint mit dem festen Ersatztext und Fundstelle."""
    alert = _alert(meldung="\u0007\u200b", regel="")
    alert["most_recent_instance"] = {"location": {"path": None, "start_line": None}}

    befunde = _scan_ausgabe([alert])

    assert len(befunde) == 1
    assert befunde[0]["text"] == "Befund ohne darstellbaren Text"
    assert befunde[0]["pfad"] is None


def test_scanbefund_regeltext_erscheint_nur_gekuerzt_als_text() -> None:
    """`rule.description` ist Quelle, kein Ausgabefeld; `pfad`/`tool` tragen keine Steuerzeichen."""
    regel = "R" * 150 + "\u0007\u200e" + "R" * 150
    alert = _alert(meldung=None, regel=regel, werkzeug="Code\u200eQL", pfad="backend/\u200ex.py")

    befunde = _scan_ausgabe([alert])

    assert len(befunde) == 1
    eintrag = befunde[0]
    assert "regel" not in eintrag
    assert eintrag["text"] == "R" * 150 + " " + "R" * 49
    assert len(str(eintrag["text"])) == 200
    assert eintrag["tool"] == "CodeQL"
    assert eintrag["pfad"] == "backend/x.py"


def test_die_verengung_wird_je_seite_angewandt() -> None:
    """`--paginate --jq` wertet je Seite aus: zwei Seiten ergeben beide Mengen, nichts zaehlt neu."""
    erste = _scan_ausgabe([_alert(nummer=1), _alert(nummer=2)])
    zweite = _scan_ausgabe([_alert(nummer=3)])

    assert [befund["number"] for befund in erste] == [1, 2]
    assert [befund["number"] for befunde in (erste, zweite) for befund in befunde] == [1, 2, 3]


# --- Die Copilot-Lesung: das `--jq`-Literal von `pr-reviewstand-lesen` gegen Fixtures ----------

_COPILOT = {"__typename": "Bot", "login": COPILOT_LOGIN}
_NULLLESUNG = {"anfragen": 0, "reviews": 0, "vollstaendig": True}


def _reviewstand_dokument(
    angefordert: list[object],
    autoren: list[object],
    *,
    weitere_anfragen: object = False,
    weitere_reviews: object = False,
) -> dict:
    """Eine Antwort in der Form der am 2026-12-17 gemessenen Abfrage."""
    return {
        "data": {
            "repository": {
                "pullRequest": {
                    "timelineItems": {
                        "pageInfo": {"hasNextPage": weitere_anfragen},
                        "nodes": [{"requestedReviewer": wer} for wer in angefordert],
                    },
                    "reviews": {
                        "pageInfo": {"hasNextPage": weitere_reviews},
                        "nodes": [{"author": wer} for wer in autoren],
                    },
                }
            }
        }
    }


def _reviewstand_ausgabe(dokument: object) -> dict[str, object]:
    ausgabe = _ausfuehren(_programm(REVIEWSTAND), dokument)
    assert len(ausgabe) == 1, f"erwartet genau eine Zeile, erhalten {ausgabe}"
    return ausgabe[0]


def test_die_form_von_695_ergibt_angekommen_und_vorliegend() -> None:
    """Ein Ereignis und ein Review von Copilot, daneben ein Mensch: eins, eins, vollstaendig."""
    mensch = {"__typename": "User", "login": "TheRealKoller"}

    lesung = _reviewstand_ausgabe(_reviewstand_dokument([_COPILOT], [mensch, _COPILOT]))

    assert lesung == {"anfragen": 1, "reviews": 1, "vollstaendig": True}
    assert type(lesung["anfragen"]) is int
    assert type(lesung["reviews"]) is int
    assert type(lesung["vollstaendig"]) is bool


def test_leere_listen_ergeben_eine_gueltige_nulllesung() -> None:
    """Die Form von #619: weder Ereignis noch Review - eine gueltige Null, kein Lesefehler."""
    assert _reviewstand_ausgabe(_reviewstand_dokument([], [])) == _NULLLESUNG


def test_nur_ein_bot_mit_dem_literal_zaehlt() -> None:
    """Gleicher Name als Nutzer oder Team, fremde Bot-Schreibweisen und leere Knoten zaehlen nicht."""
    fremde: list[object] = [
        {"__typename": "User", "login": COPILOT_LOGIN},
        {"__typename": "Team", "login": COPILOT_LOGIN},
        {"__typename": "Bot", "login": "Copilot"},
        {"__typename": "Bot", "login": f"{COPILOT_LOGIN}[bot]"},
        None,
        {},
    ]

    assert _reviewstand_ausgabe(_reviewstand_dokument(fremde, fremde)) == _NULLLESUNG


def test_zwei_copilot_ereignisse_zaehlen_zwei() -> None:
    """Ein wieder geoeffneter Pull Request traegt die fruehere Runde mit - gezaehlt wird alles."""
    lesung = _reviewstand_ausgabe(_reviewstand_dokument([_COPILOT, _COPILOT], [_COPILOT]))

    assert lesung == {"anfragen": 2, "reviews": 1, "vollstaendig": True}


_FEHLT = object()


@pytest.mark.parametrize("verbindung", ["timelineItems", "reviews"])
@pytest.mark.parametrize("weiter", [True, None, _FEHLT], ids=["true", "null", "fehlt"])
def test_eine_offene_oder_unbelegte_seite_ist_nie_vollstaendig(
    verbindung: str, weiter: object
) -> None:
    """`hasNextPage` wird streng mit `false` verglichen: `true`, `null` und Fehlen sind unvollstaendig."""
    dokument = _reviewstand_dokument([_COPILOT], [_COPILOT])
    seite = dokument["data"]["repository"]["pullRequest"][verbindung]["pageInfo"]
    if weiter is _FEHLT:
        del seite["hasNextPage"]
    else:
        seite["hasNextPage"] = weiter

    assert _reviewstand_ausgabe(dokument)["vollstaendig"] is False


@pytest.mark.parametrize(
    "dokument",
    [{"data": {"repository": {"pullRequest": None}}}, {"data": None}],
    ids=["pullRequest-null", "data-null"],
)
def test_ein_unvollstaendiges_dokument_ergibt_nie_eine_nulllesung(dokument: object) -> None:
    """Ohne Pull Request scheitert das `--jq`, statt Nullen auszugeben - die Fangform faengt das."""
    ergebnis = subprocess.run(
        ["jq", "-r", _programm(REVIEWSTAND)],
        input=json.dumps(dokument),
        capture_output=True,
        text=True,
        check=False,
    )

    assert ergebnis.returncode != 0
    zeilen = [zeile for zeile in ergebnis.stdout.split("\n") if zeile.strip()]
    assert all(json.loads(zeile) != _NULLLESUNG for zeile in zeilen)
