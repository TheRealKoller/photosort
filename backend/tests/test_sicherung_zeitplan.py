"""Takt der automatischen Sicherung in Ortszeit (Spec 0685, AK 1)."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from photosort.sicherung.zeitplan import (
    MAX_FEHLVERSUCHE,
    MAX_SCHLAF,
    heute,
    ist_faellig,
    naechster_lauf,
    schlafdauer,
)

BERLIN = ZoneInfo("Europe/Berlin")
DREI = time(3, 0)


def _ort(jahr: int, monat: int, tag: int, stunde: int = 0, minute: int = 0) -> datetime:
    return datetime(jahr, monat, tag, stunde, minute, tzinfo=BERLIN)


def _simuliere(start: datetime, ende: datetime, uhrzeit: time) -> Counter[date]:
    """Die Dienstschleife mit fehlerfreien Laeufen: Schlafen nach `schlafdauer`, sonst Lauf."""
    laeufe: Counter[date] = Counter()
    jetzt = start.astimezone(UTC)
    while jetzt < ende:
        ort = jetzt.astimezone(BERLIN)
        tag = heute(ort)
        naechster = naechster_lauf(ort, uhrzeit, tag in laeufe, 0, None)
        if ist_faellig(ort, naechster):
            laeufe[tag] += 1
            jetzt += timedelta(minutes=2)
            continue
        dauer = schlafdauer(ort, naechster)
        assert 0 < dauer <= MAX_SCHLAF.total_seconds()
        jetzt += timedelta(seconds=dauer)
    return laeufe


@pytest.mark.parametrize("uhrzeit", [DREI, time(2, 30), time(0, 0), time(23, 59)])
def test_every_day_of_two_years_gets_exactly_one_run_on_its_local_date(uhrzeit: time) -> None:
    start = _ort(2026, 1, 1)
    ende = _ort(2028, 1, 1).astimezone(UTC)
    laeufe = _simuliere(start, ende, uhrzeit)
    alle_tage = {date(2026, 1, 1) + timedelta(days=i) for i in range(730)}
    assert set(laeufe) == alle_tage
    assert set(laeufe.values()) == {1}


def test_runs_happen_at_the_configured_local_time() -> None:
    naechster = naechster_lauf(_ort(2026, 7, 1, 1, 0), DREI, False, 0, None)
    assert naechster is not None
    assert naechster.astimezone(BERLIN).time() == DREI
    assert naechster.astimezone(BERLIN).date() == date(2026, 7, 1)


def test_time_in_the_skipped_hour_still_runs_that_day() -> None:
    # 2027-03-28: 02:00 -> 03:00 MESZ, 02:30 gibt es nicht.
    vorher = _ort(2027, 3, 28, 1, 0)
    naechster = naechster_lauf(vorher, time(2, 30), False, 0, None)
    assert naechster is not None
    assert heute(naechster.astimezone(BERLIN)) == date(2027, 3, 28)
    spaeter = (vorher.astimezone(UTC) + timedelta(hours=2)).astimezone(BERLIN)
    assert ist_faellig(spaeter, naechster_lauf(spaeter, time(2, 30), False, 0, None))


def test_time_in_the_doubled_hour_runs_once() -> None:
    start = _ort(2027, 10, 30, 12, 0)
    ende = _ort(2027, 11, 1, 12, 0).astimezone(UTC)
    laeufe = _simuliere(start, ende, time(2, 30))
    assert laeufe[date(2027, 10, 31)] == 1


def test_catches_up_when_started_after_the_time() -> None:
    jetzt = _ort(2026, 12, 15, 10, 0)
    assert ist_faellig(jetzt, naechster_lauf(jetzt, DREI, False, 0, None))


def test_waits_until_the_time_when_started_before_it() -> None:
    jetzt = _ort(2026, 12, 15, 1, 0)
    naechster = naechster_lauf(jetzt, DREI, False, 0, None)
    assert not ist_faellig(jetzt, naechster)
    assert schlafdauer(jetzt, naechster) == MAX_SCHLAF.total_seconds()


def test_valid_backup_today_means_no_run() -> None:
    jetzt = _ort(2026, 12, 15, 10, 0)
    assert naechster_lauf(jetzt, DREI, True, 0, None) is None


def test_after_a_failure_the_next_attempt_is_sixty_minutes_later() -> None:
    fehlschlag = _ort(2026, 12, 15, 3, 5)
    jetzt = _ort(2026, 12, 15, 3, 30)
    naechster = naechster_lauf(jetzt, DREI, False, 1, fehlschlag)
    assert naechster == _ort(2026, 12, 15, 4, 5)
    assert not ist_faellig(jetzt, naechster)
    assert ist_faellig(_ort(2026, 12, 15, 4, 5), naechster)


def test_after_the_third_failure_nothing_more_that_day() -> None:
    jetzt = _ort(2026, 12, 15, 9, 0)
    assert MAX_FEHLVERSUCHE == 3
    assert naechster_lauf(jetzt, DREI, False, 3, _ort(2026, 12, 15, 5, 0)) is None


def test_the_next_day_is_due_again_after_three_failures() -> None:
    jetzt = _ort(2026, 12, 16, 3, 0)
    # Die Zaehlung beginnt um Mitternacht neu: der Aufrufer reicht 0 Fehlversuche fuer heute.
    assert ist_faellig(jetzt, naechster_lauf(jetzt, DREI, False, 0, _ort(2026, 12, 15, 5, 0)))


def test_retry_spacing_holds_across_midnight() -> None:
    fehlschlag = _ort(2026, 12, 15, 23, 30)
    jetzt = _ort(2026, 12, 16, 0, 5)
    naechster = naechster_lauf(jetzt, time(0, 0), False, 0, fehlschlag)
    assert naechster == _ort(2026, 12, 16, 0, 30)
    assert not ist_faellig(jetzt, naechster)


def test_sleep_is_at_most_five_minutes() -> None:
    jetzt = _ort(2026, 12, 15, 10, 0)
    assert schlafdauer(jetzt, None) == MAX_SCHLAF.total_seconds() == 300
    assert schlafdauer(jetzt, _ort(2026, 12, 16, 3, 0)) == 300
    assert schlafdauer(jetzt, _ort(2026, 12, 15, 10, 2)) == 120


def test_today_is_the_local_date_not_the_utc_date() -> None:
    # 00:30 Ortszeit ist noch 23:30 UTC des Vortags; Dateiname und "heute" folgen dem Ortsdatum.
    jetzt = _ort(2026, 12, 16, 0, 30)
    assert jetzt.astimezone(UTC).date() == date(2026, 12, 15)
    assert heute(jetzt) == date(2026, 12, 16)
