"""Dateien der automatischen Sicherung im Host-Verzeichnis.

Gueltig ist nur ein vollstaendiges Paar regulaerer Dateien `photosort-JJJJ-MM-TT.dump` und
`photosort-JJJJ-MM-TT.bestand.txt` mit gueltigem Datum. Angefasst werden ausschliesslich Namen, die
diesem Muster per `fullmatch` folgen, und nie ueber einen Symlink: Fremde Dateien, Verzeichnisse
und Symlinks in der Ablage bleiben unberuehrt und ungezaehlt. Entsteht eine Sicherung, liegt sie
zuerst in `.arbeit/` (dasselbe Dateisystem, damit `rename` atomar ist) und wandert erst nach
bestandener Pruefung in die Ablage - die Bestandsdatei zuerst, die Sicherung zuletzt.
"""

from __future__ import annotations

import os
import re
import stat
from datetime import date
from pathlib import Path

ARBEIT = ".arbeit"
_NAME = re.compile(r"photosort-(\d{4}-\d{2}-\d{2})\.(dump|bestand\.txt)")
_DUMP = "dump"


class AblageFehler(Exception):
    """Die Ablage hat eine Form, in der der Lauf nichts anfassen darf."""


def name_dump(tag: date) -> str:
    return f"photosort-{tag.isoformat()}.dump"


def name_bestand(tag: date) -> str:
    return f"photosort-{tag.isoformat()}.bestand.txt"


def _muster(name: str) -> tuple[date, str] | None:
    treffer = _NAME.fullmatch(name)
    if treffer is None:
        return None
    try:
        tag = date.fromisoformat(treffer.group(1))
    except ValueError:
        return None
    return tag, treffer.group(2)


def _gemusterte_dateien(verzeichnis: Path) -> list[tuple[Path, date, str]]:
    """Regulaere Dateien mit Musternamen; ein Symlink ist nie eine regulaere Datei."""
    ergebnis: list[tuple[Path, date, str]] = []
    with os.scandir(verzeichnis) as eintraege:
        for eintrag in eintraege:
            muster = _muster(eintrag.name)
            if muster is not None and eintrag.is_file(follow_symlinks=False):
                ergebnis.append((Path(eintrag.path), *muster))
    return ergebnis


def vorbereiten(wurzel: Path) -> None:
    os.chmod(wurzel, 0o700)


def gueltige(wurzel: Path) -> dict[date, Path]:
    """Datum -> Sicherungsdatei jedes vollstaendigen Paares."""
    arten: dict[date, set[str]] = {}
    for _, tag, art in _gemusterte_dateien(wurzel):
        arten.setdefault(tag, set()).add(art)
    return {tag: wurzel / name_dump(tag) for tag, a in arten.items() if len(a) == 2}


def _arbeitsverzeichnis(wurzel: Path) -> Path:
    arbeit = wurzel / ARBEIT
    try:
        modus = arbeit.lstat().st_mode
    except FileNotFoundError:
        arbeit.mkdir(mode=0o700)
        return arbeit
    if not stat.S_ISDIR(modus):
        raise AblageFehler
    return arbeit


def reste_raeumen(wurzel: Path) -> None:
    """Entfernt Musterdateien in `.arbeit/` und jede Paarhaelfte ohne Gegenstueck in der Ablage."""
    for pfad, _, _ in _gemusterte_dateien(_arbeitsverzeichnis(wurzel)):
        pfad.unlink()
    dateien = _gemusterte_dateien(wurzel)
    vollstaendig = set(gueltige(wurzel))
    for pfad, tag, _ in dateien:
        if tag not in vollstaendig:
            pfad.unlink()


def arbeitsdateien(wurzel: Path, tag: date) -> tuple[Path, Path]:
    """(Sicherung, Bestandsausgabe) im Arbeitsverzeichnis."""
    arbeit = wurzel / ARBEIT
    return arbeit / name_dump(tag), arbeit / name_bestand(tag)


def bestand_schreiben(pfad: Path, inhalt: bytes) -> None:
    fd = os.open(pfad, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as datei:
        datei.write(inhalt)
        datei.flush()
        os.fsync(datei.fileno())


def uebernehmen(wurzel: Path, tag: date) -> None:
    """Legt das geprufte Paar in die Ablage: erst die Bestandsausgabe, die Sicherung zuletzt.

    Scheitert die zweite Umbenennung, liegt nur eine Paarhaelfte in der Ablage - kein gueltiges
    Paar, und der naechste Lauf raeumt sie."""
    dump, bestand = arbeitsdateien(wurzel, tag)
    for pfad in (dump, bestand):
        os.chmod(pfad, 0o600, follow_symlinks=False)
    os.replace(bestand, wurzel / name_bestand(tag))
    os.replace(dump, wurzel / name_dump(tag))


def aufraeumen(wurzel: Path, behalten: set[date]) -> None:
    for pfad, tag, _ in _gemusterte_dateien(wurzel):
        if tag not in behalten:
            pfad.unlink()
