"""Einstieg `python3 -m photosort.sicherung` (dienst/status) und Importwaechter (Spec 0685)."""

from __future__ import annotations

import ast
import fcntl
import os
import stat
import sys
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from photosort.sicherung import __main__ as einstieg
from photosort.sicherung import ablage, zustand
from photosort.sicherung.zustand import Lauf, Zustand
from tests.import_closure import SRC_DIR, package_files
from tests.support.sicherung import MARKER, FakeDatenbank

BERLIN = ZoneInfo("Europe/Berlin")
UMGEBUNG = {"PGDATABASE": "photosort", "SICHERUNG_UHRZEIT": "03:00", "TZ": "Europe/Berlin"}


class _Stopp(Exception):
    pass


@pytest.fixture
def wurzel(tmp_path: Path) -> Path:
    pfad = tmp_path / "sicherungen"
    pfad.mkdir(mode=0o755)
    return pfad


@pytest.fixture
def umask_zurueck() -> object:
    alte = os.umask(0o022)
    os.umask(alte)
    yield
    os.umask(alte)


def test_defaults_with_empty_environment() -> None:
    konf = einstieg.konfiguration({})
    assert konf.uhrzeit == time(3, 0)
    assert konf.zone == ZoneInfo("Europe/Berlin")
    assert einstieg.WURZEL == Path("/sicherungen")


@pytest.mark.parametrize("uhrzeit", ["24:00", "3:00", "03:60", "", "03:00:00", " 03:00"])
def test_invalid_time_ends_the_service_with_exit_2(
    uhrzeit: str, wurzel: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    umgebung = {**UMGEBUNG, "SICHERUNG_UHRZEIT": uhrzeit}
    assert einstieg.main(["dienst"], umgebung, wurzel=wurzel) == 2
    assert "SICHERUNG_UHRZEIT" in capsys.readouterr().err
    assert list(wurzel.iterdir()) == []


@pytest.mark.parametrize("datenbank", ["photosort_autopruefung", "photosort_pruefung"])
def test_service_refuses_to_back_up_a_probe_database(datenbank: str, wurzel: Path) -> None:
    umgebung = {**UMGEBUNG, "PGDATABASE": datenbank}
    assert einstieg.main(["dienst"], umgebung, wurzel=wurzel) == 2
    assert list(wurzel.iterdir()) == []


def test_unknown_time_zone_ends_with_exit_2(wurzel: Path) -> None:
    assert einstieg.main(["dienst"], {**UMGEBUNG, "TZ": "Mond/Krater"}, wurzel=wurzel) == 2


def test_unknown_command_ends_with_exit_2(wurzel: Path) -> None:
    assert einstieg.main(["sichern"], UMGEBUNG, wurzel=wurzel) == 2


def test_service_catches_up_with_private_modes_and_then_sleeps(
    wurzel: Path, umask_zurueck: object
) -> None:
    schlaf: list[float] = []

    def schlafen(sekunden: float) -> None:
        schlaf.append(sekunden)
        raise _Stopp

    db = FakeDatenbank()
    with pytest.raises(_Stopp):
        einstieg.main(
            ["dienst"],
            UMGEBUNG,
            wurzel=wurzel,
            uhr=lambda: datetime(2026, 12, 15, 10, 0, tzinfo=BERLIN),
            schlafen=schlafen,
            datenbank=db,
        )
    assert db.namen().count("dump") == 1
    assert schlaf == [300]
    assert stat.S_IMODE(wurzel.stat().st_mode) == 0o700
    assert set(ablage.gueltige(wurzel)) == {date(2026, 12, 15)}
    for name in ("photosort-2026-12-15.dump", "photosort-2026-12-15.bestand.txt", "zustand.json"):
        assert stat.S_IMODE((wurzel / name).stat().st_mode) == 0o600


def test_service_sleeps_when_another_run_holds_the_lock(
    wurzel: Path, umask_zurueck: object
) -> None:
    schlaf: list[float] = []

    def schlafen(sekunden: float) -> None:
        schlaf.append(sekunden)
        raise _Stopp

    db = FakeDatenbank()
    fd = os.open(wurzel / ".lauf.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        with pytest.raises(_Stopp):
            einstieg.main(
                ["dienst"],
                UMGEBUNG,
                wurzel=wurzel,
                uhr=lambda: datetime(2026, 12, 15, 10, 0, tzinfo=BERLIN),
                schlafen=schlafen,
                datenbank=db,
                log=lambda _: None,
            )
    finally:
        os.close(fd)
    assert db.aufrufe == []
    assert schlaf == [300]


def test_service_start_marks_an_interrupted_run(wurzel: Path, umask_zurueck: object) -> None:
    beginn = datetime(2026, 12, 15, 0, 30, tzinfo=BERLIN)
    zustand.speichern(
        wurzel / "zustand.json",
        Zustand(lauf=Lauf(beginn=beginn, ergebnis="laeuft", schritt="dump")),
    )

    def schlafen(sekunden: float) -> None:
        raise _Stopp

    db = FakeDatenbank()
    with pytest.raises(_Stopp):
        einstieg.main(
            ["dienst"],
            UMGEBUNG,
            wurzel=wurzel,
            uhr=lambda: datetime(2026, 12, 15, 1, 0, tzinfo=BERLIN),
            schlafen=schlafen,
            datenbank=db,
        )
    assert db.aufrufe == []
    stand = zustand.laden(wurzel / "zustand.json")
    assert stand.lauf is not None
    assert (stand.lauf.ergebnis, stand.lauf.grund) == ("fehlgeschlagen", "abgebrochen")
    assert stand.fehlversuche_am(date(2026, 12, 15)) == 1


def _status(wurzel: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    code = einstieg.main(
        ["status"], UMGEBUNG, wurzel=wurzel, uhr=lambda: datetime(2026, 12, 15, 10, tzinfo=BERLIN)
    )
    return code, capsys.readouterr().out


def test_status_without_state_file_is_0(wurzel: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, ausgabe = _status(wurzel, capsys)
    assert code == 0
    assert "Letzter Lauf: noch keiner" in ausgabe


def test_status_after_valid_run_names_the_pair_and_is_0(
    wurzel: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from photosort.sicherung import lauf

    lauf.lauf(
        wurzel,
        FakeDatenbank(),
        lambda: datetime(2026, 12, 15, 3, tzinfo=BERLIN),
        log=lambda _: None,
    )
    code, ausgabe = _status(wurzel, capsys)
    assert code == 0
    assert ausgabe.startswith("Jüngste gültige Sicherung: photosort-2026-12-15.dump (entstanden ")
    assert "Nächster Versuch: 2026-12-16 03:00 CET" in ausgabe
    assert MARKER not in ausgabe


def test_status_after_failed_run_names_the_step_and_is_1(
    wurzel: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from photosort.sicherung import lauf

    lauf.lauf(
        wurzel,
        FakeDatenbank(fehler_bei="bestand_probe"),
        lambda: datetime(2026, 12, 15, 3, tzinfo=BERLIN),
        log=lambda _: None,
    )
    code, ausgabe = _status(wurzel, capsys)
    assert code == 1
    assert "fehlgeschlagen im Schritt bestand_probe" in ausgabe
    assert MARKER not in ausgabe


def test_status_with_unreadable_state_is_1(
    wurzel: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (wurzel / "zustand.json").write_text("{kaputt")
    code, ausgabe = _status(wurzel, capsys)
    assert code == 1
    assert "Zustandsdatei unlesbar" in ausgabe


def test_status_shows_an_orphaned_running_state_as_failed(
    wurzel: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    beginn = datetime(2026, 12, 15, 3, tzinfo=BERLIN)
    zustand.speichern(
        wurzel / "zustand.json",
        Zustand(lauf=Lauf(beginn=beginn, ergebnis="laeuft", schritt="dump")),
    )
    code, ausgabe = _status(wurzel, capsys)
    assert code == 1
    assert "läuft" not in ausgabe
    assert "fehlgeschlagen im Schritt dump (Lauf abgebrochen)" in ausgabe


def test_status_shows_a_run_holding_the_lock_as_running(
    wurzel: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    beginn = datetime(2026, 12, 15, 3, tzinfo=BERLIN)
    zustand.speichern(
        wurzel / "zustand.json",
        Zustand(lauf=Lauf(beginn=beginn, ergebnis="laeuft", schritt="dump")),
    )
    fd = os.open(wurzel / ".lauf.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        code, ausgabe = _status(wurzel, capsys)
    finally:
        os.close(fd)
    assert code == 0
    assert "Letzter Lauf: läuft" in ausgabe


def test_status_does_not_call_a_run_aborted_that_ends_while_status_reads(
    wurzel: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # Der Lauf haelt die Sperre, waehrend `status` den Zustand liest, und endet gueltig, bevor
    # `status` weiter rechnet. Der gelesene `laeuft`-Stand ist dann "laeuft", nie "abgebrochen".
    pfad = wurzel / "zustand.json"
    beginn = datetime(2026, 12, 15, 3, tzinfo=BERLIN)
    zustand.speichern(pfad, Zustand(lauf=Lauf(beginn=beginn, ergebnis="laeuft", schritt="dump")))
    fd = os.open(wurzel / ".lauf.lock", os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(fd, fcntl.LOCK_EX)
    echtes_laden = zustand.laden

    def laden_und_lauf_endet(datei: Path) -> Zustand:
        stand = echtes_laden(datei)
        zustand.speichern(datei, Zustand(lauf=Lauf(beginn=beginn, ende=beginn, ergebnis="gueltig")))
        os.close(fd)
        return stand

    monkeypatch.setattr(zustand, "laden", laden_und_lauf_endet)
    code, ausgabe = _status(wurzel, capsys)
    assert code == 0
    assert "abgebrochen" not in ausgabe
    assert "Letzter Lauf: läuft" in ausgabe


def _fremde_importe(quelltext: str) -> list[str]:
    fremd = []
    for knoten in ast.walk(ast.parse(quelltext)):
        if isinstance(knoten, ast.Import):
            namen = [alias.name for alias in knoten.names]
        elif isinstance(knoten, ast.ImportFrom):
            if knoten.level:
                continue
            namen = [knoten.module or ""]
        else:
            continue
        for name in namen:
            wurzelname = name.split(".")[0]
            if wurzelname in sys.stdlib_module_names or wurzelname == "psycopg":
                continue
            if name == "photosort.sicherung" or name.startswith("photosort.sicherung."):
                continue
            fremd.append(name)
    return fremd


def test_package_imports_only_stdlib_psycopg_and_itself() -> None:
    dateien = package_files("photosort.sicherung") + [SRC_DIR / "photosort" / "__init__.py"]
    assert len(dateien) >= 8
    for datei in dateien:
        assert _fremde_importe(datei.read_text(encoding="utf-8")) == [], datei


def test_import_guard_sees_imports_inside_functions() -> None:
    quelltext = "def f():\n    import sqlalchemy\n    from photosort.db import x\n"
    assert _fremde_importe(quelltext) == ["sqlalchemy", "photosort.db"]
