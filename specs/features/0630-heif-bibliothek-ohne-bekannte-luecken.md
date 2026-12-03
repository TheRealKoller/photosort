# 0630 - HEIC-Fotos ohne bekannte Sicherheitslücken der HEIF-Bibliothek dekodieren

**Status:** Implemented ([PR #681](https://github.com/TheRealKoller/photosort/pull/681))
**Erstellt:** 2026-12-03
**Bezug:** [Issue #630](https://github.com/TheRealKoller/photosort/issues/630), ADR
[`0142`](../decisions/0142-heic-dekodierung-ueber-pillow-heif.md)

## Ziel

PhotoSort dekodiert HEIC/HEIF über `pillow-heif` 1.8.1 mit gebündeltem libheif 1.23.6. Für diese
libheif sind 14 hoch eingestufte Lücken veröffentlicht. Eine davon (GHSA-35mc-3887-rr37,
Heap-Use-after-free bei paralleler Grid-Tile-Dekodierung) fängt heute die Übergangsauflage
`decode_threads=0` ab. Die übrigen, vor allem CPU-Erschöpfung über abgeleitete Bilder, führt das
Sicherheitskonzept als hingenommenes Restrisiko. `pillow-heif` 1.9.0 (2026-11-25) bringt libheif
1.23.7 mit den Korrekturen. Diese Spec stellt darauf um, nimmt die Auflage zurück und bringt
Sicherheitskonzept und ADR auf den neuen Stand.

## User Story

Als Betreiber von PhotoSort möchte ich, dass HEIC-Fotos mit einer HEIF-Bibliothek ohne bekannte
offene Sicherheitslücken verarbeitet werden, damit eine präparierte Datei im Fotospeicher weder den
Dienst zum Absturz bringen noch ihn über lange Zeit auslasten kann — und ohne dass dafür eine
Übergangsbeschränkung im Betrieb nötig bleibt.

## Akzeptanzkriterien

- [ ] **AK1 — Korrigierte Bibliothek:** Die installierte libheif ist ≥ 1.23.7; ein automatisierter
  Test prüft die Version der gebündelten libheif (nicht die des Wrappers) und ist auf dem
  Ausgangsstand rot. `backend/pyproject.toml` fordert `pillow-heif>=1.9.0`, `backend/uv.lock`
  steht auf 1.9.0, `uv lock --check` ist grün.
- [ ] **AK2 — Auflage entfernt:** `image_codecs.py` registriert den Opener ohne `decode_threads`.
  Der Subprozess-Test belegt weiterhin die Registrierung in einem frischen Worker-Prozess, ohne
  Aussage über die Thread-Zahl.
- [ ] **AK3 — HEIC wie bisher:** Eine HEIC ergibt beide JPEG-Varianten, auch als Grid mit über den
  Rand ragenden Kacheln (richtige Maße, richtiger Inhalt an beiden Rändern). Aufnahmedatum, Ort und
  Kamera werden wie bisher gelesen.
- [ ] **AK4 — Beschädigte HEIC:** Müll im Dateikopf oder abgeschnittene Bilddaten ergeben keine
  Cache-Datei; der Scan endet `SUCCESS`, die übrigen Fotos werden vollständig eingelesen. Eine HEIC
  mit unlesbarem EXIF-Element, aber intakten Bilddaten ergibt Vorschau und Pixelzahl; Datum, Ort und
  Kamera bleiben leer, ohne Fehler.
- [ ] **AK5 — JPEG/PNG unverändert:** Die bestehende JPEG/PNG-Suite bleibt ohne Änderung grün.
- [ ] **AK6 — Doku:** Der HEIC-Abschnitt in `specs/architecture/0003-securitykonzept.md` führt
  statt der Auflage die Zusicherung zur Untergrenze und kein Restrisiko „CPU-Amplifikation" mehr;
  ADR 0142 trägt einen Nachtrag.

## Datenmodell-Bezug

Keine Änderung.

## Architektur / Umsetzung

Versionsanhebung innerhalb von ADR 0142: Pillow bleibt der einzige Bild-I/O-Weg,
`image_codecs.py` die einzige Registrierungsstelle. Keine neue ADR, kein neuer Code-Pfad.

1. `backend/pyproject.toml`: `pillow-heif>=1.9.0`, mit einzeiliger Zusicherung am Eintrag
   (Untergrenze = erste Version mit libheif 1.23.7). `pillow>=11.0` bleibt; Pillow ≥ 13 setzt
   `pillow-heif` 1.9.0 transitiv durch, der Lock steht bereits auf 13.0.0.
2. `backend/uv.lock`: `uv lock --upgrade-package pillow-heif`; der Diff enthält nur dieses Paket.
3. `backend/src/photosort/image_codecs.py`: `pillow_heif.register_heif_opener()` ohne Argument; der
   Kommentar zu `decode_threads` entfällt, der Modul-Docstring bleibt.
4. `backend/tests/test_exif.py`: Die Assertion `DECODE_THREADS == 0` im Subprozess-Test entfällt
   ersatzlos.
5. `specs/architecture/0003-securitykonzept.md`, HEIC-Abschnitt: Ersatztext aus „Security" unten
   für die Punkte „Lieferkette", „Sicherheitsauflage" und „Restrisiko".
6. ADR 0142: Nachtrag „Auflage `decode_threads=0` entfällt" (Untergrenze als Zusicherung:
   was/wofür/bei Verletzung).

**Verhaltensänderungen von 1.9.0 gegenüber den Dekodierpfaden:** HEIC wird nur aus Bytes geöffnet
(`thumbnails.py::generate_variants`, `opencloud/exif.py`); das verzögerte Öffnen per Pfad betrifft
nur die JPEG-Cache-Varianten (`duplicate_probe.py`, `face_analysis.py`,
`aspect_ratio_of_cached_thumbnail`). `ValueError` statt `EOFError` deckt das breite
`except Exception` ab. Eine Datei mit unlesbarem Metadaten-Item öffnet jetzt — mehr Vorschau statt
„kein Bild" (AK4, zweiter Teil). `docs/architecture.md` nennt weder Version noch Auflage und bleibt
unverändert.

## UI/UX

Nicht relevant: keine sichtbare Oberfläche ändert sich; HEIC-Fotos erscheinen wie bisher.

## Security

Sicherheitsrelevant: ein nativer Decoder für fremde Dateien wird angehoben, eine Auflage entfällt.

- **Geschlossen:** libheif 1.23.7 behebt GHSA-35mc-3887-rr37 und die CPU-Erschöpfung über
  abgeleitete Bilder (Pixelbudget je Decode, höchstens 8 Bilder und 32 Transformationen je Decode,
  keine Grid-Tiles außerhalb des Bildes) sowie den Deadlock bei paralleler Tile-Dekodierung
  (GHSA-rcqc-842v-m26h). Die Auflage hat damit keinen Grund mehr; das Restrisiko ist geschlossen.
- **Parallele Dekodierung:** Ohne Argument nutzt `pillow-heif` mehrere Threads je Bild; die Last
  steigt um einen festen Faktor, nicht mit dem Dateiinhalt.
- **Grenzen unverändert:** Exception → `None` ohne Laufabbruch; ein nie zurückkehrender Decoder
  blockiert die Event-Loop des Workers, und der Heartbeat-Watchdog (`reap_stalled_runs`, arq-Cron
  im selben Prozess) kann erst beim nächsten möglichen Lauf greifen — er finalisiert dann den
  Lauf-Status, garantiert aber weder den Abbruch des Decoders noch ein CPU-Zeitlimit; HEIC
  verlässt den Server nie; Eingaben nur aus dem eigenen OpenCloud-Speicher.
- **Lieferkette:** Das Backend-Image löst frisch aus `[project].dependencies` auf, CI aus `uv.lock`.
  Die Untergrenze in `pyproject.toml` ist die eine Schranke für beide Wege.

**Ersatztext für 0003** (ersetzt „Lieferkette", „Sicherheitsauflage `decode_threads=0`" und
„Restrisiko"; „Fehlergrenze" und „Auslieferung" bleiben):

> - **Lieferkette:** `pillow-heif>=1.9.0` (BSD-3-Clause) kommt als Wheel von PyPI, cp312/
>   manylinux_2_28 für x86_64 und aarch64, und bringt libheif selbst mit — kein apt-Paket, kein
>   Build-Schritt, keine zweite libheif-Quelle im Image; installiert wie jede andere
>   Python-Abhängigkeit, nie als Fremd-Download und nie aus einem sdist-Bau. **Was gilt:** Die
>   Untergrenze in `backend/pyproject.toml` ist die erste Version mit libheif 1.23.7, die
>   GHSA-35mc-3887-rr37 schließt und die Dekodierung begrenzt (Pixelbudget, höchstens 8 Bilder und
>   32 Transformationen je Decode); der Opener wird deshalb ohne Sonderparameter registriert.
>   **Wofür:** Image und CI lösen beide gegen diese Untergrenze auf. **Bei Verletzung:** Eine
>   gesenkte Untergrenze lässt libheif ≤ 1.23.6 wieder zu, und der parallele Decode-Pfad ist wieder
>   ausnutzbar; wer sie senkt, muss `decode_threads=0` wieder einführen und die CPU-Amplifikation
>   neu bewerten.

## Teststrategie

Testkonzept 0002 ist um den Abschnitt „Sicherheitsanhebung einer Abhängigkeit mit gebündelter
nativer Bibliothek" ergänzt.

- **Rot vor grün 1:** `tests/test_image_codecs.py` — `pillow_heif.libheif_version()` als
  Zahlentupel ≥ `(1, 23, 7)`; Meldung nennt 0003 und ADR 0142. Fängt einen gemeinsamen Rückbau von
  pyproject und Lock, den der Lock-Wächter nicht sieht. Kein Test auf `pillow_heif.__version__`.
- **Rot vor grün 2:** HEIC mit EXIF, hinter dem Bildinhalt im EXIF-Element abgeschnitten. Unter
  1.8.1 `None`, unter 1.9.0 Vorschau und Pixelzahl; die drei EXIF-Extraktoren liefern `None`. Je
  ein Test in `test_exif.py` und `test_thumbnails.py`; der Erzeuger liegt unter `tests/support/`.
- **Nicht-Regression:** Grid-HEIC 1500×1000 mit `GRID_TILE_SIZE = 512` (per `monkeypatch`), links
  rot, rechts blau; Vorbedingung `b"grid"` im Inhalt; Maße, Seitenverhältnis 1,5, Randfarben.
- **Grenzfall:** HEIC mit abgeschnittenen Bilddaten → `generate_variants` gibt `None`, keine
  Cache-Datei.
- **Schon abgedeckt:** AK3/AK4/AK5 durch die bestehenden HEIC-, Scan- und JPEG/PNG-Tests.
- **Nicht getestet:** die libheif-Korrekturen selbst, die Ausnahmeklasse, Quelltext von
  `pyproject.toml`/`image_codecs.py` (Review).
- **Manueller Smoke vor dem PR:** echte iPhone-HEIC (Grid) mit Datum, Ort und Kamera in der App.

## Entscheidungen

- **Nachtrag zu ADR 0142 statt neuer ADR:** Die Auflage steht dort nur unter „Konsequenzen"; die
  Entscheidung selbst bleibt.
- **`pillow>=11.0` bleibt:** Pillow ≥ 13 kommt transitiv; eine zweite Untergrenze liefe
  auseinander.
- **`register_heif_opener()` ohne Argument:** Ein expliziter Wert ohne Grund sähe wie eine
  Zusicherung aus.
- **Versionstest auf libheif:** trägt die Zusicherung aus 0003, nicht ein Echo der Deklaration.
- `architect` konsultiert (Schritt 1).
- `ux-ui-designer` nicht konsultiert (Schritt 2): keine sichtbare Oberfläche, die Story ändert nur
  die Dekodierbibliothek hinter unveränderten Ansichten.
- `test-engineer` konsultiert (Schritt 3); 0002 ergänzt.
- `security-engineer` konsultiert (Schritt 3); Ersatztext für 0003 oben.

## Offene Fragen

Keine.

## Out of Scope

- Laufende Überwachung der Python-Abhängigkeiten auf neue Lücken (eigene Story bei Bedarf).
- Neue Bildformate oder geänderte Darstellung.
- EXIF großer, nicht von Kameras erzeugter HEICs außerhalb des 128-KiB-Fensters (Nebenbefund,
  unter beiden Versionen gleich).
