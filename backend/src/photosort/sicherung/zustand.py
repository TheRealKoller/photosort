"""Zustand des letzten Laufs (`zustand.json`) und Statusbericht.

`schritt`, `grund` und `ergebnis` stammen ausschliesslich aus geschlossenen Wertemengen, dazu
hoechstens ein Exit-Code. Damit gelangen weder Bestandsausgabe noch Diff, Projektnamen,
Datenbank-Fehlertexte oder Zugangsdaten in Zustand oder Statusausgabe - ein Wert ausserhalb der
Mengen ist schon beim Anlegen ein Fehler und macht eine gelesene Datei unlesbar.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, replace
from datetime import date, datetime, tzinfo
from pathlib import Path
from typing import Any

from photosort.sicherung.zeitplan import heute

ERGEBNISSE = {"laeuft": "läuft", "gueltig": "gültig", "fehlgeschlagen": "fehlgeschlagen"}
SCHRITTE = (
    "reste",
    "schnappschuss",
    "dump",
    "bestand",
    "schnappschuss_schliessen",
    "probe_einspielen",
    "bestand_probe",
    "probe_entfernen",
    "vergleich",
    "uebernehmen",
    "aufbewahrung",
)
GRUENDE = {
    "werkzeug": "Werkzeug endete mit Fehler",
    "ausnahme": "unerwarteter Fehler",
    "abweichung": "Probe weicht vom Original ab",
    "ohne_schema": "Datenbank ohne Schema",
    "abgebrochen": "Lauf abgebrochen",
}


class ZustandUnlesbar(Exception):
    """Die Zustandsdatei ist nicht lesbar oder traegt Werte ausserhalb der geschlossenen Mengen."""


@dataclass(frozen=True)
class Lauf:
    beginn: datetime
    ergebnis: str
    ende: datetime | None = None
    schritt: str | None = None
    grund: str | None = None
    exit_code: int | None = None

    def __post_init__(self) -> None:
        if self.ergebnis not in ERGEBNISSE:
            raise ValueError("ergebnis")
        if self.schritt is not None and self.schritt not in SCHRITTE:
            raise ValueError("schritt")
        if self.grund is not None and self.grund not in GRUENDE:
            raise ValueError("grund")
        if self.exit_code is not None and type(self.exit_code) is not int:
            raise ValueError("exit_code")


@dataclass(frozen=True)
class Zustand:
    lauf: Lauf | None = None
    fehlversuche_tag: date | None = None
    fehlversuche: int = 0
    letzter_fehlversuch: datetime | None = None

    def fehlversuche_am(self, tag: date) -> int:
        return self.fehlversuche if self.fehlversuche_tag == tag else 0

    def mit_fehlversuch(self, zeitpunkt: datetime) -> Zustand:
        """Zaehlt einen Fehlversuch am Ortsdatum von `zeitpunkt`; um Mitternacht beginnt die
        Zaehlung neu."""
        tag = heute(zeitpunkt)
        return replace(
            self,
            fehlversuche_tag=tag,
            fehlversuche=self.fehlversuche_am(tag) + 1,
            letzter_fehlversuch=zeitpunkt,
        )


def abgebrochen(zustand: Zustand, jetzt: datetime) -> Zustand:
    """Ein Lauf, der noch `laeuft` traegt, ohne dass ihn jemand ausfuehrt, ist abgebrochen und
    zaehlt als Fehlversuch seines Tages."""
    lauf = zustand.lauf
    if lauf is None or lauf.ergebnis != "laeuft":
        return zustand
    beendet = replace(lauf, ergebnis="fehlgeschlagen", ende=jetzt, grund="abgebrochen")
    return replace(zustand, lauf=beendet).mit_fehlversuch(jetzt)


def _zeit(wert: datetime | None) -> str | None:
    return None if wert is None else wert.isoformat()


def _als_json(zustand: Zustand) -> dict[str, Any]:
    daten: dict[str, Any] = {"lauf": None, "fehlversuche": None}
    if zustand.lauf is not None:
        lauf = zustand.lauf
        daten["lauf"] = {
            "beginn": _zeit(lauf.beginn),
            "ende": _zeit(lauf.ende),
            "ergebnis": lauf.ergebnis,
            "schritt": lauf.schritt,
            "grund": lauf.grund,
            "exit_code": lauf.exit_code,
        }
    if zustand.fehlversuche_tag is not None:
        daten["fehlversuche"] = {
            "tag": zustand.fehlversuche_tag.isoformat(),
            "anzahl": zustand.fehlversuche,
            "letzter": _zeit(zustand.letzter_fehlversuch),
        }
    return daten


def _zeitpunkt(wert: Any) -> datetime:
    if not isinstance(wert, str):
        raise ValueError
    zeitpunkt = datetime.fromisoformat(wert)
    if zeitpunkt.tzinfo is None:
        raise ValueError
    return zeitpunkt


def _vielleicht_zeitpunkt(wert: Any) -> datetime | None:
    return None if wert is None else _zeitpunkt(wert)


def _aus_json(daten: Any) -> Zustand:
    if not isinstance(daten, dict):
        raise ValueError
    lauf = None
    roh = daten.get("lauf")
    if roh is not None:
        lauf = Lauf(
            beginn=_zeitpunkt(roh["beginn"]),
            ende=_vielleicht_zeitpunkt(roh.get("ende")),
            ergebnis=roh["ergebnis"],
            schritt=roh.get("schritt"),
            grund=roh.get("grund"),
            exit_code=roh.get("exit_code"),
        )
    versuche = daten.get("fehlversuche")
    if versuche is None:
        return Zustand(lauf=lauf)
    anzahl = versuche["anzahl"]
    if type(anzahl) is not int or not isinstance(versuche["tag"], str):
        raise ValueError
    return Zustand(
        lauf=lauf,
        fehlversuche_tag=date.fromisoformat(versuche["tag"]),
        fehlversuche=anzahl,
        letzter_fehlversuch=_vielleicht_zeitpunkt(versuche.get("letzter")),
    )


def laden(pfad: Path) -> Zustand:
    try:
        text = pfad.read_text(encoding="utf-8")
    except FileNotFoundError:
        return Zustand()
    except (OSError, UnicodeDecodeError) as fehler:
        raise ZustandUnlesbar from fehler
    try:
        return _aus_json(json.loads(text))
    except (ValueError, KeyError, TypeError, AttributeError) as fehler:
        raise ZustandUnlesbar from fehler


def speichern(pfad: Path, zustand: Zustand) -> None:
    """Atomar: erst eine `0600`-Datei daneben, dann `rename` an ihren Platz."""
    tmp = pfad.with_name(f".{pfad.name}.tmp")
    tmp.unlink(missing_ok=True)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as datei:
            json.dump(_als_json(zustand), datei)
            datei.flush()
            os.fsync(datei.fileno())
        os.replace(tmp, pfad)
    finally:
        tmp.unlink(missing_ok=True)


def _anzeige(wert: datetime, zone: tzinfo, mit_sekunden: bool = True) -> str:
    form = "%Y-%m-%d %H:%M:%S %Z" if mit_sekunden else "%Y-%m-%d %H:%M %Z"
    return wert.astimezone(zone).strftime(form)


def _lauf_zeile(lauf: Lauf | None, zone: tzinfo) -> str:
    if lauf is None:
        return "Letzter Lauf: noch keiner"
    text = f"Letzter Lauf: {ERGEBNISSE[lauf.ergebnis]}"
    if lauf.ergebnis != "gueltig" and lauf.schritt is not None:
        text += f" im Schritt {lauf.schritt}"
    if lauf.grund is not None:
        text += f" ({GRUENDE[lauf.grund]}"
        if lauf.exit_code is not None:
            text += f", Exit {lauf.exit_code}"
        text += ")"
    text += f", Beginn {_anzeige(lauf.beginn, zone)}"
    if lauf.ende is not None:
        text += f", Ende {_anzeige(lauf.ende, zone)}"
    return text


def bericht(
    zustand: Zustand, sicherungen: dict[date, Path], naechster: datetime | None, zone: tzinfo
) -> str:
    """Juengste gueltige Sicherung (Name, Entstehungszeit aus der `mtime`), letzter Lauf, Zahl und
    aelteste der aufbewahrten Sicherungen, naechster Versuch."""
    zeilen = []
    if sicherungen:
        juengste = sicherungen[max(sicherungen)]
        entstanden = datetime.fromtimestamp(juengste.stat().st_mtime, zone)
        zeilen.append(
            f"Jüngste gültige Sicherung: {juengste.name} (entstanden {_anzeige(entstanden, zone)})"
        )
    else:
        zeilen.append("Jüngste gültige Sicherung: keine")
    zeilen.append(_lauf_zeile(zustand.lauf, zone))
    anzahl = f"{len(sicherungen)} Sicherung{'' if len(sicherungen) == 1 else 'en'}"
    if sicherungen:
        aelteste = sicherungen[min(sicherungen)].name
        zeilen.append(f"Aufbewahrt: {anzahl}, älteste {aelteste}")
    else:
        zeilen.append(f"Aufbewahrt: {anzahl}")
    if naechster is None:
        zeilen.append("Nächster Versuch: keiner geplant")
    else:
        zeilen.append(f"Nächster Versuch: {_anzeige(naechster, zone, mit_sekunden=False)}")
    return "\n".join(zeilen)
