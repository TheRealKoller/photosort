"""Gestaffelte Aufbewahrung: welche gueltigen Sicherungen bleiben."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

TAGE = 7
WOCHEN = 4


def zu_behalten(daten: Iterable[date]) -> set[date]:
    """Die 7 neuesten gueltigen Tage, dazu je der neueste Tag der 4 neuesten ISO-Wochen, die eine
    gueltige Sicherung haben.

    Der Wochenschluessel ist (ISO-Jahr, ISO-Woche): mit dem Kalenderjahr zerfiele Woche 53 am
    Jahreswechsel in zwei Wochen."""
    neueste_zuerst = sorted(set(daten), reverse=True)
    behalten = set(neueste_zuerst[:TAGE])
    je_woche: dict[tuple[int, int], date] = {}
    for tag in neueste_zuerst:
        jahr, woche, _ = tag.isocalendar()
        je_woche.setdefault((jahr, woche), tag)
    for schluessel in sorted(je_woche, reverse=True)[:WOCHEN]:
        behalten.add(je_woche[schluessel])
    return behalten
