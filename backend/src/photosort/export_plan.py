"""Der Exportplan: der Zielpfad jedes Fotos, festgelegt VOR dem ersten Schreibzugriff.

REIN und DB-FREI: keine Session, keine Uhr, kein Zufall, kein `api/`-Import. Dieselbe Eingabe
liefert dieselbe geordnete Liste - der Worker committet sie, bevor er `MKCOL`/`COPY` ruft, damit
ein einzelnes gescheitertes Foto die Nummern der uebrigen nicht verschiebt.

DREI BESTEHENDE REGELN, keine vierte daneben: die Endauswahl kommt aus
`final_selection.included_photos`, der Tag eines Events aus `events.calendar_day`, und die
Event-Zugehoerigkeit aus `events.event_containing` (die Enthaltensein-Stufe, NICHT die Naeherung).

SICHERHEIT: Der Event-Teil ist der einzige fremd erzeugte Text im Zielpfad. Er passiert
ausschliesslich `slug`; ein Zielpfad enthaelt danach nur `[A-Za-z0-9_.-]` und genau ein `/`.

BEGLEITZEILEN: `companions_of` sieht nur den Fotopfad und die Namen DESSELBEN Elternordners -
ein fremder Ordner kann strukturell kein Partner sein. `plan_companions` bildet das Ziel aus dem
Foto-Zielpfad plus dem gematchten Rest der Quelle; der Listing-Name fliesst nie als Ganzes ein.
Bei Verletzung stuende eine fremde Datei unter einem Album-Namen.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from photosort.events import EventSpan, calendar_day, event_containing
from photosort.opencloud.client import IMAGE_EXTENSIONS

# Die RAW-Endungen des Partnermodus - eine GESCHLOSSENE Menge, unabhaengig von
# `IMAGE_EXTENSIONS` (Disjunktheit haelt ein Test fest). Verglichen wird ausschliesslich
# ASCII-kleingeschrieben; der Name aus dem Listing behaelt seine Schreibweise im Zielrest.
RAW_EXTENSIONS = {".cr2", ".cr3", ".nef", ".arw", ".raf", ".orf", ".rw2", ".dng"}

# Die Art einer Begleitzeile. `photo` kommt hier nicht vor: eine Begleitzeile ist immer `raw`
# oder `sidecar`.
CompanionKind = Literal["raw", "sidecar"]

# Obergrenze des Event-Teils nach dem Slug. ASCII heisst Zeichen = Byte; zusammen mit Tag,
# Nummer und Endung bleibt jeder Zielname unter der 255-Byte-Grenze eines WebDAV-Segments.
EVENT_NAME_PART_MAX_LENGTH = 200

# Ein Suffix ausserhalb `IMAGE_EXTENSIONS` stammt nicht aus dem Bildbestand des Scans. Die Zeile
# bleibt mit diesem festen Satz im Schnappschuss und wird nie als Ziel geschrieben.
UNSUPPORTED_EXTENSION_ERROR = "Die Quelldatei hat eine nicht unterstuetzte Bildendung."

# Umlaute werden ausgeschrieben, nicht zerlegt: NFKD allein machte aus `ü` ein `u`, und `ß` hat
# keine Zerlegung. Die feste Tabelle deckt Buchstaben ab, die NFKD ebenfalls nicht aufloest.
_SPECIAL_LETTERS = str.maketrans(
    {
        "ä": "ae",
        "ö": "oe",
        "ü": "ue",
        "ß": "ss",
        "Ä": "AE",
        "Ö": "OE",
        "Ü": "UE",
        "ẞ": "SS",
        "đ": "d",
        "Đ": "D",
        "ł": "l",
        "Ł": "L",
        "ø": "o",
        "Ø": "O",
        "ħ": "h",
        "Ħ": "H",
        "æ": "ae",
        "Æ": "AE",
        "œ": "oe",
        "Œ": "OE",
    }
)

# ASCII-Kleinschreibung: `str.lower()` bildet auch ausserhalb von ASCII ab (`İ`), die Endung
# stammt aber aus einem Fremdwert und soll genau die geschlossene Menge treffen.
_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")

_NOT_SAFE = re.compile(r"[^A-Za-z0-9]+")


@dataclass(frozen=True)
class ExportEntry:
    """Ein Foto der Endauswahl, wie `final_selection.included_photos` es liefert."""

    photo_id: int
    relative_path: str
    taken_at: datetime
    ranked_event_id: int | None


@dataclass(frozen=True)
class EventFacts:
    """Die sechs Spalten eines Events, die der Plan braucht - mehr liest der Worker nicht."""

    event_id: int
    started_at: datetime
    ended_at: datetime
    place_kind: str | None
    landmark_name: str | None
    place_name: str | None


@dataclass(frozen=True)
class PlannedPhoto:
    """Eine geplante Zeile: Zieltag, Zielpfad und - bei unbrauchbarer Endung - der feste Satz.

    `destination_path` ist bei `error is not None` der eingefrorene Quellpfad: die Zeile bleibt
    nachvollziehbar, wird aber nie als `Destination` verwendet.
    """

    photo_id: int
    relative_path: str
    day: date
    destination_path: str
    error: str | None = None


@dataclass(frozen=True)
class Companion:
    """Ein Treffer im Elternordner: Art und NAME aus dem Listing, unveraendert.

    Der Name wird nie als Ganzes zum Zielbaustein - `plan_companions` nimmt nur den gematchten
    Rest hinter dem Stamm."""

    kind: CompanionKind
    name: str


@dataclass(frozen=True)
class PlannedCompanion:
    """Eine geplante Begleitzeile: Quelle aus dem Listing, Ziel unter dem Namen ihres Fotos."""

    photo_id: int
    kind: CompanionKind
    relative_path: str
    destination_path: str


def slug(value: str) -> str:
    """Ein fremder Name auf `[A-Za-z0-9-]` - die EINZIGE Uebergangsstelle in den Zielpfad.

    Reihenfolge: NFC (eine zerlegt gelieferte Schreibweise trifft die Umlautregel) -> ä/ö/ü/ß
    ausgeschrieben -> feste Tabelle -> NFKD ohne kombinierende Zeichen -> jede Folge ausserhalb
    `[A-Za-z0-9]` wird EIN Bindestrich -> Randstriche entfallen. Leer heisst "kein Event-Teil".

    Homoglyphen bleiben unschaedlich: NFC/NFKD bilden nie ueber Alphabete hinweg ab, kyrillisch
    `а` wird `-`. Emoji und fremde Schrift hinterlassen nichts.
    """
    transliterated = unicodedata.normalize("NFC", value).translate(_SPECIAL_LETTERS)
    decomposed = unicodedata.normalize("NFKD", transliterated)
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _NOT_SAFE.sub("-", plain).strip("-")


def event_name_part(facts: EventFacts | None) -> str:
    """Der Event-Teil eines Zielnamens oder `""`.

    Dieselbe Teilwahl wie `timeOfDay.ts::eventPlaceName`: `landmark_name` nur bei
    `place_kind='landmark'`, danach `place_name`; leere Teile entfallen, vorhandene werden mit `-`
    verbunden. Der verbundene Teil wird bei `EVENT_NAME_PART_MAX_LENGTH` gekappt, ein Bindestrich
    am neuen Ende entfaellt.
    """
    if facts is None:
        return ""
    parts: list[str] = []
    if facts.place_kind == "landmark":
        parts.append(slug(facts.landmark_name or ""))
    parts.append(slug(facts.place_name or ""))
    joined = "-".join(part for part in parts if part)
    return joined[:EVENT_NAME_PART_MAX_LENGTH].rstrip("-")


def number_width(photo_count: int) -> int:
    """Stellen der laufenden Nummer: mindestens drei, sonst so viele wie die Anzahl."""
    return max(3, len(str(photo_count)))


def _extension(relative_path: str) -> str | None:
    """Die Endung der Quelle, ASCII-kleingeschrieben - `None` ausserhalb `IMAGE_EXTENSIONS`."""
    parts = _name_parts(relative_path.rsplit("/", 1)[-1])
    if parts is None:
        return None
    extension = parts[1]
    return extension if extension in IMAGE_EXTENSIONS else None


def _name_parts(name: str) -> tuple[str, str] | None:
    """`(Stamm, ".endung")` eines Dateinamens oder `None` ohne Stamm und Endung.

    Der Stamm ist der Name ohne die LETZTE Endung, zeichengenau. Die Endung wird nur fuer den
    Vergleich ASCII-kleingeschrieben; die Schreibweise der Quelle bleibt erhalten."""
    stem, dot, suffix = name.rpartition(".")
    if not stem or not dot or not suffix:
        return None
    return stem, f".{suffix.translate(_ASCII_LOWER)}"


def companions_of(photo_relative_path: str, folder_file_names: Iterable[str]) -> list[Companion]:
    """Die Begleitdateien EINES Fotos aus den Namen seines Elternordners.

    Drei Restformen hinter dem zeichengenauen Stamm: `.<R>` mit `R` aus `RAW_EXTENSIONS` ist ein
    RAW-Partner; `.<R>.xmp` ist eine Bearbeitungsdatei nur bei exakt gefundenem `<Stamm>.<R>`;
    `.xmp` nur bei mindestens einem RAW-Partner. Die Endungen werden - wie die RAW-Endungen - nur
    ASCII-kleingeschrieben verglichen; Stamm und `R` bleiben zeichengenau. Rueckgabe: RAW nach
    Name, dann Sidecars nach Name. Eine Fotoendung ausserhalb `IMAGE_EXTENSIONS` liefert nichts,
    weil solche Zeilen gar nicht kopiert werden."""
    parts = _name_parts(photo_relative_path.rsplit("/", 1)[-1])
    if parts is None or parts[1] not in IMAGE_EXTENSIONS:
        return []
    stem = parts[0]
    prefix = f"{stem}."
    names = list(folder_file_names)

    raws: list[tuple[str, str]] = []
    for candidate in names:
        if not candidate.startswith(prefix):
            continue
        raw_suffix = candidate[len(stem) + 1 :]
        if (
            raw_suffix.isascii()
            and "." not in raw_suffix
            and f".{raw_suffix.translate(_ASCII_LOWER)}" in RAW_EXTENSIONS
        ):
            raws.append((candidate, raw_suffix))
    raws.sort()

    raw_spellings = {raw_suffix for _name, raw_suffix in raws}
    sidecars: list[str] = []
    for candidate in names:
        if not candidate.startswith(prefix):
            continue
        rest = candidate[len(stem) :]
        lowered = rest.translate(_ASCII_LOWER)
        if not lowered.endswith(".xmp"):
            continue
        raw_part = rest[1:-4]
        if raw_part == "" and lowered == ".xmp":
            if raws:
                sidecars.append(candidate)
        elif raw_part in raw_spellings:
            sidecars.append(candidate)
    sidecars.sort()

    return [Companion(kind="raw", name=name) for name, _raw_suffix in raws] + [
        Companion(kind="sidecar", name=name) for name in sidecars
    ]


def parent_folder(relative_path: str) -> str:
    """Der Elternordner eines Quellpfads, `""` fuer die Wurzel."""
    parent, separator, _name = relative_path.rpartition("/")
    return parent if separator else ""


def plan_companions(
    photos: Iterable[PlannedPhoto],
    folder_file_names: Mapping[str, Iterable[str]],
) -> list[PlannedCompanion]:
    """Alle Begleitzeilen in Planreihenfolge - je Foto zuerst RAW, dann Bearbeitungsdateien.

    Eine Zeile mit geplantem Fehler bekommt keine Begleitdatei. Das Ziel ist
    `<Zielpfad des Fotos ohne Endung><Rest der Quelle>`; aus dem Listing fliesst nur der gematchte
    Rest ein, nie der Name als Ganzes. `folder_file_names` ist der Inhalt des Elternordners, wie
    `export_source.list_parent_folders` ihn liefert."""
    planned: list[PlannedCompanion] = []
    for photo in photos:
        if photo.error is not None:
            continue
        parent = parent_folder(photo.relative_path)
        name = photo.relative_path.rsplit("/", 1)[-1]
        matches = companions_of(photo.relative_path, folder_file_names.get(parent, ()))
        if not matches:
            continue
        stem = name.rsplit(".", 1)[0]
        destination_base = photo.destination_path.rsplit(".", 1)[0]
        relative_prefix = f"{parent}/" if parent else ""
        for match in matches:
            planned.append(
                PlannedCompanion(
                    photo_id=photo.photo_id,
                    kind=match.kind,
                    relative_path=f"{relative_prefix}{match.name}",
                    destination_path=f"{destination_base}{match.name[len(stem) :]}",
                )
            )
    return planned


def plan_export(
    photos: Iterable[ExportEntry],
    spans: Iterable[EventSpan],
    event_facts: Iterable[EventFacts],
) -> list[PlannedPhoto]:
    """Der Zielplan aller Fotos, in Kopierreihenfolge: Tag aufsteigend, Nummer aufsteigend.

    Der Tag eines Fotos ist der Kalendertag seines Events (Rangzeile zuerst, sonst die Spanne,
    die seine Aufnahmezeit enthaelt), sonst `taken_at.date()`. Sortiert wird je Tag nach
    `(taken_at, relative_path)` - `photo_id` entscheidet nie, und die Eingabereihenfolge wirkt
    sich nicht aus. Die Nummer zaehlt je Tag ab 1 ueber Eventwechsel hinweg; ihre Breite gilt fuer
    den ganzen Tag.

    KEIN Naeherungsrueckfall: Eine Zeit ausserhalb jeder Spanne ohne Rangzeile bekommt keinen
    Event-Teil und den Tag ihrer Aufnahme.
    """
    span_list = list(spans)
    facts_by_id = {facts.event_id: facts for facts in event_facts}

    per_day: dict[date, list[tuple[ExportEntry, EventFacts | None]]] = {}
    for photo in photos:
        event_id = photo.ranked_event_id
        if event_id is None:
            event_id = event_containing(span_list, photo.taken_at)
        facts = facts_by_id.get(event_id) if event_id is not None else None
        day = calendar_day(facts.started_at) if facts is not None else photo.taken_at.date()
        per_day.setdefault(day, []).append((photo, facts))

    plan: list[PlannedPhoto] = []
    for day in sorted(per_day):
        entries = sorted(per_day[day], key=lambda item: (item[0].taken_at, item[0].relative_path))
        width = number_width(len(entries))
        for position, (photo, facts) in enumerate(entries, start=1):
            extension = _extension(photo.relative_path)
            if extension is None:
                plan.append(
                    PlannedPhoto(
                        photo_id=photo.photo_id,
                        relative_path=photo.relative_path,
                        day=day,
                        destination_path=photo.relative_path,
                        error=UNSUPPORTED_EXTENSION_ERROR,
                    )
                )
                continue
            stem = f"{day.isoformat()}_{position:0{width}d}"
            part = event_name_part(facts)
            name = f"{stem}_{part}" if part else stem
            plan.append(
                PlannedPhoto(
                    photo_id=photo.photo_id,
                    relative_path=photo.relative_path,
                    day=day,
                    destination_path=f"{day.isoformat()}/{name}{extension}",
                )
            )
    return plan
