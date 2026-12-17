## `pr-reviewstand-lesen` — Ankunft der Copilot-Anforderung und Vorliegen des Reviews lesen

**Wege:** `gh`
**Ziel (auf jedem Weg als Literal):** `owner` = `TheRealKoller`, `repo` = `photosort`
**Auswertungsgrenze:** `__typename`, `login`, `hasNextPage` — und nichts sonst.
**Aufrufer:** `ship-feature` Schritt 7 — Ausgangsstand, Ankunft, Review.
**Kein `mcp`-Weg:** Kein MCP-Werkzeug liefert Anforderungsereignisse typisiert, und die
Review-Werkzeuge liefern den Review-Text mit — also vor jeder Verengung.
**`gh`:**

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

**Die Ausgabe ist genau eine Zeile:** entweder ein JSON-Objekt mit den Schlüsseln `anfragen` (Zahl
der Anforderungsereignisse für Copilot), `reviews` (Zahl der Reviews von Copilot) und
`vollstaendig` (Wahrheitswert), oder `nicht festgestellt`. **Gültig** ist eine Lesung nur, wenn sie
nicht `nicht festgestellt` lautet und `vollstaendig: true` trägt. Was aus einer gültigen oder
ungültigen Lesung folgt, entscheidet der Ablauf.

**Copilot gilt ausschließlich über Typ und Anmeldenamen.** Gezählt wird ein Knoten, dessen
`requestedReviewer` bzw. `author` vom Typ `Bot` ist und den Anmeldenamen
"copilot-pull-request-reviewer" trägt — das Literal aus diesem Katalogtext. Im `--jq` steht es
genau einmal, in derselben `def` für beide Zählstellen. Ein Nutzerkonto oder Team gleichen Namens
zählt nicht, ebenso wenig eine andere Schreibweise. Kein Freitext der Antwort wird gelesen.
`reviewRequests` ist keine Quelle: Copilot erscheint dort nie, auch nicht, solange sein Review
aussteht (ADR 0162).

**Vollständig heißt `hasNextPage == false` an beiden Verbindungen**, streng verglichen — ein
fehlendes oder `null`-Feld ergibt `vollstaendig: false`. `totalCount` wird nicht angefordert: An
der mit `itemTypes` gefilterten `timelineItems`-Verbindung zählt es ungefiltert (am 2026-12-17
gemessen: 18 bei einem Knoten), und die Regel „Knoten unter `totalCount`" aus
`pr-reviewbefunde-lesen` meldete hier an jedem Pull Request mit mehr als einem Ereignis `nicht
festgestellt`. Nicht nachblättern, nicht aufstocken.

**Die Fangform trägt, nicht das `--jq` allein.** `gh api` schreibt bei HTTP ≥ 400 und bei einem
GraphQL-`errors`-Feld den vollständigen Antwortkörper ungefiltert auf stdout und wendet `--jq`
nicht an; deshalb wird stdout erst in `out` gefangen und nur bei Exit `0` ausgegeben, stderr geht
nach `/dev/null`, und die Ausgabe geht als Argument an eine feste Formatzeichenkette. Bei Exit ≠ 0
lautet das Ergebnis ausschließlich `nicht festgestellt` — am 2026-12-17 für eine nicht existierende
Nummer gemessen. Ein Dokument ohne Pull Request lässt das `--jq` scheitern, statt Nullen
auszugeben: Eine unvollständige Antwort ergibt nie eine gültige Null. Die rohe Antwort wird nie
ausgegeben, auch nicht zur Fehlersuche.

**Die Fehlermeldung des gescheiterten Aufrufs wird nicht berichtet** (enge Ausnahme von
Wegleiter-Regel 5): Sie ist die einzige Stelle, an der roher Antworttext in den Kontext gelangen
könnte. Die Ursache ist lokal mit diesem Befehl reproduzierbar.

**Die dritte benannte Ausnahme von Härtungsregel 4.5:** Kein Unterbefehl trägt
`ReviewRequestedEvent`. Die REST-Timeline wäre das benannte Mittel ohne Ausnahme, brächte aber
fremden Freitext und ein zweites Copilot-Literal in die Antwort. Die Query ist vom Typ `query`,
Owner und Repository stehen als Literal darin, `$number: Int!` ist ihre einzige Variable, und sie
steht als Literal in einfachen Anführungszeichen. `<MMM>` ist die Pull-Request-Nummer aus
`pr-erstellen` dieses Laufs, wird vor jeder Einsetzung gegen `^[0-9]+$` geprüft und geht
ausschließlich als typisierte Variable `-F number=<MMM>` hinein — kein weiteres `-f`/`-F`, kein
`--paginate`, kein `-X`, kein `--method`, kein `--input`, kein `eval`. Die gelesenen Zahlen werden
nur verglichen und gehen nie in einen Aufruf.

**Diese Operation trägt keine Nachhol-Zeile**, und das ist eine Feststellung, keine Auslassung: Ein
ausgebliebener Lesezugriff hinterlässt keinen Zustand, der nachzuziehen wäre.
