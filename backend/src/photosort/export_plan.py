"""Der Exportplan: der Zielpfad jedes Fotos, festgelegt VOR dem ersten Schreibzugriff.

REIN und DB-FREI: keine Session, keine Uhr, kein Zufall, kein `api/`-Import. Dieselbe Eingabe
liefert dieselbe geordnete Liste - der Worker committet sie, bevor er `MKCOL`/`COPY` ruft, damit
ein einzelnes gescheitertes Foto die Nummern der uebrigen nicht verschiebt.

DREI BESTEHENDE REGELN, keine vierte daneben: die Endauswahl kommt aus
`final_selection.included_photos`, der Tag eines Events aus `events.calendar_day`, und die
Event-Zugehoerigkeit aus `events.event_containing` (die Enthaltensein-Stufe, NICHT die Naeherung).

SICHERHEIT: Der Event-Teil ist der einzige fremd erzeugte Text im Zielpfad. Er passiert
ausschliesslich `slug`; ein Zielpfad enthaelt danach nur `[A-Za-z0-9_.-]` und genau ein `/`.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime

from photosort.events import EventSpan, calendar_day, event_containing
from photosort.opencloud.client import IMAGE_EXTENSIONS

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
    name = relative_path.rsplit("/", 1)[-1]
    stem, dot, suffix = name.rpartition(".")
    if not stem or not dot or not suffix:
        return None
    extension = f".{suffix.translate(_ASCII_LOWER)}"
    return extension if extension in IMAGE_EXTENSIONS else None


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
