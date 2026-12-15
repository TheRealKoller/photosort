"""Echter Adapter des Protokolls `Datenbank`: psycopg fuer den Schnappschuss, die Werkzeuge des
`postgres`-Images fuer Dump, Abfrage und Probe.

Verbunden wird ausschliesslich ueber die libpq-Umgebung (`PGHOST`, `PGUSER`, `PGPASSWORD`,
`PGDATABASE`): Kein Kennwort steht in einer Argumentliste, die `ps` auf dem Host zeigen wuerde,
und jedes Werkzeug laeuft als Argumentliste ohne Shell. Die Schnappschuss-Kennung gelangt nur nach
`fullmatch` gegen das Format von `pg_export_snapshot()` in einen Befehl. `dropdb`, `createdb`,
`pg_restore` und die Probeabfrage zielen nur auf `photosort_autopruefung` - nie auf die
Anwendungsdatenbank und nie auf `photosort_pruefung` der haendischen Pruefung. stderr der
Werkzeuge geht ins Container-Log; eine Ausnahme traegt nur den Exit-Code.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import psycopg

from photosort.sicherung.lauf import WerkzeugFehler

PROBE = "photosort_autopruefung"
ABFRAGE = Path("/opt/sicherung/db-bestand.sql")
_KENNUNG = re.compile(r"[0-9A-F]+-[0-9A-F]+-[0-9]+")
_PSQL = ["psql", "-X", "-At", "-q", "-v", "ON_ERROR_STOP=1"]

Run = Callable[..., subprocess.CompletedProcess[bytes]]


class SchnappschussUngueltig(Exception):
    """`pg_export_snapshot()` lieferte keine Kennung im erwarteten Format."""


def _verbinden() -> Any:
    return psycopg.connect()


class Postgres:
    def __init__(
        self,
        abfrage: Path = ABFRAGE,
        run: Run = subprocess.run,
        connect: Callable[[], Any] = _verbinden,
    ) -> None:
        self._abfrage = str(abfrage)
        self._run = run
        self._connect = connect
        self._verbindung: Any = None

    def _werkzeug(self, argumente: list[str], ausgabe: bool = False) -> bytes:
        ergebnis = self._run(
            argumente,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE if ausgabe else None,
            check=False,
        )
        if ergebnis.returncode != 0:
            raise WerkzeugFehler(ergebnis.returncode)
        return ergebnis.stdout if ausgabe else b""

    def schnappschuss_oeffnen(self) -> str:
        """Haelt eine `REPEATABLE READ, READ ONLY`-Transaktion offen und exportiert ihren
        Schnappschuss; sie bleibt offen bis `schnappschuss_schliessen`."""
        self.schnappschuss_schliessen()
        verbindung = self._connect()
        try:
            verbindung.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
            verbindung.read_only = True
            zeile = verbindung.execute("SELECT pg_export_snapshot()").fetchone()
            kennung = zeile[0] if zeile is not None else None
            if not isinstance(kennung, str) or _KENNUNG.fullmatch(kennung) is None:
                raise SchnappschussUngueltig
        except BaseException:
            verbindung.close()
            raise
        self._verbindung = verbindung
        return kennung

    def schnappschuss_schliessen(self) -> None:
        verbindung, self._verbindung = self._verbindung, None
        if verbindung is not None:
            verbindung.close()

    def dump(self, schnappschuss: str, ziel: Path) -> None:
        self._werkzeug(["pg_dump", "-Fc", f"--snapshot={schnappschuss}", "-f", str(ziel)])

    def bestand(self, schnappschuss: str) -> bytes:
        return self._werkzeug(
            [
                *_PSQL,
                "-c",
                "BEGIN ISOLATION LEVEL REPEATABLE READ",
                "-c",
                f"SET TRANSACTION SNAPSHOT '{schnappschuss}'",
                "-f",
                self._abfrage,
                "-c",
                "COMMIT",
            ],
            ausgabe=True,
        )

    def probe_einspielen(self, sicherung: Path) -> None:
        self._werkzeug(["dropdb", "--if-exists", PROBE])
        self._werkzeug(["createdb", PROBE])
        self._werkzeug(
            ["pg_restore", "--single-transaction", "--no-owner", "--no-acl", "-d", PROBE]
            + [str(sicherung)]
        )

    def bestand_probe(self) -> bytes:
        return self._werkzeug([*_PSQL, "-d", PROBE, "-f", self._abfrage], ausgabe=True)

    def probe_entfernen(self) -> None:
        self._werkzeug(["dropdb", "--if-exists", PROBE])
