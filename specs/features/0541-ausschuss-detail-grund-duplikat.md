# 0541 - Ausschuss-Detailansicht nennt beim Gewinner einer Duplikatgruppe den Grund „Duplikat“

**Status:** Implemented ([PR #676](https://github.com/TheRealKoller/photosort/pull/676))
**Erstellt:** 2026-11-29
**Bezug:** Issue [#541](https://github.com/TheRealKoller/photosort/issues/541)

## Ziel

Wer im Ausschuss eine Aufnahme über einen direkten Link oder den Browser-Verlauf öffnet, soll dort
den tatsächlichen Grund ihres Ausschuss-Eintrags sehen. Heute trägt der Gewinner einer
Duplikatgruppe, der nur wegen einer eigenen Gruppenentscheidung („Alle behalten“ oder „Alle in den
Ausschuss“) im Ausschuss steht und keine eigene Ablehnung wegen geringer Bildqualität hat, den
Grund `earlier_decision`: Die Detailansicht verschweigt dann das Grund-Kennzeichen und zeigt „Aus
früherem Lauf“ direkt neben dem Link „Duplikat-Gruppe vergleichen“. Das widerspricht dem Stapel der
Übersicht und dem Link in derselben Ansicht.

Künftig trägt ein solcher Gewinner den Grund „Duplikat“. Nur die Anzeige des Grundes ändert sich;
Bestand, Entscheidungen, Handlungen, Zahlen und spätere Weiterverarbeitung bleiben unberührt.

## User Story

Als Nutzer, der im Ausschuss eine Aufnahme über einen direkten Link oder den Browser-Verlauf
öffnet, möchte ich dort den tatsächlichen Grund ihres Ausschuss-Eintrags sehen, damit ich einen
guten Gewinner einer Duplikatgruppe nicht für ein qualitativ schwaches Bild halte und meine
Entscheidung auf einer richtigen Angabe treffe.

## Akzeptanzkriterien

- [ ] Ein Gewinner, der nach „Alle behalten“ nur über seine gespeicherte Behalten-Entscheidung im
  Ausschuss steht und keine eigene Ablehnung wegen geringer Bildqualität hat, zeigt in der
  Detailansicht den Grund „Duplikat“.
- [ ] Ein Gewinner, der nach „Alle in den Ausschuss“ nur über seine gespeicherte
  Ausschuss-Entscheidung im Ausschuss steht und keine eigene Ablehnung wegen geringer
  Bildqualität hat, zeigt in der Detailansicht den Grund „Duplikat“.
- [ ] Ein Gewinner mit eigener Ablehnung wegen geringer Bildqualität (z. B. Unschärfe) zeigt
  weiterhin „Geringe Bildqualität“ – unabhängig davon, ob und wie für ihn oder seine Gruppe
  entschieden wurde.
- [ ] Aufnahmen, die als Duplikat einer anderen Aufnahme im Ausschuss stehen, zeigen unverändert
  „Duplikat“.
- [ ] Aufnahmen, die zu keiner Duplikatgruppe gehören, zeigen ihren Grund unverändert; das gilt
  auch für eine Aufnahme, deren gespeicherte Entscheidung einen Neulauf überstanden hat und die
  keiner Gruppe mehr angehört.
- [ ] Grund und Link „Duplikat-Gruppe vergleichen“ widersprechen sich in der Detailansicht nicht
  mehr: Ein Gewinner ohne eigene Qualitätsablehnung, der den Link zeigt, trägt den Grund
  „Duplikat“.
- [ ] Der Grund erscheint weiterhin mit Zeichen und Wort in derselben Form wie bisher.
- [ ] Nur die Angabe des Grundes ändert sich: welche Aufnahmen im Ausschuss stehen, gespeicherte
  Entscheidungen, die möglichen Handlungen in Detail- und Vergleichsansicht, die Zahlen der
  Übersicht, der Abschluss des Ausschusses und welche Aufnahmen später weiterverarbeitet werden,
  bleiben unverändert.
- [ ] Übersicht (Stapel und Einzelkacheln) und Vergleichsansicht sehen unverändert aus.

## Datenmodell-Bezug

Keine Migration, keine neue Spalte, keine neue Tabelle. Geändert wird ausschließlich die Ableitung
des bereits ausgelieferten Felds `AusschussPhotoEntryOut.reason`; sein Wertevorrat bleibt
dreiwertig (`duplicate` | `low_quality` | `earlier_decision`). Nachzuziehen sind allein die
Beschreibung im generierten Vertrag (`backend/openapi.json`,
`frontend/src/api/generated/schema.d.ts`) und der Eintrag zu `GET /projects/{id}/ausschuss` in
[`docs/architecture.md`](../../docs/architecture.md).

## Architektur / Umsetzung

Der Grund bleibt eine reine Anzeige-Ableitung der API-Schicht. Es ändert sich genau eine Funktion
samt ihrer einen Aufrufstelle; Datenmodell, Bestandsgrenze (`duplicates.py::has_ausschuss_entry`,
`survives_ausschuss`) und alle Schreibwege bleiben unberührt.

Es gilt die erste zutreffende Zeile; die Reihenfolge ist die Entscheidung.

| Lage der Bestandsaufnahme | Grund |
|---|---|
| `PhotoScore.duplicate_of IS NOT NULL` (Duplikat-Verlierer) | `duplicate` |
| `suggested_status IS NOT NULL`, `duplicate_of IS NULL` (eigene Ablehnung des Laufs) | `low_quality` |
| beides leer, Entscheidungszeile vorhanden, Anker gesetzt | `duplicate` |
| beides leer, Entscheidungszeile vorhanden, Anker `NULL` | `earlier_decision` |

Eine fünfte Lage gibt es nicht: Der Bestand ist „offener Vorschlag **oder** Entscheidungszeile“.
Die zweite Zeile steht bewusst vor der dritten: Eine eigene Unschärfe-Ablehnung des Gewinners
schlägt seine Gruppenzugehörigkeit.

`_ausschuss_reason` in `backend/src/photosort/api/photos/ausschuss.py` erhält den bereits
aufgelösten `group_anchor_photo_id: int | None`. `_ausschuss_photo_entry_out` berechnet ihn heute
schon mit `representative_of(photo.id, links)` für das Antwortfeld; derselbe Wert geht an die
Ableitung. Damit ist die Gruppenzugehörigkeit des Grundes **genau** der Anker der Antwort und
niemals eine zweite Auskunft: kein Vergleich auf rohem `PhotoScore.duplicate_of`, keine eigene
SQL-Abfrage, kein zweiter `representative_of`-Aufruf. Bei Verletzung nennt die Detailansicht
„Duplikat“ ohne Vergleichsziel oder verschweigt den Grund trotz vorhandenem Link; eine
ungefilterte Kante ließe zudem ein fremdes Projekt über den Grund mitreden.

Im Listenzweig ist der Anker für Einzelkacheln per Konstruktion `NULL`
(`group_ausschuss_stock` legt jedes auflösbare Mitglied in einen Stapel); die dritte Zeile greift
also nur im Detailzweig `?photo=<id>`. `AusschussGroupEntryOut` trägt keinen Grund.

Unverändert bleiben `reason` als dreiwertiges Feld, Bestand, gespeicherte Entscheidungen,
`keep_possible`, `decision_effective`, `auto_decided`, Anker und alle Zahlen. Wer für den Grund
eine dieser Größen anfasst, verschiebt den Ausschuss-Bestand oder die Cloud-Kandidaten — Bilder
verließen dann den Homeserver, oder die Schätzung nennte eine andere Zahl als der Lauf.

Ein `duplicate_of`, dessen Ziel außerhalb des Projekts liegt, zeigt unverändert `duplicate` ohne
Anker; diese bestehende Anzeige ist nicht Gegenstand dieser Spec.

Reihenfolge: erst die Tests, dann die Ableitung, dann die beiden Doku-Blöcke (`_ausschuss_reason`,
`AusschussPhotoEntryOut.reason`), zuletzt die erzeugten Artefakte (`python
backend/scripts/export_openapi.py`, `npm --prefix frontend run api:generate`) und
`docs/architecture.md`. Kein ADR: keine neue Technologie, keine externe Abhängigkeit, keine
Änderung der Datenmodell-Grundstruktur.

## UI/UX

Sichtbare Oberfläche: die Detailansicht des Ausschusses (`?photo=<id>`,
`components/AusschussDetail.tsx`). Es entsteht kein neues Token, kein neues Symbol, kein neuer
Baustein — und **keine Frontend-Code-Änderung**: Die Oberfläche stellt den Grund bereits aus dem
Serverwert `reason` dar.

Einzige sichtbare Änderung: Der Gewinner aus AK 1/2 trägt künftig Stapelzeichen + „Duplikat“; der
bisherige Zusatz „Aus früherem Lauf“ entfällt. Beides hängt allein am Serverwert —
`GrundKennzeichen` erscheint bei `reason !== 'earlier_decision'`, `Entscheidungshinweise` zeigt
„Aus früherem Lauf“ bei `reason === 'earlier_decision'`. Der Link hängt unverändert am Anker.
„Duplikat“ benennt hier die Zugehörigkeit zu einer Duplikatgruppe, dieselbe Bedeutung wie am
Stapel; der danebenstehende Link macht sie lesbar. Form (Zeichen UND Wort), Farbe (`--accent`) und
die übrigen Fälle bleiben unverändert.

AK 9 trägt: Stapel setzen ihr Grund-Wort fest (`DuplicateStackTile`), Einzelkacheln sind
gruppenlos, die Vergleichsansicht zeigt keinen Grund. Kein Design-System-Eintrag und keine
Penpot-Anpassung: kein neues Muster, nur eine bereits dokumentierte Darstellung an einer neuen
Stelle.

## Security

**Einordnung: sicherheitsrelevant nur als Invariante, kein Blocker.** Geändert wird allein die
Ableitung eines bereits ausgelieferten Anzeigewerts: kein neuer Endpunkt, keine neue Eingabe von
außen, kein neues Feld, keine Migration, keine Änderung an Auth, Berechtigungen oder
Datensichtbarkeit zwischen den beiden Nutzern. Fünf Auflagen halten die Grenze:

- **S1 — Der neue Zweig sitzt im Ausschuss, nicht in `suggestion_reason`.** `suggestion_reason`
  speist `PhotoOut.suggestion` in jeder Fotoansicht; eine Mitgliedschaftsprüfung dort etikettierte
  Gruppen-Repräsentanten in Fotoliste, Entwurf und Vergleichsansicht als „Duplikat“ und bräche
  den `PhotoOut`-Vertrag.
- **S2 — Bestands- und Überlebensbedingung bleiben unberührt.** `has_ausschuss_entry`,
  `survives_ausschuss` und `has_open_suggestion` werden nicht angefasst. `survives_ausschuss` ist
  zugleich die Grenze des Homeservers (vier cloud-bestimmende Abfragen hängen an ihr); bei
  Verletzung verschöbe sich, welche Bilddaten den Homeserver verlassen oder welche behaltenen
  Fotos in der Bewertung fehlen.
- **S3 — Gruppenmitgliedschaft ausschließlich über die projektbegrenzte Kantenliste.** Der Grund
  liest denselben Anker aus `load_duplicate_links(project.id)`/`representative_of`, der im selben
  Eintrag `group_anchor_photo_id` bildet. Untersagt sind rohes `PhotoScore.duplicate_of` als
  Mitgliedschaftsauskunft und eine eigene Abfrage ohne `Photo.project_id`: `duplicate_of` zeigt
  auf `photos.id` ohne Projektbedingung. Bei Verletzung macht ein fremder Verlierer eine hiesige
  Aufnahme zur „Duplikat“-Aufnahme ohne Gruppe, oder eine rohe Id erscheint als fremder Anker —
  eine plausible, falsche Aussage statt eines Fehlers.
- **S4 — Der Wertevorrat bleibt geschlossen und nutzerunabhängig.** Kein vierter Wert, kein
  Umbenennen, keine Ableitung aus `current_user`; der Grund ist für beide Nutzer derselbe.
- **S5 — `earlier_decision` bleibt für gruppenlose Aufnahmen.** Sonst behauptete die Zeile
  „Duplikat“ über einen Zustand, den keine Gruppe mehr trägt.

Sicherheitskonzept: keine Ergänzung. Die Projektgrenze des Duplikat-Sterns ist dort bereits
verankert; dieses Feature gewinnt nur einen weiteren Verbraucher derselben Regel.

## Teststrategie

Ausschließlich Backend-Integration in `backend/tests/test_api_ausschuss.py`, über den produktiven
Gruppen-Schreibweg `PUT /projects/{project_id}/duplicate-groups/{anchor}/decision` und den
Detailzweig `GET /projects/{project_id}/ausschuss?photo=<id>`. Kein Mock, keine Unit-Ebene, kein
Frontend-Test, kein E2E-Fall.

Neue Tests — die beobachtbare Regel steht als Tabelle in `## Architektur / Umsetzung`:

1. **Rot-Anker:** `test_a_winner_carried_only_by_a_group_decision_carries_duplicate`,
   parametrisiert über `keep`/`discard`. Gewinner ohne Vorschlag, Gruppen-Schreibweg, dann
   Detailzweig: `reason == "duplicate"`, `group_anchor_photo_id` gesetzt, `decision` ist der
   gespeicherte Wert.
2. **Gegenprobe eigene Ablehnung:**
   `test_a_sharpness_rejected_winner_keeps_low_quality_whatever_the_decision`, parametrisiert
   über keine/`keep`/`discard`-Entscheidung: `low_quality`, Anker gesetzt. Gegen die naive Regel
   „in Gruppe ⇒ Duplikat“ rot.
3. **Gegenprobe Projektgrenze:**
   `test_a_foreign_pointer_never_turns_an_earlier_decision_into_a_duplicate`: eigenes
   Entscheidungsfoto ohne Vorschlag, nur ein Foto des anderen Projekts zeigt darauf →
   `earlier_decision`, Anker `NULL`. Gegen eine ungefilterte Rückwärtssuche rot.

| AK | prüfender Test |
|---|---|
| 1, 2 | neu `…carries_duplicate[keep]`/`[discard]` |
| 3 | neu `…keeps_low_quality_whatever_the_decision` |
| 4 | bestehend `test_the_reason_matches_the_suggestion_reason_of_the_score` |
| 5 | bestehend `test_a_stale_decision_without_a_suggestion_carries_earlier_decision`; neu `test_a_foreign_pointer_…` |
| 6 | neu `…carries_duplicate` (Grund und Anker am selben Eintrag); bestehend `AusschussStepPage.test.tsx` (Link bei `duplicate` + Anker) |
| 7 | bestehend `DuplicateStackTile.test.tsx`, `AusschussStepPage.test.tsx` |
| 8 | alle bestehenden Erwartungen in `test_api_ausschuss.py`, `test_api_duplicate_decisions.py`, `test_ausschuss_ueberlebende.py` bleiben unverändert; der neue Test assertiert zusätzlich `decision` |
| 9 | bestehend `AusschussStepPage.test.tsx`, `DuplicateComparePage.test.tsx`; strukturell kein Einzel-Grund im Listenzweig |

Bewusst nicht getestet: die Abbildung `reason → Zeichen/Wort` (unveränderte Komponente, bereits an
Kachel und Stapel belegt), ein Neulauf als Herkunftsnachweis (der Zustand danach ist zeilengleich),
der Einzel-Schreibweg (schreibt dieselbe Zeile). Nachführkette: Docstring-Änderung zieht
`backend/openapi.json` und `schema.d.ts` nach; Wächter sind `test_openapi_vertrag.py` und
`npm run api:check`. Testkonzept: keine Ergänzung.

## Entscheidungen

- `architect` konsultiert (Schritt 1): Anzeige-Ableitung in `_ausschuss_reason`, Anker als
  `int | None` durchgereicht statt der Kantenliste; kein ADR.
- `ux-ui-designer` konsultiert (Schritt 2): keine Frontend-Code-Änderung, kein Design-System-
  Eintrag, keine Penpot-Anpassung; nur der Serverwert wechselt.
- `test-engineer` konsultiert (Schritt 3): Backend-Integration über den echten Schreibweg, zwei
  Gegenproben; kein Testkonzept-Eintrag.
- `security-engineer` konsultiert (Schritt 3): sicherheitsrelevant nur als Invariante; kein
  Sicherheitskonzept-Eintrag.

## Offene Fragen

Keine.

## Out of Scope

- Eine Aufnahme, deren gespeicherte Entscheidung einen Neulauf überstanden hat und die zu keiner
  Duplikatgruppe mehr gehört: Sie bleibt bei `earlier_decision` (AK 5).
- Ein `duplicate_of`, dessen Ziel außerhalb des Projekts liegt: unverändert `duplicate` ohne Anker.
- Neue Felder, eine vierte Grund-Art, Änderungen an Stapel, Zählungen, Abschluss oder
  Vergleichsansicht.
