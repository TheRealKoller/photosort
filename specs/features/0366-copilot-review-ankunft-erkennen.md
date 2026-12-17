# 0366 - Copilot-Review: Ankunft und Vorliegen verlässlich erkennen

**Status:** Implemented ([PR #696](https://github.com/TheRealKoller/photosort/pull/696))
**Erstellt:** 2026-12-17
**Bezug:** [Issue #366](https://github.com/TheRealKoller/photosort/issues/366), ADR [`0162`](../decisions/0162-copilot-review-ankunft-am-anforderungsereignis-erkennen.md)

Die Spec liegt über dem Richtwert von rund 200 Zeilen, weil die Umsetzung drei Skill-Dateien, zwei
ADR-Kopfzeilen und vier neue Wächter-Invarianten mit Mutationen umfasst, die der `developer` ohne
GitHub-Zugriff vollständig aus dieser Datei entnehmen muss.

## Ziel

Nach dem Eröffnen eines Pull Requests mit Code fordert der Entwicklungsablauf ein Copilot-Review an.
Danach prüft er, ob die Anforderung angekommen ist und ob das Review vorliegt. Diese Prüfung stützt
sich auf eine Angabe, in der Copilot nie erscheint, auch nicht direkt nach einer erfolgreichen
Anforderung. Beobachtet wurde das an PR #362. Daraus folgen zwei Fehler. Erstens wird eine
angekommene Anforderung für gescheitert gehalten und ein zweites Mal über einen anderen Weg
gestellt. Zweitens schlägt die Regel „Anforderung nicht sichtbar → Guthaben erschöpft, Befund an
Daniel“ bei jeder Anforderung an. Ein Befund, der immer kommt, wird überlesen, und ein tatsächlich
erschöpftes Guthaben fällt dann nicht mehr auf.

Ziel ist, dass Daniel einen Befund zum Copilot-Review nur bekommt, wenn wirklich etwas fehlt. Am
Wortlaut soll er erkennen, was fehlt. Außerdem wird festgelegt, was gilt, wenn das Review ausbleibt.

## User Story

Als Daniel möchte ich, dass der Ablauf nach dem Anfordern des Copilot-Reviews verlässlich erkennt,
ob die Anforderung angekommen ist und ob das Review vorliegt. So bekomme ich nur bei einem echten
Ausfall einen Befund, und keine Anforderung wird doppelt gestellt.

## Akzeptanzkriterien

- [ ] **AK 1:** Kommt eine Anforderung an, erkennt der Ablauf das innerhalb der Ankunftsphase als
  „angekommen“, noch bevor er auf das Review wartet. Daniel bekommt dazu keinen Befund.
  *(Wirkungsprüfung des `--jq` an einer Antwort in der Form von #695; Wächter
  `ausgangsstand-vor-anforderung`.)*
- [ ] **AK 2:** Kommt eine Anforderung nicht an (z. B. wegen erschöpften Copilot-Guthabens), lautet
  das Ergebnis am Ende der Ankunftsphase `nicht angekommen`. Auf das Review wird nicht gewartet.
  *(Wirkungsprüfung: leere Listen ergeben eine gültige Null-Lesung; an #619 gemessen.)*
- [ ] **AK 3:** Hat ein Weg eine Anforderung angenommen, wird sie über keinen anderen Weg
  wiederholt, auch wenn ihre Ankunft noch nicht erkennbar ist. *(Sichtprüfung; siehe Teststrategie.)*
- [ ] **AK 4:** Liegt das Copilot-Review vor, erkennt der Ablauf das und geht zum Auswerten der
  Kommentare über.
- [ ] **AK 5:** Die Wartezeit auf das Review ist eine feste Dauer und steht an genau einer Stelle.
  Liegt bis dahin kein Review vor, lautet das Ergebnis
  `angekommen, kein Review bis Wartezeitende`. Der Ablauf geht ohne Copilot-Review mit Schritt 8
  weiter, der PR bleibt offen. *(Wächter `copilot-warten-endlich`, `copilot-ergebnis-geschlossen`.)*
- [ ] **AK 6:** Die Ergebnisse `nicht angekommen`, `angekommen, kein Review bis Wartezeitende` und
  `Stand nicht feststellbar` sind am Wortlaut unterscheidbar. Ein Lesefehlschlag oder eine
  unvollständige Lesung ergibt nie `nicht angekommen`. *(Fangform; ein unvollständiges Dokument
  ergibt nie `{0,0,true}`; eine nicht existierende PR-Nummer ergibt `nicht festgestellt`, am
  2026-12-17 gemessen.)*
- [ ] **AK 7:** Für Ankunft und Vorliegen liest der Ablauf keinen fremden Freitext. Copilot gilt nur
  über den Typ `Bot` und das Login-Literal aus dem Katalogtext. *(Wächter `reviewstand-verengt`:
  Blattfelder der Query sind gleich der Auswertungsgrenze.)*
- [ ] **AK 8:** Katalog und `ship-feature` enthalten keine durch #362 widerlegte Aussage mehr; es
  gibt kein `reviewRequests` als Quelle. Die Aussage zur Erkennung erschöpften Guthabens trägt
  Messung und Datum.

## Datenmodell-Bezug

Keiner. Betroffen sind ausschließlich Ablauf-Skills, Katalog, ADR-Kopfzeilen, Konzepte und Wächter
unter `scripts/tests/`.

## Architektur / Umsetzung

**ADR:** [`0162`](../decisions/0162-copilot-review-ankunft-am-anforderungsereignis-erkennen.md). Sie
ergänzt ADR 0061 und ADR 0154 und löst darin einzelne, benannte Sätze ab.

### Ansatz

- **Eine typisierte GraphQL-Abfrage beantwortet beide Fragen.** „Angekommen“ zählt
  `ReviewRequestedEvent`-Knoten, deren `requestedReviewer` ein `Bot` mit dem Login
  `copilot-pull-request-reviewer` ist. „Liegt vor“ zählt `reviews`-Knoten mit demselben `Bot` als
  `author`. `reviewRequests` wird nicht mehr gelesen.
- **Ausgangsstand statt Zeitstempel.** Unmittelbar vor dem Anfordern wird einmal gelesen (A0, R0).
  „Angekommen“ heißt: mehr Ereignisse als A0. „Liegt vor“ heißt: mehr Reviews als R0.
- **Vollständig** heißt `hasNextPage == false` an beiden Verbindungen. `totalCount` wird nicht
  angefordert, weil es an der gefilterten Verbindung ungefiltert zählt.
- **Gültige Lesung:** Die Ausgabe ist nicht `nicht festgestellt` und trägt `vollstaendig: true`.
  Ein positiver Zustand entsteht an der ersten gültigen Lesung, die ihn zeigt. Ein negatives Ergebnis
  am Phasenende entsteht nur, wenn die letzte Lesung der Phase gültig war; sonst lautet es
  `Stand nicht feststellbar`. Gescheiterte Zwischenlesungen werden übergangen.
- **Angenommen heißt erledigt (AK 3).** Nach Annahme folgt kein weiterer Anforderungsversuch auf
  keinem Weg. `copilot-review-anfordern` kommt in die Ausnahmeliste der Wegleiter-Regel 4: Bei einem
  mehrdeutigen Fehlschlag läuft vor einem Wegwechsel die ganze Ankunftsphase. Angekommen bedeutet
  angenommen. Ist die letzte Lesung gültig und nichts angekommen, wird der nächste Weg versucht. Ohne
  gültigen Ausgangsstand oder bei nicht feststellbarem Stand gibt es keinen Wegwechsel.
- **Zeitregime: Lesen in festen Abständen**, die Zahlen stehen genau einmal in `ship-feature`
  Schritt 7:

| Phase | Zeitraum ab Annahme der Anforderung | Leseabstand |
|---|---|---|
| Ankunft | 60 Sekunden (erste Lesung nach 10 s, letzte bei 60 s) | 10 Sekunden |
| Review | 15 Minuten (letzte Lesung bei 15 min) | 30 Sekunden |

### Betroffene Dateien

1. **`.claude/skills/github-access/operationen/pr-reviewstand-lesen.md`**, neu gefasst:
   - `**Wege:** `gh``. Die Zeile `**Kein `mcp`-Weg:**` begründet: Kein MCP-Werkzeug liefert
     Anforderungsereignisse typisiert, und die Review-Werkzeuge liefern den Review-Text mit.
   - `**Auswertungsgrenze:** `__typename`, `login`, `hasNextPage` — und nichts sonst.`
   - `**Aufrufer:**` `ship-feature` Schritt 7 (Ausgangsstand, Ankunft, Review).
   - Der Befehl, genau so (am 2026-12-17 gegen #695, #619 und eine nicht existierende Nummer
     ausgeführt):

     ```bash
     if out=$(gh api graphql -f query='
       query($number: Int!) {
         repository(owner: "TheRealKoller", name: "photosort") {
           pullRequest(number: $number) {
             timelineItems(first: 100, itemTypes: [REVIEW_REQUESTED_EVENT]) {
               pageInfo { hasNextPage }
               nodes {
                 ... on ReviewRequestedEvent {
                   requestedReviewer { __typename ... on Bot { login } }
                 }
               }
             }
             reviews(first: 100) {
               pageInfo { hasNextPage }
               nodes { author { __typename login } }
             }
           }
         }
       }' -F number=<MMM> --jq '
       def copilot: .__typename == "Bot" and .login == "copilot-pull-request-reviewer";
       (.data.repository.pullRequest) as $pr
       | { anfragen: ([$pr.timelineItems.nodes[] | .requestedReviewer | select(copilot)] | length),
           reviews: ([$pr.reviews.nodes[] | .author | select(copilot)] | length),
           vollstaendig: ($pr.timelineItems.pageInfo.hasNextPage == false
                          and $pr.reviews.pageInfo.hasNextPage == false) }
       | tojson
     ' 2>/dev/null); then
       printf '%s\n' "$out"
     else
       printf 'nicht festgestellt\n'
     fi
     ```

   - Prosa: Die Ausgabe ist genau eine Zeile, entweder JSON mit `anfragen`, `reviews`,
     `vollstaendig` oder `nicht festgestellt`. Gültig ist sie nur mit `vollstaendig: true`. Dazu kommt
     die Begründung für `hasNextPage` statt `totalCount`. Bei `nicht festgestellt` wird die
     Fehlermeldung nicht berichtet (enge Ausnahme von Regel 5). `<MMM>` ist gegen `^[0-9]+$` geprüft
     und geht nur über `-F` hinein. Eine Nachhol-Zeile gibt es nicht.
2. **`.claude/skills/github-access/operationen/copilot-review-anfordern.md`:** Der Absatz zum
   erschöpften Guthaben wird ersetzt. Neue Aussage: Beide Wege nehmen auch bei erschöpftem Guthaben
   mit Erfolg an. Erkennbar ist es daran, dass kein Anforderungsereignis entsteht. Gemessen am
   2026-12-17: Ereignis an #695 vorhanden; an #619, #626 und #629 aus dem Zeitraum erschöpften
   Guthabens weder Ereignis noch Review. Dazu kommen die Absätze „Angenommen heißt erledigt“ und
   „mehrdeutiger Fehlschlag“; das Artefakt ist dort das Anforderungsereignis.
3. **`.claude/skills/github-access/SKILL.md`:**
   - Neuer Zweck in der Übersichtszeile von `pr-reviewstand-lesen`: „Ankunft der
     Copilot-Anforderung und Vorliegen des Reviews lesen“.
   - Regel 4: `copilot-review-anfordern` kommt in die Liste der mehrdeutigen Fehlschläge, mit Grund
     (zweites öffentliches Review, zweiter Guthabenverbrauch).
   - Regel 4.5: Aus zwei benannten Ausnahmen werden drei, `pr-reviewstand-lesen` kommt hinzu.
4. **`.claude/skills/ship-feature/SKILL.md`**, Schritt 7 neu gegliedert:
   1. **Ausgangsstand:** einmal `pr-reviewstand-lesen`, direkt nach dem Push aus 6.6. Ist die
      Lesung ungültig, wird trotzdem angefordert. Ergebnis ist dann `Stand nicht feststellbar`
      (Phase Ausgangsstand), weiter mit Schritt 8.
   2. **Anfordern:** `copilot-review-anfordern`. Scheitert es auf allen Wegen, lautet das Ergebnis
      `nicht angekommen` (Grund: Anforderung gescheitert; die Meldung des zuletzt versuchten Wegs
      steht wörtlich im Chat, außerhalb der Grund-Zeile). Bei einem mehrdeutigen Fehlschlag wird wie
      im Ansatz beschrieben verfahren.
   3. **Ankunft** laut Tabelle. Reviews über R0: „liegt vor“, weiter mit 5. Ereignisse über A0:
      angekommen, weiter mit 4. Ist die letzte Lesung am Phasenende gültig, lautet das Ergebnis
      `nicht angekommen` (Grund: angenommen, aber kein Anforderungsereignis; so zeigt sich ein
      erschöpftes Copilot-Guthaben). Sonst `Stand nicht feststellbar`. Danach weiter mit Schritt 8,
      ohne zweiten Anforderungsversuch.
   4. **Review abwarten** laut Tabelle. Reviews über R0: „liegt vor“, weiter mit 5. Ist die letzte
      Lesung am Ende gültig, lautet das Ergebnis `angekommen, kein Review bis Wartezeitende`. Sonst
      `Stand nicht feststellbar`. Danach weiter mit Schritt 8; der PR bleibt offen.
   5. bis 8. Die bisherigen Punkte 3 bis 6 bleiben unverändert.

   Am Ende von Schritt 7 wird der Berichtsblock einmal umzäunt definiert. Er steht in jedem Lauf und
   ersetzt im Abschlussbericht den Punkt „Copilot-Ergebnis (falls gelaufen)“. Der Absatz zum
   Überspringen setzt `übersprungen`. Der Block steht nur im Chat, nie im PR-Body; ein Befund löst
   nichts aus.

   ```markdown
   ## Copilot-Review

   **Ergebnis:** <liegt vor | nicht angekommen | angekommen, kein Review bis Wartezeitende | Stand nicht feststellbar | übersprungen>
   **Grund:** <feste Zeile je Fall, siehe Schritt 7>
   ```

   Stolperstellen: Schritt 7 nennt `pr-reviewbefunde-lesen` und `pr-scanbefunde-lesen` nicht, und
   die Wendung „ist das kein Fall für den Subagenten“ kommt dort nicht vor (beides sind Ankermarken
   von Schritt 9). `## Befunde am Pull Request` wird nicht umzäunt zitiert. Ein Ersatzweg (MCP-Review-Werkzeug,
   REST-Timeline, `gh pr view --json reviews`) wird nicht genannt.
5. **`specs/decisions/0061-…md` und `0154-…md`:** je eine Kopfzeile
   `**Teilweise abgelöst:** … seit [ADR 0162](./0162-…md)`, ohne Änderung am Entscheidungstext.
6. **`specs/architecture/0002-testkonzept.md`:** Unter „Repo-Konfiguration & Dokumentation“ kommt
   Punkt 15 hinzu. Er legt fest:
   - Die Blattfelder eines Query-Literals sind gleich der Auswertungsgrenze. Ein strenger Leser
     prüft das; Alias, Direktive und benanntes Fragment sind Befunde.
   - Trägt eine Null eine Aussage, ergibt ein unvollständiges Dokument nie Null.
   - Bei gefilterten Verbindungen entscheidet `hasNextPage`, nie `totalCount`.
   - Das Zeitregime ist endlich und steht an einer Stelle.
   - Der Ausgangsstand wird vor dem Auslöser gelesen, geprüft über Zeichenoffsets.

   Unter „Bekannte Lücken“ kommt ein Eintrag für 0366 hinzu (siehe Teststrategie).
7. **Wächter:** siehe Teststrategie.

**Reihenfolge für den developer:**
1. Wächter erweitern und rot sehen.
2. Katalog umbauen (1 bis 3).
3. `ship-feature` anpassen (4).
4. ADR-Kopfzeilen und Testkonzept (5, 6).
5. Den vollen `scripts/`-Testlauf ausführen; die Mutationsprüfung ist modulübergreifend.

## UI/UX

Nicht relevant: Es gibt keine sichtbare Oberfläche. Geändert werden ausschließlich Skill-, ADR-,
Konzept- und Testdateien des Entwicklungsablaufs.

## Security

**Einstufung:** sicherheitsrelevant, kein Blocker. Geschützt ist, dass die Befunde des Ablaufs
stimmen. Ein falsches „Guthaben erschöpft“ führt Daniel in die Irre, ein falsches „liegt vor“
überspringt eine Prüfung. Die Bedrohungen C1 bis C7 und die Restrisiken stehen im Sicherheitskonzept
(`specs/architecture/0003-securitykonzept.md`, Abschnitt zu ADR 0162, und „Bewusst akzeptierte
Restrisiken“). Die Lesequelle wird enger: Der `--jq` gibt immer genau zwei Zahlen und einen
Wahrheitswert aus, und kein Zeichen der Antwort erreicht den Kontext.

**Muss-Punkte:**
1. Die Fangform steht vollständig und wörtlich da. Die rohe Antwort wird nie ausgegeben, auch nicht
   zur Fehlersuche.
2. Die Query hat den Operationstyp `query`, Owner und Repo als Literal, als einzige Variable
   `$number: Int!` und steht in einfachen Anführungszeichen. Übergeben wird mit `-F number=<MMM>`,
   ohne weitere `-f`/`-F`. Nicht vorkommen dürfen `--paginate`, `-X`, `--method`, `--input` und
   `mutation`.
3. `<MMM>` ist die Nummer des eigenen PR aus Schritt 6 und wird vor jeder Einsetzung gegen
   `^[0-9]+$` geprüft.
4. Im `--jq` steht das Literal genau einmal. `__typename == "Bot"` gilt über dieselbe `def` an beiden
   Zählstellen. `vollstaendig` vergleicht streng mit `== false`, nie mit `!= true` oder `not`.
5. Die Auswertungsgrenze ist genau `__typename`, `login`, `hasNextPage`: kein `totalCount`, kein
   `reviewRequests`, kein Body, kein Zustand, kein Zeitstempel.
6. Es gibt keinen `mcp`-Weg und keinen Ersatzweg in Schritt 7.
7. Ein negatives Ergebnis entsteht nur, wenn die letzte Lesung der Phase gültig war.
8. Für AK 3 gelten die Regeln aus dem Ansatz: Nach Annahme folgt kein Versuch mehr, vor einem
   Wegwechsel läuft die ganze Ankunftsphase, und ohne gültigen Stand gibt es keinen Wegwechsel.
9. `## Copilot-Review` steht nur im Chat-Bericht. Ergebnis und Grund stammen aus festen Werten. Bei
   `Stand nicht feststellbar` wird keine Fehlermeldung berichtet.
10. Gelesene Zahlen (A0, R0 und die späteren Werte) gehen nie in einen Aufruf.

## Teststrategie

**Ebene:** Repo-Konsistenzwächter unter `scripts/tests/` (Job `demo-scripts`, blankes `pytest`)
plus Wirkungsprüfung des `--jq`-Literals mit `jq`. Fehlt `jq`, wird der Prüfer rot statt
übersprungen.

**Statisch** (`test_ci_warten_verankert.py`, je Invariante mindestens eine Mutation in
`mutationen.py`, alle Klasse B in `waechter_aussagen.json`):
- `reviewstand-verengt` prüft:
  - Die Fangform; dafür bekommt `_fangform_befunde` die Invarianten-ID als Parameter.
  - Genau ein `gh api graphql`, `-f query='` und genau ein `-F number=<MMM>`.
  - Die Blattfelder der Query sind gleich der Grenzzeile. Der Leser ist streng: Alias, Direktive
    und benanntes Fragment sind Befunde.
  - `itemTypes: [REVIEW_REQUESTED_EVENT]` steht in der Query, `first: 100` und `hasNextPage` je
    zweimal.
  - Im `--jq` steht das Literal genau einmal, dazu `"Bot"`.
  - Die verbotenen Formen aus Security-Muss-Punkt 2 fehlen.
  - `befund-kein-schreibweg` gilt auch für `pr-reviewstand-lesen`.
  - Die Operation steht **nicht** in `BEFUND_PFADE`, sondern als eigene Konstante
    `REVIEWSTAND_PFAD`. `_schreibwege` und `_programm` werden entsprechend parametrisiert.
- `copilot-ergebnis-geschlossen`: `## Copilot-Review` steht genau einmal umzäunt im
  Anweisungsraum. `**Ergebnis:**` trägt genau die fünf Werte, verglichen als Menge.
- `ausgangsstand-vor-anforderung`: In `## Schritt 7` steht das erste `pr-reviewstand-lesen` vor dem
  ersten `copilot-review-anfordern`, geprüft über Zeichenoffsets.
- `copilot-warten-endlich`: Die Tabelle `| Phase |` steht genau einmal. Die Zeilen Ankunft und Review
  tragen eine endliche Dauer (`\d+ (Sekunden|Minuten)`); die Werte werden nicht gepinnt.
- `test_github_zugriff_an_einer_stelle.py`:
  `ERWARTETE_AUSWERTUNGSGRENZE["pr-reviewstand-lesen"] = ("__typename", "login", "hasNextPage")`,
  der Text von `lesende-grenze` sagt „fünf“.
- Mutationen, die rot werden müssen:
  - `reviewRequests(first: 10) { totalCount }` in der Query.
  - `body` in `reviews.nodes`.
  - `.__typename == "Bot" and ` entfernt.
  - `== false` → `!= true`.
  - Ein doppelter Ergebniswert; `alt` ist dabei die ganze `**Ergebnis:**`-Zeile.
  - Eine zweite umzäunte Blockdefinition.
  - Ausgangsstand und Anfordern vertauscht.
  - „15 Minuten“ → „bis das Review vorliegt“.
- Umformulierungen, die grün bleiben müssen: Feldreihenfolge in der Query, Reihenfolge der
  Ergebniswerte.
- Der neue Fixture-Bauer heißt nicht `_reviewstand`, weil der Name schon vergeben ist.

**Wirkung** (das Literal aus der Katalogdatei gelesen, nie nachgebaut; verglichen werden geparste
Objekte):
- Die Form von #695 ergibt `{1,1,true}`, leere Listen ergeben `{0,0,true}`.
- Nicht gezählt werden `User` oder `Team` mit dem Literal, `Bot` `Copilot`, `Bot`
  `copilot-pull-request-reviewer[bot]`, `null` und `{}`.
- Zwei Copilot-Ereignisse ergeben `anfragen: 2`.
- `hasNextPage: true`, fehlend oder `null` an einer der Verbindungen ergibt `vollstaendig: false`.
- `pullRequest: null` und `data: null` lassen jq scheitern; das Ergebnis ist nie `{0,0,true}`.
- Die Ausgabe hat genau die Schlüssel `anfragen`, `reviews` (Zahl) und `vollstaendig`
  (Wahrheitswert).

**Am echten PR** (Hauptsession, lesend, am 2026-12-17 erledigt):
- #695 ergibt `{"anfragen":1,"reviews":1,"vollstaendig":true}`.
- #619 ergibt `{"anfragen":0,"reviews":0,"vollstaendig":true}`.
- #999999 ergibt `nicht festgestellt`.
- Der erste Nachweis des ganzen Ablaufs für AK 1 und AK 4 ist der Lauf von Schritt 7 am
  Umsetzungs-PR.

**Bekannte Lücken** (im Testkonzept eingetragen): AK 3, das Phasenende nur bei gültiger letzter
Lesung und das Weitermachen bei offenem PR sind Regeln, die das Modell auslegt. AK 2 lässt sich als
ganzer Ablauf nicht herstellen. Produktiv läuft gojq, im Test jq.

## Entscheidungen

- `architect`, `test-engineer` und `security-engineer` konsultiert.
- `ux-ui-designer` nicht konsultiert (Schritt 2): keine sichtbare Oberfläche; der Diff betrifft
  ausschließlich Skill-, ADR-, Konzept- und Testdateien.
- Von Daniel entschieden (Refinement, 2026-12-17): Der Ablauf erkennt sowohl die Ankunft als auch
  das Vorliegen. Bleibt das Review bis zum Ende der Wartezeit aus, bekommt Daniel einen Befund, und
  der Ablauf geht ohne Copilot-Review weiter.
- Die Review-Wartezeit beträgt 15 statt der vom `architect` vorgeschlagenen 10 Minuten. Gemessen
  wurde der Abstand zwischen Anforderungsereignis und Copilot-Review an 12 PRs (#611 bis #695): 116
  bis 508 s.
- „Sofort“ aus der Story bedeutet: am Ende der Ankunftsphase, ohne die Review-Wartezeit. Eine eigene
  Zwischenmeldung gibt es nicht.
- Ein Ausgangsstand, der nicht gelesen werden kann, verhindert die Anforderung nicht. Das Review
  kommt dann ohne Auswertung durch den Ablauf an den PR.
- `gh event listen` wird nicht verwendet (ADR 0162, Abschnitt 5).
- Ein Filter `reviews(author: …)` wird nicht verwendet; ob er bei Bot-Logins greift, ist nicht
  gemessen.

## Offene Fragen

Keine.

## Out of Scope

- Ein Herkunftsfilter in `pr-reviewkommentare-lesen` (die Kommentare werden weiter ohne Filter nach
  Autor gelesen).
- Die Aussage in `github-access/SKILL.md`, dass alle PR-Operationen remote tragen. Sie gilt schon
  heute für mehrere `gh`-only-Operationen nicht.
- Ein MCP-Weg für Projects oder Timeline-Ereignisse.
