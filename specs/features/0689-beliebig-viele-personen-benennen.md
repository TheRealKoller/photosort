# 0689 - Gesichtserkennung: weitere Personen benennen

**Status:** Implemented ([PR #695](https://github.com/TheRealKoller/photosort/pull/695))
**Erstellt:** 2026-12-16
**Bezug:** [Issue #689](https://github.com/TheRealKoller/photosort/issues/689), ADR [`0161`](../decisions/0161-beliebig-viele-personen-markierung-im-album.md), Vorgänger [Spec 0292](./0292-personen-erkennen.md), [Spec 0548](./0548-auswahlvorschlag-personen.md), [Spec 0551](./0551-personenuebersicht-je-projekt.md)

**Umfang:** über dem Richtwert von rund 200 Zeilen. Grund: Die Story hebt eine Datenmodell-Grenze auf, verallgemeinert die Erkennung auf N Personen, erweitert Filter, Direktlink, Personenübersicht, Auswahlvorschlag und die Oberfläche und ändert die Lösch- und Anzeigezusagen an mehreren Stellen; jede davon braucht eigene Zusagen zu Test und Security.

## Ziel

PhotoSort benennt auf den Fotos heute nur die beiden Nutzer, Daniel und seine Frau. Nach einem gemeinsamen Urlaub mit Freunden wollen die beiden auch deren Fotos gezielt finden, im Album-Entwurf ansehen und dafür sorgen können, dass ausgewählte Menschen im Album vorkommen. Anlass ist ein Urlaubsalbum, das gerade zusammengestellt wird.

Deshalb lassen sich beliebig viele Menschen benennen. Benannt wird nur, wen ein Nutzer ausdrücklich festlegt; über alle anderen Menschen speichert PhotoSort weiterhin nichts. Wie bisher wiegt eine falsche Benennung schwerer als ein übersehenes Foto, und die Erkennung bleibt auf dem eigenen Server. Welche Personen der Auswahlvorschlag berücksichtigt, bestimmen die Nutzer je Person ausdrücklich — nicht jede benannte Person zählt automatisch dazu.

Diese Story löst die bisherige Festlegung „höchstens zwei Personen, über andere Menschen wird nichts gespeichert" bewusst ab: An ihre Stelle tritt „nur ausdrücklich benannte Menschen, über Menschen ohne Namen wird nichts gespeichert".

## User Story

Als einer der beiden Nutzer möchte ich neben uns beiden auch weitere Menschen, etwa Freunde aus einem gemeinsamen Urlaub, auf den Fotos benennen und für ausgewählte von ihnen festlegen können, dass der Auswahlvorschlag sie im Album berücksichtigt, damit ich ihre Fotos gezielt finde und im Album-Entwurf ansehe — ohne dass ein Foto fälschlich jemandem zugeschrieben wird und ohne dass über Menschen ohne Namen etwas gespeichert wird.

## Akzeptanzkriterien

**Personen anlegen, auflisten und entfernen**

- [ ] Eine Person lässt sich mit gültigem Namen und gültigem Gesicht unabhängig von der Zahl bereits festgelegter Personen anlegen; insbesondere liefert `POST /persons` für die 31. Person `201`. Zwei gleichzeitige Anlagen mit verschiedenen Namen liefern beide `201`.
- [ ] Ein doppelter Name wird in jeder Schreibweise nach `name_key` (Groß-/Kleinschreibung, NFC/NFD) mit `409` abgelehnt; es entstehen weder eine Person noch eine Referenz noch eine Korrektur. Ein umgangener Vorabcheck endet weiterhin als `409`, nie als `500`.
- [ ] Eine neue Person entsteht ausschließlich mit ihrer ersten Referenz und der Korrektur dieses Fotos; die Prüfungen „ein Gesicht je Person und Foto", „ein Gesicht gehört höchstens einer Person" und „ähnelt einer anderen Person" gelten unverändert gegen **jede** andere festgelegte Person, auch bei mehr als zwei. Abweisungen nennen keinen Namen und schreiben nichts.
- [ ] Eine neue Person ist mit `consider_in_album = false` angelegt. `GET /persons` liefert alle Personen in aufsteigender `Person.id`-Reihenfolge, jeweils mit `{id, name, reference_count, consider_in_album}`; die Reihenfolge hängt weder von einem Gesicht noch von einer Ähnlichkeit oder der Markierung ab.
- [ ] Die Migration erhält bei den vorhandenen Personen Namen, Referenzen, Erkennungen und Korrekturen unverändert und setzt ihre Markierung auf `true`; `slot`, `ck_persons_slot` und `uq_persons_slot` entfallen, `UNIQUE(name_key)` und die drei neuen Indizes auf `person_id` bestehen. Der Downgrade bricht bei mehr als zwei Personen laut ab, ohne eine Zeile zu verändern; bei höchstens zwei vergibt er `slot` in `id`-Reihenfolge und stellt die alten Regeln wieder her.
- [ ] `DELETE /persons/{id}` antwortet `204` und danach `404`. Nach dem Commit existiert in **keinem** Projekt und an keinem Foto eine Zeile mit dieser `person_id` in `photo_person_corrections`, `photo_person_detections`, `person_references` oder `persons`; alle anderen Personen samt ihren Zeilen bleiben unverändert, die entfernte Person wird nicht mehr erkannt und ihre Markierung ist fort. Projektlöschung und Fotolöschung behalten ihre bisherigen Kaskadenregeln: Personen, Referenzen und Markierung überleben eine Projektlöschung.

**Gesicht zuordnen und Person wählen**

- [ ] Detailansicht und „Ohne Namen" verwenden dasselbe Auswahl-Element. Es zeigt die festgelegten Personen in `GET /persons`-Reihenfolge, unabhängig vom gewählten Gesicht und von der Markierung; kein Eintrag ist vorausgewählt, hervorgehoben, vorgeschlagen oder fokussiert. Die Suche filtert nur, sortiert nicht um, hebt keine Treffer hervor und löst je Tastendruck keine Anfrage aus.
- [ ] Mit mindestens einer festgelegten Person enthält das Auswahl-Element ein Suchfeld; bei null Treffern erscheint „Keine Person mit diesem Namen.", ohne die Möglichkeit „Neue Person…" zu entfernen. „Neue Person…" steht außerhalb des scrollbaren Personenbereichs und bleibt auch bei 31 Personen ohne Scrollen durch die Liste erreichbar. Bei noch keiner festgelegten Person erscheint direkt das Namensformular.
- [ ] „Neue Person…" ist unabhängig von der Zahl festgelegter Personen verfügbar; es gibt weder eine `<2`-Bedingung noch die Ablehnung „Es sind bereits zwei Personen festgelegt.". „Festlegen" ist bei getrimmt leerem Namen deaktiviert; ein doppelter oder ungültiger Name wird als `Alert` mit `aria-invalid` am Feld gemeldet, die Eingabe bleibt stehen.
- [ ] „Abbrechen" und Esc schließen bzw. leeren nach der festgelegten Reihenfolge (erst Suchbegriff leeren, dann schließen) und geben den Fokus an den Auslöser zurück; beim Öffnen liegt der Fokus im Suchfeld bzw. Namensfeld. Während einer Anfrage sind nur die Bedienelemente **dieses** Auswahl-Elements gesperrt; andere Karten bleiben bedienbar.
- [ ] In der Detailansicht erscheinen nur die Personen, die das Foto tatsächlich trägt, in `Person.id`-Reihenfolge mit dem bisherigen Herkunftswort („Erkannt" / „Von Hand zugeordnet") und dem bisherigen Gesichtsstatus. „Person ergänzen" erscheint nur, solange mindestens eine festgelegte Person fehlt, bietet nur fehlende Personen ohne „Neue Person…" an und verschwindet danach.
- [ ] Ein Foto ohne Person zeigt „Diesem Foto ist noch keine Person zugeordnet."; ohne festgelegte Person „Noch keine Person festgelegt.". Nach erfolgreicher Zuordnung schließt das Auswahl-Element, die Zeile erscheint sofort, und der Fokus kehrt an den Auslöser zurück.
- [ ] In „Ohne Namen" öffnet je Karte genau ein Auslöser „Person wählen" das gemeinsame Auswahl-Element. Nach erfolgreicher Zuordnung oder Neuanlage verlässt die Karte die Liste, der Fokus geht auf „Person wählen" der nachrückenden Karte, sonst der vorherigen, sonst auf das `h2` „Ohne Namen"; bei Ablehnung bleibt Karte und Auswahl mit `Alert` stehen. Der Einleitungstext lautet wörtlich: „Gesichter, die noch keiner Person zugeordnet sind – auch auf Fotos, die schon einen Namen tragen. Über Menschen ohne Namen speichert PhotoSort nichts."
- [ ] Ein von Hand entfernter Name kehrt auch nach weiteren Klassifizierungsläufen nicht von selbst zurück, auch wenn die Erkennung die Person erneut findet. Die Hinweistexte verwenden „Menschen ohne Namen"; „andere Menschen" und Texte zur Zwei-Personen-Grenze kommen in der Oberfläche nicht mehr vor.
- [ ] Bei 360 px ist die Personenwahl mobil bedienbar: kein waagerechtes Scrollen der Seite, der Personenbereich scrollt senkrecht in sich (`max-h-64`), „Neue Person…" und „Abbrechen" stehen fest darunter, Personenschaltflächen sind sichtbar mindestens 44 px hoch, Namen werden nicht gekürzt und brechen um; je Seite ist höchstens ein Auswahl-Element offen.

**Erkennung und Schutz**

- [ ] Für ein verwertbares Gesicht gilt: Es ist Kandidat genau einer Person, wenn die größte Ähnlichkeit zu deren Schwerpunkt `ACCEPT_SIMILARITY` erreicht **und** die größte Ähnlichkeit die zweitgrößte um mindestens `DISTINCT_MARGIN` übertrifft; gibt es keine zweite Person mit Schwerpunkt, entfällt der Abstand. Beide Schwellen gelten inklusiv (`>=`); Gleichstand an der Spitze ergibt keinen Kandidaten, NaN nie.
- [ ] Eine Person ist auf einem Foto erkannt genau dann, wenn genau ein Gesicht ihr Kandidat ist. Je Gesicht gibt es höchstens einen Kandidaten, je Person auf einem Foto höchstens eine Benennung. Ein nicht benanntes Gesicht darf unerkannt bleiben; eine falsche Benennung entsteht unter keiner Eingabe. Die Markierung beeinflusst die Erkennung nicht: Auch unmarkierte Personen werden erkannt und verglichen.
- [ ] Über Menschen ohne Namen entsteht weiterhin nichts Dauerhaftes: kein Tabelleneintrag, kein Merkmal, keine Box, kein Ausschnitt, kein Protokolleintrag. Ein vollständiger Durchlauf von „Ohne Namen" lässt sämtliche Tabellen unverändert, ruft nie `embed` auf und schreibt weder Dateien noch Prozess-Cache. Ein einprägsames Merkmal unbekannter Gesichter taucht außer im zugelassenen Schreibweg einer benannten Person weder in Tabellen noch in Logs, API-Antworten oder Cloud-Anfragen auf.
- [ ] Erkennung, Merkmale, Ausschnitte und Namen verlassen den Server auch mit Cloud-Einwilligung nicht. Ein Lauf mit und ohne festgelegte Personen bzw. mit unterschiedlichen Markierungen erzeugt dieselben Anfragen an Dritte. Der Import-Graph-Wächter bleibt unverändert; kein Cloud-Modul erreicht Personenmodule und `selection.py` bleibt frei von Personen- und Netzimporten.
- [ ] Die Konstanten in `person_matching.py` bleiben unverändert; ein Lauf mit vielen Personen benennt ausschließlich nach der Top-1/Top-2-Regel, und die Prüfung gegen jede andere Person ist äquivalent zu ihr (gleiches Ergebnis für dieselben Ähnlichkeiten).

**Filter in Bildbestand, Detailansicht und Album-Entwurf**

- [ ] `GET /projects/{id}/photos` und `GET /projects/{id}/photos/{photo_id}/sequence-position` akzeptieren beliebig viele wiederholte `person_id`-Werte bis einschließlich `MAX_PERSON_FILTER_IDS = 100`, dedupliziert; 101 Werte oder ein Wert außerhalb `1 … MAX_QUERY_POSITION` ergeben `422`. Eine unbekannte oder entfernte Id liefert eine leere Liste.
- [ ] Mehrere `person_id`-Werte sind UND-verknüpft: Geliefert werden genau die Fotos, die jede genannte Person wirksam tragen. Die Abfrage ist als gruppierte Zählabfrage umgesetzt; die Zahl der ausgeführten SELECTs hängt nicht von der Zahl der Personenfilter ab.
- [ ] Die Positionsabfrage ist für jede Mehrpersonen-Filterkombination das Orakel der seitenweise gelieferten Liste: Für jedes Foto und jede Kombination (einzeln, mehrere, zusammen mit Bewertungs- und Kamera-Filter) stimmt der Index mit der Stelle in der Liste überein; Fotos außerhalb des Filters haben keinen Index. `total` und Seitengrenzen bleiben konsistent.
- [ ] Die Personenfilterung ist rein lesend: Ein Aufruf mit einer oder mehreren Person-Ids verändert weder Entwurf noch Vorschlag, Bewertungen, `selection_position` noch sonst eine Zeile. Im Album-Entwurf wird die Auswahl clientseitig über `PhotoOut.persons` auf dieselbe UND-Regel angewendet; Zählung, gestrichene Zeile, Hinzufügen-Panel, Band und Tagesstand bleiben unverändert, und ein Filterwechsel löst weder Schreiben noch Neuladen aus.
- [ ] Die Filtergruppe heißt „Personen" und enthält „Alle" sowie jede festgelegte Person in `GET /persons`-Reihenfolge; der Sonderfall „Beide" entfällt. Mehrere Personen sind gleichzeitig wählbar (`aria-pressed`), „Alle" ist genau bei leerer Auswahl gedrückt und setzt die Auswahl leer. Die Auswahl steht als wiederholtes `?person=<id>` in `GET /persons`-Reihenfolge in der Adresse; ein Direktlink stellt dieselbe Auswahl her.
- [ ] Unbekannte oder inzwischen entfernte Ids werden erst nach geladenem `GET /persons` per `replace` aus der Adresse entfernt; die übrigen bleiben erhalten. In Bildbestand wirkt die Personenauswahl zusammen mit der Bewertungs- und Kameraleiste (UND); „Filter zurücksetzen" leert beide Dimensionen. Die Gruppe erscheint nicht während des Ladens und ohne Personen; ein Ladefehler zeigt „Die Personen konnten nicht geladen werden." mit „Erneut versuchen".
- [ ] In der Detailansicht laufen Blättern, Positionszähler und „Zurück zum Grid" innerhalb der gefilterten Mehrpersonen-Folge und tragen dieselbe wiederholte `person`-Liste; ein Direktlink funktioniert. Bei 360 px bleibt die Filtergruppe ein eigener waagerechter Scrollbereich; auch mit 30 Personen erzeugt sie kein waagerechtes Scrollen der Seite.

**Personenübersicht**

- [ ] Die Übersicht zeigt je festgelegter Person genau eine Gruppe in `GET /persons`-Reihenfolge und genau eine Gruppe „Ohne Namen", immer zuletzt; ohne festgelegte Person gibt es nur „Ohne Namen" und keine Sprungleiste.
- [ ] Die Gruppenleiste ist einzeilig und haftet unter der App-Kopfzeile: links ein `<select>` mit Ausgangsoption „Zu Gruppe springen…", den Personen in `GET /persons`-Reihenfolge und „Ohne Namen" als letztem Eintrag, rechts eine Schaltfläche „Ohne Namen", die von jeder Scrollposition aus erreichbar ist, unabhängig davon, ob Personen geladen sind.
- [ ] Ein Sprung scrollt das `h2` der Gruppe unter beide haftenden Leisten und setzt den Fokus auf das `h2`; die Adresse bleibt unverändert, Gruppen-Ids stammen aus `person.id`, nie aus einem Namen, und das Auswahlfeld steht danach wieder auf der Ausgangsoption.
- [ ] Die Fotoabfrage einer Personengruppe startet erst, wenn die Gruppe sichtbar wird oder angesprungen wird; beim Öffnen mit 30 Personen entstehen nicht 30 gleichzeitige Fotolisten. Überschrift und Platzhalter stehen von Anfang an; Lade-, Fehler-, Leer- und `404`-Zustände sowie das Entfernen der Gruppe mit Fokus auf das `h1` bleiben wie festgelegt.
- [ ] Statusleiste und Einleitung von „Ohne Namen" bleiben inhaltlich unverändert; die Statusleiste liegt unter der Gruppenleiste und überlappt sie nicht.

**Markierung „Im Album berücksichtigen"**

- [ ] `PersonOut.consider_in_album` wird von `GET /persons` geliefert. `PUT /persons/{id}/consider-in-album` mit exakt `{consider_in_album: bool}` liefert `PersonOut`, wirkt global für beide Nutzer und alle Projekte (zuletzt gesetzte Einstellung gilt), liefert `404` für unbekannte Personen und `422` für fehlende, zusätzliche oder falsch typisierte Felder; der Router-Vollständigkeitstest erfasst den Endpunkt und seinen `401`-Fall.
- [ ] Ein Umschalten schreibt kein `FeedbackEvent` und löst keinen sofortigen Neuaufbau aus: `selection_position` und der Album-Entwurf bleiben bis zum nächsten Auslöser unverändert. Die eigene Entscheidung im Album-Entwurf (aufgenommen/gestrichen) bleibt auch dann erhalten, wenn sich der Vorschlag wegen der Markierung ändert.
- [ ] Nur `apply_run_selection` liest die Markierung: Die wirksamen Personen-Ids werden auf die markierten Personen beschnitten. Erkennung, Filter, Detailansicht und Personenübersicht kennen weiterhin alle festgelegten Personen, auch unmarkierte. Sind keine Personen markiert, ist der Vorschlag identisch mit demselben Projekt ohne festgelegte Personen; eine markierte Person ist im Vorschlag gleichrangig mit einem Motiv, und die Platzzahl je Event und insgesamt bleibt unverändert.
- [ ] Die Wirkung tritt spätestens mit dem nächsten erfolgreichen Klassifizierungslauf ein, ebenso bei Versatz- oder Richtwert-Neuaufbau; einen vierten Auslöser gibt es nicht. Wird die Markierung nach einem Lauf umgeschaltet, wirkt sie erst beim nächsten dieser Auslöser.
- [ ] Auf `/persons` trägt jede Personenkarte einen Schalter „Im Album berücksichtigen" mit `aria-labelledby`, `aria-checked` und `role="switch"`; während einer Anfrage ist nur dieser Schalter deaktiviert. Der angezeigte Zustand folgt der Serverantwort; bei Fehlschlag bleibt der bisherige Zustand stehen und die Karte zeigt einen `Alert` mit wörtlichem `detail` bzw. „Die Markierung konnte nicht gespeichert werden.". Es gibt keine Bestätigung und keinen zweiten Schalter in der Projektübersicht. Der erklärende Satz lautet: „Im Album berücksichtigen wirkt auf den Auswahlvorschlag und spätestens mit dem nächsten Klassifizierungslauf." Neue Personen zeigen „aus", die beiden migrierten Personen „an".

## Datenmodell-Bezug

`persons` verliert `slot` samt `ck_persons_slot`/`uq_persons_slot` und gewinnt `consider_in_album BOOLEAN NOT NULL DEFAULT false`; die bei der Migration vorhandenen Personen erhalten `true`. Drei Indizes auf `person_id` in `person_references`, `photo_person_detections` und `photo_person_corrections`. Form, Kaskaden und Migration stehen unter „Architektur / Umsetzung"; [`docs/architecture.md`](../../docs/architecture.md) wird im selben PR nachgezogen.

## Architektur / Umsetzung

**Entscheidung:** ADR [`0161`](../decisions/0161-beliebig-viele-personen-markierung-im-album.md) — beliebig viele benannte Personen, `slot` entfällt, Markierung `consider_in_album`, Erkennungsregel und Filter für N Personen. Die ADR löst ADR [`0126`](../decisions/0126-personen-lokal-erkennen-global-festlegen-korrektur-getrennt.md) in Punkt 4, 5 und 6 sowie ADR [`0129`](../decisions/0129-personen-als-abdeckungsziel-des-auswahlvorschlags-nach-der-phase-persons.md) in Punkt 2 teilweise ab; ADR [`0127`](../decisions/0127-personen-gesichtsbezug-nur-fuer-festgelegte-ohne-namen-auf-anfrage.md) bleibt unberührt.

### Ansatz

- **Personen ohne Obergrenze, ohne `slot`.** `persons.slot`, `ck_persons_slot` und `uq_persons_slot` entfallen; `MAX_PERSONS`, `PERSON_SLOTS`, `PersonLimitReached` und `taken_slots` werden gelöscht. `UNIQUE(name_key)` bleibt und trägt den doppelten Namen weiterhin auch im gleichzeitigen Fall (`409`). Eine Person entsteht wie bisher nur zusammen mit ihrer ersten Referenz und der Korrektur dieses Fotos; die Prüfungen „ein Gesicht je Person und Foto", „ein Gesicht gehört höchstens einer Person" und die Ablehnung einer neuen Referenz, die einer anderen Person zu ähnlich ist, bleiben bestehen und prüfen künftig gegen **jede** andere Person. Die Person ist überall nach `Person.id` aufsteigend geordnet (`GET /persons`, `load_effective_persons`, Filter, Gesichtsauswahl, Personenübersicht); die Reihenfolge hängt nie von einem Gesicht oder einer Ähnlichkeit ab.
- **Markierung `consider_in_album` als Personeneigenschaft.** `persons.consider_in_album BOOLEAN NOT NULL DEFAULT false`; neue Person = `false`, die bei der Migration vorhandenen Personen = `true`. Sie ist globale, für beide Nutzer gemeinsame Eigenschaft einer Person (letzte Einstellung gilt) und wird über `GET /persons` (`PersonOut.consider_in_album`) an alle Ansichten geliefert. Gesetzt wird sie über `PUT /persons/{person_id}/consider-in-album` mit Body `{consider_in_album: bool}` und Antwort `PersonOut`, unter `person_write_lock`, ohne `FeedbackEvent` und ohne Neuaufbau-Auslöser. Nur der Auswahlvorschlag liest die Markierung; Erkennung, Filter, Detailansicht und Übersicht kennen weiterhin alle festgelegten Personen.
- **Erkennung bleibt lokal und wird auf N Personen verallgemeinert.** Die Konstanten in `person_matching.py` bleiben unverändert. Kandidat einer Person ist ein verwertbares Gesicht weiterhin genau dann, wenn seine Ähnlichkeit zu ihrem Schwerpunkt `ACCEPT_SIMILARITY` erreicht und zu jeder anderen festgelegten Person um mindestens `DISTINCT_MARGIN` übertrifft; ohne andere Person mit Schwerpunkt entfällt der Abstand. Das ist je Gesicht gleichbedeutend mit: größte Ähnlichkeit ≥ `ACCEPT_SIMILARITY` und größte minus zweitgrößte ≥ `DISTINCT_MARGIN`. Die Berechnung über die beiden größten Ähnlichkeiten ist `O(Gesichter × Personen)` statt `O(Gesichter × Personen²)`; Gleichstand an der Spitze ergibt keinen Kandidaten. Alle Vergleiche in Einschlussform (`>=`), NaN ist nie Kandidat. Je Gesicht höchstens ein Kandidat, je Person nur bei genau einem Kandidatengesicht eine Benennung. Die Markierung hat keinen Einfluss auf Erkennung oder Schwellen. Die Referenzprüfung beim Zeigen (`conflicts_with_other_person`) läuft weiter gegen den Schwerpunkt jeder anderen Person; die Ablehnungstexte sagen „einer anderen Person" statt „der anderen Person".
- **Nur benannte Personen speichern.** Die Zusicherungen aus ADR 0126 Punkt 6 und ADR 0127 Punkt 1 gelten unverändert: Für Menschen ohne Namen entsteht keine Zeile, kein Merkmal, keine Box, kein Ausschnitt und kein Protokolleintrag; „Ohne Namen" rechnet weiter auf Anfrage und schreibt nichts. Die neue Spalte hängt allein an `persons`, also an einer benannten Person. Die Markierung wird nur lokal im Auswahlpfad gelesen, nach allen Cloud-Phasen; der Import-Graph-Wächter aus ADR 0126 bleibt unverändert.
- **Filter und Direktlink.** `person_id` an `GET /projects/{id}/photos` und `GET /projects/{id}/photos/{photo_id}/sequence-position` nimmt beliebig viele wiederholte Werte, dedupliziert; die Grenze `max_length=2` entfällt. Ein fester Schutzdeckel `MAX_PERSON_FILTER_IDS = 100` je Abfrage bleibt (darüber `422`, jeder Wert weiter `1 … MAX_QUERY_POSITION`); das Frontend verwirft überzählige Wiederholungen aus einer Adresse wie bisher, statt `422` zu provozieren. Die UND-Verknüpfung wird in **einer** gruppierten Abfrage auf `effective_person_assignments` geprüft (`WHERE person_id IN (…) GROUP BY photo_id HAVING COUNT(DISTINCT person_id) = n`) statt einer `IN`-Unterabfrage je Person; eine unbekannte Id ergibt weiterhin eine leere Liste. Der Direktlink trägt die Wahl als wiederholtes `?person=<id>`; Detailansicht und Rückweg zum Bildbestand reichen dieselbe Liste durch.
- **Skalenfestigkeit für 30+ Personen.** Neue Indizes auf `person_id` in `person_references`, `photo_person_detections` und `photo_person_corrections` für Entfernen, Personenfilter und Schwerpunktbildung. Die Schwerpunkte entstehen je Lauf einmal; die Erkennung hält keine Zwischenergebnisse über unbenannte Gesichter. Die Personenübersicht erzeugt je Personengruppe weiterhin eine Abfrage, aktiviert sie aber erst, wenn die Gruppe sichtbar ist oder angesprungen wird (keine 30 gleichzeitigen Fotolisten beim Öffnen); Sprungnavigation und „Ohne Namen" hängen nicht von den Gruppen ab. Die Gesichtsauswahl ist **ein** geteiltes Element für Detailansicht und „Ohne Namen", gespeist aus dem zwischengespeicherten `GET /persons`: durchsuchbar bzw. scrollbar, Reihenfolge `Person.id`, keine Vorauswahl.

### Datenmodell und Migration

Kennung aus `scripts/nummern.py`; `down_revision` ist der dann aktuelle Head (heute `3b988c63b6cd`). Kein anderer Spaltensatz ändert sich; Namen, Referenzen, Erkennungen und Korrekturen der bestehenden Personen bleiben unangetastet.

1. `persons.consider_in_album BOOLEAN NOT NULL DEFAULT false` anlegen.
2. `UPDATE persons SET consider_in_album = true` für alle vorhandenen Zeilen (bisher höchstens zwei).
3. `ck_persons_slot` und `uq_persons_slot` entfernen, danach `slot` entfernen.
4. Indizes `ix_person_references_person_id`, `ix_photo_person_detections_person_id`, `ix_photo_person_corrections_person_id` anlegen.

SQLite läuft im Batch-Modus. Der Downgrade bricht laut ab, sobald mehr als zwei Personen vorhanden sind; bei höchstens zwei Personen vergibt er `slot` in `id`-Reihenfolge als 1…n, stellt Prüf- und Eindeutigkeitsregel wieder her und entfernt Spalte und Indizes. Die Markierung geht beim Downgrade verloren.

### Entfernen und Kaskaden

- `DELETE /persons/{id}` löscht unter `person_write_lock` in einer Transaktion Korrekturen, Erkennungen, Referenzen und die Person (damit auch ihre Markierung). Danach gibt es in keinem Projekt und an keinem Foto eine Zeile mit dieser `person_id`; alle anderen Personen bleiben unverändert. Die Reihenfolge bleibt: Korrekturen (enthält die Kante `reference_id`), Erkennungen, Referenzen, Person.
- Projektlöschung (`project_deletion.py`) löscht weiterhin Erkennungen und Korrekturen der Fotos des Projekts; Personen, Referenzen und Markierung bleiben und wirken in anderen Projekten weiter. Ein beim Scan verschwundenes Foto nimmt Erkennungen und Korrekturen per ORM-Kaskade mit; eine Referenz ohne Korrektur bleibt bis zum Entfernen ihrer Person. Die Markierung hängt an der Person, nicht am Projekt oder Foto.
- `selection_position` ist ein materialisiertes Lauf-Artefakt (ADR 0097) und kein Personenbezug; es bleibt nach Entfernen oder Umschalten der Markierung bis zum nächsten Auslöser stehen.

### Datenfluss

```
Erkennung:  recognize_persons
              current_centroids(session, model_key)        alle festgelegten Personen, ohne Markierung
              detect/embed je Foto                        nur lokal, über alle Fotos des Projekts
              decide_assignments                          Top-1-Top-2 je Gesicht, N Personen
              → photo_person_detections                   je erkanntem Paar eine Box, nichts für Unbenannte

Auswahl:    apply_run_selection
              eligible_ids − excluded_document
              load_effective_strengths(...)
              load_effective_persons(...)                 Korrektur vor Erkennung
              album_considered_person_ids(session)        nur markierte Personen
              person_ids = wirksame ∩ markierte
              select_album_draft(...)                     unverändert, selection.py kennt die Markierung nicht
              → photo_rankings.selection_position

Filter:     GET /projects/{id}/photos?person_id=…
              filtered_photos_select                      ein GROUP-BY/HAVING über effective_person_assignments
              PhotoOut.persons                            Ordnung Person.id

Entfernen:  delete_person
              photo_person_corrections → photo_person_detections → person_references → persons
```

### Betroffene Dateien und Komponenten

**Backend, geändert:**
- `models.py`: `Person.slot` und die beiden Slot-Constraints entfallen; `Person.consider_in_album`; `Index` auf den drei `person_id`-Spalten der Personentabellen.
- neue Migration unter `backend/alembic/versions/` wie oben.
- `persons.py`: `MAX_PERSONS`, `PERSON_SLOTS`, `PersonLimitReached`, `taken_slots` entfallen; `PersonSummary` und `list_persons` um `consider_in_album` und Ordnung `Person.id`; `load_effective_persons` Ordnung `Person.id`; `create_person` ohne Slot/Limit und mit `consider_in_album=False`; `_refuse_if_like_the_other` gegen alle anderen; neues `album_considered_person_ids(session)`; neues `set_consider_in_album(...)`; Texte/`_refuse_if_face_of_other` auf „einer anderen Person".
- `person_matching.py`: `decide_assignments` über die beiden größten Ähnlichkeiten je Gesicht, ansonsten gleiche Aussage; Docstrings auf „jede andere Person"; `conflicts_with_other_person` unverändert in der Semantik.
- `api/persons.py`: `PersonOut` um `consider_in_album`; neuer Endpunkt `PUT /persons/{person_id}/consider-in-album` (`extra="forbid"`, Antwort `PersonOut`, Sperre, `404`); `_conflict_after_integrity_error` ohne Limit-Zweig; Meldungstexte ohne „zwei Personen" und mit „einer anderen Person"; `post_person`/`post_reference`/`put_photo_person` weiterhin für jede Person.
- `api/photos/_reads.py`: `MAX_PERSON_FILTER_IDS = 100`; `filtered_photos_select` mit einer gruppierten Zählabfrage statt Schleife über Personen.
- `api/photos/album_draft.py`: beide `person_id`-Parameter auf `MAX_PERSON_FILTER_IDS`; Kommentare zur UND-Verknüpfung.
- `worker/_criterion/ranking.py::apply_run_selection`: markierte Personen-Ids schneiden die wirksamen Personen-Ids zu; `worker/_criterion/persons.py` bleibt in der Erkennung unverändert (alle festgelegten Personen).
- `person_probe.py`: Ordnung `Person.id`, Beschriftung `Person <id>` (ohne Namen).
- `demo_state.py`: die beiden Demo-Personen werden über `set_consider_in_album(..., True)` markiert, damit der Demo-Vorschlag weiter personenberücksichtigend ist.
- `backend/openapi.json` neu erzeugen; `docs/architecture.md` (Personen-Abschnitt, API, Datenmodell, Phase `persons`, Auswahl) im selben PR nachziehen.

**Frontend, geändert:**
- `api/persons.ts`, `api/types.ts`, generierte `api/generated/schema.d.ts`: `PersonOut.consider_in_album`, `setConsiderInAlbum`-Mutation; `PERSON_REFUSALS.limitReached` entfällt, `faceOfOtherPerson`-Text auf „einer anderen Person"; `faceAlreadyOnPhoto` bleibt.
- `hooks/usePersons.ts`: Mutation zum Umschalten der Markierung (invalidiert `PERSONS_QUERY_KEY`, keine Fotolisten-Invalidierung nötig).
- `utils/personFilter.ts`: `parsePersonIds` ohne Zwei-Werte-Grenze (dedupliziert, höchstens `MAX_PERSON_FILTER_IDS`); `withPersonIds` unverändert; `carriesPersons`/`filterByPersons` bereits UND-fähig.
- `hooks/usePersonFilter.ts`: unbekannte/entfernte Ids weiter per `replace` entfernen.
- `components/PersonFilterGroup.tsx`: Mehrfachauswahl mit „Alle"; kein Sonderfall „Beide" mehr.
- `components/PhotoPersonsSection.tsx`: zeigt die Personen, die das Foto trägt (aus `photo.persons`, Namen aus `GET /persons`), Herkunft wie bisher, Entfernen je zugeordneter Person und „weitere Person ergänzen" über das geteilte Auswahl-Element.
- neues geteiltes Auswahl-Element (`components/PersonChoicePicker.tsx`, Name aus dem UI/UX-Abschnitt): nutzt `GET /persons`, Reihenfolge `Person.id`, keine Vorauswahl/Hervorhebung, mit 30+ Personen bedienbar; verwendet von `PersonFacePicker.tsx` und `UnnamedFacesGroup.tsx`.
- `components/PersonFacePicker.tsx`: Personenwahl über das geteilte Element; „Neue Person" ohne `<2`-Bedingung.
- `components/UnnamedFacesGroup.tsx`: Personenwahl je Karte über das geteilte Element; „Neue Person" immer möglich; Hinweistext „Über Menschen ohne Namen speichert PhotoSort nichts."
- `pages/PersonsPage.tsx`: Markierung je Person sichtbar und umschaltbar; Entfernen-Dialog unverändert.
- `pages/ProjectPersonsPage.tsx` / `components/PersonPhotoGroup.tsx`: Gruppenabfrage erst bei Sichtbarkeit/Ansprung aktivieren; Sprungnavigation aus `GET /persons`; „Ohne Namen" bleibt aus jeder Position erreichbar (ohne auf die Gruppen zu warten).
- `pages/PhotoDetailPage.tsx`, `pages/PhotoGridPage.tsx`, `pages/AlbumDraftPage.tsx` und `hooks/usePhotoDirectEntry.ts`: bestehende Durchreichung der `personIds` bleibt, jetzt für beliebig viele Werte.

### Reihenfolge der Umsetzung

1. `models.py` und Migration (Spalte, Constraints, Indizes, Downgrade).
2. `persons.py` (Personenliste, Markierung, Entfernen, Hilfsfunktionen) und `person_matching.py` (Top-2-Regel).
3. `api/persons.py` (Endpunkt, `PersonOut`, Texte) und `api/photos/_reads.py` + `api/photos/album_draft.py` (Filtergrenze, gruppierte Abfrage).
4. `worker/_criterion/ranking.py` (Markierung im Vorschlag), `person_probe.py`, `demo_state.py`.
5. `backend/openapi.json` und die generierten Frontend-Typen erzeugen.
6. Frontend: Typen/API/Hooks, `personFilter`, Filtergruppe, Detailansicht, geteiltes Auswahl-Element, Personenübersicht, Textkorrekturen.
7. `docs/architecture.md` nachziehen.

### Bestehende Zusagen, die fallen

- „Höchstens zwei Personen" samt `slot`, `PersonLimitReached` und dem 409-Text „Es sind bereits zwei Personen festgelegt."; Tests, die die Zwei-Personen-Grenze oder `slot` festschreiben, werden ersetzt.
- Der Filter-Sonderfall „Beide" für genau zwei Personen.
- Die paarweise Kandidatenprüfung über alle anderen Personen wird durch die äquivalente Top-2-Regel ersetzt; die Aussage bleibt, die Laufzeit sinkt.
- `person_probe`s „Person 1/2 nach Slot" wird `Person <id>` in `Person.id`-Reihenfolge.
- Hinweistexte „andere Menschen" werden „Menschen ohne Namen".

## UI/UX

Zur Story gibt es keinen `## Design`-Block und keinen Penpot-Entwurf. Maßgeblich sind `specs/architecture/0004-design-system.md` und der Skill `design-system`. Es kommen keine neue Abhängigkeit, kein neues Symbol und kein neues Farbtoken hinzu; einzige neue Geometriegröße ist ein Layout-Token für die zweite haftende Leiste. Namen, Dateinamen und Gesichtszuordnungen sind Fremdtext und werden ausschließlich als React-Textknoten gerendert.

### 1. Gemeinsames Personen-Auswahl-Element (`PersonChoicePicker`)

Ein **einziges** Auswahl-Element dient allen Stellen, an denen ein Gesicht oder eine Person aus der Liste der festgelegten Personen gewählt wird: im Abschnitt „Personen" der Detailansicht (nach gewähltem Gesicht und für „Person ergänzen") und auf jeder Karte in „Ohne Namen". Die frühere Schaltflächenwand je Person auf jeder Karte und das auf zwei Personen beschränkte Formular entfallen. Es nutzt ausschließlich vorhandene Bausteine (`Button`, `Input`, `Alert`, `Skeleton`); kein Dialog, kein Popover, keine Fokusfalle.

**Aufbau von oben nach unten:**
1. **Kontextzeile** (nur Detailansicht): „Wer ist das?" bzw. die Überschrift des Auslösers (`text-sm text-text-h`), per `aria-labelledby` an die `role="group"` gebunden.
2. **Suchfeld**, sobald mindestens eine Person festgelegt ist: sichtbares Label „Person suchen" (`text-xs font-medium text-text-h`, `htmlFor`), `Input type="text"` ohne `name`, `autoComplete="off"`, `autoCorrect="off"`, `spellCheck={false}`. Gefiltert wird im Client bei jedem Tastendruck, ohne Anfrage; Enter sendet nichts ab. Esc leert einen nicht leeren Begriff und lässt den Fokus im Feld; bei leerem Feld schließt Esc das Auswahl-Element und gibt den Fokus an den Auslöser zurück.
3. **Scrollbarer Personenbereich**: `max-h-64 overflow-y-auto` mit `-m-2 p-2`, damit die abgesetzte Fokuskontur und die aufgespannte Trefferfläche an den Rändern nicht abgeschnitten werden. Darin die festgelegten Personen als Schaltflächen in `flex flex-wrap gap-3`.
4. **„Neue Person…"** als `Button variant="ghost" size="sm"` **unter** dem Scrollbereich, damit sie ohne Scrollen durch 30 Namen erreichbar bleibt; `aria-expanded`/`aria-controls` auf das Namensformular.
5. **Namensformular** (aufgeklappt an Stelle von Punkt 4): Label „Name der neuen Person", `Input`, darunter „Festlegen" (`default`) und „Abbrechen" (`ghost`). „Festlegen" ist deaktiviert, solange der getrimmte Name leer ist; Enter sendet ab. Beim Aufklappen geht der Fokus ins Feld, „Abbrechen" oder Esc schließt und gibt den Fokus an „Neue Person…" zurück. Der Suchbegriff wird nie ins Namensfeld übernommen. Höchstens ein Formular bzw. ein Auswahl-Element je Seite ist offen.
6. **„Abbrechen"** (`ghost`, `self-start`) schließt das Auswahl-Element; wo es aus einem Trigger geöffnet wurde, zurück zu diesem.

**Personeneinträge:**
- Reihenfolge immer `GET /persons` (`Person.id` aufsteigend), unabhängig vom Gesicht, von der Suche und von der Markierung „im Album berücksichtigen". Die Suche filtert nur, sie sortiert nicht um und hebt keine Treffer hervor.
- **Keine Vorauswahl, keine Hervorhebung, kein Fokus auf einer Person.** Beim Öffnen steht die Liste oben; der Fokus liegt im Suchfeld (bzw. im Namensfeld, wenn keine Person festgelegt ist). Kein Eintrag trägt `default`, Akzentkante oder eine Markierung.
- Je Person `Button variant="outline" size="sm"` mit dem Namen als sichtbarer Beschriftung; zugänglicher Name `Zuordnen: {Name}` (beim Ergänzen ohne Gesicht `Ergänzen: {Name}`). Der sichtbare Name ist im zugänglichen Namen enthalten (WCAG 2.5.3). **Heißer Pfad:** `h-auto min-h-11 whitespace-normal break-words sm:min-h-8` — Namen bis 40 Zeichen brechen um, werden nie gekürzt, und am Telefon sind die Schaltflächen sichtbar 44 px hoch.
- Während einer Anfrage sind die Bedienelemente **dieses** Auswahl-Elements gesperrt; die gewählte Person zeigt „Wird gespeichert…". Andere Karten bleiben bedienbar.
- Ablehnungen stehen als `Alert` unter den Schaltflächen bzw. dem Formular (wörtliches `detail`; doppelter/ungültiger Name zusätzlich `aria-invalid` am Feld und `aria-describedby`, Eingabe bleibt). Ein neuer Versuch ist der nächste Druck; kein separates „Erneut versuchen".

**Zustände:**
- Personen laden: das Auswahl-Element wird erst mit geladenen Personen geöffnet; solange `GET /persons` lädt, zeigt der Auslöser keinen Text und die Personenliste ist nicht verfügbar (Auslöser deaktiviert).
- Keine Person festgelegt: kein Suchfeld, leere Personenliste, direkt das Namensformular mit „Festlegen"/„Abbrechen".
- Kein Suchtreffer: „Keine Person mit diesem Namen." (`text-sm text-text`), darunter „Neue Person…" unverändert.
- Ladefehler der Personen: `Alert` „Die Personen konnten nicht geladen werden." mit „Erneut versuchen" an der Stelle des Auslösers (bestehendes Verhalten).

### 2. Detailansicht (`PhotoPersonsSection`, `PersonFacePicker`)

**Personenzeilen:** Die Sektion zeigt nur noch die Personen, die das Foto tatsächlich trägt, in `Person.id`-Reihenfolge — nicht mehr alle festgelegten Personen (bei 30 Personen wäre das eine 30-zeilige Wand).
- Je Zeile wie bisher: Name (`text-sm font-medium text-text-h`), Herkunft als ein Wort („Erkannt" / „Von Hand zugeordnet", ggf. mit der bestehenden Gesichtszeile „Gesicht gezeigt" / „Gesicht gewählt, nicht gelernt"), rechts die eine Aktion „Entfernen" bzw. „Gesicht zurücknehmen" mit `aria-label` `{Aktion}: {Name}`. Kein Badge, keine Farbe, kein Symbol (Muster „Zuordnung mit Herkunft").
- Trägt das Foto keine Person: „Diesem Foto ist noch keine Person zugeordnet." (`text-sm text-text`). Ist gar keine Person festgelegt: „Noch keine Person festgelegt." Beides ersetzt den bisherigen Satz „Noch keine Person festgelegt." in der Personenliste.
- **Ergänzen ohne Gesicht:** Solange mindestens eine festgelegte Person fehlt, steht unter der Liste `Button variant="outline" size="sm"` „Person ergänzen" (`aria-expanded`/`aria-controls`). Es öffnet dasselbe Auswahl-Element **ohne** „Neue Person…" (eine neue Person entsteht immer mit einem Gesicht). Es werden nur die noch nicht getragenen Personen angeboten, in `Person.id`-Reihenfolge, ohne Vorauswahl. Nach Erfolg erscheint die Zeile sofort mit „Von Hand zugeordnet", das Auswahl-Element schließt, der Fokus kehrt auf „Person ergänzen" zurück. Gibt es nichts mehr zu ergänzen, entfällt die Schaltfläche.
- Entfernen, Busy je Zeile und `Alert` bei Fehlern bleiben wie bisher.

**Gesichterwahl (`PersonFacePicker`):**
- „Gesicht zeigen" und die Gesichts-Kacheln (64 px, wählbar, `aria-pressed`) bleiben unverändert, ebenso die Zustände: Laden (Skeletons + `sr-only` „Gesichter werden gesucht…"), `404`/`409` („Für dieses Foto gibt es noch keine Vorschau – Gesichter lassen sich erst danach zeigen."), Ladefehler mit „Erneut versuchen", „Auf diesem Foto ist kein Gesicht zu finden, das sich zeigen lässt."
- Nach Wahl eines Gesichts steht unter der Überschrift „Wer ist das?" das **gemeinsame Auswahl-Element** (Abschnitt 1) mit allen festgelegten Personen, Suchfeld und „Neue Person…" — ohne Vorauswahl und ohne Hervorhebung. Die frühere Bedingung „nur bei weniger als zwei Personen" für das Namensformular entfällt.
- Nach Erfolg klappt die Gesichterwahl zu, die Statuszeile meldet wie bisher, der Fokus kehrt an „Gesicht zeigen" zurück. Ablehnungen stehen als `Alert` über der Wahl; die „bereits zwei Personen"-Behandlung entfällt ersatzlos.

### 3. Personenübersicht eines Projekts (`ProjectPersonsPage`, `PersonPhotoGroup`, `UnnamedFacesGroup`)

**Sprungleiste bei vielen Gruppen:** Die bisherige mehrzeilige Sprungleiste aus Knöpfen wird für beliebig viele Personen durch eine **einzeilige, haftende Gruppenleiste** direkt unter der App-Kopfzeile ersetzt (`sticky top-header z-10`, deckend `bg-bg`, `border-b border-separator`, `py-2`, feste Höhe). Sie hängt allein an `GET /persons` und ist sofort da, die Gruppenabfragen warten nicht auf sie.
- Links ein natives `<select>` (`min-w-0 flex-1`, `h-11` als Eingabefeld): sichtbare Ausgangsoption „Zu Gruppe springen…", darunter die Personen in `GET /persons`-Reihenfolge und als letzter Eintrag „Ohne Namen". Zugänglicher Name „Zu Gruppe springen". Nach dem Sprung steht das Feld wieder auf der Ausgangsoption.
- Rechts, `shrink-0`, `Button variant="outline" size="sm"` „Ohne Namen": von **jeder** Scrollposition aus mit einem Tipp erreichbar, unabhängig davon, ob Personen geladen sind oder nicht.
- Ein Sprung scrollt ohne Animation zum `h2` der Gruppe unter beide haftenden Leisten (`scroll-mt` um App-Kopfzeile **und** Gruppenleiste) und setzt den Fokus auf das `h2` (`tabIndex={-1}`); die Adresse bleibt unverändert, `id`s entstehen aus der `person.id`, nie aus einem Namen.
- Die mitlaufende Statusleiste von „Ohne Namen" rückt auf dieser Seite unter die Gruppenleiste; sie überlappt sie nicht. Die Gruppenleiste ist keine Landmark.

**Personengruppen:**
- Je Person eine `section` mit `h2` und Sprungziel, in `GET /persons`-Reihenfolge; „Ohne Namen" bleibt **immer zuletzt**.
- Überschrift und ein Platzhalter (`Skeleton`, Höhe einer Karte plus Überschrift) stehen von Anfang an, damit das Scroll-Anchoring die Stelle hält. Die Abfrage der Gruppe startet erst, wenn die Gruppe sichtbar wird oder angesprungen wird; erst dann erscheinen die bisherigen Ladezustände drei Kartenplatzhalter + `sr-only` „Fotos werden geladen…".
- Fehler (`Alert` mit `detail` bzw. „Die Fotos konnten nicht geladen werden." und „Erneut versuchen"), leer („Kein Foto in diesem Projekt trägt diesen Namen."), Karten, „Name entfernen"/„Gesicht zurücknehmen", „Mehr laden" und Großansicht bleiben unverändert. Bei `404` verschwindet die Gruppe, der Fokus geht auf das `h1`.

**„Ohne Namen":**
- Einleitungstext: „Gesichter, die noch keiner Person zugeordnet sind – auch auf Fotos, die schon einen Namen tragen. Über Menschen ohne Namen speichert PhotoSort nichts." Statusleiste mit Fortschritt, „nicht bereit", Ergebniszeile und `refreshFailures` bleibt inhaltlich unverändert und haftet unter der Gruppenleiste.
- Jede Karte zeigt in der Aktionsspalte genau **einen** Auslöser „Person wählen" (`Button variant="outline" size="sm"`) statt der bisherigen Personen-Schaltflächen je Karte; er öffnet das gemeinsame Auswahl-Element **in der Karte** (Abschnitt 1), mit Suche, scrollbarer Liste, „Neue Person…" und „Abbrechen".
- Nach erfolgreichem Zuordnen oder Festlegen verlässt die Karte die Liste, die Statusleiste meldet wie bisher, und der Fokus geht auf „Person wählen" der nachrückenden Karte, sonst der vorherigen, sonst auf das `h2` „Ohne Namen" — nie auf `body`. Bei Ablehnung bleibt die Karte samt offenem Auswahl-Element und `Alert` stehen.
- Zustände der Gruppe (Laden, Suche läuft/unterbrochen, Projekt ohne Fotos, kein Gesicht ohne Namen, „nicht bereit") bleiben unverändert.

### 4. Seite `/persons` und Markierung „Im Album berücksichtigen"

Die Markierung ist global (alle Projekte, beide Nutzer). Sie wird deshalb an **einer** Stelle sichtbar und schaltbar gehalten: auf `/persons`, wo heute schon „Gilt für alle Projekte." steht und alle Personen verwaltet werden. Die Projektübersicht wiederholt sie nicht mit einem zweiten Schalter.

- **Kopf:** Unter „Gilt für alle Projekte." steht ein zweiter ruhiger Satz (`text-sm text-text`): „Im Album berücksichtigen wirkt auf den Auswahlvorschlag und spätestens mit dem nächsten Klassifizierungslauf."
- **Je Personenkarte** (`li`, bestehende Karte `rounded-lg border border-border bg-surface p-4`) kommt unter die Referenzzeile eine Zeile `flex flex-wrap items-center justify-between gap-3`:
  - links das sichtbare Label „Im Album berücksichtigen" (`span` mit `id`, `font-medium text-text-h`), das bei schmaler Breite umbricht statt den Schalter zu verdrängen;
  - rechts `Switch` aus `ui/switch.tsx` (dauerhafte Einstellung, nicht `Checkbox`), `aria-labelledby` auf das Label. Den Zustand tragen Knaufposition und `aria-checked`, nicht nur die Farbe.
- **Verhalten:** Ein Umschalten sendet `PUT /persons/{id}/consider-in-album` mit dem Zielwert; **keine Bestätigung**. Während der Anfrage ist der Schalter deaktiviert (Busy-Button-Muster), andere Karten bleiben bedienbar. Der angezeigte Zustand folgt der Serverantwort; scheitert der Aufruf, bleibt der bisherige Zustand stehen und in der Karte erscheint ein `Alert` mit wörtlichem `detail` bzw. „Die Markierung konnte nicht gespeichert werden.". Der nächste Umschalten-Versuch ist die Wiederholung, kein zusätzliches „Erneut versuchen".
- **Neue Person:** Ihr Schalter steht auf „aus" (Server-Vorgabe); es gibt im Namensformular keine zusätzliche Markierungs-Checkbox. Die beiden bei der Umstellung vorhandenen Personen zeigen „an".
- Laden/Fehler/Leerzustand der Seite, Entfernen-Dialog und Gefahrenzone bleiben unverändert; die Skelettkarten passen ihre Höhe an die zusätzliche Zeile an.

### 5. Personenfilter in Bildbestand und Album-Entwurf (`PersonFilterGroup`, `PhotoGridPage`, `AlbumDraftPage`)

**Filtergruppe:**
- Beschriftete Filtergruppe „Personen" (`text-xs font-semibold uppercase tracking-wide text-text-h`, per `aria-labelledby` an die `role="group"`) bleibt. Einträge in dieser Reihenfolge: **„Alle"**, danach jede festgelegte Person in `GET /persons`-Reihenfolge. Der Sonderfall „Beide" entfällt vollständig.
- **Mehrfachauswahl:** Jeder Eintrag ist `Button type="button" size="sm"` mit `aria-pressed`. Aktive Einträge tragen `default` (gefüllt), inaktive `outline`; mehrere Personen können gleichzeitig gedrückt sein. „Alle" ist gedrückt, genau solange keine Person gewählt ist, und setzt die Auswahl leer („Alle" hebt die Einschränkung auf). Ein Druck auf eine Person fügt sie hinzu bzw. entfernt sie wieder.
- Die Auswahl wird in der Adresse als wiederholtes `?person=<id>` geführt, geschrieben in `GET /persons`-Reihenfolge. Druckzustände kommen aus der Adresse, ein Direktlink zeigt dieselbe Auswahl. Unbekannte oder inzwischen entfernte Ids werden erst nach geladenem `GET /persons` per `replace` aus der Adresse entfernt; die übrige Auswahl bleibt stehen, eine leere Auswahl heißt „Alle".
- Namen werden nie gekürzt; unter `sm` bleibt die Gruppe ein eigener waagerechter Scrollbereich mit `py-2 -mb-2`, ab `sm` bricht sie um (`flex-wrap`). Zwischen aufgespannten Schaltflächen liegt `gap-2`/`gap-3` wie bisher.
- Zustände: Personen laden → Gruppe erscheint nicht (kein flackerndes „Alle"); keine Person festgelegt → Gruppe erscheint nicht; Ladefehler → `Alert` „Die Personen konnten nicht geladen werden." mit „Erneut versuchen" an ihrer Stelle.

**Bildbestand (`PhotoGridPage`):**
- Die Personengruppe steht unter der Bewertungs-Filterleiste und gilt mit ihr zusammen (UND); „Alle" der Bewertungsleiste und „Alle" der Personengruppe sind getrennt und heißen beide „Alle". Der Leerzustand bleibt „Keine Fotos mit diesem Filter." mit „Filter zurücksetzen", das beide Dimensionen leert.
- Detailansicht: Blättern und Zähler laufen innerhalb der gefilterten Folge, „Zurück" und Direktlink tragen `?person=` mit; am UI der Detailansicht ändert sich dafür nichts.

**Album-Entwurf (`AlbumDraftPage`, `AlbumDraftFilterNotices`):**
- Dieselbe `PersonFilterGroup`; die Einschränkung blendet clientseitig nur aus. Statuszeile („{sichtbar} von {im Entwurf} Fotos des Entwurfs sichtbar."), Hinweis auf das ausgeblendete eingetauschte Foto, Leerzustand „Keine Fotos des Entwurfs mit diesem Filter." und „Filter zurücksetzen" (setzt die Auswahl auf „Alle") bleiben wortgleich. Zählung, Entwurf und Auswahlvorschlag bleiben unverändert; es gibt keine neue Bearbeitungsaktion in der gefilterten Ansicht.

### 6. Hinweistexte

- In `UnnamedFacesGroup` wird der Einleitungstext zu: „Gesichter, die noch keiner Person zugeordnet sind – auch auf Fotos, die schon einen Namen tragen. Über Menschen ohne Namen speichert PhotoSort nichts." Damit ist „andere Menschen" im Produkt nicht mehr vorhanden; der Satz steht als ruhiger Text (`text-sm text-text`), kein `Alert`, kein Symbol.
- Die Ablehnung „Es sind bereits zwei Personen festgelegt." und ihr Frontend-Zweig (`PERSON_REFUSALS.limitReached`) entfallen; die übrigen `detail`-Texte bleiben unverändert.

### 7. Betroffene Zustände

| Ansicht | Laden | Fehler | Leer |
|---|---|---|---|
| Personen-Liste (`GET /persons`) | Skelettkarten; `sr-only` „Personen werden geladen…"; Auswahl-Element und Filtergruppe nicht verfügbar | `Alert` mit „Erneut versuchen" | `/persons`: bestehender Leertext; Detail: „Noch keine Person festgelegt."; Auswahl-Element: nur Namensformular; Filtergruppe: entfällt |
| Gemeinsames Auswahl-Element | öffnet erst mit geladenen Personen | Personenfehler am Auslöser; Zuordnungsfehler als `Alert` im Element | keine Person: nur Namensformular; kein Suchtreffer: „Keine Person mit diesem Namen." + „Neue Person…" |
| Detailansicht Personen | Skelettzeilen; `sr-only` „Personen werden geladen…" | `Alert` „Die Personen konnten nicht geladen werden." / Zuordnungsfehler `Alert` | „Diesem Foto ist noch keine Person zugeordnet."; „Person ergänzen" entfällt, wenn nichts offen ist |
| Detailansicht Gesichter | Skelettkacheln | `Alert` mit „Erneut versuchen"; `404`/`409` als ruhiger Zustandstext | „Auf diesem Foto ist kein Gesicht zu finden, das sich zeigen lässt." |
| Projekt-Personengruppe | Platzhalter, Abfrage erst bei Sichtbarkeit/Ansprung; drei Kartenplatzhalter + `sr-only` „Fotos werden geladen…" | `Alert` mit „Erneut versuchen" | „Kein Foto in diesem Projekt trägt diesen Namen." |
| „Ohne Namen" | bestehende Fortschritts-/Statusleiste, Skelettkarten | bestehende `Alert`s mit „Erneut versuchen" | „Kein Gesicht ohne Namen." / „Das Projekt hat noch keine Fotos." |
| Markierung „im Album" | Schalter deaktiviert während Schreibanfrage | `Alert` in der Karte, Zustand bleibt | entfällt (je Person vorhanden) |

### 8. Schmale Breite und 30+ Personen

- **360 px:** kein horizontales Scrollen der Seite. Eigene Scrollbereiche sind die Filtergruppe (waagerecht, wie bisher) und der Personenbereich im Auswahl-Element (senkrecht, `max-h-64`). Namen werden nie gekürzt, sondern brechen um (`whitespace-normal break-words`).
- **Auswahl-Element:** Suche statt Personenwand; Personenbereich scrollt, „Neue Person…" und „Abbrechen" stehen fest darunter. Je Seite ist höchstens ein Auswahl-Element offen. Die Personenschaltflächen sind am Telefon sichtbar 44 px hoch (`min-h-11`, heißer Pfad), mit `gap-3` (≥ 12 px) zueinander; die Aufspannung wird durch `p-2` im Scrollbereich nicht abgeschnitten.
- **Gruppenleiste:** einzeilig, feste Höhe, `select` mit `min-w-0`, „Ohne Namen" `shrink-0`; beide passen auch bei 360 px nebeneinander. Der Store-/Systempicker zeigt die 31 Einträge vollständig; im Feld steht nach dem Sprung wieder die Ausgangsoption.
- **Detailansicht:** statt 30 Zeilen nur die Personen des Fotos (in der Regel wenige) plus „Person ergänzen"; die Personenwahl öffnet sich als scrollbares Element.
- **Seite `/persons`:** Kartenliste wächst vertikal; Schalterzeile bricht um; Gefahrenzone mit 30 `destructive`-Schaltflächen bleibt `flex-wrap`.
- **Trefferflächen:** heißer Pfad (Person zuordnen/ergänzen) `min-h-11 sm:min-h-8`; übrige Bedienelemente Board-Maß 32 px plus `tap-target`; Zeilen mindestens 44 px. `overflow-hidden` nur an Bildflächen; die Scrollbereiche haben Innenabstand für Fokusring und Aufspannung.

### 9. Barrierefreiheit

- Nur native Elemente (`button`, `input`, `select`, `form`) und der bestehende `Switch` (`role="switch"`, `aria-checked`). Keine eigenen Tastenkürzel, keine Fokusfalle (das Auswahl-Element ist inline).
- Auswahl-Element: `role="group"` mit `aria-labelledby`; Suchfeld mit sichtbarem `<label htmlFor>`; Auslöser und „Neue Person…" mit `aria-expanded`/`aria-controls`; Personenschaltflächen mit `aria-label` `{Handlung}: {Name}`, das den sichtbaren Namen enthält. Esc leert den Suchbegriff, bei leerem Feld schließt Esc; Fokus kehrt an den Auslöser zurück. Nach dem Entfernen einer Karte wird der Fokus nie dem `body` überlassen (Regeln aus Spec 0551 gelten mit „Person wählen" als neuem Fokusziel).
- Filtergruppe: `aria-pressed` je Eintrag, „Alle" als eigener Schalter; Auswahl ist nicht allein Farbe (gefüllt/umrandet plus `aria-pressed`). Statuszeilen und Fortschritt bleiben wie festgelegt (`role="status"` nur für Ergebnisse, Fortschritt nicht live).
- Gruppenleiste: `select` mit zugänglichem Namen, `Ohne Namen`-Schaltfläche mit sichtbarem Text; nach dem Sprung Fokus auf das `h2` (`tabIndex={-1}`), das nicht unter den beiden haftenden Leisten liegt. Zustand der Markierung: Knaufposition plus `aria-checked`; Label per `aria-labelledby` verknüpft.
- Fokusdarstellung ausschließlich über die globale `:focus-visible`-Regel; keine `focus-visible:`-/`outline-none`-Utilities. Kontraste, Flächen und Typografie bleiben unverändert; es entstehen keine neuen Farbtokens. Keine neue Bewegung.

### 10. Bezug zum Design-System

Wiederverwendet werden die Muster „Beschriftete Filtergruppe", „Zuordnung mit Herkunft", „Zeilenkarte mit Bildfläche", „Erledigte Karte verlässt die Arbeitsliste", „Mitlaufende Statusleiste einer Gruppe", „Sprungleiste zu Gruppen", „Suche und Sortierung über einer Liste", „Mehrere gleichzeitig fixierte Bereiche am oberen Rand", „Checkbox für laufbezogene Freigabe neben Switch für Dauereinstellung" und die Trefferflächen-Regeln. Im Umsetzungs-PR sind in `0004-design-system.md` und im Skill `design-system` zu ergänzen bzw. fortzuschreiben:

1. **Beschriftete Filtergruppe:** Mehrfachauswahl mit `aria-pressed` und eigenem „Alle" (setzt leer); der Sonderfall „Beide" entfällt. Protokoll der bisherigen Aussage „Genau ein Eintrag ist aktiv".
2. **Gemeinsames Personen-Auswahl-Element:** durchsuchbar, scrollbar, Reihenfolge aus `GET /persons`, keine Vorauswahl/Hervorhebung/Umsortierung, „Neue Person…" fest unter dem Scrollbereich, hot-path-Schaltflächen `min-h-11 sm:min-h-8`; löst die Personen-Schaltflächenreihe in Spec 0551 ab.
3. **Sprungleiste zu Gruppen bei vielen Gruppen:** haftende einzeilige Leiste mit nativem `<select>` und festem Weg zu „Ohne Namen". Dafür ein Layout-Token analog zu `--spacing-header` (z. B. `--spacing-groupbar`) für die feste Höhe; der Haftpunkt der Statusleiste von „Ohne Namen" und der Scroll-Abstand der Sprungziele werden daraus abgeleitet, nicht freihändig gesetzt (Regel „Ein Wert, zwei Aufrufstellen").
4. **Markierung „Im Album berücksichtigen":** `Switch`-Zeile auf der Personenkarte, Label per `aria-labelledby`, deaktiviert während der Anfrage, `Alert` in der Karte bei Fehler; keine Bestätigung.
5. **Wortlaut „Menschen ohne Namen"** statt „andere Menschen" in den Hinweistexten; die Fundstelle `UnnamedFacesGroup` ist damit im Bestand korrigiert.

Kontrast-, Radius-, Spacing- und Fokusregeln bleiben unberührt; kein neues Symbol, keine neue Farbe, keine neue Abhängigkeit.

### 11. Was die Oberfläche nie zeigt

- Keinen Ähnlichkeitswert, keine Sicherheit, keine Zahl zu einem Gesicht oder eine Anzahl unbenannter Gesichter.
- Keine vorgeschlagene, vorgewählte, hervorgehobene oder nach Nähe sortierte Person — in keiner Ansicht und in keinem Zustand des Auswahl-Elements; die Reihenfolge ist überall `Person.id`.
- Keine Vorauswahl der Markierung beim Anlegen; keine Markierung an Fotos oder im Auswahlvorschlag.
- Keine Bestätigungsdialoge für Zuordnen, Entfernen eines Namens oder Umschalten der Markierung; der bestehende harte Dialog zum Entfernen einer Person bleibt unverändert.

## Security

**Einstufung:** Das Feature ist sicherheitsrelevant, aber kein Blocker. Neu sind:

- ein neunter Endpunkt am `persons.router` (`PUT /persons/{person_id}/consider-in-album`) mit einem Schreibvorgang auf eine für beide Nutzer gemeinsame Personen-Eigenschaft;
- der Wegfall der strukturellen Zwei-Personen-Grenze (`slot`, `MAX_PERSONS`): Das bestehende biometrische Asset (Referenzmerkmale, Gesichtsboxen, Namen) umfasst beliebig viele ausdrücklich benannte Personen, und die Erkennung wird auf N Personen verallgemeinert;
- ein nach oben offener Personenfilter mit neuem Schutzdeckel (`MAX_PERSON_FILTER_IDS = 100`) und einer geänderten Abfrageform (eine gruppierte `HAVING`-Abfrage mit gebundenen Parametern statt einer Unterabfrage je Person);
- ein gemeinsames Auswahl-Element im Frontend, eine Mehrfachauswahl im Filter samt Direktlink (`?person=<id>`, wiederholt), ein Schalter für die Markierung und die Texte „Menschen ohne Namen".

Es gibt kein neues Secret, keinen neuen Empfänger, keinen externen Dienst zur Laufzeit, keine neue Abhängigkeit und keine Änderung an Auth oder an der Sichtbarkeit zwischen den beiden Nutzern. Die projektweiten Aussagen stehen in `specs/architecture/0003-securitykonzept.md`: im Asset „Biometrische Referenzmerkmale", im Abschnitt „Personen auf Fotos erkennen" in der Fortschreibung zu Spec 0689/ADR 0161 und unter „Bewusst akzeptierte Restrisiken". Die Auflagen S1–S15 aus Spec 0292, S1–S12 aus Spec 0551 und S1–S4 aus Spec 0548 gelten weiter, soweit unten nichts fortgeschrieben ist.

**Bedrohungen**

- **B1:** Der neue Schreibweg oder die geänderte Personen-Anlage erlaubt eine unberechtigte oder ungenau beabsichtigte Änderung: fehlender Auth-Torwächter, ein offener Body (eingeschmuggeltes `user_id`, `consider_in_album` beim Anlegen, `person_id`), ein koerzierter Wahrheitswert (`"false"` wird zu `True`, `1` wird akzeptiert), oder eine unbekannte Person wird angelegt/wiederbelebt statt mit `404` beantwortet.
- **B2:** Der erweiterte Personenfilter wird zur Last- oder Umgehungsfläche: unbegrenzt viele Werte im Query, ein Wert jenseits des gültigen Zahlenbereichs als `500`, nicht gebundenes SQL, Verlust der Projektbindung (`Photo.project_id`), oder eine unbekannte/projektfremde Id verrät ihre Existenz durch eine andere Antwort.
- **B3:** Einer der neuen Wege speichert, zeigt oder protokolliert etwas über Menschen ohne Namen: neue Spalte oder Index an einer Erkennung/Korrektur, ein Zwischenergebnis der Top-2-Regel, ein Vergleich im Auswahl-Element, oder die Auflistung „Ohne Namen" schreibt bzw. ruft `embed`.
- **B4:** Falsche Benennungen über N Personen: NaN-Ähnlichkeit wird Kandidat, ein Gleichstand an der Spitze wird willkürlich aufgelöst, das Ergebnis hängt von Personen- oder Gesichtsreihenfolge ab, die Markierung verfälscht die Kandidatenmenge, oder eine zu ähnliche neue Referenz wird angenommen. Die Ablehnung nennt Name oder Id der anderen Person und wird zum Orakel.
- **B5:** Personenbezogene Daten (Name, Merkmal, Schwerpunkt, Markierung) verlassen den Server, auch mit Cloud-Einwilligung: Der Import-Graph wird durch die neue Hilfsfunktion gebrochen, die Phase `persons` liest die Markierung oder einen Namen, ein Cloud-Kandidatenpfad liest `selection_position`, oder die Markierung ändert die Cloud-Anfragen.
- **B6:** Die Löschzusage bleibt unvollständig: Nach `delete_person` steht noch eine Zeile mit der `person_id` in einem anderen Projekt, die Markierung überlebt, ein gleichzeitiges Umschalten legt die Person wieder an oder schreibt in eine gelöschte Zeile, oder die Projektlöschung fasst Personen/Referenzen/Markierung an.
- **B7:** Eine entfernte Person wirkt weiter: zwischengespeicherte Schwerpunkte, stehengebliebene Erkennungen/Korrekturen, oder Filter/Vorschlag zeigen den alten Namen.
- **B8:** Ein Name, Suchbegriff oder die Personenliste landet in URL, Query, Zugriffslog, Fehlertext oder `person_probe`-Ausgabe; `person_probe` nennt Namen oder Zeilen je Foto; die Migration gibt Namen aus.
- **B9:** Die neuen Anzeigestellen öffnen einen XSS-/Navigationsweg: Name als Markup oder in `href`/`src`/`style`/`key`, Name in einer `id`, Suchbegriff im Request, Direktlink mit beliebig vielen oder ungültigen `?person=`-Werten löst unbegrenzte oder fehlerhafte Anfragen aus, oder die Oberfläche zeigt Ähnlichkeit, Anzahl, Sortierung nach Nähe oder eine Vorauswahl.
- **B10:** Migration oder Testdaten verletzen eine bestehende Zusage: Upgrade ändert mehr als die Personen-Zeile, Downgrade verliert bei mehr als zwei Personen still Daten, oder neue Tests/Demo-Daten enthalten echte Gesichter.
- **B11:** Ohne strukturelle Obergrenze wächst das Merkmalsregister und die Erkennungskosten (`O(Gesichter × Personen)`); ein gestohlenes JWT kann beliebig viele benannte Personen anlegen.

**Auflagen.** **Muss** ist eine Abnahmebedingung. **Soll** ist empfohlen; eine Abweichung wird im PR begründet.

- **S1 – Muss – Auth und geschlossene, strenge Eingaben am neuen Endpunkt und an den bestehenden Personen-Schreibwegen.**
  - `PUT /persons/{person_id}/consider-in-album` liegt im `persons.router` mit `dependencies=[Depends(get_current_user)]`. Der Vollständigkeitstest `test_auth_guard.py::_protected_router_operations()` erfasst ihn über die Router-Iteration; der Kommentar am Router und in `api/persons.py` zählt **neun** Endpunkte. Dazu ein pfadbenannter `401`-Fall für den neuen Endpunkt.
  - Die Pfad-Id ist `_PersonId` (`ge=1, le=MAX_ID`); ein Wert außerhalb ergibt `422`, nie `500`. Eine unbekannte Person ergibt `404` (`Person nicht gefunden.`) **vor** jedem Schreiben.
  - Der Body ist ein eigenes Schema `ConsiderInAlbumIn` mit `extra="forbid"` und genau einem Feld `consider_in_album: bool` als **echtem** Wahrheitswert (strikte Bool-Prüfung, kein Koerzieren von `"true"`, `"false"`, `1`, `0`, `null`). Fehlendes Feld oder Nicht-Bool ergibt `422` ohne Schreibvorgang; ein eingeschmuggeltes `user_id`, `person_id` oder `id` ergibt `422`.
  - Die bestehenden Schemata `PersonCreateIn`, `ReferenceIn` und `PersonCorrectionIn` bleiben unverändert geschlossen; `consider_in_album` im `POST /persons`-Body ergibt `422`. Eine neue Person entsteht mit `consider_in_album = false`; nur der neue Endpunkt setzt die Markierung.
  - Antwort ist `PersonOut` (mit `consider_in_album`), nie ein serialisiertes `Person`-Objekt; kein `user_id`, kein `slot`.
  - Nachweis: `401`-Fall; Grenzfälle der Pfad-Id; die Matrix der abgewiesenen Body-Werte mit Zeilenstand unverändert; `404` für unbekannte Person ohne Schreiben; Feldmengen-Test.
- **S2 – Muss – Der neue Schreibweg läuft unter `person_write_lock` und ist ein gezieltes Update.**
  - Prüfen, Schreiben und Commit des neuen Endpunkts laufen unter `person_write_lock`; der Sperrkommentar, der Moduldocstring und die Ankerzeile in 0003 nennen künftig **fünf** schreibende Personen-Endpunkte (`POST /persons`, `POST /persons/{id}/references`, `PUT /photos/{id}/persons/{person_id}`, `DELETE /persons/{id}`, `PUT /persons/{id}/consider-in-album`). Die Voraussetzung „genau ein API-Prozess" bleibt unverändert genannt.
  - Geschrieben wird ausschließlich `persons.consider_in_album` der einen Zeile per gezieltem `UPDATE` (kein `INSERT`, kein Anlegen einer fehlenden Person, keine Wiederbelebung). Trifft das Update keine Zeile, folgt `404`.
  - Der Endpunkt schreibt kein `FeedbackEvent`, keine `selection_position`, keine Erkennung/Korrektur und löst keinen Neuaufbau aus. Die Markierung ist eine gemeinsame Eigenschaft beider Nutzer; die letzte Einstellung gilt (konsistent mit dem fehlenden Innentäter-Modell, Spec 0292 S2).
  - Nachweis: ein Lock-Test nach dem `RecordingLock`-Muster belegt, dass der neue Endpunkt wartet; Umschalten und `DELETE` in beiden Reihenfolgen ergeben je nach Reihenfolge `200`/`404` und hinterlassen keine Personen-Zeile; nach einem Umschalten sind `FeedbackEvent`, `selection_position`, Erkennungen und Korrekturen unverändert.
- **S3 – Muss – Antworten, Ablehnungstexte und `person_probe` bleiben geschlossen.**
  - `PersonOut` trägt genau `{id, name, reference_count, consider_in_album}` (Feldmengen-Test auf Gleichheit); kein `slot`, kein Merkmal, kein Schwerpunkt, keine Ähnlichkeit, keine Box, kein `user_id`. `PhotoPersonOut` bleibt `{person_id, origin, face}`; `consider_in_album` steht nicht an `PhotoOut.persons`, sondern nur an `GET /persons`.
  - Ablehnungstexte nennen keinen Namen, keine Id, keine Ähnlichkeit; die Texte „anderen Person" werden zu „einer anderen Person" und bleiben ohne Identifizierung der anderen Person und ohne Anzahl der festgelegten Personen. `404` und `409` spiegeln keine Eingabe.
  - Der neue Endpunkt schreibt keine Logzeile mit einem Namen (möglichst gar keine); kein Logpfad der Story trägt Namen, Merkmalswerte, Schwerpunkte, Ähnlichkeiten oder Boxen.
  - `person_probe` bleibt rein lesend und gibt nur Anzahlen aus, beschriftet nach `Person <id>` in `Person.id`-Reihenfolge, ohne Namen, Pfad oder Zeile je Foto, ohne Schalter für Namen, ohne Datei-Ausgabe, von keinem Anwendungspfad aus erreichbar; die bestehenden Wächter werden auf die neue Beschriftung umgestellt, nicht abgeschwächt.
  - Nachweis: Feldmengen-Test `PersonOut`; Test der Ablehnungstexte gegen einprägsame Namen und gegen die andere Personen-Id; `caplog` über Anlegen, Umschalten, Erkennen und Entfernen enthält keinen Namen und keinen Merkmalswert; `person_probe`-Tests mit Geheimnamen und Zeilenstand.
- **S4 – Muss – Der Personenfilter ist begrenzt, parametergebunden und projektgebunden.**
  - An beiden Lesepfaden (`GET /projects/{id}/photos` und `GET /projects/{id}/photos/{photo_id}/sequence-position`) ist `person_id` eine Liste aus ganzzahligen Werten `ge=1, le=MAX_QUERY_POSITION` mit `max_length=MAX_PERSON_FILTER_IDS` (100). Die rohe Werteliste ist gedeckelt: mehr als 100 Werte ergeben `422`, **auch** bei lauter gleichen Werten; dedupliziert (`sorted(set(...))`) wird erst danach. Ein Wert außerhalb des Bereichs ergibt `422`, nie `500`. Die alten `draft`/`selection`-Wächter (`422`) bleiben unverändert.
  - Die UND-Verknüpfung läuft in **einer** gruppierten Abfrage über `effective_person_assignments` (`WHERE person_id IN (…) GROUP BY photo_id HAVING COUNT(DISTINCT person_id) = n`, `n` = Anzahl der verschiedenen angeforderten Ids) mit gebundenen Parametern aus SQLAlchemy; kein SQL wird aus Werten zusammengesetzt.
  - `Photo.project_id == project_id` bleibt Prädikat derselben Anweisung, nie eine vorgeschaltete Auflösung über eine Personen-Id. Eine unbekannte oder projektfremde Id trifft kein Foto und ergibt eine leere Liste bzw. `index = null`, ohne den Wert zu spiegeln; eine fremde Personen-Id öffnet keinen Zugriff auf Fotos eines anderen Projekts.
  - Nachweis: je 100 Werte akzeptiert, 101 Werte `422` (auch 101-mal dieselbe Id) an beiden Endpunkten; `0`/negativ/`MAX_QUERY_POSITION+1` `422`; unbekannte Id → leere Liste/`index=null`; eine Personen-Id mit Fotos nur in einem anderen Projekt liefert im gefilterten Projekt eine leere Liste; ein Fall mit drei Personen prüft die UND-Verknüpfung (Foto mit allen drei, Foto mit zwei bleibt draußen).
- **S5 – Muss – Nichts über Menschen ohne Namen, auch mit N Personen und Markierung.**
  - `consider_in_album` ist eine Spalte an `persons` und damit an einer benannten Person; an `photo_person_detections`, `photo_person_corrections` und `person_references` ändert sich kein Spaltensatz (Gleichheitstests bleiben; siehe 0292 S5, 0551 S3). Die neuen Indizes speichern nichts. `person_references` bleibt ohne Foto- und Projektspalte.
  - Die Erkennung speichert nur die Paare (Foto, Person) benannter Erkennungen; keine Zwischenergebnisse, keine Ähnlichkeit, kein Schwerpunkt, keine Box für ein unbenanntes Gesicht. Die Auflistung „Ohne Namen" schreibt weiterhin nichts und ruft `embed` nie. Das gemeinsame Auswahl-Element nutzt ausschließlich `GET /persons` (zwischengespeichert), löst keine Gesichtsabfrage und keinen Vergleich aus und schickt kein Gesicht an den Server.
  - **Die Markierung beeinflusst weder Erkennung noch Filter noch Anzeige.** `recognize_persons` liest die Schwerpunkte aller festgelegten Personen unabhängig von `consider_in_album`; Filter, Detailansicht, Personenübersicht und „Ohne Namen" kennen weiterhin alle Personen. Nur `apply_run_selection` liest die Markierung, nach allen Cloud-Phasen, und liefert an `selection.py` ausschließlich Ids (Spec 0548 S1/S2).
  - Nachweis: ein Lauf mit gesetzter und mit gelöschter Markierung liefert dieselben Erkennungen/Korrekturen; ein Lauf über ein Foto mit einem benannten und zwei unbenannten Gesichtern hinterlässt genau eine neue Erkennungszeile; `embed`-Zähler der Auflistung ist null; Feldmengen-Tests der Tabellen und Schemata; ein Test belegt, dass ein unmarkiertes Gesicht einer anderen Person nicht als die markierte Person erkannt wird.
- **S6 – Muss – Die N-Personen-Regel ist deterministisch, NaN-fest und ordnungsunabhängig; Ablehnungen sind namensfrei.**
  - In `person_matching.py` bleiben alle Schwellen unverändert und alle Vergleiche in Einschlussform (`>=`). Die Regel „größte Ähnlichkeit ≥ `ACCEPT_SIMILARITY` und größte minus zweitgrößte ≥ `DISTINCT_MARGIN`" ist zur bisherigen Aussage äquivalent: NaN-Ähnlichkeit ist nie Kandidat, ein Gleichstand an der Spitze ist keiner, ohne zweite Person mit Schwerpunkt entfällt der Abstand, je Gesicht höchstens ein Kandidat, je Person höchstens eine Benennung, „genau ein Gesicht" bleibt.
  - Ergebnis und Reihenfolge sind unabhängig von der Reihenfolge der Personen und der Gesichter sowie von der Markierung; das Ergebnis ordnet nach `Person.id`.
  - `_refuse_if_like_the_other` prüft eine neue Referenz gegen **jede** andere Person mit Schwerpunkt und lehnt ab (`409`), ohne Name, Id oder Anzahl der anderen Personen zu nennen.
  - Nachweis: `test_person_matching.py` erweitert um Drei-plus-Personen-Fälle für NaN an erster/zweiter Stelle, Gleichstand, Permutation der Personen, Einzelperson, Schwellengrenzen beidseitig; ein API-Test prüft den `409`-Text gegen Geheimnamen und die andere Personen-Id.
- **S7 – Muss – Erkennung, Merkmale und Namen verlassen den Server nicht, auch nicht mit Cloud-Einwilligung.**
  - Der Import-Graph-Wächter bleibt unverändert in beide Richtungen: `api/persons.py` bleibt in `PERSON_MODULES` und `DATABASE_BOUND_PERSON_MODULES`; `album_considered_person_ids` und `set_consider_in_album` liegen in `persons.py` (kein direkter Netzwerk-Import); kein neues Modul; `selection.py` importiert weiterhin kein Personen- und kein Netzwerkmodul; kein Cloud-Modul erreicht ein Personenmodul; kein Cloud-Kandidatenpfad liest `selection_position` (Spec 0548 S3).
  - Der Nutzlast-Zwilling bleibt bestehen und wird um die Markierung erweitert: Ein voller Kriterien-Lauf mit Cloud-Einwilligung und mindestens drei Personen, einmal mit und einmal ohne Markierung, schickt dieselben Anfragen; in keinem Anfragekörper steht ein Personenname, ein Merkmalswert, ein Schwerpunkt oder eine Ähnlichkeit.
  - Die Markierung wird ausschließlich lokal nach allen Cloud-Phasen gelesen und nie an den Cloud-Pfad weitergereicht.
  - Nachweis: `test_persons_import_graph.py` unverändert grün; `test_worker_persons.py::test_the_cloud_sees_the_same_requests_with_and_without_persons` unverändert; ein neuer Markierungs-Zwilling (`same requests with marking on and off`); `caplog` ohne Namen/Merkmale in den Läufen.
- **S8 – Muss – Person entfernen: danach keine Spur mit dieser `person_id` in irgendeinem Projekt.**
  - `DELETE /persons/{id}` löscht unter `person_write_lock` in **einer** Transaktion Korrekturen, Erkennungen, Referenzen und die Person samt `consider_in_album`; danach trägt keine Zeile der drei Tabellen in irgendeinem Projekt diese `person_id`, und die übrigen Personen bleiben unverändert. Die echten Fremdschlüssel auf `persons.id` bleiben; die neuen Indizes auf `person_id` tragen nur zur Geschwindigkeit bei.
  - Ein gleichzeitiges Umschalten und Entfernen ist durch die gemeinsame Sperre serialisiert: nach dem Entfernen antwortet das Umschalten `404` ohne Schreiben und ohne die Person wieder anzulegen.
  - Projektlöschung `project_deletion.py` löscht weiterhin nur Erkennungen und Korrekturen der Fotos des Projekts; Personen, Referenzen und Markierung bleiben und wirken in anderen Projekten. Die geschriebene `selection_position` bleibt ein materialisiertes Lauf-Artefakt ohne Personenbezug bis zum nächsten Auslöser (Spec 0548 S4, ADR 0161 Punkt 5).
  - Nachweis: `test_persons.py::TestDeletingAPerson` erweitert um Zeilen mit mehreren Projekten und gesetzter Markierung: Zählung mit der `person_id` über alle Projekte in allen drei Tabellen = 0, Personenzeile weg, andere Person unverändert; beide Reihenfolgen von Entfernen und Umschalten; „Personliste/Filter nach dem Entfernen" zeigt die Person nicht mehr und der Filter mit ihrer Id liefert eine leere Liste (kein Fehler, der die frühere Existenz verrät); Projektlöschung lässt `persons`, `person_references` und die Markierung stehen.
- **S9 – Muss – Migration und Downgrade.**
  - Das Upgrade legt `persons.consider_in_album BOOLEAN NOT NULL DEFAULT false` an, setzt `true` ausschließlich für die bei der Migration vorhandenen Personen-Zeilen, entfernt dann `slot` samt Prüf- und Eindeutigkeitsregel und legt die drei Indizes auf `person_id` an. Keine andere Tabelle und kein anderer Spaltensatz wird angefasst; Namen, Referenzen, Erkennungen und Korrekturen bleiben unverändert. Kein Name, keine Personen-Id oder sonstiger Datenwert erscheint in Migrationsausgaben oder Logs.
  - Der Downgrade bricht laut ab, sobald mehr als zwei Personen vorhanden sind, **bevor** er etwas entfernt; bei höchstens zwei Personen stellt er `slot` deterministisch in `id`-Reihenfolge her und entfernt Spalte und Indizes. Die Markierung geht dabei verloren; das ist dokumentiert.
  - Nachweis: Migrationstest prüft Schema (Spalte, Indizes, Abwesenheit von `slot`), Zeilenzahl und Inhalt der Personentabellen vor/nach dem Upgrade; Downgrade mit drei Personen scheitert und lässt Schema und Daten unverändert; eingefangene Migrationsausgabe enthält keinen Geheimnamen.
- **S10 – Muss – Frontend: Namen bleiben Text, Auswahl bleibt Ids, Direktlink ist begrenzt.**
  - Namen erscheinen im Auswahl-Element, in den Personenkarten, im Filter, im `<select>` der Gruppenleiste und an der Markierung ausschließlich als React-Textknoten (bzw. als Textinhalt von `<option>`); nie in `href`, `src`, `style`, `dangerouslySetInnerHTML` oder als `key`. `id` und `href="#person-{id}"` entstehen aus `Person.id`. Der Name steht nie in URL, Query oder Hash.
  - Die Suche im gemeinsamen Auswahl-Element filtert nur clientseitig aus `GET /persons`; der Suchbegriff steht in keiner Anfrage, keiner URL und keinem Log.
  - Die Personenwahl im URL ist eine wiederholte `?person=<id>`-Liste. `parsePersonIds` akzeptiert nur ganze Zahlen `1 … MAX_QUERY_POSITION`, dedupliziert und kappt vor jeder Anfrage auf `MAX_PERSON_FILTER_IDS = 100`; ungültige Werte werden verworfen, nicht gesendet. Unbekannte oder inzwischen entfernte Ids werden erst nach geladenem `GET /persons` per `replace` aus der Adresse entfernt; die übrige Auswahl bleibt stehen. Ein Direktlink mit 500 Ids löst höchstens eine Anfrage mit 100 Ids aus, nie einen `422`-Sturm.
  - Der Schalter sendet `PUT /persons/{id}/consider-in-album` mit exakt `{ "consider_in_album": true|false }`; der angezeigte Zustand folgt der Serverantwort, bei Fehler bleibt der bisherige Zustand und eine feste Fehlermeldung erscheint. Keine Bestätigung, kein optimistischer Dauerzustand.
  - Keine Ansicht zeigt einen Ähnlichkeitswert, eine Sicherheit, eine Anzahl zu einem Gesicht oder unbenannter Gesichter, eine Sortierung nach Nähe oder eine Vorauswahl/Hervorhebung; die Reihenfolge ist überall `GET /persons` (`Person.id`). Kein neuer persistenter Browser-Speicher, kein neuer Query-Cache-Eintrag mit Namen.
  - Nachweis: vitest mit einem Namen, der `#`, `"`, `<`, `>` und Leerzeichen enthält (kein Attribut/`href`/`id` trägt den Namen, `href="#person-{id}"`); ein Fetch-Spy belegt, dass der Suchbegriff in keiner Anfrage vorkommt; Direktlink mit 150/500 Ids ergibt höchstens 100 gesendete Ids; Schalter-Test für echten Bool-Body und Zustandsbleibe bei Fehler; Test, dass das Auswahl-Element nur `GET /persons` nutzt und keine Gesichts-/Vergleichsanfrage absetzt.
- **S11 – Muss – Keine echten Gesichter und keine echten Personendaten in Tests, Demo und CI (fortgeschrieben aus 0292 S14, 0551 S11).**
  - `demo_state.py` legt auch künftig ausschließlich erfundene Namen, synthetische Boxen und Einheitsvektoren an; die beiden Demo-Personen werden über `set_consider_in_album(..., True)` markiert, ohne neue Datenquelle.
  - Neue Tests mit 30+ Personen, Mehrfachfilter und Auswahl-Element nutzen erfundene Namen und synthetische Daten; kein Foto einer realen Person, auch nicht aus einem öffentlichen Datensatz; Playwright-Traces zeigen nur den Demo-Bestand.
- **S12 – Muss – Sicherheitskonzept und Ankerliste im Umsetzungs-PR nachziehen.**
  - In `specs/architecture/0003-securitykonzept.md` wechselt die Fortschreibung „Spec 0689/ADR 0161" von „Vorausschau" auf „umgesetzt"; die Asset-Ergänzung wird zur geltenden Fassung („festgelegte Personen" statt „die beiden Nutzer", „andere Menschen" wird „Menschen ohne Namen" in der Beschreibung).
  - Die Ankerliste erhält die durchsetzenden Stellen: (a) neuer Endpunkt mit geschlossenem striktem Body, `404` vor Schreiben und Schreibsperre — die bestehende Sperr-Ankerzeile wird von **vier** auf **fünf** schreibende Personen-Endpunkte umgestellt; (b) `MAX_PERSON_FILTER_IDS` an beiden Lesepfaden samt gebundener `HAVING`-Abfrage und unveränderter Projektbedingung; (c) die Lösch-Ankerzeile nennt die Löschung über alle Projekte samt Markierung; (d) die N-Personen-Regel samt NaN/Gleichstand/Ordnungsunabhängigkeit und Markierungsblindheit der Erkennung; (e) der Nutzlast-Zwilling mit Markierung; die `person_probe`-Ankerzeile nennt `Person <id>`.
  - Nachweis: Review im PR; die genannten Tests aus S1–S11 stehen als Belege an den Ankerzeilen.

**Geprüft und ohne Befund**

- **Sichtbarkeit zwischen den Nutzern:** unverändert gemeinsam (0292 S2). Markierung und Personendaten gelten für beide; `PersonOut` und der neue Endpunkt tragen kein nutzerabhängiges Feld und keinen `user_id`. Es gibt kein Innentäter-Modell.
- **Neue Angriffsfläche des Schalters:** Der Wechsel des Schalters ist eine Zustandsänderung ohne Vertraulichkeitsfolge; mangels Cookie-Auth (`Authorization: Bearer`) entsteht kein CSRF-Weg. Die Erhöhung der XSS-Folgen durch einen zusätzlichen Schreibweg bleibt innerhalb des bereits akzeptierten `localStorage`-Token-Risikos.
- **Cache-Schlüssel-Auflage:** Die Antwortmenge von `GET /projects/{id}/photos` bleibt nutzerabhängig wie bisher (Bewertungsfilter); die neue `person_id`-Liste ändert daran nichts. `GET /persons` ist für beide Nutzer gleich (kein nutzerabhängiger Inhalt), die Antwort enthält weiterhin keinen gespeicherten Zwischenspeicher oder ETag-bedürftigen Nutzeranteil.
- **Kein neuer Ausgabekanal:** Kein Export, kein Cloud-Pfad, kein Job-Argument nimmt die neuen Personen-Ids oder die Markierung auf; `selection_position` bleibt ohne Personenbezug.
- **`selection.py`:** unverändert, keine Personen- oder Netzwerkimporte; die Markierung schneidet nur die Id-Menge vor dem Aufruf zu.
- **Stale-Vorgaben:** Die Zwei-Personen-Grenze (`slot`, `MAX_PERSONS`, `PersonLimitReached`) wird ersatzlos entfernt statt kaschiert; Tests, die sie festschreiben, werden durch die neue Aussage ersetzt (nicht abgeschwächt).

**Restrisiken (zur Annahme mit der Spec; im Konzept vermerkt)**

- **R1 – Personenliste ohne strukturelle Obergrenze:** Mit Wegfall von `slot`/`MAX_PERSONS` wächst das Merkmalsregister mit jedem Anlegen einer Person; die Erkennungskosten wachsen mit `Gesichter × Personen`, ein Rate-Limit gibt es nicht. Ein gestohlenes JWT konnte bereits Personen lesen, anlegen, entfernen und Referenzen unterschieben sowie Projekte löschen; es entsteht kein neuer Zugriffsweg und keine neue Datenklasse. Für das private Zwei-Nutzer-Setup als geringes Restrisiko akzeptiert (0003, „Bewusst akzeptierte Restrisiken").
- **R2 – Markierung ist gemeinsam:** Die zuletzt gesetzte Einstellung gilt für beide Nutzer; es gibt keine persönliche Markierung. Konsistent mit dem fehlenden Innentäter-Modell, kein neuer Kanal.
- **R3 – Entfernte Person in materialisierten Plätzen:** `selection_position` des letzten erfolgreichen Laufs bleibt bis zum nächsten Auslöser stehen (Spec 0548 S4, ADR 0161 Punkt 5); sie trägt weder Id noch Name und ist kein Personenbezug.
- **R4 – Sicherungen und PostgreSQL-Seiten:** Datenbanksicherungen bis zur Rotation und noch nicht überschriebene PostgreSQL-Seiten bis `VACUUM` enthalten gelöschte Personendaten weiter (unverändert 0292 S10).
- **R5 – Personen-Ids im Direktlink:** `?person=<id>` steht in Browserverlauf und Zugriffslog; es sind nur numerische Ids, keine Namen. Die Oberfläche kappt und bereinigt vor jeder Anfrage; der Server deckelt bei 100 Werten.
- **R6 – Gestohlenes JWT:** Kann die Markierung beider Nutzer setzen und Personen anlegen; keine neue Fähigkeitsklasse (0292, 0551 R6). Ein neues Rate-Limit ist nicht eingeführt.

## Teststrategie

Grundlage ist das Testkonzept [`0002`](../architecture/0002-testkonzept.md); die Sektionen zu ADR 0126/0127 (Personen), Spec 0551 (Personenübersicht, Schreibsperre), Spec 0548/ADR 0129 (Personen im Auswahlvorschlag) und Spec 0614 (Direktlink als Seitenabruf-Orakel) gelten weiter. **`0002` wird ergänzt** um vier Prüfmuster: N-Personen-Regel gegen ein paarweises Orakel, Migration mit bedingtem Downgrade (verweigert oberhalb der alten Grenze), mehrfachwertiger Filter mit Deckel und personenunabhängiger SELECT-Zahl, geteiltes Auswahl-Element mit vielen Einträgen ohne Vorauswahl (samt Observer-Muster für Gruppenabfragen). E2E prüft nur Geometrie und echtes CSS; die 30-Personen-Geometrie entsteht über eine `page.route`-Attrappe von `GET /api/persons`.

- **Unit (Backend, ohne DB/Netz):** `test_person_matching.py` mit 3/30 Personen gegen das paarweise Orakel, Schwellengrenzen beidseitig, Gleichstand, NaN, Einzelperson, Permutationen, 1:1-Zusicherungen; `test_persons.py` für Listenordnung, Markierung, Anlegen ohne Limit, Ähnlichkeitsprüfung gegen jede andere Person, `album_considered_person_ids`, `set_consider_in_album`, `delete_person`; `test_person_probe.py` (`Person <id>`, ohne Namen).
- **Integration (Backend, In-Memory-DB/FastAPI/Worker/Migration):** 31. Person `201`, gleichzeitige Anlagen, doppelter Name in Varianten und umgangenem Vorabcheck, exakte `PersonOut`-Feldmenge, `GET /persons` in `Person.id`-Reihenfolge; `PUT /persons/{id}/consider-in-album` mit `200`/`404`/`422`/`401`, letzter Wert gilt, kein `FeedbackEvent`, keine sofortige Wirkung, Wirkung bei allen drei Auslösern; Entfernen über mehrere Projekte und Markierung, Projektlöschung unverändert; Filter mit 0/1/3/30/100/101 Werten, Deduplizierung, UND, Bewertungs-/Kamerakombination, unbekannter/projektfremder Id, Seitenorakel inkl. `sequence-position`, gleiche SELECT-Zahl für 1 und 30 Personen, Tabellenschnappschuss vor/nach Filter; Erkennung mit 3/30 Personen, Markierungsblindheit der Erkennung, Vorschlag mit/ohne Markierung, Entwurfsentscheidungen bleiben, Cloud-Zwillingsanfragen mit/ohne Markierung, Schutz-Zusicherungen (Zwillingsschnappschuss, Sentinel, `embed`-Zähler 0, keine Namen in Logs), Import-Graph unverändert; Migration: Upgrade erhält Zeilen, setzt Bestand auf `true`, entfernt `slot`/Constraints, legt Indizes an; Downgrade mit 0/1/2 Personen stellt Slots her, mit 3 Personen scheitert er ohne Änderung; ein Head, PostgreSQL-DDL-Kompatibilität erfasst.
- **Frontend (`vitest` + Testing Library):** neues `PersonChoicePicker.test.tsx` (Reihenfolge, keine Vorauswahl/Hervorhebung/Fokus, Suche filtert nur, 31 Personen + „Neue Person…" außerhalb des Scrollbereichs, Esc/Fokus, Busy nur dieses Elements, Fehler); `PhotoPersonsSection` (nur getragene Personen, Herkünfte, „Person ergänzen" nur für Fehlende, Leerzustände, `≥2`-Fälle ersatzlos); `UnnamedFacesGroup` (exakter Text, „Person wählen", Fokus nach Zuordnung, Ablehnung bleibt); `PersonsPage` (Switch, `aria-checked`, Serverantwort, Fehler-`Alert`, Erklärsatz, neue Person aus, Bestand an); `personFilter`/`PersonFilterGroup` (beliebig viele Werte, Deduplizierung, Deckel 100/101, UND über drei, kein „Beide", Mehrfachauswahl `aria-pressed`, „Alle" bei leerer Auswahl, Ladefehler); `PhotoGridPage`/`PhotoDetailPage`/`AlbumDraftPage` (Mehrfachfilter samt Direktlink, Kombination mit Bewertung/Kamera, unbekannte Id per `replace` entfernt, Blättern in der Folge, Album-Entwurf clientseitig und ohne Schreiben/Neuladen); `ProjectPersonsPage`/`PersonPhotoGroup` (Gruppenleiste `<select>` + „Ohne Namen", Sprung-Fokus, IDs aus `person.id`, Gruppenabfrage erst bei Sichtbarkeit/Ansprung, 30 Personen ohne 30 Abfragen); Text- und Abwesenheitswächter („Über Menschen ohne Namen speichert PhotoSort nichts.", kein „andere Menschen", kein `limitReached`); Vertragsartefakt `openapi.json`/`schema.d.ts` samt `npm run api:check`, `tsc`.
- **E2E (Playwright):** `no-horizontal-scroll.spec.ts` um `/persons`, Projekt-Personenübersicht, Bildbestand/Album-Entwurf mit 30 gestubbten Personen erweitern; `tap-targets.spec.ts` für Auswahl-Element (44 px, „Neue Person…" ohne Scrollen), Schalter und Gruppenleiste; neuer/erweiterter Geometrie-Spec für die zwei haftenden Leisten, Statusleiste darunter, Sprungziel unter beiden Leisten mit Fokus und unveränderter Adresse.
- **Wichtigste Edge Cases:** Schwellen exakt/knapp darunter, Gleichstand, NaN, 30 Personen, Kandidat zweier Personen, zwei Kandidatengesichter für eine Person; 31. Person, gleichzeitige Anlage, Downgrade mit drei Personen; Filter 0/1/3/100/101, doppelte/unbekannte/entfernte/projektfremde Id, Seitenwechsel; Markierung neue aus/migriert an, letzter Schreiber, keine/alle/Teilmenge, Umschalten ohne Sofortwirkung, Widerruf, Entwurfsentscheidungen; Oberfläche ohne Person, kein Suchtreffer, 31 Personen mit langem Namen, 360 px, Fehler, Fokus, genau ein offenes Auswahl-Element, unbekannter Direktlink, von Hand entfernter Name; unbekannte Gesichter in allen Tabellen/Dateien/Cache, Cloud-Anfragen identisch.
- **Bestehende Tests, deren Zusage fällt (ersetzen, nicht abschwächen):** Backend `test_api_persons.py::{test_the_third_person_and_a_look_alike_are_refused, test_the_constraint_behind_a_bypassed_precheck_gives_409_not_500 (nur slot-Zweig), test_get_persons_by_slot_counting_only_the_current_model, test_the_filter_is_bounded}`, `test_persons.py::{test_a_third_person_is_refused, test_after_removing_a_person_a_slot_is_free_again, test_both_persons_are_listed_by_slot, test_persons_are_listed_by_slot_with_their_current_reference_count}`, `test_models.py::test_a_third_slot_is_refused_by_the_check_constraint` sowie Fixtures mit `Person(slot=…)`; Frontend `PhotoPersonsSection.test.tsx` (Namensformular nur bei `<2`, Neuladen bei „schon zwei"), `PhotoGridPage.test.tsx` („Beide nur bei zwei"), `personFilter.test.ts` (Dritter Wert verworfen), `PhotoDetailPage.persons.test.tsx` („Beide zweimal person"), E2E `no-horizontal-scroll.spec.ts` (vier Schaltflächen in der Filtergruppe). Unverändert grün bleiben müssen: `test_selection.py` (Gleichrang Person ↔ Motiv, Platzzahl), `test_persons_import_graph.py`, die Zwillings-/Sentinel-/Cloud-/Log-Tests, `PhotoPersonOut`-Schematest, Kaskaden- und Positionsorakel-Fälle.

## Entscheidungen

- `architect` konsultiert (Schritt 1): Datenmodell, Migration, N-Personen-Erkennung, Filter, Markierung, Kaskaden; ADR 0161 angelegt, ADR 0126/0129 teilweise abgelöst.
- `ux-ui-designer` konsultiert (Schritt 2): gemeinsames Auswahl-Element, nur getragene Personen in der Detailansicht, haftende Gruppenleiste, Switch auf `/persons`, Mehrfachfilter, Textkorrekturen, Design-System-Fortschreibung.
- `test-engineer` konsultiert (Schritt 3): Akzeptanzkriterien geschärft, Teststrategie und Testkonzept-Ergänzung festgelegt.
- `security-engineer` konsultiert (Schritt 3): sicherheitsrelevant, kein Blocker; Auflagen S1–S12 und Restrisiken R1–R6, Sicherheitskonzept ergänzt.
- Technische Detailentscheidungen: `consider_in_album` im Request-Body als strikter Bool (kein Koerzieren); Deckel 100 greift auf die rohe Werteliste vor der Deduplizierung; Migration nutzt `scripts/nummern.py`; `docs/architecture.md`, `specs/architecture/0003-securitykonzept.md` und `0004-design-system.md` werden im Umsetzungs-PR nachgezogen.

## Offene Fragen

Keine. Die Abnahme im laufenden Betrieb (vollständige Durchsicht der eingeschränkten Ansicht jeder benannten Person in einem echten Projekt; bei einem Fehlgriff Erkennung verschärfen und Durchsicht wiederholen) erfolgt nach der Umsetzung durch Daniel.

## Out of Scope

- Persönliche Markierung „im Album berücksichtigen" je Nutzer oder je Projekt.
- Vorschläge, Hervorhebung oder Sortierung nach Ähnlichkeit im Auswahl-Element.
- Speichern von Merkmalen, Boxen oder Daten über Menschen ohne Namen.
- Neue Erkennungsverfahren, neue Schwellen oder neue Modellgewichte.
- Änderung der Platzzahl oder der Motivregeln des Auswahlvorschlags.
