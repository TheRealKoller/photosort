"""Leerstart-Sperre: verhindert, dass das Backend eine verlorene Datenbank still neu anlegt.

Laeuft vor `alembic upgrade head` (specs/features/0684-postgres-18-sicherung-und-umzug.md,
ADR 0158). Fehlt das Schema, waehrend der Bildcache Kopien dieser Instanz haelt, ist die Datenbank
verloren oder noch nicht wiederhergestellt - dann legt der Start weder Schema noch Konten an.

Exit-Codes: 0 = Start frei, 1 = gesperrt, 2 = nicht entscheidbar (faellt geschlossen aus).
Meldungen tragen nur den Fehlertyp, nie `DATABASE_URL` oder Pfade.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.exc import SQLAlchemyError

from photosort.db import make_engine
from photosort.thumbnails import CACHE_FILE_PATTERN

MARKER = "Leerstart-Sperre:"

BLOCKED_MESSAGE = (
    f"{MARKER} Die Datenbank hat kein Schema, der Bildcache enthaelt aber Bildkopien dieser "
    "Instanz - die Datenbank ist verloren oder noch nicht wiederhergestellt. Das Backend legt "
    "deshalb weder Schema noch Konten an. Auswege: (1) die Sicherung nach docs/betrieb.md "
    "wiederherstellen, oder (2) fuer einen bewusst leeren Neubeginn das Volume photo_cache leeren."
)


async def _has_schema(database_url: str) -> bool:
    engine = make_engine(database_url)
    try:
        async with engine.connect() as conn:
            return await conn.run_sync(lambda sync: inspect(sync).has_table("alembic_version"))
    finally:
        await engine.dispose()


def _cache_has_copies(cache_dir: Path) -> bool:
    """Bricht beim ersten passenden Namen ab; oeffnet, stat-et und folgt nichts."""
    try:
        with os.scandir(cache_dir) as entries:
            return any(CACHE_FILE_PATTERN.fullmatch(entry.name) for entry in entries)
    except FileNotFoundError:
        return False


def _undecidable(what: str, error: Exception) -> int:
    print(
        f"{MARKER} {what} nicht pruefbar ({type(error).__name__}); Start abgebrochen.",
        file=sys.stderr,
    )
    return 2


def main(database_url: str, cache_dir: Path | str) -> int:
    try:
        if asyncio.run(_has_schema(database_url)):
            return 0
    except (SQLAlchemyError, OSError) as error:
        return _undecidable("Datenbank", error)
    try:
        blocked = _cache_has_copies(Path(cache_dir))
    except OSError as error:
        return _undecidable("Bildcache", error)
    if blocked:
        print(BLOCKED_MESSAGE, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover - Einstieg im Container-Kommando
    from photosort.config import settings

    sys.exit(main(settings.database_url, settings.photo_cache_dir))
