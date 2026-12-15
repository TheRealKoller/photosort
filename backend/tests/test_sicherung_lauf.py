"""Ein Sicherungslauf gegen das Protokoll `Datenbank` (Spec 0685, AK 3, 6, 7, 8, 9)."""

from __future__ import annotations

import fcntl
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from photosort.sicherung import ablage, lauf, zustand
from photosort.sicherung.lauf import WerkzeugFehler
from photosort.sicherung.zustand import Lauf, Zustand
from tests.support.sicherung import BESTAND, MARKER, SCHNAPPSCHUSS, FakeDatenbank

BERLIN = ZoneInfo("Europe/Berlin")
JETZT = datetime(2026, 12, 15, 3, 0, tzinfo=BERLIN)
TAG = date(2026, 12, 15)


def _uhr() -> datetime:
    return JETZT


@pytest.fixture
def wurzel(tmp_path: Path) -> Path:
    pfad = tmp_path / "sicherungen"
    pfad.mkdir()
    return pfad


def _alte_paare(wurzel: Path, anzahl: int = 10) -> None:
    for i in range(1, anzahl + 1):
        tag = TAG - timedelta(days=3 * i)
        (wurzel / ablage.name_dump(tag)).write_bytes(b"alt")
        (wurzel / ablage.name_bestand(tag)).write_bytes(b"alt")


def _bild(wurzel: Path) -> dict[str, int]:
    return {p.name: p.stat().st_ino for p in wurzel.iterdir() if p.name.startswith("photosort-")}


def test_valid_run_follows_the_order_and_keeps_the_pair(
    wurzel: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = FakeDatenbank()
    ereignisse: list[str] = []
    echtes_replace = os.replace
    echtes_aufraeumen = ablage.aufraeumen
    echtes_speichern = zustand.speichern

    def replace_(quelle: str | Path, ziel: str | Path) -> None:
        if Path(ziel).name.startswith("photosort-"):
            ereignisse.append(f"replace {Path(ziel).name}")
        echtes_replace(quelle, ziel)

    def aufraeumen_(w: Path, behalten: set[date]) -> None:
        ereignisse.append("aufbewahrung")
        echtes_aufraeumen(w, behalten)

    def speichern_(pfad: Path, stand: Zustand) -> None:
        assert stand.lauf is not None
        if stand.lauf.ergebnis != "laeuft":
            ereignisse.append(stand.lauf.ergebnis)
        echtes_speichern(pfad, stand)

    monkeypatch.setattr(os, "replace", replace_)
    monkeypatch.setattr(ablage, "aufraeumen", aufraeumen_)
    monkeypatch.setattr(zustand, "speichern", speichern_)

    ergebnis = lauf.lauf(wurzel, db, _uhr, log=lambda _: None)

    assert ergebnis is not None and ergebnis.ergebnis == "gueltig"
    arbeitsdump = str(wurzel / ".arbeit" / "photosort-2026-12-15.dump")
    assert db.aufrufe == [
        ("schnappschuss_oeffnen",),
        ("dump", SCHNAPPSCHUSS, arbeitsdump),
        ("bestand", SCHNAPPSCHUSS),
        ("schnappschuss_schliessen",),
        ("probe_einspielen", arbeitsdump),
        ("bestand_probe",),
        ("probe_entfernen",),
    ]
    assert db.eingespielt == b"PGDMP-fake"
    assert ereignisse == [
        "replace photosort-2026-12-15.bestand.txt",
        "replace photosort-2026-12-15.dump",
        "aufbewahrung",
        "gueltig",
    ]
    assert set(ablage.gueltige(wurzel)) == {TAG}
    assert (wurzel / "photosort-2026-12-15.bestand.txt").read_bytes() == BESTAND
    assert zustand.laden(wurzel / "zustand.json").lauf == Lauf(
        beginn=JETZT, ende=JETZT, ergebnis="gueltig"
    )


def _ungueltig(wurzel: Path, db: FakeDatenbank, grund: str, schritt: str = "vergleich") -> None:
    _alte_paare(wurzel)
    vorher = _bild(wurzel)
    ergebnis = lauf.lauf(wurzel, db, _uhr, log=lambda _: None)
    assert ergebnis is not None
    assert (ergebnis.ergebnis, ergebnis.schritt, ergebnis.grund) == (
        "fehlgeschlagen",
        schritt,
        grund,
    )
    assert _bild(wurzel) == vorher
    assert db.namen().count("probe_entfernen") == 1


def test_probe_differing_by_one_byte_is_invalid(wurzel: Path) -> None:
    probe = BESTAND[:-2] + bytes([BESTAND[-2] ^ 1]) + BESTAND[-1:]
    _ungueltig(wurzel, FakeDatenbank(probe=probe), "abweichung")


@pytest.mark.parametrize(
    "original",
    [
        b"tabelle|projects|2|def\n",
        b"tabelle|alembic_version|0|-\ntabelle|projects|0|-\n",
        b"tabelle|alembic_version_alt|1|abc\n",
        b"",
    ],
)
def test_original_without_schema_is_never_valid(wurzel: Path, original: bytes) -> None:
    _ungueltig(wurzel, FakeDatenbank(original=original), "ohne_schema")


SCHRITT_JE_AUFRUF = {
    "schnappschuss_oeffnen": "schnappschuss",
    "dump": "dump",
    "bestand": "bestand",
    "schnappschuss_schliessen": "schnappschuss_schliessen",
    "probe_einspielen": "probe_einspielen",
    "bestand_probe": "bestand_probe",
    "probe_entfernen": "probe_entfernen",
}


@pytest.mark.parametrize("aufruf", list(SCHRITT_JE_AUFRUF))
def test_exception_in_any_step_fails_without_touching_backups(
    wurzel: Path, aufruf: str, capsys: pytest.CaptureFixture[str]
) -> None:
    zeilen: list[str] = []
    _alte_paare(wurzel)
    vorher = _bild(wurzel)
    db = FakeDatenbank(fehler_bei=aufruf)

    ergebnis = lauf.lauf(wurzel, db, _uhr, log=zeilen.append)

    assert ergebnis is not None
    assert (ergebnis.ergebnis, ergebnis.schritt, ergebnis.grund) == (
        "fehlgeschlagen",
        SCHRITT_JE_AUFRUF[aufruf],
        "ausnahme",
    )
    assert _bild(wurzel) == vorher
    assert db.namen().count("probe_entfernen") == 1
    gespeichert = zustand.laden(wurzel / "zustand.json")
    assert gespeichert.fehlversuche_am(TAG) == 1
    ausgabe = capsys.readouterr()
    for text in ((wurzel / "zustand.json").read_text(), *zeilen, ausgabe.out, ausgabe.err):
        assert MARKER not in text
    assert zeilen


def test_tool_failure_records_step_and_exit_code(wurzel: Path) -> None:
    db = FakeDatenbank(fehler_bei="probe_einspielen", fehler=WerkzeugFehler(1))
    ergebnis = lauf.lauf(wurzel, db, _uhr, log=lambda _: None)
    assert ergebnis is not None
    assert (ergebnis.schritt, ergebnis.grund, ergebnis.exit_code) == (
        "probe_einspielen",
        "werkzeug",
        1,
    )


@pytest.mark.parametrize(
    ("schritt", "aufruf"),
    [
        ("schnappschuss_schliessen", "schnappschuss_schliessen"),
        ("probe_entfernen", "probe_entfernen"),
    ],
)
def test_cleanup_runs_exactly_once_even_if_writing_the_state_fails(
    wurzel: Path, monkeypatch: pytest.MonkeyPatch, schritt: str, aufruf: str
) -> None:
    echtes_speichern = zustand.speichern

    def platte_voll_bei_schritt(pfad: Path, stand: Zustand) -> None:
        assert stand.lauf is not None
        if stand.lauf.ergebnis == "laeuft" and stand.lauf.schritt == schritt:
            raise OSError("platte voll")
        echtes_speichern(pfad, stand)

    monkeypatch.setattr(zustand, "speichern", platte_voll_bei_schritt)
    db = FakeDatenbank()
    ergebnis = lauf.lauf(wurzel, db, _uhr, log=lambda _: None)
    assert ergebnis is not None
    assert (ergebnis.ergebnis, ergebnis.schritt) == ("fehlgeschlagen", schritt)
    assert db.namen().count(aufruf) == 1
    assert db.namen().count("probe_entfernen") == 1
    assert ablage.gueltige(wurzel) == {}


def test_snapshot_is_closed_even_when_the_dump_fails(wurzel: Path) -> None:
    db = FakeDatenbank(fehler_bei="dump")
    lauf.lauf(wurzel, db, _uhr, log=lambda _: None)
    assert "schnappschuss_schliessen" in db.namen()
    assert "probe_einspielen" not in db.namen()


def test_differing_inventory_never_reaches_state_or_log(
    wurzel: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    zeilen: list[str] = []
    probe = BESTAND.replace(MARKER.encode(), b"anders")
    lauf.lauf(wurzel, FakeDatenbank(probe=probe), _uhr, log=zeilen.append)
    ausgabe = capsys.readouterr()
    for text in ((wurzel / "zustand.json").read_text(), *zeilen, ausgabe.out, ausgabe.err):
        assert MARKER not in text
        assert "anders" not in text


def test_retention_runs_only_after_a_valid_run(wurzel: Path) -> None:
    _alte_paare(wurzel, 20)
    vorher = _bild(wurzel)
    lauf.lauf(wurzel, FakeDatenbank(fehler_bei="dump"), _uhr, log=lambda _: None)
    assert _bild(wurzel) == vorher

    lauf.lauf(wurzel, FakeDatenbank(), _uhr, log=lambda _: None)
    gueltige = set(ablage.gueltige(wurzel))
    assert TAG in gueltige
    assert len(gueltige) < 21


def test_busy_lock_skips_without_calls_or_state_change(wurzel: Path) -> None:
    db = FakeDatenbank()
    fd = os.open(wurzel / ".lauf.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with lauf.lesesperre(wurzel) as kein_lauf:
            assert not kein_lauf
        assert lauf.lauf(wurzel, db, _uhr, log=lambda _: None) is None
        lauf.abgebrochene_markieren(wurzel, JETZT)
    finally:
        os.close(fd)
    assert db.aufrufe == []
    assert not (wurzel / "zustand.json").exists()


def test_no_run_starts_while_the_read_lock_is_held(wurzel: Path) -> None:
    db = FakeDatenbank()
    with lauf.lesesperre(wurzel) as kein_lauf:
        assert kein_lauf
        assert lauf.lauf(wurzel, db, _uhr, log=lambda _: None) is None
    assert db.aufrufe == []
    assert lauf.lauf(wurzel, db, _uhr, log=lambda _: None) is not None


def test_running_state_at_start_becomes_interrupted(wurzel: Path) -> None:
    pfad = wurzel / "zustand.json"
    zustand.speichern(pfad, Zustand(lauf=Lauf(beginn=JETZT, ergebnis="laeuft", schritt="dump")))
    spaeter = JETZT + timedelta(minutes=5)
    lauf.abgebrochene_markieren(wurzel, spaeter)
    stand = zustand.laden(pfad)
    assert stand.lauf == Lauf(
        beginn=JETZT, ende=spaeter, ergebnis="fehlgeschlagen", schritt="dump", grund="abgebrochen"
    )
    assert stand.fehlversuche_am(TAG) == 1


def test_failures_accumulate_per_day(wurzel: Path) -> None:
    for _ in range(2):
        lauf.lauf(wurzel, FakeDatenbank(fehler_bei="dump"), _uhr, log=lambda _: None)
    assert zustand.laden(wurzel / "zustand.json").fehlversuche_am(TAG) == 2


def test_unreadable_state_does_not_stop_the_run(wurzel: Path) -> None:
    (wurzel / "zustand.json").write_text("{kaputt")
    ergebnis = lauf.lauf(wurzel, FakeDatenbank(), _uhr, log=lambda _: None)
    assert ergebnis is not None and ergebnis.ergebnis == "gueltig"
    assert zustand.laden(wurzel / "zustand.json").lauf == ergebnis
