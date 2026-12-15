"""Takt: wann der naechste Sicherungslauf faellig ist.

Rein und in Ortszeit: `jetzt` traegt die eingestellte Zeitzone. Vergleiche und Abstaende laufen
ueber den absoluten Zeitpunkt - zwei `datetime` mit derselben `tzinfo` vergleicht Python sonst
nach Wanduhr, und an den Tagen der Zeitumstellung laege der Takt eine Stunde daneben.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta

MAX_FEHLVERSUCHE = 3
WIEDERHOLUNG_NACH = timedelta(minutes=60)
MAX_SCHLAF = timedelta(minutes=5)


def heute(jetzt: datetime) -> date:
    """Der Kalendertag in Ortszeit - die eine Quelle fuer "heute" und fuer den Dateinamen."""
    return jetzt.date()


def naechster_lauf(
    jetzt: datetime,
    uhrzeit: time,
    gueltig_heute: bool,
    fehlversuche_heute: int,
    letzter_fehlversuch: datetime | None,
) -> datetime | None:
    """Fruehester Zeitpunkt des naechsten Laufs heute, oder `None`, wenn heute keiner mehr ansteht.

    Ein Zeitpunkt in der Vergangenheit heisst: jetzt faellig (Nachholen beim Start). Eine Uhrzeit
    in der uebersprungenen Stunde liegt danach, in der doppelten Stunde beim ersten Auftreten."""
    if gueltig_heute or fehlversuche_heute >= MAX_FEHLVERSUCHE:
        return None
    termin = datetime.combine(heute(jetzt), uhrzeit, tzinfo=jetzt.tzinfo)
    if letzter_fehlversuch is not None:
        wiederholung = letzter_fehlversuch.astimezone(UTC) + WIEDERHOLUNG_NACH
        if wiederholung.timestamp() > termin.timestamp():
            termin = wiederholung.astimezone(jetzt.tzinfo)
    return termin


def ist_faellig(jetzt: datetime, naechster: datetime | None) -> bool:
    return naechster is not None and naechster.timestamp() <= jetzt.timestamp()


def schlafdauer(jetzt: datetime, naechster: datetime | None) -> float:
    """Sekunden bis zum naechsten Blick auf den Takt, hoechstens 5 Minuten."""
    hoechstens = MAX_SCHLAF.total_seconds()
    if naechster is None:
        return hoechstens
    return max(0.0, min(hoechstens, naechster.timestamp() - jetzt.timestamp()))
