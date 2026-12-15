"""Gestaffelte Aufbewahrung der automatischen Sicherungen (Spec 0685, AK 6)."""

from __future__ import annotations

from datetime import date, timedelta

from photosort.sicherung.aufbewahrung import zu_behalten


def _folge(ende: date, tage: int, schritt: int = 1) -> list[date]:
    return [ende - timedelta(days=i * schritt) for i in range(tage)]


def test_empty_set_keeps_nothing() -> None:
    assert zu_behalten([]) == set()


def test_up_to_seven_days_are_all_kept() -> None:
    daten = _folge(date(2026, 12, 15), 7)
    assert zu_behalten(daten) == set(daten)


def test_eight_consecutive_days_drop_only_the_oldest_if_its_week_is_covered() -> None:
    # 2026-12-08 (Di) .. 2026-12-15 (Di): Wochen 50 und 51. Der aelteste Tag 12-08 liegt in Woche
    # 50, deren juengster Tag 12-13 (So) ohnehin unter den 7 neuesten ist.
    daten = _folge(date(2026, 12, 15), 8)
    assert zu_behalten(daten) == set(daten) - {date(2026, 12, 8)}


def test_thirty_five_consecutive_days_keep_seven_days_and_four_week_ends() -> None:
    heute = date(2026, 12, 15)  # Dienstag, ISO-Woche 51
    daten = _folge(heute, 35)
    erwartet = set(_folge(heute, 7)) | {
        date(2026, 12, 15),  # Woche 51 (laufende Woche zaehlt mit)
        date(2026, 12, 13),  # Woche 50
        date(2026, 12, 6),  # Woche 49
        date(2026, 11, 29),  # Woche 48
    }
    assert zu_behalten(daten) == erwartet


def test_week_53_spans_the_turn_of_the_year_as_one_week() -> None:
    # 2026-12-28 .. 2027-01-03 sind ISO 2026-W53. Mit dem Kalenderjahr als Schluessel zerfiele sie
    # in zwei Wochen, und 2026-12-31 bliebe als "neueste" einer eigenen Woche stehen.
    woche_53 = [date(2026, 12, 29), date(2026, 12, 31), date(2027, 1, 2)]
    woche_1 = [date(2027, 1, 4) + timedelta(days=i) for i in range(7)]
    assert zu_behalten(woche_53 + woche_1) == set(woche_1) | {date(2027, 1, 2)}


def test_week_53_is_not_the_newest_week_of_the_following_year() -> None:
    # Mit (Kalenderjahr, Woche) als Schluessel sortierte 2027-01-02 als "Woche 2027/53" vor jede
    # Woche des Jahres 2027 und bliebe stehen.
    daten = [date(2026, 12, 31), date(2027, 1, 2)] + [
        date(2027, 1, 10) + timedelta(weeks=w) for w in range(8)
    ]
    assert zu_behalten(daten) == {date(2027, 1, 10) + timedelta(weeks=w) for w in range(1, 8)}


def test_a_five_week_pause_keeps_the_four_newest_weeks_with_a_backup() -> None:
    heute = date(2026, 12, 15)
    neu = _folge(heute, 3)  # 13., 14., 15.
    alt_ende = heute - timedelta(weeks=6)
    alt = _folge(alt_ende, 28)
    behalten = zu_behalten(neu + alt)
    # 7 neueste gueltige: die drei neuen und die vier juengsten alten.
    assert set(neu) | set(_folge(alt_ende, 4)) <= behalten
    wochen = sorted({d.isocalendar()[:2] for d in neu + alt}, reverse=True)[:4]
    for woche in wochen:
        neueste_der_woche = max(d for d in neu + alt if d.isocalendar()[:2] == woche)
        assert neueste_der_woche in behalten
    assert len(behalten) >= 7


def test_gaps_keep_seven_backups_and_four_weeks_like_daily_operation() -> None:
    # "Nie weniger als im taeglichen Betrieb" heisst: dieselbe Zusage (7 Sicherungen, 4 Wochen)
    # ueber vorhandene Sicherungen statt Kalendertage - nicht dieselbe Dateizahl.
    heute = date(2026, 12, 15)
    for schritt in (1, 2, 3, 5, 9, 15):
        daten = _folge(heute, 60, schritt=schritt)
        behalten = zu_behalten(daten)
        assert set(sorted(daten, reverse=True)[:7]) <= behalten
        assert len({d.isocalendar()[:2] for d in behalten}) >= 4
        assert behalten <= set(daten)


def test_duplicate_dates_count_once() -> None:
    daten = _folge(date(2026, 12, 15), 7)
    assert zu_behalten(daten + daten) == set(daten)
