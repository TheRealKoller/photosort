# 0155 - Tagesstand des Album-Entwurfs: je Person am Kalendertag, gelesen gegen den jüngsten Lauf

**Status:** Accepted
**Datum:** 2026-11-29
**Bezug:** Issue [#659](https://github.com/TheRealKoller/photosort/issues/659), Spec 0659. Ergänzt
ADR [`0098`](./0098-album-entwurf-aus-vorschlag-und-eigener-entscheidung.md) Punkt 1, ohne ihn zu
ändern.

## Kontext

Der Album-Entwurf soll sich je Person und Projekt merken, welche Tage zugeklappt und welche als
erledigt markiert sind, und zwar geräteübergreifend. Browser-Speicher scheidet aus: Die Regel im
Sicherheitskonzept erlaubt dort nur einen Wahrheitswert, nie eine Projekt-Id oder einen Tag, und ein
zweites Gerät liefe auseinander. Ein Tag des Entwurfs ist kein gespeichertes Objekt. Er ist das
Datum von `events.started_at`. Events sind Laufartefakte und werden bei jedem Lauf und jedem
Versatz-Neuaufbau gelöscht und neu geschrieben.

## Entscheidung

### 1. Zwei Anwesenheitstabellen, Schlüssel Person, Projekt, Kalendertag

`album_draft_collapsed_days` („zugeklappt") und `album_draft_done_days` („erledigt") haben je den
Primärschlüssel `(user_id, project_id, day)`. `day` ist ein SQL-`DATE`, und beide Fremdschlüssel
sind echt und benannt. Die Zeile ist die ganze Aussage, ihre Abwesenheit der Ausgangszustand
(aufgeklappt bzw. nicht erledigt). Es gibt keine weitere Spalte.

**Was gilt:** Arbeitsposition und Fortschritt liegen in getrennten Tabellen, und kein Schreibweg
berührt beide. **Wo:** `models.py`, `api/album_draft_days.py`. **Bei Verletzung:** Ein Klappen
könnte eine Markierung ändern, oder ein Schreibfehler am einen Zustand nähme den anderen mit.

Das ist keine Entwurfstabelle im Sinne von ADR 0098 Punkt 1. Kein Foto, kein Event und keine
Albumentscheidung steht darin, und der Entwurf bleibt abgeleitet.

### 2. Der Schlüssel ist der Kalendertag, nie eine Event- oder Lauf-Id

Der Tag ist `events.started_at.date()`. Das ist der Wert, den die Oberfläche über
`dayKeyOf(event.started_at)` als `YYYY-MM-DD` bildet. **Was gilt:** Kein Fremdschlüssel und keine
Spalte verweist auf `events` oder `criterion_scoring_runs`. **Wo:** Modell und Migration.
**Bei Verletzung:** Jeder neue Lauf und jeder Versatz-Neuaufbau löschte die Markierungen über die
Kaskade der Laufartefakte, obwohl der Tag fortbesteht.

### 3. Gültig ist, was der jüngste erfolgreiche Lauf als Tag kennt: gelesen, nicht aufgeräumt

Der Schreibweg bestimmt die Tagesmenge aus den Events des jüngsten erfolgreichen Kriterien-Laufs
dieses Projekts. Ein setzender Schreibweg (Markieren, Zuklapp-Menge) mit einem Tag außerhalb der
Menge endet mit `422` und schreibt nichts. Das Entfernen einer Markierung gilt für jeden Tag, weil
es nur die eigene Zeile löscht. Der Lesepfad liefert dagegen alle Zeilen der Person, und die
Oberfläche schneidet sie mit den Tagen des geladenen Entwurfs. **Warum nicht schon am Server
gefiltert:** Ein Tag kann verschwinden und zurückkommen (Lauf, Versatz). Seine Markierung soll ihn
überdauern, und ein Lesefilter müsste sie dafür erst verwerfen. Zeilen eines verschwundenen Tages
bleiben ruhend stehen. Kein Lauf, kein Neuaufbau und kein Lesezugriff löscht sie.

**Was gilt:** Kein Pfad außer den Schreibwegen der Person ändert die beiden Tabellen. Einzige
Ausnahme ist die Projektlöschung (`project_deletion.py`). **Wo:** Worker
(`build_grouping_and_rankings`, `rebuild_run_grouping`) und alle Lesepfade. **Bei Verletzung:**
Ein Lauf oder ein Versatz hin und zurück, der einen Tag nur vorübergehend verschwinden lässt,
nähme dessen Markierung ohne Zutun der Person mit.

### 4. Zwei Schreibformen nach der Art des Zustands

- Die Arbeitsposition wird als Menge ersetzt (`PUT …/album-draft/days/collapsed`), und zwar
  innerhalb der Tagesmenge des jüngsten Laufs. Ruhende Zeilen bleiben dabei unberührt. „Alle
  zuklappen" und „Alle aufklappen" sind damit je ein Aufruf, und ein späterer Aufruf heilt einen
  gescheiterten.
- Der Fortschritt wird je Tag gesetzt und entfernt
  (`PUT`/`DELETE …/album-draft/days/done/{day}`). Beide
  Aufrufe sind idempotent. **Was gilt:** Eine Markierung wird nie über eine ersetzte Menge
  geschrieben. **Bei Verletzung:** Zwei Geräte derselben Person überschrieben sich gegenseitig,
  und ein Haken verschwände ohne Zutun.

## Konsequenzen

- Eine Migration mit zwei Tabellen und ohne Datenwanderung. Bestehende Projekte starten für beide
  Personen vollständig aufgeklappt und ohne Markierung.
- Der Zustand steht weder an `ProjectOut` noch an `AlbumDraftOut`. Er hat ein eigenes
  Router-Modul mit routerweiter Auth-Dependency (`api/album_draft_days.py`, Muster
  `api/project_overview.py`), und `user_id` kommt allein aus dem Token. Schrittmodell,
  Ablaufübersicht, Endauswahl und Export lesen ihn nicht.
- Ruhende Zeilen wachsen nur, wenn Tage verschwinden. Ihre Zahl ist durch die Tage begrenzt, die
  ein Projekt je hatte.
