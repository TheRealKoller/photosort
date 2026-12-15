"""`python3 -m photosort.sicherung dienst|status`.

`dienst` ist die Schleife des Containers: Sie schlaeft hoechstens 5 Minuten am Stueck, rechnet
danach den Takt neu und fuehrt einen faelligen Lauf aus. Eine ungueltige Konfiguration beendet
ihn mit Exit 2, bevor er etwas anfasst - ebenso eine `PGDATABASE`, die eine der beiden
Pruefdatenbanken nennt: Deren Probe-Wiederherstellung wuerde sonst die Datenbank entfernen, die
gerade gesichert werden soll.

`status` gibt den Bericht aus und endet mit Exit 1, wenn der letzte Lauf fehlgeschlagen oder
abgebrochen ist oder die Zustandsdatei unlesbar ist, sonst mit 0.
"""

from __future__ import annotations

import os
import re
import sys
import time as zeitmodul
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from photosort.sicherung import ablage, lauf, zustand
from photosort.sicherung.postgres import PROBE, Postgres
from photosort.sicherung.zeitplan import (
    heute,
    ist_faellig,
    naechster_lauf,
    schlafdauer,
)
from photosort.sicherung.zustand import Zustand

WURZEL = Path("/sicherungen")
VORGABE_UHRZEIT = "03:00"
VORGABE_ZONE = "Europe/Berlin"
_UHRZEIT = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")
_FREMDE_DATENBANKEN = {PROBE, "photosort_pruefung"}


class KonfigFehler(Exception):
    pass


@dataclass(frozen=True)
class Konfiguration:
    uhrzeit: time
    zone: ZoneInfo


def konfiguration(umgebung: Mapping[str, str]) -> Konfiguration:
    roh = umgebung.get("SICHERUNG_UHRZEIT", VORGABE_UHRZEIT)
    treffer = _UHRZEIT.fullmatch(roh)
    if treffer is None:
        raise KonfigFehler("SICHERUNG_UHRZEIT muss die Form HH:MM haben (00:00 bis 23:59)")
    try:
        zone = ZoneInfo(umgebung.get("TZ") or VORGABE_ZONE)
    except (ZoneInfoNotFoundError, ValueError) as fehler:
        raise KonfigFehler("Die Zeitzone (SICHERUNG_ZEITZONE) ist unbekannt") from fehler
    return Konfiguration(uhrzeit=time(int(treffer.group(1)), int(treffer.group(2))), zone=zone)


def _still(_: str) -> None:
    pass


def _naechster(
    wurzel: Path, konf: Konfiguration, jetzt: datetime, stand: Zustand
) -> datetime | None:
    tag = heute(jetzt)
    return naechster_lauf(
        jetzt,
        konf.uhrzeit,
        tag in ablage.gueltige(wurzel),
        stand.fehlversuche_am(tag),
        stand.letzter_fehlversuch,
    )


def _naechster_versuch(
    wurzel: Path, konf: Konfiguration, jetzt: datetime, stand: Zustand
) -> datetime | None:
    """Fuer den Bericht: heute noch, sonst der erste Termin des Folgetags."""
    naechster = _naechster(wurzel, konf, jetzt, stand)
    if naechster is not None:
        return jetzt if ist_faellig(jetzt, naechster) else naechster
    morgen = datetime.combine(heute(jetzt) + timedelta(days=1), time(0), tzinfo=konf.zone)
    return naechster_lauf(morgen, konf.uhrzeit, False, 0, stand.letzter_fehlversuch)


def _dienst(
    wurzel: Path,
    konf: Konfiguration,
    uhr: Callable[[], datetime],
    schlafen: Callable[[float], None],
    datenbank: lauf.Datenbank,
    log: lauf.Log,
) -> int:
    os.umask(0o077)
    ablage.vorbereiten(wurzel)
    lauf.abgebrochene_markieren(wurzel, uhr(), log)
    while True:
        jetzt = uhr()
        stand = lauf.laden_oder_neu(wurzel / lauf.ZUSTAND, _still)
        naechster = _naechster(wurzel, konf, jetzt, stand)
        if ist_faellig(jetzt, naechster):
            if lauf.lauf(wurzel, datenbank, uhr, log) is not None:
                continue
            # Ein anderer Prozess haelt die Sperre: warten statt ohne Pause erneut zu versuchen.
            naechster = None
        schlafen(schlafdauer(jetzt, naechster))


def _status(wurzel: Path, konf: Konfiguration, jetzt: datetime) -> int:
    pfad = wurzel / lauf.ZUSTAND
    with lauf.lesesperre(wurzel) as kein_lauf:
        try:
            stand = zustand.laden(pfad)
            unlesbar = False
        except zustand.ZustandUnlesbar:
            stand, unlesbar = Zustand(), True
        if kein_lauf:
            stand = zustand.abgebrochen(stand, jetzt)
    sicherungen = ablage.gueltige(wurzel)
    naechster = _naechster_versuch(wurzel, konf, jetzt, stand)
    if unlesbar:
        print("Zustandsdatei unlesbar: Ergebnis des letzten Laufs unbekannt")
    print(zustand.bericht(stand, sicherungen, naechster, konf.zone))
    if unlesbar or (stand.lauf is not None and stand.lauf.ergebnis == "fehlgeschlagen"):
        return 1
    return 0


def _stderr(zeile: str) -> None:
    print(zeile, file=sys.stderr, flush=True)


def main(
    argumente: Sequence[str],
    umgebung: Mapping[str, str],
    *,
    wurzel: Path = WURZEL,
    uhr: Callable[[], datetime] | None = None,
    schlafen: Callable[[float], None] = zeitmodul.sleep,
    datenbank: lauf.Datenbank | None = None,
    log: lauf.Log = _stderr,
) -> int:
    befehl = argumente[0] if argumente else "dienst"
    if befehl not in ("dienst", "status"):
        log("Aufruf: python3 -m photosort.sicherung [dienst|status]")
        return 2
    try:
        konf = konfiguration(umgebung)
    except KonfigFehler as fehler:
        log(f"sicherung: {fehler}")
        return 2
    zone = konf.zone
    jetzt_fn = uhr if uhr is not None else (lambda: datetime.now(zone))
    if befehl == "status":
        return _status(wurzel, konf, jetzt_fn())
    if umgebung.get("PGDATABASE", "") in _FREMDE_DATENBANKEN:
        log("sicherung: PGDATABASE nennt eine Pruefdatenbank, nicht die Anwendungsdatenbank")
        return 2
    return _dienst(wurzel, konf, jetzt_fn, schlafen, datenbank or Postgres(), log)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
