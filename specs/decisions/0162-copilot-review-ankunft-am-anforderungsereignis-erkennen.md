# 0162 - Die Ankunft einer Copilot-Anforderung wird am Anforderungsereignis erkannt, nicht an `reviewRequests`

**Status:** Accepted
**Datum:** 2026-12-17
**Bezug:** GitHub-Issue [#366](https://github.com/TheRealKoller/photosort/issues/366), Feature-Spec
[`0366`](../features/0366-copilot-review-ankunft-erkennen.md) (die Spec trägt die Nummer des Issues,
ADR 0043).
**Ergänzt, ohne abzulösen:** ADR
[`0061`](./0061-ein-ort-fuer-jeden-github-zugriff-wege-in-fester-reihenfolge.md) (Wegleiter,
Härtungsregeln und Auswertungsgrenzen bleiben in Kraft) und ADR
[`0154`](./0154-wartepunkt-liest-offene-nicht-check-befunde.md) (Fangform, „nicht festgestellt" am
Exit-Code).
**Löst teilweise ab:** ADR 0061, Abschnitt 2 — die Tabellenzeile `pr-reviewstand-lesen` (Wege
`mcp`, `gh`), der Satz „zu `pr-reviewstand-lesen` `reviewRequests` und `reviews`" und dessen
Folgesatz „trifft das `pr-verknuepfung-lesen` und `pr-reviewstand-lesen` im Regelbetrieb";
Abschnitt 2 und 3 Punkt 4 — die Aufzählung der Operationen mit mehrdeutigem Fehlschlag (drei
werden vier); Abschnitt 4.5 und ADR 0154, Abschnitt 4 — die Zahl der benannten GraphQL-Ausnahmen
(zwei werden drei); ADR 0154, Abschnitt 3 — die Ausnahme von Wegleiter-Regel 5 gilt für drei statt
zwei Operationen.

## Kontext

Nach dem Anfordern prüft `ship-feature` Schritt 7 über `pr-reviewstand-lesen`, ob Copilot in
`reviewRequests` steht bzw. in `reviews` erscheint. Copilot erscheint in `reviewRequests` nie, auch
nicht, solange sein Review aussteht (Issue #366, an PR #362 beobachtet; an #362 und #695 nach dem
Review gemessen: `reviewRequests` leer). Jede angekommene Anforderung gilt damit als gescheitert.

Gemessen am 2026-12-17, nur lesend, `gh` 2.107.0:

- `reviews` führt Copilot als `author{__typename: "Bot", login: "copilot-pull-request-reviewer"}`.
- Das typisierte GraphQL-Ereignis `ReviewRequestedEvent` führt an #695 genau einen Knoten mit
  `requestedReviewer{__typename: "Bot", login: "copilot-pull-request-reviewer"}` — dasselbe Literal.
  Die Abfrage braucht kein Freitextfeld.
- `totalCount` einer mit `itemTypes` gefilterten `timelineItems`-Verbindung zählt **ungefiltert**
  (18 bei einem Knoten).
- Jeder Code-PR mit Copilot-Review (#611–#618, #679–#695) trägt das Ereignis. Die Code-PRs #619,
  #626 und #629 aus dem Zeitraum, für den am 2026-11-08 ein erschöpftes Guthaben festgehalten ist
  („Anforderung mit Erfolg angenommen, kein Eintrag, kein Review"), tragen weder Ereignis noch
  Review.
- Die REST-Timeline führt Copilot als `Copilot` (anderes Literal) und liefert Kommentarereignisse
  mit fremdem Freitext mit.

## Entscheidung

### 1. Zwei Feldquellen in einer typisierten Abfrage

- **Angekommen** heißt: Die Zahl der `ReviewRequestedEvent`-Knoten, deren `requestedReviewer` ein
  `Bot` mit dem Login `copilot-pull-request-reviewer` ist, liegt über dem Ausgangsstand.
- **Liegt vor** heißt: Die Zahl der Knoten in `reviews`, deren `author` ein `Bot` mit demselben
  Login ist, liegt über dem Ausgangsstand.

Der **Ausgangsstand** ist eine Lesung unmittelbar vor dem Anfordern. Verglichen werden Zahlen, nicht
Zeitstempel: Ein wieder geöffneter Pull Request trägt Ereignis und Review der früheren Runde, und
ein Vergleich mit der lokalen Uhr hinge an deren Abweichung von GitHubs Serverzeit.

Copilot gilt ausschließlich über das Literal und den Typ `Bot`; beide stehen im Katalogtext. Ein
Nutzerkonto gleichen Namens zählt nicht. `reviewRequests` wird nicht mehr gelesen.

### 2. `pr-reviewstand-lesen` wird umgebaut, nicht ergänzt

Dieselbe Operation, dieselbe Frage („wie steht das angeforderte Review?"), neue Quelle. Eine zweite
Operation ließe die widerlegte Quelle im Katalog stehen. Die Operation wird:

- **`gh` allein**, mit der Zeile `**Kein `mcp`-Weg:**`: Ein MCP-Werkzeug, das Anforderungsereignisse
  typisiert liefert, ist nicht belegt. Die Review-Werkzeuge liefern den Review-Text mit, also vor
  jeder Verengung.
- **die dritte benannte Ausnahme von Härtungsregel 4.5**: Kein Unterbefehl trägt
  `ReviewRequestedEvent`. Die REST-Timeline wäre das benannte Mittel ohne Ausnahme. Sie brächte aber
  fremden Freitext und ein zweites Copilot-Literal in die Antwort. Die Query steht als Literal in
  einfachen Anführungszeichen, die Nummer geht als typisierte Variable hinein.
- **in der Fangform aus ADR 0154, Abschnitt 3**, einschließlich der engen Ausnahme von
  Wegleiter-Regel 5. Ein `--jq`-Ausdruck zählt mit dem Literal und gibt genau eine Zeile aus:
  zwei Zahlen und ein Wahrheitswert. Kein Wert aus der Antwort erreicht den Kontext.
- **Auswertungsgrenze `__typename`, `login`, `hasNextPage`** — genau die Felder, die die Query
  anfordert.

### 3. Vollständig heißt `hasNextPage == false`, nie ein Vergleich mit `totalCount`

Beide Verbindungen werden mit `first: 100` gelesen. Steht an einer davon `hasNextPage == true`, ist
die Lesung **nicht festgestellt**. `totalCount` wird nicht angefordert: An der gefilterten
`timelineItems`-Verbindung zählt es ungefiltert. Die Regel „Knoten < `totalCount`" aus
`pr-reviewbefunde-lesen` meldete dort an jedem Pull Request mit mehr als einem Ereignis
„nicht festgestellt".

### 4. Eine angenommene Anforderung wird nie wiederholt; ein mehrdeutiger Fehlschlag wird erst gelesen

- **Erfolg ist endgültig.** Hat ein Weg die Anforderung angenommen, folgt kein weiterer
  Anforderungsversuch, auf keinem Weg — auch wenn das Ereignis nicht erscheint. Ein fehlendes
  Ereignis ist ein Befund, kein Fehlschlag der Operation.
- **`copilot-review-anfordern` kommt in die Ausnahmeliste der Wegleiter-Regel 4.** Bei einem
  mehrdeutigen Fehlschlag wird vor dem Wegwechsel über die Ankunftsprüfung aus `ship-feature`
  Schritt 7 gelesen. Ist die Anforderung angekommen, gilt sie als angenommen. Ist die Ankunft nicht
  feststellbar, wird kein anderer Weg versucht, und der Befund geht an Daniel. Grund: Eine zweite
  Anforderung kann ein zweites öffentliches Review auslösen und Guthaben ein zweites Mal
  verbrauchen. Bei erschöpftem Guthaben führt die Prüfung zum zweiten Weg. Das ist folgenlos, weil
  dort ohnehin nichts entsteht.

### 5. Gewartet wird durch Lesen in festen Abständen; `gh event listen` wird nicht verwendet

`gh event listen` wartet blockierend auf `review.submitted`. Es wird nicht verwendet:

- Es deckt nur „liegt vor" ab, nicht „angekommen".
- Es legt ein serverseitiges Abonnement an. Die Zahl der Abonnements ist begrenzt, und eines lebt
  24 Stunden. Damit entstünde Zustand bei GitHub, den ein Lesevorgang sonst nicht erzeugt.
- Ereignisse vor dem Anmelden und während einer Unterbrechung gehen verloren, also bleibt ein
  Lesen ohnehin nötig.
- Es setzte eine `gh`-Fassung voraus, die den Unterbefehl kennt. Gemessen ist er an 2.107.0;
  die dokumentierte Mindestversion ist 2.97.0.

Ein Lesen alle paar Sekunden über eine kleine typisierte Abfrage kostet dagegen nichts Nennenswertes.
Die Zahlen sind Ablauf-Logik und stehen genau einmal in `ship-feature` Schritt 7.

## Begründung

Die naheliegende Alternative, bei `reviewRequests` zu bleiben und „nicht sichtbar" zu dulden, hätte
das Kriterium „Befund nur bei echtem Ausfall" nie erfüllt. Der Weg über die REST-Timeline brauchte
keine 4.5-Ausnahme, hätte aber fremden Freitext in der Antwort und zwei Literale für denselben
Reviewer. Die typisierte Abfrage ist die einzige Quelle, die beide Feststellungen mit einem Literal
und ohne Freitext trägt.

## Konsequenzen

- Copilot-Guthaben gilt nur dann als erschöpft, wenn das Ereignis ausbleibt. Das ist für den
  Ausfallzeitraum gemessen, aber für keinen Pull Request ist belegt, dass dort angefordert wurde.
  **Widerlegt** wäre die Regel durch einen Pull Request mit Ereignis, aber ohne Review bei
  erschöpftem Guthaben. Dann kommt der Befund erst nach Ablauf der Wartezeit, nicht sofort, und der
  Satz in `copilot-review-anfordern` ist zu korrigieren.
- In einer Cloud-Session scheitert die Abfrage an der dortigen GraphQL-Grenze. Das Ergebnis ist dann
  „Stand nicht feststellbar", und der Lauf geht ohne Auswertung weiter. Verloren geht nichts, was
  vorher funktionierte: Die alte Prüfung meldete dort jede Anforderung als gescheitert. Überholt
  ist diese Lage, sobald ein MCP-Werkzeug Anforderungsereignisse typisiert liefert.
- Ein Review, das nach der Wartezeit eintrifft, wird nicht als Copilot-Review ausgewertet. Offene
  Threads daraus erscheinen über `pr-reviewbefunde-lesen` im Wartepunkt, wenn das Review vor dessen
  Lesung eintrifft.
- Durchgesetzt wird das an der Form: Fangform, Query-Felder gleich Auswertungsgrenze, Literal und
  `Bot`-Typ im `--jq`. Dazu kommt eine Wirkungsprüfung des `--jq` gegen Fixtures, im Wächter
  `test_ci_warten_verankert.py`.
