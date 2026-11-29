# 0659 - Album-Entwurf merkt sich zugeklappte und erledigte Tage je Person

**Status:** Implemented ([PR #674](https://github.com/TheRealKoller/photosort/pull/674))
**Erstellt:** 2026-11-29
**Bezug:** Issue [#659](https://github.com/TheRealKoller/photosort/issues/659)
**Umfang:** über dem Richtwert von rund 200 Zeilen, weil das Dokument vier Konsultationsabschnitte
trägt (Architektur, UI/UX, Security, Teststrategie) und die Security-Auflagen einzeln nachweisbar
sind; die Architekturentscheidungen selbst stehen in
[ADR 0155](../decisions/0155-tagesstand-des-album-entwurfs-am-kalendertag.md).

## Ziel

Große Projekte lassen sich nicht in einer Sitzung kuratieren. Heute beginnt der Album-Entwurf bei
jedem Besuch mit vollständig aufgeklappten Tagen und ohne Markierung, welche Tage schon
durchgesehen sind. Der Stand gilt je Person und Projekt und liegt auf dem Server, damit beide
Personen ihn auf jedem Gerät sehen. Arbeitsposition (zugeklappte Tage) und Fortschritt (erledigt
markierte Tage) bleiben getrennt; die Markierung ist kein Abschluss des Schritts „Kuratierung".

## User Story

Als Person, die ein großes Projekt über mehrere Sitzungen kuratiert, möchte ich, dass der
Album-Entwurf sich meine zugeklappten Tage merkt und dass ich jeden Tag von Hand als erledigt
markieren kann, damit ich beim nächsten Öffnen sofort sehe, wo ich stehengeblieben bin und welche
Tage ich schon durchgegangen bin.

## Akzeptanzkriterien

- [ ] Beim erneuten Öffnen des Album-Entwurfs sind genau die Tage zugeklappt, die diese Person
      zuletzt zugeklappt hatte; alle übrigen sind aufgeklappt. Beim allerersten Besuch eines
      Projekts ist alles aufgeklappt.
- [ ] „Alle Tage aufklappen“ und „Alle Tage zuklappen“ werden genauso gemerkt wie das Zuklappen
      eines einzelnen Tages.
- [ ] Jeder Tag trägt genau ein eigenes Bedienelement „Tag erledigt“, getrennt vom
      Klapp-Bedienelement. Es lässt sich setzen und wieder entfernen, ist per Tastatur bedienbar
      und nennt seinen Zustand als Wort, nicht nur über Farbe oder Symbol.
- [ ] Auf- und Zuklappen ändert die Erledigt-Markierung nicht; die Markierung klappt den Tag weder
      auf noch zu.
- [ ] Ob ein Tag erledigt ist, ist an seiner Kopfzeile auch im zugeklappten Zustand erkennbar; die
      dortige Fotoanzahl bleibt sichtbar.
- [ ] Der Seitenkopf nennt die Zahl der erledigten Tage im Verhältnis zu allen Tagen; die Zahl
      stimmt in jedem Zustand mit den gesetzten Markierungen überein und ändert sich im selben
      Moment wie eine Markierung.
- [ ] Zuklapp-Position und Erledigt-Markierungen gelten je Person und Projekt: Nach einem
      Nutzerwechsel im selben Browser sieht niemand den Stand der anderen Person; beide Personen
      sehen ihren Stand auf jedem Gerät.
- [ ] Die Markierung ändert sich ausschließlich durch die Person selbst — nicht durch Streichen,
      Tauschen, Hinzufügen oder Wiederaufnehmen, nicht durch den Personenfilter, nicht durch einen
      neuen Klassifizierungslauf und nicht durch Entscheidungen in der Endauswahl.
- [ ] Die Markierung hängt am Kalendertag, nicht am Lauf: Ein neuer Klassifizierungslauf lässt die
      Markierungen der weiterhin vorhandenen Tage bestehen; ein erledigt markierter Tag, der Fotos
      dazubekommt, bleibt erledigt und zeigt die neue Anzahl; ein Tag, den es nicht mehr gibt,
      wirkt nicht nach.
- [ ] Die Markierung öffnet und sperrt nichts: Schrittleiste, Stand-Zeile, Ablaufübersicht,
      Endauswahl und Export bleiben unberührt; alle Handgriffe sind bei 0 erledigten Tagen genauso
      möglich wie bei allen. Auch bei allen erledigten Tagen gilt „Kuratierung“ nicht als
      abgeschlossen.
- [ ] Lässt sich der Stand nicht lesen oder schreiben, bleibt die Seite voll bedienbar, die
      Handgriffe wirken in der laufenden Sitzung, und die Seite sagt sichtbar, dass der Stand nicht
      dauerhaft gemerkt ist. Kein Haken verschwindet ohne Zutun der Person und ohne Hinweis.
- [ ] Die Endauswahl bleibt unberührt; dort gibt es keine Tagesmarkierung.

## Datenmodell-Bezug

Zwei neue Anwesenheitstabellen in `backend/src/photosort/models.py`, direkt nach
`ProjectOverviewSeen`:

- `AlbumDraftCollapsedDay`, Tabelle `album_draft_collapsed_days` — „zugeklappt"
- `AlbumDraftDoneDay`, Tabelle `album_draft_done_days` — „erledigt"

Beide mit Primärschlüssel `(user_id, project_id, day)`, `day` als SQL-`DATE`, echten benannten
Fremdschlüsseln auf `users`/`projects` und ohne weitere Spalte. Die Abwesenheit einer Zeile ist der
Ausgangszustand. Siehe
[`docs/architecture.md`](../docs/architecture.md) und
[ADR 0155](../decisions/0155-tagesstand-des-album-entwurfs-am-kalendertag.md).

## Architektur / Umsetzung

Die Entscheidung ist als ADR
[`0155`](../decisions/0155-tagesstand-des-album-entwurfs-am-kalendertag.md) festgehalten und dort
begründet. Sie ergänzt ADR
[`0098`](../decisions/0098-album-entwurf-aus-vorschlag-und-eigener-entscheidung.md) Punkt 1 („der
Entwurf wird abgeleitet, nicht gespeichert"), ohne ihn zu ändern: es entsteht keine Zeile über ein
Foto, ein Event oder eine Albumentscheidung, und der Entwurf bleibt abgeleitet.

### Gewählter Ansatz

**Der Tagesstand liegt je Person, Projekt und Kalendertag in zwei Anwesenheitstabellen.** Je
Tabelle ist eine Zeile die ganze Aussage; ihre Abwesenheit heißt „aufgeklappt" bzw. „nicht
erledigt". Aufklapp-Zustand und Markierung sind damit strukturell getrennt: kein Schreibweg
berührt beide. Das Anlegen scheitert an einer SQLite-`DATE`-Spalte nicht — der Tag geht als
`YYYY-MM-DD` in ein `sa.Date()` und kommt als derselbe String zurück.

**Warum getrennt statt einer Tabelle mit zwei Flaggen:** Eine Zeile mit „zugeklappt, nicht
erledigt" müsste bei jedem Klappen mitgeschrieben werden; ein Fehler am einen Flag nähme den
anderen Zustand mit, und ein Mengenersatz („Alle aufklappen") dürfte die Markierungen nicht
anfassen. Zwei Tabellen machen beides ohne Bedingung wahr. Die alternative Fassung mit einer
Tabelle ist verworfen, nicht blockiert — sie wäre gleichwertig, aber schwächer.

**Browser-Speicher scheidet aus:** Das Sicherheitskonzept
([`0003`](../architecture/0003-securitykonzept.md), Browser-Speicher neben dem Token) erlaubt dort
nur einen Wahrheitswert unter festem Präfix plus Anmeldenamen, nie eine Projekt-Id oder einen Tag,
und ein zweites Gerät liefe auseinander. Der Stand gehört auf den Server.

### Wie „Kalendertag" entsteht

Der Tag ist das Datum von `events.started_at`: `events.started_at` ist eine naive lokale Zeit,
`dayKeyOf(...)` in `frontend/src/utils/timeOfDay.ts` ist reines String-Slicing der ersten zehn
Zeichen. Auf dem Server entsteht derselbe Wert über eine reine Funktion
`events.py::calendar_day(started_at) -> date` — eine Ableitung, zwei Aufrufer, nie zwei Regeln.

Der Tag ist bewusst **keine** Event- oder Lauf-Id: Events sind Laufartefakte, sie werden bei jedem
Lauf (`worker/criterion_scoring.py`, `build_grouping_and_rankings`) und bei jedem
Versatz-Neuaufbau (`worker/criterion_scoring.py::rebuild_run_grouping`) gelöscht und neu
geschrieben. Ein Fremdschlüssel auf `events` oder `criterion_scoring_runs` löschte die Haken über
die Kaskade, obwohl der Tag fortbesteht.

### Datenmodell und Migration

`backend/src/photosort/models.py`, zwei Modelle direkt nach `ProjectOverviewSeen`:

- `AlbumDraftCollapsedDay`, Tabelle `album_draft_collapsed_days`
- `AlbumDraftDoneDay`, Tabelle `album_draft_done_days`

Beide: Primärschlüssel `(user_id, project_id, day)`, `user_id`/`project_id` als echte, benannte
Fremdschlüssel (`fk_album_draft_collapsed_days_user_id` usw., Muster `ProjectOverviewSeen`),
`day: Mapped[date] = mapped_column(sa.Date(), primary_key=True)`, **keine weitere Spalte, kein
Zeitstempel**. `from datetime import date` ergänzen (bisher nur `datetime` importiert).

Eine Alembic-Revision unter `backend/alembic/versions/` (Kennung und `down_revision` aus
`python3 scripts/nummern.py migration album-entwurf-tagesstand` zum Umsetzungszeitpunkt; Lauf vor
dem Anlegen liefert `revision: d5f455e276c7`, `down_revision: 2be43c4b5fb7` — der Kopf kann sich
bis dahin verschieben, deshalb im Zweifel erneut abfragen, Exit `10` mit ausgewerteter
Befundzeile). Sie legt beide Tabellen an, schreibt **keine** Zeile (bestehende Projekte starten
aufgeklappt und unmarkiert) und droppt sie im `downgrade()`.

Prüfungen dazu: eigener Migrationstest im Muster von
`backend/tests/test_migration_ablauf_uebersicht_gesehen.py` (Spaltenmenge exakt, Primärschlüssel,
beide Fremdschlüssel benannt, kein Schreibvorgang im `upgrade`) und ein Fall in
`backend/tests/test_postgres_ddl_compatibility.py`.

**Projektlöschung:** `backend/src/photosort/project_deletion.py` löscht je Tabelle in
`reversed(Base.metadata.sorted_tables)`-Reihenfolge. Beide neuen Tabellen dort VOR `projects`
eintragen (Muster `project_overview_seen`), sonst fällt
`test_project_deletion.py::test_delete_projects_covers_every_table_reachable_from_projects`.
Dazu die Zeilen in `backend/tests/project_graph.py` ergänzen. Nutzer werden nicht gelöscht; ein
eigener `users`-Pfad entsteht nicht.

### API

Neues Router-Modul `backend/src/photosort/api/album_draft_days.py` (Muster
`api/project_overview.py`: `APIRouter(prefix="/projects", dependencies=[Depends(get_current_user)])`,
eigene `_ensure_project`-Kopie, SICHERHEITS-Kommentar im Kopf). In `main.py` neben
`project_overview` einbinden, in `tests/test_auth_guard.py::_protected_router_operations()` und in
`tests/test_openapi_beschreibungen.py::DOCUMENTED_ROUTES` aufnehmen — je Endpunkt ein eigener
401-Fall in `tests/test_api_album_draft_days.py`.

| Methode | Pfad | Payload | Antwort |
|---|---|---|---|
| `GET` | `/projects/{project_id}/album-draft/days` | — | `200` `AlbumDraftDaysOut {collapsed: date[], done: date[]}`, je aufsteigend sortiert |
| `PUT` | `/projects/{project_id}/album-draft/days/collapsed` | `{"days": ["YYYY-MM-DD", …]}` | `204`; `409` nur, wenn der Abgleich auch im zweiten Versuch nicht committet |
| `PUT` | `/projects/{project_id}/album-draft/days/done/{day}` | — (Tag im Pfad) | `204` |
| `DELETE` | `/projects/{project_id}/album-draft/days/done/{day}` | — | `204` |

Regeln, die der Router durchsetzt:

- **Die Person kommt ausschließlich aus `get_current_user`**; gelesen und geschrieben wird nur
  `(current_user.id, project_id)`. Eine Zeile der anderen Person verlässt den Server auf keinem
  Weg; der Zustand steht deshalb weder an `ProjectOut` noch an `AlbumDraftOut`.
- **Lesen:** `GET` liefert alle Zeilen **dieser** Person für dieses Projekt. Die Oberfläche
  schneidet sie mit den Tagen des geladenen Entwurfs; Markierungen für Tage, die der Entwurf nicht
  zeigt, sind damit wirkungslos und zählen auch in der Kopfzeile nicht mit. Kein Schreibvorgang,
  keine Nebenwirkung beim Lesen (Muster `GET …/overview-seen`).
- **Schreiben nur für einen vorhandenen Tag:** Die gültige Tagesmenge sind die
  `calendar_day(started_at)` der Events des jüngsten erfolgreichen `CriterionScoringRun` dieses
  Projekts (Helfer `api/photos/_reads.py::latest_successful_criterion_scoring_run_id` plus eine
  schmale Event-Abfrage; keine zweite Lauf-Auflösung neben `run_events`). Ein setzender Weg
  (`PUT` Mengenersatz, `PUT` Markierung) mit einem Tag außerhalb der Menge endet mit `422` und
  schreibt nichts. `DELETE` gilt für jeden Tag, weil es nur die eigene Zeile löscht. Ohne
  erfolgreichen Lauf ist die Menge leer: lesen liefert `{collapsed: [], done: []}`, setzen ist
  `422`.
- **Mengenersatz (`collapsed`):** ersetzt die Zeilen **dieser Person** innerhalb der gültigen
  Tagesmenge vollständig (Ist-Menge abgleichen, fehlende einfügen, überzählige löschen, ein
  `commit`; Duplikate im Payload vorher zur Menge falten). Zeilen ruhender Tage außerhalb der
  Menge bleiben unberührt. „Alle zuklappen" schickt alle Tagesschlüssel des Entwurfs, „Alle
  aufklappen" die leere Liste.
- **Markierung (`done`):** `PUT` fügt die Zeile bei Bedarf ein (idempotent), `DELETE` löscht sie
  (idempotent). Eine Markierung wird nie über einen Mengenersatz geschrieben — sonst überschrieben
  sich zwei Geräte derselben Person gegenseitig.
- **Nebenläufigkeit:** `day` im Pfad als Typ `datetime.date` (FastAPI antwortet auf alles außer
  `YYYY-MM-DD` mit `422`). Ein `IntegrityError` (zwei Tabs derselben Person, gelöschtes Projekt)
  wird gefangen, es folgt `rollback` und die erneute Projektprüfung → `404`, wenn das Projekt fort
  ist. Beim `PUT`/`DELETE` der Markierung ist das Ergebnis danach `204`: ein gleichzeitiges
  Einfügen derselben Zeile stellt genau den beabsichtigten Zustand her. **Beim Mengenersatz ist
  `204` eine zu prüfende Behauptung:** nach dem `rollback` wird der eigene Ist-Stand gelesen;
  entspricht er der beabsichtigten Menge, ist `204` richtig, andernfalls wird der Abgleich **genau
  einmal** wiederholt und `204` nur nach dessen `commit` geantwortet; ist der Stand danach noch
  ein anderer, folgt `409`. Nie `500`, kein `except Exception`.
- Ein unbekanntes Projekt ist `404` mit dem wortgleichen Text der übrigen Endpunkte.

### Datenfluss im Frontend

Neue Dateien:

- `frontend/src/api/albumDraftDays.ts` — vier Aufrufe über `apiFetch` (`pathParams` mit
  `project_id`, `day`), Typen aus `frontend/src/api/types.ts` nach Regeneration von
  `backend/openapi.json` (Export über `python backend/scripts/export_openapi.py`, dann
  `npm run api:generate`; Muster Spec 0654).
- `frontend/src/hooks/useAlbumDraftDays.ts` — `useQuery` mit Schlüssel
  `['album-draft-days', username, projectId]` (der Nutzername trennt den Cache über eine Abmeldung
  hinweg, Muster `hooks/useOverviewSeen.ts`; liegt außerhalb von `['photos', projectId]`, damit
  eine Invalidierung des Entwurfs ihn nicht mitreißt), `retry: false`, damit ein Lesefehler sofort
  als Fehler ankommt; `staleTime: Infinity`, weil der Stand sich nur durch die eigene Hand ändert.
  Die Schreibwege laufen als `useMutation` in **einem** `scope` je Projekt (TanStack v5), damit
  zwei schnelle Klicks nicht in umgekehrter Reihenfolge auf dem Server landen.

Ablauf:

1. **Laden.** `AlbumDraftPage` lädt Entwurf und Tagesstand parallel. Die Tagesliste wird erst
   gerendert, wenn beide Anfragen abgeschlossen sind (der Tagesstand zählt zum bestehenden
   `loading`), sonst sprängen die Tage nach dem ersten Bild von „aufgeklappt" in den gemerkten
   Zustand. Die lokalen Sätze `collapsedDayKeys`/`doneDayKeys` entstehen einmalig aus der Antwort.
2. **Handgriff (optimistisch).** Klick auf Klappen oder Kästchen setzt den lokalen Satz sofort
   (Muster `toggleDayCollapse` in `pages/AlbumDraftPage.tsx`) und schickt den Schreibweg. Der
   Mengenersatz schickt die ganze zugeklappte Menge, die Markierung genau ihren Tag.
3. **Erfolg.** Nichts weiter — kein Neuladen. Der vorhandene `layoutKey` aus den Tages-Schlüsseln
   hält `useDraftPosition` aktuell; ein zugeklappter Tag trägt weiterhin `data-draft-position`.
4. **Fehlerpfad AC 11.** Scheitert das **Schreiben** (jeder Nicht-2xx, also auch `409`), bleibt der
   lokale Satz stehen (kein Zurückrollen — kein Haken verschwindet ohne Zutun) und ein sichtbarer
   Hinweis erscheint inline über der Tagesliste. Er bleibt für den Rest des Seitenbesuchs stehen,
   auch wenn ein späterer Handgriff gelingt: ein zuvor gescheiterter Handgriff ist nicht
   nachweislich gespeichert.
5. **Lesefehler.** Die Seite ist voll bedienbar: alle Tage aufgeklappt, keine Markierung, der
   lokale Satz startet leer, Schreibwege werden gesendet (jede Markierung ist idempotent und kann
   die Zeile einer anderen Person nicht treffen). Der Hinweis aus 4 erscheint sofort, weil der
   gespeicherte Stand unbekannt ist.

Ist der Nutzer beim Absenden abgemeldet, greift der bestehende 401-Pfad von `apiFetch`; ein
Schreibweg läuft in dieser Sitzung dann nicht mehr.

### Zählung im Kopf (AC 6)

Die fünfte Kennzahl entsteht im Render aus `days` und dem Markierungs-Satz:
`done = days.filter((day) => doneKeys.has(day.dayKey)).length`, Text über eine reine Funktion in
`frontend/src/utils/albumDraft.ts`. Weil Zähler, Nenner und Kästchen aus **demselben** Render
stammen, ändern sie sich im selben Moment. Der Nenner sind die dargestellten Tage — ein
verschwundener Tag wirkt nicht nach (AC 9), ein Tag mit neuen Fotos bleibt erledigt und trägt die
neue Fotoanzahl (die bestehende Ableitung in `AlbumDraftDay` bleibt unverändert). Der
Personenfilter lässt Tage und Zählung unberührt: die Tage kommen aus `events`, nicht aus den
gefilterten Fotos.

### Betroffene Dateien

**Backend (neu/geändert)**

- `backend/src/photosort/models.py` — zwei Modelle
- `backend/alembic/versions/<kennung>_album_entwurf_tagesstand.py` — neu
- `backend/src/photosort/api/album_draft_days.py` — neu (vier Operationen)
- `backend/src/photosort/events.py` — `calendar_day(started_at)`
- `backend/src/photosort/api/photos/_reads.py` — Tagesmenge des jüngsten Laufs (Helfer, kein
  zweiter Lauf-Auflöser)
- `backend/src/photosort/main.py`, `backend/src/photosort/project_deletion.py`,
  `backend/tests/project_graph.py`
- `backend/tests/test_api_album_draft_days.py` (neu), `backend/tests/test_auth_guard.py`,
  `backend/tests/test_migration_album_draft_days.py` (neu),
  `backend/tests/test_postgres_ddl_compatibility.py`,
  `backend/tests/test_openapi_beschreibungen.py`
- `backend/openapi.json` (Regeneration, nicht von Hand)

**Frontend (neu/geändert)**

- `frontend/src/api/albumDraftDays.ts` (neu), `frontend/src/api/types.ts`,
  `frontend/src/api/generated/schema.d.ts` (Regeneration)
- `frontend/src/hooks/useAlbumDraftDays.ts` (neu), `frontend/src/utils/albumDraft.ts`,
  `frontend/src/utils/albumDraftTexts.ts`
- `frontend/src/pages/AlbumDraftPage.tsx` — lokale Sätze aus dem Hook, Zählung, Hinweis,
  `loading` um den Tagesstand erweitern; `AlbumDraftDay` bekommt `done`/`onToggleDone`; Gerüst der
  Kopfzeile um die Kennzahl erweitern (`AlbumDraftHeader`), `AlbumDraftDayControls` unverändert in
  der API, aber an den Hook verdrahtet
- Tests: `frontend/src/hooks/useAlbumDraftDays.test.tsx` (neu),
  `frontend/src/pages/AlbumDraftPage.days.test.tsx` (neu, Muster `.editing.test.tsx`), und in
  `frontend/src/test/albumDraftPage.tsx::resetAlbumDraftMocks` der Default für
  `getAlbumDraftDays`. Die **vier** bestehenden Seitentests (`.band`, `.editing`, `.lightbox`,
  `.persons`) brauchen zusätzlich je ein dateilokales `vi.mock('../api/albumDraftDays')`; ohne das
  greift der Default ins Leere und der echte `apiFetch` liefe im Test.

**Bedienung (AC 3, AC 5)**

Jeder Tag bekommt in `AlbumDraftDay` sein eigenes Kästchen „Tag erledigt" **außerhalb** des
bisherigen Klapp-`button` (kein verschachteltes Bedienelement) links vor dem Titel. Es nutzt
`frontend/src/components/ui/checkbox.tsx` (natives `<input type="checkbox">`, 44px-Zeile,
`label` als React-Knoten); der zugängliche Name trägt den Tag, damit er nicht sechsmal gleich
lautet. Die Markierung bleibt in der Kopfzeile sichtbar, wenn der Tag zugeklappt ist, und der
erledigte Tag wird gedämpft; die Fotoanzahl bleibt wie heute sichtbar. Wortwahl, Position der
Kennzahl und Maß der Dämpfung stehen im Abschnitt `## UI/UX`.

### Wiederverwendete Muster (mit Dateipfaden)

- **Anwesenheitstabelle + eigener Lese-/Schreibweg je Person:**
  `backend/src/photosort/models.py::ProjectOverviewSeen`,
  `backend/src/photosort/api/project_overview.py`,
  `backend/alembic/versions/1d3dbfdde02e_ablauf_uebersicht_gesehen.py`.
- **Idempotenter Schreibweg, `IntegrityError` nach `rollback` erneut geprüft:**
  `api/project_overview.py::mark_overview_seen`.
- **Abfrageschlüssel mit Nutzernamen, `retry: false`, Schreiben ohne Fehleranzeige:**
  `frontend/src/hooks/useOverviewSeen.ts`.
- **Optimistischer Schreibweg mit Fehlerplatz statt Neuladen:**
  `frontend/src/hooks/useDraftDecisions.ts`.
- **Tages-Schlüssel und Tagesüberschrift:** `frontend/src/utils/timeOfDay.ts::dayKeyOf` /
  `formatDayHeading`, `frontend/src/utils/eventGrouping.ts::groupEventsByDay`.
- **Projektprüfung und 404-Text:** `api/photos/_reads.py::get_project_or_404`, wortgleich in
  `api/album_draft_days.py` gespiegelt (die drei bestehenden `_ensure_project`-Kopien sind
  dateilokal, eine vierte ist dort das etablierte Muster).

### Umsetzungsschritte (ein PR)

1. **Datenmodell zuerst.** Zwei Modelle, Migration (Kennung/Slug über `scripts/nummern.py
   migration`), Einträge in `project_deletion.py` und `tests/project_graph.py`, Migrationstest,
   Postgres-DDL-Fall, Löschtest. — Grün ohne API.
2. **Tagesmenge und Router.** `events.py::calendar_day`, Helfer in `_reads.py`, dann
   `api/album_draft_days.py` mit vier Operationen; `main.py`, `test_auth_guard.py`,
   `test_openapi_beschreibungen.py`, `test_api_album_draft_days.py` (401 je Endpunkt, Personen-,
   Projekt- und Tagesgrenze, Idempotenz, Mengenersatz, ruhender Tag, kein Schreiben beim Lesen).
3. **Schnittstellenvertrag.** `backend/scripts/export_openapi.py`, `npm run api:generate`,
   `npm run api:check`; Typen in `frontend/src/api/types.ts`.
4. **Client und Hook.** `api/albumDraftDays.ts`, `hooks/useAlbumDraftDays.ts` samt Test
   (optimistisch, Fehler setzt Hinweis, Reihenfolge über `scope`).
5. **Oberfläche.** `utils/albumDraft.ts` (Zähltext), `utils/albumDraftTexts.ts` (Hinweis),
   `AlbumDraftDay` (Kästchen, Dämpfung), Kopfzeilen-Kennzahl, Verdrahtung in `AlbumDraftPage`,
   Default und `vi.mock` in `test/albumDraftPage.tsx` und den vier Seitentests, neue Seitentests.
6. **Doku.** `docs/architecture.md`, `specs/architecture/0002-testkonzept.md` und
   `specs/architecture/0004-design-system.md` sind bereits nachgezogen; der `developer` gleicht sie
   ab, falls die Umsetzung abweicht.

## UI/UX

### Design

**Stand:** ausgearbeitet
**Penpot-Seite:** Ansicht — Album-Entwurf
**Schlüssel:** album-entwurf

Sichtbare Oberfläche: **ja**, ausschließlich im Album-Entwurf. Der Schlüssel löst auf den Eintrag
`album-entwurf` in `design/penpot/views.json` auf: Breiten `mobile`/`desktop`, Zustände
`gefuellt`/`leer`/`ladend`/`fehler`, Bausteine `button`, `badge`, `alert`, `skeleton`, `input`,
`checkbox`; als Produktdatei neu geführt: `src/components/AlbumDraftDay.tsx`. Es entsteht **kein
neues Token, kein neues Symbol, keine neue Abhängigkeit**; das Kästchen ist der vorhandene Baustein
`components/ui/checkbox.tsx`. Sticky-Leiste (`AlbumDraftBar`), Endauswahl und Ablaufübersicht
bleiben unberührt.

### Seitenkopf: die Kennzahl der erledigten Tage

- **Wortlaut** (reine Funktion `draftDaysDoneText(done, total)` in `utils/albumDraft.ts`):
  `{done} / {total} · Tage erledigt`, z. B. `2 / 4 · Tage erledigt`. Kein Singular („Tag") —
  dieselbe Entscheidung wie bei `draftOverviewText` („1 Tage · 1 Events"); eine zweite Wortform
  gäbe es sonst nur hier.
- **Position:** in der Übersichtszeile von `AlbumDraftHeader`, direkt unter der `h1`, als
  **fünfter Eintrag** derselben Zeile: eigener `<span>` hinter `overviewText`, getrennt durch
  ` · `, gleiche Typografie `text-sm text-text`. Kein `whitespace-nowrap`: bei 360 px bricht die
  Zeile zwischen den Kennzahlen um, nie waagerecht scrollend. Neue Prop `doneText: string | null`;
  die Sticky-Leiste trägt die Zahl **nicht** (eine Zahl, eine Stelle).
- **Herkunft:** `done` und `total` entstehen im selben Render wie die Kästchen —
  `total = days.length`, `done = days.filter((d) => doneDayKeys.has(d.dayKey)).length`. Deshalb
  ändern sich Zahl und Häkchen im selben Moment (AK 6), der Personenfilter lässt beide unberührt
  (die Tage kommen aus `events`).
- **0 von 0:** Die Kennzahl wird genau dann gerendert, wenn die Tagesliste gerendert wird
  (`ready && hasEvents`). Ohne Tage fehlt sie ganz — nie `0 / 0`, nie ein Platzhalter; den Zustand
  erklärt der bestehende Leerhinweis. `0 / 4` ist dagegen ein gültiger, sichtbarer Wert.
- **Keine Live-Region:** kein `aria-live` an der Kennzahl. Die Rückmeldung eines Handgriffs trägt
  das Bedienelement selbst (natives Kästchen bzw. `aria-expanded` des Klapp-Knopfes); eine
  mitgelesene Summe bei jedem Klick wäre Lärm.

### Tageskopf: Kästchen „Tag erledigt" links vor dem Titel

Aufbau von `AlbumDraftDay` (DOM- und Fokusreihenfolge):

```
<section className="flex flex-col gap-4">
  <div className="flex items-center gap-3">
    <Checkbox checked={done} onCheckedChange={onToggleDone}
              label="Tag erledigt" aria-label={`Tag erledigt: ${heading}`}
              className="shrink-0" />
    <h2 className="min-w-0 flex-1">
      <Button variant="ghost" aria-expanded={!collapsed} aria-controls={panelId} …>
        ▶/▼  {heading}  [· erledigt]  [(N Bilder)]
      </Button>
    </h2>
  </div>
  {!collapsed && <div id={panelId}>…</div>}
</section>
```

- **Genau ein Kästchen je Tag**, **außerhalb** des Klapp-`button` (Geschwister im Zeilen-`div`,
  nie verschachtelt). Ein Klick auf das Kästchen klappt nicht auf/zu, ein Klick auf den Titel setzt
  keinen Haken (AK 3, AK 4) — strukturell, nicht durch Abfangen von Events.
- **Zugänglicher Name je Tag:** `Tag erledigt: {Tagesüberschrift}` (z. B. „Tag erledigt: Montag
  20.07.2026"), sichtbare Beschriftung bleibt `Tag erledigt`; sie ist im Namen enthalten (WCAG
  2.5.3). Der Tag kommt aus `formatDayHeading(day.dayKey)`, nie aus einem Literal.
- **Zustand als Wort:** Ist der Tag erledigt, steht in der Kopfzeile sichtbar ` · erledigt` — auch
  zugeklappt (AK 5). Getragen wird der Zustand von nativem `checked` **und** diesem Wort; die
  Dämpfung ist nur die dritte, schwächste Spur („kein Zustand allein über Farbe").
- **Dämpfung ohne Deckkraft:** Bei erledigtem Tag tragen **Titel und Fotoanzahl** `--text-muted`
  (≈ 6,1:1 auf `--bg`, AA). Das Wort `erledigt` bleibt in `--text`, damit die Aussage nicht
  mitgedämpft wird; das Kästchen behält seinen voll kontrastierten Zustand (`--border-control`,
  gesetzt `--accent`, Beschriftung `--text-h`). **Bildflächen werden nicht gedämpft** (ADR 0112,
  keine `opacity-*`/Filter über bildtragenden Dateien) — „gedämpft" betrifft ausschließlich die
  Kopfzeile.
- **Trefferflächen und Abstand:** Beide Bedienelemente sind sichtbar **44 px** hoch (Kästchen über
  `min-h-11` des Primitive, Kategorie „Eingabefelder und Kontrollkästchen"; Klapp-Zeile über die
  bestehende Ausnahme „Zeilenhöhe zeilenweiser Listen"). Zwischen beiden `gap-3` = 12 px, weil
  beide `tap-target` tragen (Regel 2 der Aufspannung). Kein neues `h-11`/`min-h-11`-Literal an der
  Aufrufstelle.
- **Tastatur:** natives Vorgehen — Tab erreicht erst das Kästchen, dann den Klapp-Knopf; Leertaste
  schaltet das Kästchen, Enter/Leertaste den Knopf; die globale `:focus-visible`-Kontur ist die
  einzige Fokusdarstellung. Kein neues Kürzel.
- **Fotoanzahl bleibt sichtbar** (`(N Bilder)`, unverändert nur im zugeklappten Zustand), hinter
  dem Zustandswort.
- **Kein Fokus- und kein Scrollsprung** durch Setzen/Entfernen; kein Spinner, kein `disabled`
  während des Schreibens (optimistisch, wie `toggleDayCollapse` heute).
- **Umsetzungshinweis (statische Prüfung):** Die Zeile `h-auto min-h-11 w-full justify-start` ist
  fundstellengenau freigegeben (`designSystem.scales.contract.test.ts`, `AlbumDraftDay.tsx`). Die
  Bedingung für die Dämpfung per `cn('h-auto min-h-11 w-full justify-start whitespace-normal px-2
  py-1 text-left text-lg font-normal', done && 'text-text-muted')` anhängen, damit der Ausschnitt
  unverändert steht.

### Zustände

| Zustand | Seitenkopf | Tagesliste | Hinweis | Bedienbarkeit |
|---|---|---|---|---|
| `gefuellt` | `{n} / {m} · Tage erledigt` | Kästchen je Tag, gesetzte Haken und gedämpfte Kopfzeilen aus dem gemerkten Stand | keiner | voll |
| `leer` (kein Event/Lauf, Cloud-Freigabe fehlt, Eye abgeschaltet) | keine Kennzahl | keine Tage, keine Kästchen, keine Sammelknöpfe | keiner; bestehende Leerhinweise mit ihrem Weg | wie heute |
| `ladend` (Entwurf **und** Tagesstand) | keine Kennzahl | `CurationSkeletonList`, kein Kästchen | keiner | keine Handgriffe |
| `fehler` (Entwurf/Projekt laden scheitert) | keine Kennzahl | keine Tage | bestehender Fehler-`Alert` mit „Erneut versuchen"; **kein** Tagesstand-Hinweis (es gibt keine Liste zu bedienen) | nur der Wiederholweg |
| Lesefehler des Tagesstands (Entwurf geladen) | `0 / {m} · Tage erledigt` | alle Tage aufgeklappt, kein Haken, kein Wort | Warnhinweis **sofort** | voll, Schreibwege laufen |
| Schreibfehler | lokaler Stand | Haken bleibt stehen (kein Zurückrollen) | Warnhinweis erscheint und bleibt | voll |
| `zugeklappt` | unverändert | Titel, ggf. ` · erledigt`, `(N Bilder)`, kein Panel | — | Kästchen und Klapp-Knopf |
| `erledigt` | Zähler im selben Render | Titel und Fotoanzahl `--text-muted`, Wort `erledigt` in `--text`, Kästchen gesetzt | — | voll |

- **Kein Aufblitzen beim Laden:** Der Tagesstand zählt zum bestehenden `loading`; der erste Render
  der Tage trägt bereits den gemerkten Klapp-Zustand. Ein „alles aufgeklappt, dann zuklappend" ist
  damit ausgeschlossen.
- **Sammelknöpfe** (`AlbumDraftDayControls`, unverändert `secondary sm`, „Alle Tage
  aufklappen"/„Alle Tage zuklappen"): wirken sofort lokal, kein Spinner, keine Rückfrage, keine
  Bestätigung; sie ändern **keine** Markierung und damit nicht die Kennzahl. „Alle zuklappen"
  zugeklappter Tage bleibt ein gültiger Aufruf.
- **Endauswahl unberührt** (AK 12): `AlbumSelectionPage`/`AlbumDraftClosing` bekommen weder
  Kästchen noch Kennzahl noch Zustandswort; ihre Tagesgliederung (`groupPhotosByDay`) bleibt
  unverändert.

### Hinweis „nicht dauerhaft gemerkt" (AK 11)

- **Ort:** inline zwischen `AlbumDraftFilterNotices` und `AlbumDraftDayControls` — über der
  gesamten Tagesfläche inklusive der Sammelknöpfe, weil auch diese schreiben. Nicht `sticky`, kein
  Dialog, keine Überlagerung.
- **Form:** `Alert variant="warning"` (Baustein `alert` des Entwurfs): Fläche `--elevated`, 1 px
  `--accent`, Symbol `info`, Titel `--text-h`, Beitext `--text`, `rounded-md`, `p-3`. **Ohne**
  „Erneut versuchen" — ein gescheiterter Satz lässt sich nicht nachweislich nachholen, und ein
  Wiederholknopf behauptete das Gegenteil.
- **Wortlaut** (zwei Konstanten in `utils/albumDraftTexts.ts`): Titel `Nicht dauerhaft gemerkt`,
  Beitext `Der Tagesstand wird in dieser Sitzung nicht dauerhaft gemerkt.` Kein Schließen-Knopf;
  der Hinweis bleibt für den Rest des Seitenbesuchs, auch wenn ein späterer Handgriff gelingt.
  `role="alert"` meldet ihn beim Erscheinen an; er steht bei Lesefehler sofort, bei Schreibfehler
  nach dem ersten gescheiterten Schreibweg.
- **Was sichtbar bleibt:** Kästchen und Kennzahl zeigen den lokalen Stand; nichts verschwindet ohne
  Zutun und ohne diesen Hinweis.

### Design-System: Nutzung

Verwendet werden ausschließlich vorhandene Bausteine und Tokens: `ui/checkbox.tsx` (18 px,
`rounded-xs`, `--border-control`, `--surface`, gesetzt `--accent`; `min-h-11`-Zeile),
`ui/button.tsx` `ghost` (unverändert), `ui/alert.tsx` `warning` (unverändert), Typografie
`text-sm text-text` / `--text-muted`, Abstände `gap-3`/`gap-4`, Radien unverändert. Keine
`opacity`, keine Filter, kein neues Symbol, kein neuer Baustein in `views.json`. Das Muster steht in
[`0004-design-system.md`](../architecture/0004-design-system.md) unter „Wiederkehrende Muster".

### Offene Punkte des Entwurfs

- **Kein Zustand für „nicht dauerhaft gemerkt":** `album-entwurf` führt nur
  `gefuellt`/`leer`/`ladend`/`fehler`. Ort, Form und Wortlaut des Hinweises legt dieser Abschnitt
  fest; der Entwurf trägt sie nicht.
- **Keine Umbruchregel und kein 0-von-0-Fall** für die fünfte Kennzahl: Der Entwurf zeigt sie im
  Seitenkopf, sagt aber nichts über 360 px und nichts über „keine Tage". Hier: eigener `<span>` in
  der Übersichtszeile, Umbruch zwischen den Kennzahlen, ohne Tage gar keine Kennzahl.
- **Kein Token für das Maß der Dämpfung:** Der Entwurf sagt „gedämpft" ohne Wert. Hier:
  `--text-muted` auf Titel und Fotoanzahl, Wort `erledigt` in `--text` — keine Deckkraft (statisch
  geprüft, ADR 0112).
- **Keine zugänglichen Namen:** Penpot trägt sie nicht. Hier: `Tag erledigt: {Tagesüberschrift}`;
  der Klapp-Knopf behält seinen bisherigen Namen und trägt bei erledigtem Tag zusätzlich das Wort
  `erledigt` — Tests wählen ihn deshalb über ein Namenspräfix, nie über Gleichheit.

### Prüfbare Namen (für TDD)

- Kästchen: `getByRole('checkbox', { name: 'Tag erledigt: Montag 20.07.2026' })`.
- Kennzahl: `getByText('2 / 4 · Tage erledigt')` (der `<span>` trägt genau diesen Text).
- Hinweis: `getByRole('alert')` mit `data-alert-variant="warning"` und Titel
  `Nicht dauerhaft gemerkt`.

## Security

**Einordnung: sicherheitsrelevant, kein Blocker.** Neu sind vier Endpunkte, zwei Tabellen mit je
einer Zeile pro Person, Projekt und Kalendertag, und ein zweiter Zustand, den nur sein Eigentümer
sieht. Kein Secret, kein externer Dienst, kein Cloud-Aufruf, kein Bilddatenfluss, kein Fremdtext in
Antwort, Persistenz oder Log: Die Antwort trägt ausschließlich Datumswerte. Kein neues Asset — ein
Tag ist gröber als die Fotos, aus denen er stammt, und steht jedem angemeldeten Nutzer ohnehin im
Entwurf (`events.started_at`). Die Auflagen gelten für den `developer`; die Nachweise gehören nach
`backend/tests/test_api_album_draft_days.py`, `backend/tests/test_project_deletion.py`,
`backend/tests/test_auth_guard.py` und `frontend/src/hooks/useAlbumDraftDays.test.tsx`.

### Fremde Zeilen sind strukturell unerreichbar

- **S1 — Auth-Torwächter: router-weit, in der Vollständigkeitsliste, vier eigene 401-Fälle.**
  `api/album_draft_days.py` trägt `dependencies=[Depends(get_current_user)]` am `APIRouter` und
  wird in `tests/test_auth_guard.py::_protected_router_operations()` eingetragen; jeder der vier
  Endpunkte bekommt einen eigenen, pfadbenannten 401-Fall. Fehlt der Listeneintrag, prüft der
  Vollständigkeitstest den Router nicht, und ein später ergänzter Endpunkt ohne eigenes
  `current_user` wäre still öffentlich — ein unauthentifizierter Lese- und Schreibzugriff auf den
  Tagesstand einer Person. Die 401 steht vor jeder Aussage über das Projekt (Muster
  `test_api_duplicate_group_index.py::test_the_401_stands_before_any_statement_about_the_project`).
- **S2 — Die Person kommt ausschließlich aus `get_current_user`.** `user_id = current_user.id`
  wird einmal am Anfang gelesen, vor jedem `commit`/`rollback`; jede lesende und schreibende
  Anweisung trägt `(user_id, project_id)`. `user_id` steht in keinem Payload, keinem Pfad und
  keinem Query-Parameter. Das Eingabeschema des Mengenersatzes hat genau ein Feld `days` und
  `extra="forbid"`: ein mitgeschicktes `user_id` ist `422` und nicht still unwirksam. Nachweis:
  zwei Personen mit je einem Tag; jedes `GET` enthält nur die eigenen Tage, und nach einem
  Schreibvorgang von A sind die Zeilen von B unverändert (Zeilenzahl und Werte).
- **S3 — Der Mengenersatz fasst ausschließlich eigene Zeilen an.** Gelöscht und eingefügt wird über
  das Prädikat `(user_id, project_id, day)`, nie über `project_id` und `day` allein und nie über
  den Primärschlüssel eines aus fremder Abfrage stammenden Objekts. Bei Verletzung nimmt „Alle
  aufklappen" der einen Person die zugeklappten Tage der anderen mit — ein Schreibvorgang auf
  fremde Daten, der in keinem Antwortfeld auffiele. Nachweis: A und B haben denselben Tag
  zugeklappt; A schickt die leere Liste, B behält seine Zeile.
- **S4 — `DELETE` trifft genau eine eigene Zeile.** Gelöscht wird `(current_user.id, project_id,
  day)`; ein Tag ohne bestehende Zeile ist `204`. Die Idempotenz ist zugleich die Bedingung dafür,
  dass der Antwortweg nicht unterscheidet, ob eine Zeile da war — der Löschpfad ist kein
  Auskunftspfad über den eigenen Bestand und braucht kein Vorab-Lesen im Client.

### Projektbindung und Eingabegrenze

- **S5 — Projekt zuerst, wortgleich `404`.** `_ensure_project` läuft vor jedem Lesen und Schreiben,
  mit dem Text der übrigen Endpunkte. Ein unbekanntes Projekt ist `404` und kein neues
  Enumerationsorakel: Beide Nutzer sehen alle Projekte (`GET /projects`), und die 401 steht davor.
- **S6 — Die gültige Tagesmenge ist projektgebunden.** Sie entsteht aus
  `calendar_day(started_at)` der Events des jüngsten **erfolgreichen** `CriterionScoringRun`
  **dieses** Projekts (`api/photos/_reads.py::latest_successful_criterion_scoring_run_id` plus
  Event-Abfrage, kein zweiter Lauf-Auflöser). Eine Abfrage ohne Projektprädikat machte einen Tag
  aus Projekt B in Projekt A gültig; die Eingabegrenze wäre dann eine fremde Tagesmenge und die
  Tabelle wüchse an einem Tag, der zu diesem Projekt nie gehörte. Nachweis: ein Tag, den nur ein
  Lauf des anderen Projekts kennt, ergibt hier `422`; ein Projekt ohne erfolgreichen Lauf liefert
  `{collapsed: [], done: []}` und `422` auf jeden setzenden Weg.
- **S7 — `422` heißt: nichts geschrieben.** Beide setzenden Wege prüfen **alle** Elemente gegen die
  Menge, bevor die erste Zeile angefasst wird; ein Element außerhalb ergibt `422` und lässt den
  Ist-Stand unverändert (ein Test prüft Zeilenzahl und Werte davor/danach). `day` im Pfad ist
  `datetime.date` — alles außer `YYYY-MM-DD` ist `422` vor jedem Datenbankzugriff —, und im Body
  ist jedes Element ein Datum in diesem Format. Die Meldung des fachlichen `422` ist ein fester
  Satz ohne den Tag; der angenommene Wert wird nicht gespiegelt.
- **S8 — Die Tabelle wächst nicht über die gültige Menge hinaus.** Jeder Insert läuft durch S7, und
  der Primärschlüssel ist ein typisiertes `date`: höchstens eine Zeile je Person, Projekt und
  Kalendertag. Die Obergrenze ist die Zahl der Kalendertage, die je in einem erfolgreichen Lauf
  dieses Projekts vorkamen, mal zwei Personen und zwei Tabellen — ein Angreifer kann keinen
  beliebigen Schlüssel einfügen, auch nicht über eine wiederholte Anfrage. Zeilen verschwundener
  Tage bleiben (Architektur) und gehören zu derselben endlichen Menge.
- **S9 — Die Payload-Länge schlägt nicht in eine Anweisung durch.** Duplikate werden vor dem
  Abgleich zur Menge gefaltet (10 000 Kopien eines gültigen Tages schreiben genau eine Zeile und
  erzeugen keinen `IntegrityError`), und der Abgleich liest die eigenen Zeilen dieses Projekts
  (durch S8 begrenzt) und vergleicht im Speicher — ein `IN`-Prädikat über die Payload-Liste
  entsteht nicht: Eine überlange Liste kann an einer herstellerabhängigen Parameter-/
  Ausdrucksgrenze als `500` enden, und der Speichervergleich ist ohnehin billiger. Ein eigenes
  Body-Limit braucht es nicht: Dieselbe Größenklasse wie jeder JSON-Body, und das Projekt setzt
  kein Rate-Limiting, konsistent mit der übrigen API.

### Nebenläufigkeit

- **S10 — Nur `IntegrityError` wird gefangen, nie `Exception`.** Der Fang folgt `rollback`, dann
  eine erneute Projektprüfung über eine frische `select`-Abfrage — nie `session.get` auf der
  abgelaufenen Identity-Map (Muster `api/project_overview.py::_ensure_project`). Ergebnis: `404`,
  wenn das Projekt fort ist, sonst `204` (beim Mengenersatz nach S11); nie `500`, kein
  Datenbanktext in der Antwort. Ein `except Exception` beantwortete echte Fehler mit `204` und
  behauptete einen Schreibvorgang, der nicht stattfand.
- **S11 — Beim Mengenersatz ist `204` eine Behauptung, die geprüft werden muss.** Für
  `PUT …/done/{day}` und `DELETE` gilt „sonst `204`" unverändert: Ein gleichzeitiges Einfügen
  derselben Zeile stellt genau den beabsichtigten Zustand her. Für den Mengenersatz nicht: Zwei
  Tabs derselben Person rechnen ihren Abgleich auf demselben Ist-Stand; der zweite committet in
  einen `IntegrityError` und rollt **seine ganze Ersetzung** zurück. Ein `204` ließe die Oberfläche
  (kein Neuladen, `staleTime: Infinity`) einen Stand zeigen, den der Server nicht hat, und zwar
  ohne den Hinweis aus AC 11. Deshalb: nach dem `rollback` den eigenen Ist-Stand innerhalb der
  gültigen Tagesmenge erneut lesen; entspricht er der beabsichtigten Menge, ist `204` richtig (die
  andere Sitzung hat dasselbe geschrieben); andernfalls den Abgleich **genau einmal** wiederholen
  und `204` nur nach dessen `commit` antworten; ist der Stand danach immer noch ein anderer, `409`
  ohne Erfolgsbehauptung. Keine Schleife ohne Ende, kein zweiter `204`-Weg.

### Sichtbarkeit zwischen den beiden Nutzern

- **S12 — Ein Zustand, den nur sein Eigentümer sieht, hat genau einen Lesepfad.** Das ist
  `GET …/album-draft/days`; der Stand steht weder an `ProjectOut` noch an `AlbumDraftOut`,
  `EventOut` oder `PhotoOut`. `ProjectOut` ist für beide Personen gleich und sein Client-Schlüssel
  trägt keine Identität — ein Feld dort zeigte den Zustand der anderen Person, und der Zustand der
  anderen ist eine Produktentscheidung, keine Erweiterung. Nachweis: die beiden Personen markieren
  verschiedene Tage, keine Antwort enthält den Tag der anderen; die Feldmenge von
  `AlbumDraftDaysOut` ist auf Gleichheit gepinnt, und an `ProjectOut`/`AlbumDraftOut` ändert sich
  nichts (die bestehenden Antworttests bleiben unverändert grün).
- **S13 — Keine HTTP-Zwischenspeicherung über `no-store` hinaus.** Die Antwort ist eine Funktion des
  anfragenden Nutzers; ein `ETag` oder ein `Cache-Control` darüber hinaus ist nur zulässig, wenn
  der Schlüssel den Nutzer enthält (Sicherheitskonzept, Cache-Schlüssel-Auflage). Im Client liegt
  der Stand ausschließlich im Speicher: Der Query-Schlüssel ist
  `['album-draft-days', username, projectId]`, und `frontend/src/App.tsx::AppShell.handleLogout`
  leert den Cache mit `queryClient.clear()`, bevor es zur Anmeldung navigiert. `decodeUsername`
  trennt dabei nur den Cache und bleibt Anzeige, nie Zugriffsentscheidung — der Kommentar an der
  Schlüsselfunktion sagt das (Muster `hooks/useOverviewSeen.ts`).
- **S14 — Kein Tag und keine Projekt-Id im Browser-Speicher.** Der Stand gehört auf den Server
  (Architektur); `api/albumDraftDays.ts` und `hooks/useAlbumDraftDays.ts` schreiben nichts nach
  `localStorage`, `sessionStorage` oder IndexedDB. Die Regel des Sicherheitskonzepts („neben dem
  Token nur ein Wahrheitswert unter festem Präfix plus Anmeldenamen") gilt unverändert: ein Eintrag
  mit Tagesschlüsseln überlebte das Abmelden und läge im Browserprofil auf der Platte. Nachweis:
  statischer Wächter über die beiden neuen Dateien gegen die Speicher-APIs; der Hook-Test pinnt den
  Schlüssel samt Nutzername.

### Vertrag, Log und Löschung

- **S15 — Der Vertrag trägt keine internen Ids.** `AlbumDraftDaysOut` ist eine ausdrückliche
  Projektion auf genau `collapsed: date[]` und `done: date[]` (aufsteigend sortiert,
  `YYYY-MM-DD`), nie die Serialisierung einer Modellzeile; `user_id`, `project_id` und die
  Zeilen-Primärschlüssel kommen in keiner Antwort und in keinem der neuen Schemata von
  `backend/openapi.json` vor. Nachweis: Feldmenge auf Gleichheit, jedes Element gegen
  `^\d{4}-\d{2}-\d{2}$`, `npm run api:check` nach Regeneration grün. Beschreibungstext und
  `Field(examples=…)` nennen nur Verhalten und synthetische Daten — die Datei ist öffentlich.
- **S16 — Kein Tag im Anwendungs-Log und in keiner Fehlermeldung.** Die vier Endpunkte fügen keine
  Logzeile hinzu. Wird eine gebraucht, trägt sie `project_id` und das Ergebniswort, nie den Tag,
  nie Username oder `user_id`: Ein Tag ist eine Aussage über die Fotografier-Gewohnheiten der
  Familie, und Logzeilen überleben die Projektlöschung. Der Tag steht bei `PUT`/`DELETE` im Pfad
  und erscheint deshalb in der uvicorn-Zugriffszeile; das wird bewusst nicht als Befund geführt —
  derselbe Server, dieselben Tage stehen jedem angemeldeten Nutzer im Entwurf, und
  Zugriffsprotokolle liegen außerhalb des Bedrohungsmodells. Im Anwendungs-Log, in Fehlermeldungen
  und in einem gespiegelten Antwortfeld hat er nichts zu suchen. Nachweis: ein Marker-Tag durch
  alle vier Wege, `caplog` enthält ihn nicht; das fachliche `422` trägt den festen Satz.
- **S17 — Die Zeilen sterben mit dem Projekt.** Beide Tabellen stehen in
  `project_deletion.py` vor `projects` und in `tests/project_graph.py`; ohne die Einträge
  überlebten die Tage eines gelöschten Projekts als personenbezogene Residuen, und die beiden
  Vollständigkeitstests prüften sie stillschweigend nicht. Nutzer werden nicht gelöscht, ein
  eigener `users`-Pfad entsteht nicht.
- **S18 — Lesen ist ohne Nebenwirkung.** `GET …/album-draft/days` legt keine Zeile an und schreibt
  nichts (Muster `GET …/overview-seen`, Test „kein Schreiben beim Lesen"). Ein lesender Pfad, der
  bei fehlender Zeile eine anlegt, wäre ein zustandsändernder `GET` und veränderte den Stand beim
  bloßen Öffnen der Seite.
- **S19 — Kein zweiter Schreibpfad.** Außer `api/album_draft_days.py` und der Projektlöschung
  schreibt kein Modul die beiden Tabellen — kein Worker, kein Lauf-Aufräumen, keine
  Bereinigungsmigration. Ein Lauf, der „erledigte" Tage löscht, nähme eine Nutzeraussage ohne
  Zutun zurück (AC 8/9). Wächter: struktureller Test über den Syntaxbaum, der die Modulmenge auf
  Gleichheit prüft (Muster `test_models.py::test_exactly_the_two_known_modules_write_taken_at`) —
  eine Aufrufstellenzählung sieht ein `delete()` in einem Worker nicht.

### Ausdrücklich geprüft und ohne Befund

Kein neuer XSS-Sink: Die Antwort trägt nur Datumswerte, die Oberfläche setzt sie über
`formatDayHeading(day.dayKey)` als React-Textknoten zusammen — kein Servertext in `aria-label`,
`title` oder HTML-String-Prop. Kein CSRF: Token ausschließlich als `Authorization: Bearer`, nie als
Cookie (ADR 0005). Keine Secrets, kein Cloud-Aufruf, kein Bilddatenfluss, keine Änderung an der
Einwilligung. Kein neues Orakel: Beide Nutzer sehen alle Projekte, ein unbekanntes Projekt ist
`404` mit dem bestehenden Text, und ein `422` verrät nur, ob ein Tag im Entwurf liegt — den liest
derselbe Aufrufer ohnehin über `GET …/album-draft`. Kein Rate-Limiting nötig, konsistent mit der
übrigen API. Endauswahl, Export, Schrittleiste und Stand-Zeile lesen und schreiben die neuen
Tabellen nicht (AC 10/12); die Projektlöschung erfasst sie über S17.

**Sicherheitskonzept anpassen: nein.** Es entsteht keine neue Kategorie — die Auflagen fallen unter
bestehende: `user_id` allein aus dem JWT-Claim (Zeile, die mit `project_overview` bereits eine
Anwesenheitstabelle führt), `IntegrityError` nie als `500`, ein nutzereigener Zustand mit genau
einem Lesepfad und ohne Feld an `ProjectOut`, die Browser-Speicher-Regel, die 422-Eingabegrenze, die
Cache-Schlüssel-Auflage und „keine personenbezogenen Daten in Log oder Fehlertext". Der umsetzende
Pull Request erweitert die bestehenden Ankerzeilen um den neuen Router und die Schreibstelle.

## Teststrategie

**Grundlage:** Die Story speichert einen Zustand, dessen Schlüssel ein Kalendertag ist. Drei Zusagen
tragen sie: der Stand gilt **je Person und Projekt**, er hängt am **Tag statt am Lauf**, und ein
gescheiterter Lese- oder Schreibweg **versteckt nichts**. Die Prüfungen entstehen in der
Reihenfolge der Umsetzungsschritte (Datenmodell → API → Vertrag → Client/Hook → Oberfläche → E2E);
jede Stufe wird rot gesehen, bevor sie grün wird.

### Geschärfte Akzeptanzkriterien

Nur die Stellen, an denen ein Test ohne Schärfung nicht entscheiden könnte, ob er das Kriterium
erfüllt. Es entstehen keine neuen Produktzusagen.

| AK | Testscharfe Fassung |
|---|---|
| 1 | „Zuletzt zugeklappt" ist die gespeicherte Zuklapp-Menge von (Person, Projekt) am Ende des letzten Besuchs. Jeder Tag außerhalb ist aufgeklappt; ohne Zeilen (erster Besuch) sind alle aufgeklappt. |
| 2 | Beide Sammelknöpfe schreiben die **vollständige** Menge: „Alle zuklappen" alle Tages-Schlüssel des geladenen Entwurfs, „Alle aufklappen" die leere Menge. Nach erneutem Öffnen gilt genau diese Menge. |
| 3 | „Genau ein eigenes Bedienelement" = genau ein `checkbox` je Tagesabschnitt, Geschwister des Klapp-Knopfs (nicht darin), Name `Tag erledigt: {Tagesüberschrift}`; Tab erreicht das Kästchen vor dem Klapp-Knopf, Leertaste schaltet. „Zustand als Wort" = sichtbarer Text `erledigt` in der Tageskopfzeile, auch zugeklappt. |
| 4 | Zuklappen sendet keinen Markierungs-Schreibweg und lässt den Haken stehen; Markieren sendet keinen Zuklapp-Schreibweg und ändert `aria-expanded` nicht. |
| 5 | Zugeklappt erledigt zeigt die Kopfzeile ` · erledigt` **und** `(N Bilder)`. |
| 6 | Wortlaut exakt `{done} / {total} · Tage erledigt`; `total` = Zahl der dargestellten Tage, `done` = davon markierte; eine Serverzeile für einen nicht dargestellten Tag zählt in keinem der beiden. Kennzahl, Kästchen und Wort stammen aus demselben Render; ohne Tage gibt es keine Kennzahl (nie `0 / 0`). |
| 7 | „Selber Browser" = der Server liest je Token, und der Abfrageschlüssel enthält den Nutzernamen; „jedes Gerät" = zweiter Client mit eigenem Token derselben Person sieht dieselben Zeilen. |
| 8 | Keine der genannten Handlungen ändert eine Zeile der beiden Tagestabellen: Streichen, Wiederaufnehmen/Hinzufügen (Bewertungsschreibweg), Tauschen, Endauswahl-Entscheidung, Personenfilter, neuer Klassifizierungslauf. Ein Entwurfs-Neuladen setzt den lokalen Satz nicht zurück. |
| 9 | Tagesschlüssel = Kalenderdatum von `started_at`; keine Fremdschlüssel auf Events/Läufe, deshalb überlebt die Zeile einen neuen Lauf. Ein weiterhin vorhandener Tag bleibt erledigt und trägt die neue Fotoanzahl; ein verschwundener Tag wird weder dargestellt noch gezählt. |
| 10 | Markieren schreibt ausschließlich die beiden Tagestabellen; Schrittleiste, Stand-Zeile, Ablaufübersicht, Endauswahl und Export lesen sie nicht. „Alle erledigt" setzt keinen Abschlusszustand. |
| 11 | Wortlaut: Titel `Nicht dauerhaft gemerkt`, Beitext `Der Tagesstand wird in dieser Sitzung nicht dauerhaft gemerkt.` Lesefehler: Seite voll bedienbar, alle Tage offen, kein Haken, Hinweis sofort, Schreibwege laufen. Schreibfehler: lokaler Stand bleibt, kein erneuter Leseaufruf (kein stilles Zurückrollen), Hinweis bleibt für den Rest des Besuchs. |
| 12 | Die Endauswahl trägt weder ein `Tag erledigt`-Kästchen noch die Kennzahl `… · Tage erledigt`. |

### Was welche Ebene trägt

| Ebene | Gegenstand | Ort | AK |
|---|---|---|---|
| Backend-Unit | Tagesableitung an der Mitternachtsgrenze und in String-Form | `backend/tests/test_events_calendar_day.py` (neu) | 1, 9 |
| Backend-Integration | vier Operationen, Personen-/Projektgrenze, Tagesmenge, Idempotenz, Mengenersatz, neuer Lauf, Tabellendifferenz | `backend/tests/test_api_album_draft_days.py` (neu) | 1, 2, 4, 7, 8, 9, 10 |
| Backend-Schema | Migration, Downgrade, Postgres-Rendering, Projektlöschung | `test_migration_album_draft_days.py` (neu), `test_postgres_ddl_compatibility.py`, `project_graph.py`, `test_project_deletion.py` (unverändert), `test_migration_chain.py` (unverändert) | 9, 10 |
| Backend-Vertrag | 401 je Operation, Beschreibungspflicht, Artefakt | `test_auth_guard.py`, `test_openapi_beschreibungen.py`, `test_openapi_vertrag.py` (unverändert) | Querschnitt |
| Frontend-Unit | Zähltext | `frontend/src/utils/albumDraft.test.ts` (ein Fall) | 6 |
| Frontend-API | vier Aufrufe, Pfade, Rumpf | `frontend/src/api/albumDraftDays.test.ts` (neu) | Querschnitt |
| Frontend-Hook | Cache-Trennung, `retry`/`staleTime`, Schreibreihenfolge, Fehlerweitergabe | `frontend/src/hooks/useAlbumDraftDays.test.tsx` (neu) | 7, 8 |
| Frontend-Seite | Bedienung, Zustände, Zählung, Fehlerhinweis | `frontend/src/pages/AlbumDraftPage.days.test.tsx` (neu) sowie je ein Fall in `.persons.`/`.editing.`/`.band.test.tsx` | 1–6, 8–12 |
| Frontend-Endauswahl | keine Markierung, keine Kennzahl | `frontend/src/pages/AlbumSelectionPage.test.tsx` (ein Fall) | 12 |
| E2E | echter Reload, Trefferflächen | `e2e/tests/album-entwurf.spec.ts` (ein Fall), `e2e/tests/tap-targets.spec.ts` | 1, 2, 3, 5 |

### Backend: `test_api_album_draft_days.py`

Aufbau nach dem Muster von `test_api_project_overview.py` (echte In-Memory-DB,
`authenticated_api_client`, zweiter Client je Person mit eigenem Token). Tagesmenge und Events baut
eine dateilokale Fabrik `_event_on_day(session, run, position, day)`.

| Gegenstand | Zusicherungen (Testfälle) | Gefangene Fehlklasse |
|---|---|---|
| Zugriffsschutz | je Operation ein eigener 401-Fall (`GET days`, `PUT collapsed`, `PUT done/{day}`, `DELETE done/{day}`) | ungeschützter neuer Endpunkt, obwohl der Router im Guard steht |
| Lesen | frisches Projekt liefert exakt `{collapsed: [], done: []}`; Antwort trägt keine weitere Zeile (kein Nutzer, kein Zeitstempel); Einfügereihenfolge umgekehrt → aufsteigend sortiert; `GET` schreibt keine Zeile; alle Zeilen dieser Person werden geliefert, auch für Tage außerhalb der aktuellen Menge; ohne erfolgreichen Lauf leer | Lesen als Schreibweg; unsortierte Antwort; Zusatzfelder; Tagesmenge als Lesefilter |
| Person × Projekt | Matrix A/B × P/Q; zweiter Client derselben Person sieht denselben Stand; mitgeschicktes `user_id` im Rumpf/Query ändert nichts; Zeile der anderen Person verlässt den Server nie | Abfrage ohne `user_id`, fremder Stand sichtbar |
| Gültige Tagesmenge | mehrere Events am selben Tag ergeben **einen** Tagesschlüssel; Menge stammt aus dem jüngsten **erfolgreichen** Lauf (ein späterer `FAILED`-Lauf verschiebt sie nicht) | Menge aus allen Events oder aus dem jüngsten Lauf statt des jüngsten erfolgreichen |
| Schreiben ungültig | `PUT done` für Tag außerhalb → 422, keine Zeile; `PUT collapsed` mit `[gültig, ungültig]` → 422 und **nichts** geschrieben (Atomarität); ungültiges Datum im Pfad/Rumpf → 422; Projekt-Id ohne Ganzzahl → 422; unbekanntes/gelöschtes Projekt → 404 | Teil-Schreibung, ungeprüfter Pfad, 500 statt 422 |
| Idempotenz | `PUT done` zweimal → 204, eine Zeile; `DELETE` zweimal → 204, keine Zeile; `DELETE` für Tag ohne Zeile und für Tag außerhalb der Menge → 204 | Unique-Verletzung als 500; 404 statt 204 |
| Mengenersatz | `[D1,D2]` → beide; danach `[D2]` → nur D2; `[]` → keine; Duplikate im Rumpf werden gefaltet; Zeile eines ruhenden Tages außerhalb der Menge bleibt unberührt; Zeilen der anderen Person bleiben unberührt | Anhängen statt Ersetzen; Löschen ruhender Tage; Fremdzeilen |
| Neuer Lauf | Markierung/Zuklappung anlegen, Events des Laufs löschen, zweiten erfolgreichen Lauf mit überlappendem und verschwundenem Tag anlegen → Zeilen überleben, überlappender Tag bleibt schreibbar, verschwundener Tag ist 422, seine Zeile wird weiter geliefert | Kaskade über einen Fremdschlüssel; Menge aus dem alten Lauf |
| Nebenläufigkeit | zweiter Tab derselben Person (kommittierte Zeile zwischen Prüfung und Einfügen) → 204 und genau eine Zeile; beim Mengenersatz nach gescheitertem zweiten Versuch → 409, kein Erfolg behauptet; Projekt während des Schreibens gelöscht → 404, nie 500 | `IntegrityError` als 500; verwaiste Zeile; behaupteter Erfolg |
| AC 8 / AC 10 | Tabellendifferenz vor/nach allen vier Operationen: nur die beiden Tagestabellen ändern sich; Streichen, Wiederaufnehmen, Tauschen und Endauswahl-Entscheidung über die echten Endpunkte lassen beide Tagestabellen unverändert | Nebenwirkung auf Bewertung, Entscheidung, Projekt oder Lauf |
| Antwortvertrag | exakt `{collapsed, done}` mit `YYYY-MM-DD`-Strings | zusätzliche Felder, Datumsobjekte |

### Datenmodell, Migration, Projektlöschung

- **`test_migration_album_draft_days.py`** (neu, Muster
  `test_migration_ablauf_uebersicht_gesehen.py`): `revision`/`down_revision` aus
  `scripts/nummern.py migration album-entwurf-tagesstand` zum Umsetzungszeitpunkt; beide Tabellen
  mit Spaltenmenge exakt `{user_id, project_id, day}`, `day` als `DATE`, Primärschlüssel aus allen
  drei, beide Fremdschlüssel benannt; `upgrade` schreibt keine Zeile; zweite Zeile für dasselbe
  Tripel strukturell unmöglich; derselbe Tag für zwei Personen und zwei Tage für dieselbe Person
  erlaubt; `downgrade` droppt beide.
- **`test_postgres_ddl_compatibility.py`**: zwei Fälle für die neue Revision — `upgrade` rendert
  beide Tabellen mit `day DATE`, dem dreispaltigen Primärschlüssel und den benannten
  Fremdschlüsseln; `downgrade` droppt beide.
- **`project_graph.py`**: je eine Zeile in `album_draft_collapsed_days` und
  `album_draft_done_days` für den Graph-Nutzer. Danach verlangen die **unveränderten** Tests
  `test_delete_projects_removes_every_row_of_the_given_project`,
  `..._covers_every_table_reachable_from_projects` und `..._returns_deleted_row_counts_per_table`
  die Einträge in `project_deletion.py` (vor `projects`).
- **`test_migration_chain.py`** bleibt unverändert und prüft die Kette.

### Frontend

**`api/albumDraftDays.test.ts`** (neu, Muster `projectOverview.test.ts`): vier Aufrufe über
`apiFetch` — `GET /projects/{project_id}/album-draft/days`, `PUT …/days/collapsed` mit `{days}`,
`PUT …/days/done/{day}`, `DELETE …/days/done/{day}`; Pfadparameter als `pathParams`; `204` →
`undefined`.

**`hooks/useAlbumDraftDays.test.tsx`** (neu):

1. Schlüssel `['album-draft-days', 'daniel', 7]` (Nutzername aus dem Token).
2. Lesefehler ohne Wiederholung: genau ein Aufruf (bare `QueryClient`, damit ein vergessenes
   `retry: false` auffällt).
3. `staleTime: Infinity`: Rerender und zweiter Mount mit demselben Client → ein Aufruf;
   `invalidateQueries({queryKey: ['photos', 7]})` löst keinen Tagesabruf aus.
4. Schreibreihenfolge im gemeinsamen `scope`: zweiter Schreibweg startet erst, wenn der erste
   abgeschlossen ist (erster Mock als offenes Promise).
5. Schreibfehler wird als abgelehntes Promise weitergereicht (kein Verschlucken; wo der Hinweis
   lebt, entscheidet die Seite).

**`pages/AlbumDraftPage.days.test.tsx`** (neu, Muster `.editing.test.tsx`):

| Fall | Zusicherung | AK |
|---|---|---|
| Erster Besuch | `{collapsed: [], done: []}` → alle Tage aufgeklappt, `0 / 3 · Tage erledigt`, kein Haken | 1, 6 |
| Gemerkter Stand | `{collapsed: ['2026-07-21'], done: ['2026-07-20']}` → Tag 21 zu, 20/22 offen; Tag 20 Haken und ` · erledigt`; Kopf `1 / 3` | 1, 5, 6 |
| Laden | Tagesabfrage offen → kein Tagesabschnitt, kein Kästchen (Skeleton); nach Auflösen trägt der **erste** Render den gemerkten Zustand (kein Aufklapp-Blitz) | 1 |
| Zuklappen | `setCollapsedDays` mit voller Menge, kein `markDayDone`/`unmarkDayDone`; Haken unverändert; zugeklappter Tag trägt weiter `data-draft-position` | 2, 4 |
| Erledigt setzen/entfernen | `markDayDone`/`unmarkDayDone` genau mit dem Tag; `aria-expanded` unverändert; kein `setCollapsedDays` | 3, 4 |
| Optimistisch | offenes Promise → Haken/Zuklappen sofort sichtbar, Bedienelement bleibt `enabled`, kein Spinner | 3 |
| Sammelknöpfe | „Alle zuklappen" = alle Tages-Schlüssel, „Alle aufklappen" = `[]`; Haken und Kopf unverändert; Serverzeile für einen nicht dargestellten Tag wird nicht mitgeschickt; kein Dialog, keine Rückfrage | 2, 4, 6, 9 |
| Struktur/Tastatur | genau ein `checkbox` je Abschnitt, nicht in einem `button`; Name `Tag erledigt: Montag 20.07.2026`; Tab-Reihenfolge Kästchen → Klapp-Knopf; Leertaste schaltet | 3 |
| Zugeklappt erledigt | Kopfzeile trägt ` · erledigt` und `(N Bilder)` | 5 |
| Neuer Lauf/neue Fotos | derselbe Tag mit einem Foto mehr → Haken bleibt, `(N+1 Bilder)`; `getAlbumDraftDays` wird nicht erneut aufgerufen | 9 |
| Verschwundener Tag | `done`-Zeile für einen Tag, den der Entwurf nicht zeigt → kein Kästchen, Zähler und Nenner ohne ihn | 9 |
| Lesefehler | Warnhinweis (`role=alert`, `data-alert-variant=warning`, Titel `Nicht dauerhaft gemerkt`) sofort; alle Tage offen, `0 / m`; Klick schreibt und hakt; Entwurfshandgriffe bedienbar | 11 |
| Schreibfehler | Haken bleibt, `getAlbumDraftDays` bleibt bei einem Aufruf, Hinweis erscheint und bleibt nach einem späteren erfolgreichen Handgriff | 11 |
| Alle erledigt | `m / m · Tage erledigt`; „Zur Endauswahl" weiter vorhanden und nicht gesperrt; Zählerzeile der Sticky-Leiste unverändert (keine zweite Zahl) | 6, 10 |
| Ohne Tage | keine Kennzahl, kein Kästchen (bestehender Leerhinweis) | 6 |

**Je ein Fall in bestehenden Dateien** (nutzt deren Fixtures, statt sie zu duplizieren):

- `AlbumDraftPage.persons.test.tsx`: Personenfilter setzen → Haken und Kennzahl unverändert (AK 8).
- `AlbumDraftPage.editing.test.tsx`: Streichen und Wiederaufnehmen → Haken/Kennzahl unverändert,
  `getAlbumDraftDays` bleibt bei einem Aufruf (AK 8).
- `AlbumDraftPage.band.test.tsx`: Tausch → dasselbe (AK 8).
- `AlbumSelectionPage.test.tsx`: kein `Tag erledigt`-Kästchen, keine Kennzahl (AK 12).

**Testunterbau:** `src/test/albumDraftPage.tsx::resetAlbumDraftMocks` bekommt den Default
`getAlbumDraftDays → {collapsed: [], done: []}`. **Jede** der vier bestehenden Seitentests
(`.band`, `.editing`, `.lightbox`, `.persons`) braucht zusätzlich
`vi.mock('../api/albumDraftDays')` — `vi.mock` ist dateilokal; ohne die Zeile greift der Default ins
Leere und der echte `apiFetch` liefe im Test.

**`utils/albumDraft.test.ts`:** `draftDaysDoneText(0, 4) === '0 / 4 · Tage erledigt'`, `(2, 4)`, und
kein Singular bei `(1, 1)`.

**Nicht per Verhaltenstest geprüft:** die Dämpfung (Farbe/Deckkraft) — sie ist Gestaltung,
getragen vom Design-Vertrag und der Sichtprüfung; der Verhaltensnachweis ist das Wort `erledigt`,
der nicht-farbliche Kanal. Ebenso ungeprüft in jsdom: Fokus- und Scrollsprung, tatsächliche
44-px-Flächen.

### E2E

- **`e2e/tests/album-entwurf.spec.ts`, ein neuer Fall:** einen Tag erledigt setzen und zuklappen,
  **echt neu laden**, danach Haken, Zuklapp-Zustand und Kennzahl unverändert; im `finally` über die
  API zurücksetzen. Neuer Helfer `e2e/lib/albumDraftDays.ts` (`readOwnDayState`,
  `restoreOwnDayState`) liest den Vorzustand über den neuen `GET` und schreibt ihn über
  `PUT collapsed`/`PUT`/`DELETE done` zurück — Rücksetzung über die API, damit sie auch bei
  kaputter Oberfläche greift.
- **`e2e/tests/tap-targets.spec.ts`:** das neue Kästchen und den Tages-Klapp-Knopf in den
  Album-Abschnitt aufnehmen; `EXPECTED_CONTROL_COUNT` 52 → 54. Beide sind laut UI-Abschnitt 44 px
  hoch und stehen mit 12 px Abstand nebeneinander — genau die Fehlerklasse „überlappende
  Trefferflächen", die der Spec per `elementFromPoint` fängt. `assertTappable` klickt nicht, deshalb
  keine Zustandsrücksetzung nötig.
- **`e2e/tests/no-horizontal-scroll.spec.ts`:** unverändert; die Album-Route ist bereits erfasst,
  die fünfte Kennzahl und die Kästchenzeile bei 360 px laufen automatisch mit.
- **Kein zweiter Reload-Fall über mehrere Tage:** Der Seed führt genau einen Entwurfstag (acht
  Fotos, 17 Minuten Abstand); „genau die zuletzt zugeklappten" über mehrere Tage ist damit im
  Browser nicht darstellbar. Diese Zusage trägt der Seitentest mit synthetischen Tagen; der echte
  Reload belegt Setzen/Entfernen und Zuklappen am einen Tag.

### Vertragsartefakt und Register

- **`test_openapi_beschreibungen.py`:** die vier Operationen in `DOCUMENTED_ROUTES` aufnehmen
  (Beschreibungspflicht). Der Test prüft **nur gelistete** Routen — der Eintrag ist Handarbeit und
  gehört in den Schritt „Schnittstellenvertrag".
- **`test_auth_guard.py`:** `album_draft_days.router` in `_protected_router_operations()`; der
  parametrisierte Test erzeugt daraus die 401-Fälle. Die vier pfadbenannten 401-Fälle in der neuen
  API-Datei bleiben zusätzlich.
- **`backend/openapi.json`** regenerieren (`python backend/scripts/export_openapi.py`),
  `npm run api:generate`; `test_openapi_vertrag.py` ist bis dahin rot und nennt den
  Nachführbefehl. `npm run api:check` (in `typecheck`) und `tsc` prüfen die erzeugten Typen an jeder
  Aufrufstelle; `src/api/types.ts` bekommt die Aliase auf `components['schemas']`.

### Testkonzept

[`0002-testkonzept.md`](../architecture/0002-testkonzept.md) ist ergänzt: Abschnitt „Tagesstand je
Person: Kalendertag als Schlüssel, Mengenersatz neben idempotentem Einzelweg" mit fünf
Festlegungen (Grenzprüfung der Tagesableitung, neuer Lauf als Abwesenheitsnachweis eines
Fremdschlüssels, Tagesmenge als Schreibvorbedingung mit Atomarität, getrennte Prüfung von Ersatz-
und Einzelweg, Serverzeile ≠ Anzeige) und der benannten Grenze des E2E-Seeds.

## Entscheidungen

- **architect konsultiert (Schritt 1):** konkreter Bezug auf Datenmodell, Router und Entwurfsseite;
  Ergebnis ist ADR 0155 plus der Architektur-Abschnitt dieser Spec.
- **ux-ui-designer konsultiert (Schritt 2):** `## Design` im Issue-Body schließt den Skip aus;
  Ergebnis ist der UI/UX-Abschnitt und der Eintrag in `0004-design-system.md`.
- **test-engineer konsultiert (Schritt 3):** nicht-triviales Verhalten mit Serverzustand,
  Idempotenz und Fehlerpfad; Ergebnis ist der Teststrategie-Abschnitt und der Nachtrag in
  `0002-testkonzept.md`.
- **security-engineer konsultiert (Schritt 3):** neue Eingaben von außen, neues Datenmodell und
  Datensichtbarkeit zwischen den beiden Nutzern; Ergebnis ist der Security-Abschnitt.
- **Mengenersatz antwortet nach `IntegrityError` nicht blind mit `204`:** Ist-Stand lesen, sonst
  einmal wiederholen, sonst `409` (Security S11). Die Architektur-Zeile ist entsprechend
  angeglichen; das Frontend behandelt jeden Nicht-2xx als Schreibfehler und zeigt den Hinweis.
- **Vier statt drei bestehende Seitentests** brauchen den neuen Mock (`.band`, `.editing`,
  `.lightbox`, `.persons`); die Architektur-Zeile ist korrigiert.
- **`design/penpot/views.json`** trägt den Eintrag `album-entwurf` mit `AlbumDraftDay.tsx` und
  `checkbox` (Nachzug aus dem Entwurfslauf); er gehört zu diesem Feature-Branch.

## Offene Fragen

Keine.

## Out of Scope

- Eine Markierung des Schritts „Kuratierung" als abgeschlossen (AC 10); die Endauswahl bleibt ohne
  Tagesmarkierung (AC 12).
- Persistenz im Browser (Sicherheitskonzept verbietet Projekt-Ids und Tage dort).
- Ein Aufräumjob für ruhende Zeilen verschwundener Tage (ADR 0155: sie bleiben, endlich begrenzt).
- Automatisch abgeleitete Erledigung aus der Bewertungslage; die Markierung setzt nur die Person.
