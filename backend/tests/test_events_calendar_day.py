"""Die Tagesableitung des Album-Entwurfs: `events.calendar_day`.

Der Tag ist das Datum von `events.started_at` - eine naive lokale Zeit. Dieselbe Zusage traegt im
Frontend `utils/timeOfDay.ts::dayKeyOf` (reines String-Slicing der ersten zehn Zeichen). Der
Grenzfall ist die Mitternacht: `23:59:59` gehoert noch zum Tag, `00:00:00` schon zum naechsten.
"""

from __future__ import annotations

from datetime import date, datetime

from photosort.events import calendar_day


def test_a_moment_before_midnight_stays_on_its_day() -> None:
    assert calendar_day(datetime(2026, 7, 20, 23, 59, 59, 999999)) == date(2026, 7, 20)


def test_midnight_belongs_to_the_next_day() -> None:
    assert calendar_day(datetime(2026, 7, 21, 0, 0, 0)) == date(2026, 7, 21)


def test_the_calendar_day_matches_the_frontend_string_slice() -> None:
    """Dieselbe Zeichenkette, die `dayKeyOf` aus der ISO-Form schneidet - eine Ableitung, zwei
    Aufrufer, nie zwei Regeln."""
    moment = datetime(2026, 7, 20, 10, 0, 0)

    assert calendar_day(moment).isoformat() == moment.isoformat()[:10]
