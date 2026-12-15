"""Zustand und Statusbericht der automatischen Sicherung (Spec 0685, AK 7 und AK 9)."""

from __future__ import annotations

import json
import os
import stat
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from photosort.sicherung import zustand
from photosort.sicherung.zustand import Lauf, Zustand

BERLIN = ZoneInfo("Europe/Berlin")
BEGINN = datetime(2026, 12, 15, 3, 0, 5, tzinfo=BERLIN)
ENDE = datetime(2026, 12, 15, 3, 1, 40, tzinfo=BERLIN)


def test_missing_state_file_is_an_empty_state(tmp_path: Path) -> None:
    assert zustand.laden(tmp_path / "zustand.json") == Zustand()


@pytest.mark.parametrize(
    "inhalt",
    [
        "{kaputt",
        "[]",
        '{"lauf": {"beginn": "gestern", "ergebnis": "gueltig"}}',
        '{"lauf": {"beginn": "2026-12-15T03:00:00+01:00", "ergebnis": "erfunden"}}',
        '{"lauf": {"beginn": "2026-12-15T03:00:00+01:00", "ergebnis": "fehlgeschlagen",'
        ' "schritt": "dump", "grund": "password=geheim"}}',
        '{"fehlversuche": {"tag": "2026-12-15", "anzahl": "drei"}}',
    ],
)
def test_unreadable_state_raises(tmp_path: Path, inhalt: str) -> None:
    pfad = tmp_path / "zustand.json"
    pfad.write_text(inhalt)
    with pytest.raises(zustand.ZustandUnlesbar):
        zustand.laden(pfad)


def test_round_trip_and_private_file_mode(tmp_path: Path) -> None:
    pfad = tmp_path / "zustand.json"
    stand = Zustand(
        lauf=Lauf(
            beginn=BEGINN,
            ende=ENDE,
            ergebnis="fehlgeschlagen",
            schritt="dump",
            grund="werkzeug",
            exit_code=1,
        ),
    ).mit_fehlversuch(BEGINN)
    alte_umask = os.umask(0o022)
    try:
        zustand.speichern(pfad, stand)
    finally:
        os.umask(alte_umask)
    assert zustand.laden(pfad) == stand
    assert stat.S_IMODE(pfad.stat().st_mode) == 0o600
    assert sorted(p.name for p in tmp_path.iterdir()) == ["zustand.json"]


def test_writing_is_atomic(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pfad = tmp_path / "zustand.json"
    alt = Zustand(lauf=Lauf(beginn=BEGINN, ende=ENDE, ergebnis="gueltig"))
    zustand.speichern(pfad, alt)
    vorher = pfad.read_bytes()

    def scheitert(quelle: str | Path, ziel: str | Path) -> None:
        raise OSError("platte voll")

    monkeypatch.setattr(os, "replace", scheitert)
    with pytest.raises(OSError):
        zustand.speichern(pfad, Zustand(lauf=Lauf(beginn=ENDE, ergebnis="laeuft")))
    assert pfad.read_bytes() == vorher


@pytest.mark.parametrize(
    ("feld", "wert"),
    [("schritt", "SELECT * FROM users"), ("grund", "Projekt Sommerurlaub"), ("ergebnis", "ok")],
)
def test_step_reason_and_result_come_from_a_closed_set(feld: str, wert: str) -> None:
    werte: dict[str, object] = {"beginn": BEGINN, "ergebnis": "fehlgeschlagen"}
    werte[feld] = wert
    with pytest.raises(ValueError):
        Lauf(**werte)  # type: ignore[arg-type]


def test_failures_are_counted_per_local_day() -> None:
    stand = Zustand().mit_fehlversuch(BEGINN).mit_fehlversuch(ENDE)
    assert stand.fehlversuche_am(date(2026, 12, 15)) == 2
    assert stand.fehlversuche_am(date(2026, 12, 16)) == 0
    morgen = datetime(2026, 12, 16, 3, 0, tzinfo=BERLIN)
    stand = stand.mit_fehlversuch(morgen)
    assert stand.fehlversuche_am(date(2026, 12, 16)) == 1
    assert stand.letzter_fehlversuch == morgen


def test_interrupted_run_becomes_failed_and_counts_as_attempt() -> None:
    stand = Zustand(lauf=Lauf(beginn=BEGINN, ergebnis="laeuft", schritt="dump"))
    jetzt = datetime(2026, 12, 15, 9, 0, tzinfo=BERLIN)
    abgebrochen = zustand.abgebrochen(stand, jetzt)
    assert abgebrochen.lauf == Lauf(
        beginn=BEGINN, ende=jetzt, ergebnis="fehlgeschlagen", schritt="dump", grund="abgebrochen"
    )
    assert abgebrochen.fehlversuche_am(date(2026, 12, 15)) == 1


def test_finished_run_is_not_marked_interrupted() -> None:
    stand = Zustand(lauf=Lauf(beginn=BEGINN, ende=ENDE, ergebnis="gueltig"))
    assert zustand.abgebrochen(stand, ENDE) == stand


def _sicherungen(tmp_path: Path) -> dict[date, Path]:
    ergebnis = {}
    for tag, zeit in ((date(2026, 12, 13), 1_797_127_200), (date(2026, 12, 15), 1_797_300_100)):
        pfad = tmp_path / f"photosort-{tag.isoformat()}.dump"
        pfad.write_bytes(b"x")
        os.utime(pfad, (zeit, zeit))
        ergebnis[tag] = pfad
    return ergebnis


def test_report_names_newest_backup_with_its_mtime_count_oldest_and_next(tmp_path: Path) -> None:
    stand = Zustand(lauf=Lauf(beginn=BEGINN, ende=ENDE, ergebnis="gueltig"))
    naechster = datetime(2026, 12, 16, 3, 0, tzinfo=BERLIN)
    text = zustand.bericht(stand, _sicherungen(tmp_path), naechster, BERLIN)
    zeilen = text.splitlines()
    # 1_797_300_100 = 2026-12-15 02:01:40 UTC = 03:01:40 MEZ
    assert zeilen[0] == (
        "Jüngste gültige Sicherung: photosort-2026-12-15.dump (entstanden 2026-12-15 03:01:40 CET)"
    )
    assert zeilen[1].startswith("Letzter Lauf: gültig")
    assert zeilen[2] == "Aufbewahrt: 2 Sicherungen, älteste photosort-2026-12-13.dump"
    assert zeilen[3] == "Nächster Versuch: 2026-12-16 03:00 CET"


def test_report_names_failed_step_and_exit_code(tmp_path: Path) -> None:
    stand = Zustand(
        lauf=Lauf(
            beginn=BEGINN,
            ende=ENDE,
            ergebnis="fehlgeschlagen",
            schritt="probe_einspielen",
            grund="werkzeug",
            exit_code=1,
        )
    )
    text = zustand.bericht(stand, {}, None, BERLIN)
    assert "Jüngste gültige Sicherung: keine" in text
    assert "Letzter Lauf: fehlgeschlagen im Schritt probe_einspielen" in text
    assert "Exit 1" in text


def test_report_without_any_run(tmp_path: Path) -> None:
    text = zustand.bericht(Zustand(), {}, None, BERLIN)
    assert "Letzter Lauf: noch keiner" in text


def test_state_file_holds_only_the_closed_fields(tmp_path: Path) -> None:
    pfad = tmp_path / "zustand.json"
    stand = Zustand(
        lauf=Lauf(
            beginn=BEGINN,
            ende=ENDE,
            ergebnis="fehlgeschlagen",
            schritt="vergleich",
            grund="abweichung",
        )
    ).mit_fehlversuch(ENDE)
    zustand.speichern(pfad, stand)
    daten = json.loads(pfad.read_text())
    assert set(daten) == {"lauf", "fehlversuche"}
    assert set(daten["lauf"]) == {"beginn", "ende", "ergebnis", "schritt", "grund", "exit_code"}
    assert set(daten["fehlversuche"]) == {"tag", "anzahl", "letzter"}
