"""Doppelgaenger der Datenbank fuer den Sicherungslauf (`photosort.sicherung.lauf.Datenbank`).

Protokolliert jeden Aufruf samt Schnappschuss-Kennung bzw. Pfad und laesst auf Wunsch genau einen
Schritt scheitern. `MARKER` steht in der Bestandsausgabe und in jeder geworfenen Ausnahme: Er darf
weder im Zustand noch in der Statusausgabe noch im Log auftauchen.
"""

from __future__ import annotations

from pathlib import Path

MARKER = "Projekt-Sommerurlaub-geheim-4711"
SCHNAPPSCHUSS = "00000003-0000001B-1"
BESTAND = (
    f"tabelle|alembic_version|1|abc\ntabelle|projects|2|def\nprojekt|1|{MARKER}|12\n"
).encode()


class FakeDatenbank:
    def __init__(
        self,
        original: bytes = BESTAND,
        probe: bytes | None = None,
        fehler_bei: str | None = None,
        fehler: Exception | None = None,
    ) -> None:
        self.original = original
        self.probe = original if probe is None else probe
        self.fehler_bei = fehler_bei
        self.fehler = fehler if fehler is not None else RuntimeError(f"psql: {MARKER}")
        self.aufrufe: list[tuple[str, ...]] = []
        self.eingespielt: bytes | None = None

    def _aufruf(self, name: str, *argumente: str) -> None:
        self.aufrufe.append((name, *argumente))
        if name == self.fehler_bei:
            raise self.fehler

    def namen(self) -> list[str]:
        return [aufruf[0] for aufruf in self.aufrufe]

    def schnappschuss_oeffnen(self) -> str:
        self._aufruf("schnappschuss_oeffnen")
        return SCHNAPPSCHUSS

    def dump(self, schnappschuss: str, ziel: Path) -> None:
        self._aufruf("dump", schnappschuss, str(ziel))
        ziel.write_bytes(b"PGDMP-fake")

    def bestand(self, schnappschuss: str) -> bytes:
        self._aufruf("bestand", schnappschuss)
        return self.original

    def schnappschuss_schliessen(self) -> None:
        self._aufruf("schnappschuss_schliessen")

    def probe_einspielen(self, sicherung: Path) -> None:
        self._aufruf("probe_einspielen", str(sicherung))
        self.eingespielt = sicherung.read_bytes()

    def bestand_probe(self) -> bytes:
        self._aufruf("bestand_probe")
        return self.probe

    def probe_entfernen(self) -> None:
        self._aufruf("probe_entfernen")
