## `copilot-review-anfordern` — Copilot als Reviewer eintragen

**Wege:** `mcp`, `gh`
**Ziel (auf jedem Weg als Literal):** `owner` = `TheRealKoller`, `repo` = `photosort`
**`mcp`:** das GitHub-MCP-Werkzeug, das einen Reviewer anfordert. Werkzeugname nicht notiert.
**`gh`:**

```bash
gh pr edit <MMM> --repo TheRealKoller/photosort --add-reviewer "@copilot"
```

Der Reviewer-Name ist ein Literal aus diesem Katalogtext, nie aus einer Antwort übernommen.

**Ein erschöpftes Copilot-Guthaben meldet sich nicht als Fehler.** Beide Wege nehmen die
Anforderung auch dann mit Erfolg an (HTTP `200` bzw. Exit `0`). Erkennbar ist es allein daran, dass
danach kein Anforderungsereignis für Copilot entsteht — gelesen über `pr-reviewstand-lesen`.
Gemessen am 2026-12-17: An #695 steht das Ereignis; an #619, #626 und #629 aus dem Zeitraum
erschöpften Guthabens stehen weder Ereignis noch Review. Für keinen dieser drei Pull Requests ist
belegt, dass dort angefordert wurde. **Widerlegt** wäre die Aussage durch einen Pull Request mit
Ereignis, aber ohne Review bei erschöpftem Guthaben; dann ist dieser Absatz zu korrigieren
(ADR 0162, Konsequenzen).

**Angenommen heißt erledigt.** Hat ein Weg die Anforderung angenommen, folgt kein weiterer
Anforderungsversuch, auf keinem Weg — auch dann nicht, wenn das Anforderungsereignis noch nicht
erkennbar ist oder ausbleibt. Ein ausbleibendes Ereignis ist ein Befund, kein Fehlschlag dieser
Operation. **Bei Verletzung:** Eine zweite Anforderung kann ein zweites öffentliches Review
auslösen und Guthaben ein zweites Mal verbrauchen.

**Mehrdeutiger Fehlschlag** (abgerissene Verbindung, Zeitüberschreitung — die Anforderung kann
angekommen sein): Diese Operation steht in der Ausnahme von Wegleiter-Regel 4. Das Artefakt, dessen
Existenz vor einem Wegwechsel lesend verifiziert wird, ist das Anforderungsereignis; gelesen wird
über die Ankunftsphase aus `ship-feature` Schritt 7, dort steht auch, wann der nächste Weg
versucht wird.
