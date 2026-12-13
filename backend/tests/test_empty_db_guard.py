"""Leerstart-Sperre (specs/features/0684-postgres-18-sicherung-und-umzug.md, Faelle G1-G8)."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

from photosort import empty_db_guard

MARKER = "Leerstart-Sperre:"
THUMB = "a" * 64 + "_thumbnail.jpg"


def _db(tmp_path: Path, *, schema: bool) -> str:
    path = tmp_path / "app.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE other (id INTEGER)")
    if schema:
        con.execute("CREATE TABLE alembic_version (version_num VARCHAR(32))")
    con.commit()
    con.close()
    return f"sqlite+aiosqlite:///{path}"


def _cache(tmp_path: Path, *names: str) -> Path:
    cache = tmp_path / "cache"
    cache.mkdir()
    for name in names:
        (cache / name).write_bytes(b"x")
    return cache


def test_g1_missing_schema_with_cached_copies_blocks(tmp_path, capsys):
    code = empty_db_guard.main(_db(tmp_path, schema=False), _cache(tmp_path, THUMB))
    err = capsys.readouterr().err
    assert code == 1
    assert err.startswith(MARKER)
    assert "docs/betrieb.md" in err
    assert "photo_cache" in err


def test_g2_missing_schema_empty_cache_starts(tmp_path, capsys):
    assert empty_db_guard.main(_db(tmp_path, schema=False), _cache(tmp_path)) == 0
    assert MARKER not in capsys.readouterr().err


def test_g3_missing_schema_missing_cache_starts(tmp_path):
    assert empty_db_guard.main(_db(tmp_path, schema=False), tmp_path / "fehlt") == 0


def test_g4_schema_present_with_cached_copies_starts(tmp_path, capsys):
    assert empty_db_guard.main(_db(tmp_path, schema=True), _cache(tmp_path, THUMB)) == 0
    assert MARKER not in capsys.readouterr().err


def test_g5_foreign_entries_do_not_count(tmp_path, capsys):
    cache = _cache(
        tmp_path,
        "README",
        THUMB + ".bak",
        "A" * 64 + "_thumbnail.jpg",
        "a" * 64 + "_thumbnail.jpg\n",
    )
    (cache / "lost+found").mkdir()
    assert empty_db_guard.main(_db(tmp_path, schema=False), cache) == 0
    assert MARKER not in capsys.readouterr().err


def test_g6_unreachable_database_fails_closed_without_url_or_path(tmp_path, capsys):
    # Port 1 auf der Loopback-Schnittstelle: die Verbindung wird sofort abgelehnt.
    url = "postgresql+psycopg://geheim-nutzer:geheim-kennwort@127.0.0.1:1/geheim-db"
    cache = _cache(tmp_path, THUMB)
    assert empty_db_guard.main(url, cache) == 2
    err = capsys.readouterr().err
    assert MARKER in err
    assert "geheim" not in err
    assert "127.0.0.1" not in err
    assert str(tmp_path) not in err


def test_g7_unreadable_cache_with_missing_schema_fails_closed(tmp_path, monkeypatch, capsys):
    url = _db(tmp_path, schema=False)
    cache = _cache(tmp_path, THUMB)

    def deny(_path: object) -> object:
        raise PermissionError("verweigert")

    monkeypatch.setattr(os, "scandir", deny)
    assert empty_db_guard.main(url, cache) == 2
    err = capsys.readouterr().err
    assert MARKER in err
    assert str(tmp_path) not in err


def test_g8_schema_present_cache_not_read(tmp_path, monkeypatch):
    url = _db(tmp_path, schema=True)

    def deny(_path: object) -> object:
        raise PermissionError("verweigert")

    monkeypatch.setattr(os, "scandir", deny)
    assert empty_db_guard.main(url, tmp_path) == 0


@pytest.mark.parametrize("variant", ["thumbnail", "display"])
def test_both_cached_variants_count(tmp_path, variant):
    name = "b" * 64 + f"_{variant}.jpg"
    assert empty_db_guard.main(_db(tmp_path, schema=False), _cache(tmp_path, name)) == 1
