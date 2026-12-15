"""Ein Sicherungslauf: sichern, im selben Schnappschuss pruefen, ablegen, aufbewahren.

Gueltig ist der Lauf nur, wenn die Bestandsausgabe der Probe bytegleich der am Original ist und
das Original eine Zeile `tabelle|alembic_version|n|...` mit n >= 1 traegt - sonst verdraengte die
"gueltige" Sicherung einer leeren Datenbank die echten. Jeder andere Ausgang schreibt
`fehlgeschlagen` mit dem Schritt; uebernommen und entfernt wird dann nichts. Die Pruefdatenbank
wird in jedem Lauf genau einmal entfernt, auch nach einem Fehlschlag.

Ein Lauf haelt `fcntl.flock` auf `.lauf.lock`; ist die Sperre belegt, wird er uebersprungen.
"""

from __future__ import annotations

import fcntl
import os
import sys
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, suppress
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from typing import Protocol

from photosort.sicherung import ablage, zustand
from photosort.sicherung.aufbewahrung import zu_behalten
from photosort.sicherung.zeitplan import heute
from photosort.sicherung.zustand import Lauf, Zustand

ZUSTAND = "zustand.json"
SPERRE = ".lauf.lock"

Log = Callable[[str], None]
Uhr = Callable[[], datetime]


class WerkzeugFehler(Exception):
    """Ein Postgres-Werkzeug endete mit Exit-Code ungleich 0. Traegt nur den Code, nie stderr."""

    def __init__(self, exit_code: int) -> None:
        super().__init__(exit_code)
        self.exit_code = exit_code


class Datenbank(Protocol):
    def schnappschuss_oeffnen(self) -> str: ...
    def dump(self, schnappschuss: str, ziel: Path) -> None: ...
    def bestand(self, schnappschuss: str) -> bytes: ...
    def schnappschuss_schliessen(self) -> None: ...
    def probe_einspielen(self, sicherung: Path) -> None: ...
    def bestand_probe(self) -> bytes: ...
    def probe_entfernen(self) -> None: ...


class _Ungueltig(Exception):
    def __init__(self, grund: str) -> None:
        super().__init__(grund)
        self.grund = grund


def _stderr(zeile: str) -> None:
    print(zeile, file=sys.stderr, flush=True)


@contextmanager
def _sperre(wurzel: Path, art: int = fcntl.LOCK_EX) -> Iterator[bool]:
    fd = os.open(wurzel / SPERRE, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(fd, art | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True
    finally:
        os.close(fd)


def lesesperre(wurzel: Path) -> AbstractContextManager[bool]:
    """Geteilte, nicht blockierende Sperre zum Lesen des Zustands.

    `True`: Kein Lauf ist aktiv, und solange die Sperre gehalten wird, beginnt keiner - ein
    gelesenes `laeuft` ist dann sicher abgebrochen. `False`: Ein Lauf haelt die Sperre, und der
    gelesene Stand gilt unveraendert."""
    return _sperre(wurzel, fcntl.LOCK_SH)


def laden_oder_neu(pfad: Path, log: Log = _stderr) -> Zustand:
    try:
        return zustand.laden(pfad)
    except zustand.ZustandUnlesbar:
        log("sicherung: Zustandsdatei unlesbar, beginne mit leerem Zustand")
        return Zustand()


def abgebrochene_markieren(wurzel: Path, jetzt: datetime, log: Log = _stderr) -> None:
    """Steht beim Dienststart noch `laeuft` im Zustand, war der Lauf abgebrochen."""
    with _sperre(wurzel) as frei:
        if not frei:
            return
        pfad = wurzel / ZUSTAND
        stand = laden_oder_neu(pfad, log)
        neu = zustand.abgebrochen(stand, jetzt)
        if neu != stand:
            zustand.speichern(pfad, neu)
            log("sicherung: vorheriger Lauf wurde abgebrochen")


def _vergleich(original: bytes, probe: bytes) -> str | None:
    if original != probe:
        return "abweichung"
    for zeile in original.splitlines():
        teile = zeile.split(b"|")
        if len(teile) >= 3 and teile[:2] == [b"tabelle", b"alembic_version"]:
            if teile[2].isdigit() and int(teile[2]) >= 1:
                return None
    return "ohne_schema"


class _Lauf:
    def __init__(self, wurzel: Path, db: Datenbank, uhr: Uhr, log: Log) -> None:
        self.wurzel = wurzel
        self.db = db
        self.uhr = uhr
        self.log = log
        self.pfad = wurzel / ZUSTAND
        self.beginn = uhr()
        self.tag: date = heute(self.beginn)
        self.stand = laden_oder_neu(self.pfad, log)
        self.aktuell = Lauf(beginn=self.beginn, ergebnis="laeuft")

    def schritt(self, name: str) -> None:
        self.aktuell = replace(self.aktuell, schritt=name)
        self.stand = replace(self.stand, lauf=self.aktuell)
        zustand.speichern(self.pfad, self.stand)

    def sichern_und_pruefen(self) -> tuple[bytes, bytes]:
        """(Bestand am Original, Bestand der Probe); die Probe ist danach genau einmal entfernt."""
        try:
            ergebnis = self._sichern_und_einspielen()
        except BaseException:
            with suppress(Exception):
                self.db.probe_entfernen()
            raise
        # Die Probe traegt eine Vollkopie: Sie wird entfernt, auch wenn das Zustandsschreiben scheitert.
        try:
            self.schritt("probe_entfernen")
        finally:
            self.db.probe_entfernen()
        return ergebnis

    def _sichern_und_einspielen(self) -> tuple[bytes, bytes]:
        dump, bestand_datei = ablage.arbeitsdateien(self.wurzel, self.tag)
        self.schritt("schnappschuss")
        kennung = self.db.schnappschuss_oeffnen()
        try:
            self.schritt("dump")
            self.db.dump(kennung, dump)
            self.schritt("bestand")
            original = self.db.bestand(kennung)
            ablage.bestand_schreiben(bestand_datei, original)
        except BaseException:
            with suppress(Exception):
                self.db.schnappschuss_schliessen()
            raise
        try:
            self.schritt("schnappschuss_schliessen")
        finally:
            self.db.schnappschuss_schliessen()
        self.schritt("probe_einspielen")
        self.db.probe_einspielen(dump)
        self.schritt("bestand_probe")
        probe = self.db.bestand_probe()
        return original, probe

    def ausfuehren(self) -> Lauf:
        try:
            self.schritt("reste")
            ablage.reste_raeumen(self.wurzel)
            original, probe = self.sichern_und_pruefen()
            self.schritt("vergleich")
            grund = _vergleich(original, probe)
            if grund is not None:
                raise _Ungueltig(grund)
            self.schritt("uebernehmen")
            ablage.uebernehmen(self.wurzel, self.tag)
            self.schritt("aufbewahrung")
            ablage.aufraeumen(self.wurzel, zu_behalten(ablage.gueltige(self.wurzel)))
        except _Ungueltig as fehler:
            return self._fehlgeschlagen(fehler.grund, None)
        except WerkzeugFehler as fehler:
            return self._fehlgeschlagen("werkzeug", fehler.exit_code)
        except Exception:
            return self._fehlgeschlagen("ausnahme", None)
        ergebnis = Lauf(beginn=self.beginn, ende=self.uhr(), ergebnis="gueltig")
        zustand.speichern(self.pfad, replace(self.stand, lauf=ergebnis))
        self.log(f"sicherung: gueltig, {ablage.name_dump(self.tag)}")
        return ergebnis

    def _fehlgeschlagen(self, grund: str, exit_code: int | None) -> Lauf:
        ende = self.uhr()
        ergebnis = replace(
            self.aktuell, ende=ende, ergebnis="fehlgeschlagen", grund=grund, exit_code=exit_code
        )
        zustand.speichern(self.pfad, replace(self.stand, lauf=ergebnis).mit_fehlversuch(ende))
        meldung = f"sicherung: fehlgeschlagen im Schritt {ergebnis.schritt} ({grund}"
        if exit_code is not None:
            meldung += f", Exit {exit_code}"
        self.log(meldung + ")")
        return ergebnis


def lauf(wurzel: Path, db: Datenbank, uhr: Uhr, log: Log = _stderr) -> Lauf | None:
    """Fuehrt einen Lauf aus; `None`, wenn bereits ein anderer die Sperre haelt."""
    with _sperre(wurzel) as frei:
        if not frei:
            log("sicherung: uebersprungen, ein anderer Lauf ist aktiv")
            return None
        return _Lauf(wurzel, db, uhr, log).ausfuehren()
