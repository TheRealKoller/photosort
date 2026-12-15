"""Echter Adapter der Sicherung: Argumentlisten fuer `pg_dump`/`psql`/`pg_restore` und der
exportierte Schnappschuss (Spec 0685, AK 3, 8, 9)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from photosort.sicherung.lauf import WerkzeugFehler
from photosort.sicherung.postgres import PROBE, Postgres, SchnappschussUngueltig

KENNUNG = "00000003-0000001B-1"
ABFRAGE = Path("/opt/sicherung/db-bestand.sql")
KENNWORT = "pg-kennwort-geheim-0815"
STDERR_MARKER = "FEHLER: Projekt Sommerurlaub"


class FakeRun:
    def __init__(self, exit_code: int = 0, stdout: bytes = b"tabelle|x|1|a\n") -> None:
        self.exit_code = exit_code
        self.stdout = stdout
        self.aufrufe: list[tuple[list[str], dict[str, Any]]] = []

    def __call__(self, argumente: list[str], **optionen: Any) -> subprocess.CompletedProcess[bytes]:
        self.aufrufe.append((list(argumente), optionen))
        return subprocess.CompletedProcess(
            argumente, self.exit_code, stdout=self.stdout, stderr=STDERR_MARKER.encode()
        )

    def befehle(self) -> list[list[str]]:
        return [argumente for argumente, _ in self.aufrufe]


class FakeErgebnis:
    def __init__(self, zeile: tuple[str] | None) -> None:
        self.zeile = zeile

    def fetchone(self) -> tuple[str] | None:
        return self.zeile


class FakeVerbindung:
    def __init__(self, kennung: str = KENNUNG) -> None:
        self.kennung = kennung
        self.isolation_level: Any = None
        self.read_only: bool | None = None
        self.abfragen: list[str] = []
        self.geschlossen = False

    def execute(self, abfrage: str) -> FakeErgebnis:
        self.abfragen.append(abfrage)
        return FakeErgebnis((self.kennung,))

    def close(self) -> None:
        self.geschlossen = True


@pytest.fixture(autouse=True)
def _kennwort_in_der_umgebung(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PGPASSWORD", KENNWORT)
    monkeypatch.setenv("PGUSER", "photosort")
    monkeypatch.setenv("PGDATABASE", "photosort")


def _adapter(run: FakeRun, verbindung: FakeVerbindung | None = None) -> Postgres:
    v = verbindung if verbindung is not None else FakeVerbindung()
    return Postgres(abfrage=ABFRAGE, run=run, connect=lambda: v)


def test_snapshot_is_exported_from_a_read_only_repeatable_read_transaction() -> None:
    import psycopg

    verbindung = FakeVerbindung()
    adapter = _adapter(FakeRun(), verbindung)
    assert adapter.schnappschuss_oeffnen() == KENNUNG
    assert verbindung.isolation_level == psycopg.IsolationLevel.REPEATABLE_READ
    assert verbindung.read_only is True
    assert verbindung.abfragen == ["SELECT pg_export_snapshot()"]
    assert not verbindung.geschlossen
    adapter.schnappschuss_schliessen()
    assert verbindung.geschlossen


def test_opening_a_snapshot_closes_a_still_open_one() -> None:
    verbindungen = [FakeVerbindung(), FakeVerbindung()]
    offen = iter(verbindungen)
    adapter = Postgres(abfrage=ABFRAGE, run=FakeRun(), connect=lambda: next(offen))
    adapter.schnappschuss_oeffnen()
    adapter.schnappschuss_oeffnen()
    assert verbindungen[0].geschlossen
    assert not verbindungen[1].geschlossen


@pytest.mark.parametrize(
    "kennung", ["x'; DROP DATABASE photosort; --", "0000-0000-1 ", "abc-def-1"]
)
def test_snapshot_id_outside_the_pattern_never_reaches_a_command(kennung: str) -> None:
    run = FakeRun()
    verbindung = FakeVerbindung(kennung)
    with pytest.raises(SchnappschussUngueltig):
        _adapter(run, verbindung).schnappschuss_oeffnen()
    assert verbindung.geschlossen
    assert run.aufrufe == []


def test_dump_and_original_query_use_the_same_snapshot(tmp_path: Path) -> None:
    run = FakeRun()
    adapter = _adapter(run)
    ziel = tmp_path / "photosort-2026-12-15.dump"
    adapter.dump(KENNUNG, ziel)
    ausgabe = adapter.bestand(KENNUNG)
    dump, abfrage = run.befehle()
    assert dump == ["pg_dump", "-Fc", f"--snapshot={KENNUNG}", "-f", str(ziel)]
    assert abfrage == [
        "psql",
        "-X",
        "-At",
        "-q",
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        "BEGIN ISOLATION LEVEL REPEATABLE READ",
        "-c",
        f"SET TRANSACTION SNAPSHOT '{KENNUNG}'",
        "-f",
        str(ABFRAGE),
        "-c",
        "COMMIT",
    ]
    assert ausgabe == b"tabelle|x|1|a\n"


def test_probe_commands_target_only_the_own_probe_database(tmp_path: Path) -> None:
    run = FakeRun()
    adapter = _adapter(run)
    datei = tmp_path / "photosort-2026-12-15.dump"
    adapter.probe_einspielen(datei)
    adapter.bestand_probe()
    adapter.probe_entfernen()
    assert run.befehle() == [
        ["dropdb", "--if-exists", PROBE],
        ["createdb", PROBE],
        ["pg_restore", "--single-transaction", "--no-owner", "--no-acl", "-d", PROBE, str(datei)],
        ["psql", "-X", "-At", "-q", "-v", "ON_ERROR_STOP=1", "-d", PROBE, "-f", str(ABFRAGE)],
        ["dropdb", "--if-exists", PROBE],
    ]
    assert PROBE == "photosort_autopruefung"
    for befehl in run.befehle():
        assert "photosort" not in befehl
        assert "photosort_pruefung" not in befehl


def test_no_password_in_any_argument_and_no_shell(tmp_path: Path) -> None:
    run = FakeRun()
    adapter = _adapter(run)
    adapter.schnappschuss_oeffnen()
    adapter.dump(KENNUNG, tmp_path / "d")
    adapter.bestand(KENNUNG)
    adapter.probe_einspielen(tmp_path / "d")
    adapter.bestand_probe()
    adapter.probe_entfernen()
    for argumente, optionen in run.aufrufe:
        assert all(KENNWORT not in argument for argument in argumente)
        assert optionen.get("shell", False) is False
        assert "env" not in optionen


@pytest.mark.parametrize("schritt", ["dump", "bestand", "probe_einspielen", "bestand_probe"])
def test_nonzero_exit_raises_with_exit_code_but_without_stderr(
    tmp_path: Path, schritt: str
) -> None:
    run = FakeRun(exit_code=3)
    adapter = _adapter(run)
    aufrufe = {
        "dump": lambda: adapter.dump(KENNUNG, tmp_path / "d"),
        "bestand": lambda: adapter.bestand(KENNUNG),
        "probe_einspielen": lambda: adapter.probe_einspielen(tmp_path / "d"),
        "bestand_probe": adapter.bestand_probe,
    }
    with pytest.raises(WerkzeugFehler) as fehler:
        aufrufe[schritt]()
    assert fehler.value.exit_code == 3
    assert STDERR_MARKER not in str(fehler.value)
    for _, optionen in run.aufrufe:
        assert optionen.get("stderr") is None


def test_failing_probe_removal_raises() -> None:
    with pytest.raises(WerkzeugFehler):
        _adapter(FakeRun(exit_code=1)).probe_entfernen()
