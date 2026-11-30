"""Die Migration des Tagesordner-Exports: `destination_path` und `copied` auf `export_photos`.

Die ALTE Migration (`0b9d6f8d620b`) bleibt unveraendert - `test_migration_export.py` prueft sie
weiterhin auf ihrem eigenen Stand. Diese Datei prueft die ADDITIVE Revision darauf.

DIE ZUSAGEN, die hier strukturell geprueft werden:
- `destination_path` ist nach dem Lauf NOT NULL und traegt den eingefrorenen Quellpfad.
- `copied` ist NOT NULL mit Server-Vorgabe `false` und wird nur fuer Zeilen ohne Fehler in einem
  `success`-Lauf `true` - fuer `failed`/`cancelled` ist der Kopierstand nicht bekannt.
- Der `downgrade` droppt beide Spalten und laesst die Zeilen stehen.
- Die Migration gibt nichts aus: Pfade und Namen gehoeren nicht ins CI-Log.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import Connection, create_engine, inspect, text

from tests.support.migration import apply_migration, load_migration_module

_MIGRATION_FILENAME = "9bd6dbcb9784_export_tagesordner.py"
_MIGRATION_PATH = (
    Path(__file__).resolve().parent.parent / "alembic" / "versions" / _MIGRATION_FILENAME
)

_PHOTO_TABLE = "export_photos"
_BASE_COLUMNS = {"id", "export_run_id", "photo_id", "relative_path", "error"}


def _create_pre_migration_schema(connection: Connection) -> None:
    """Der Stand unmittelbar VOR dieser Revision - die Exporttabellen aus `0b9d6f8d620b`."""
    connection.execute(
        text(
            "CREATE TABLE export_runs ("
            "id INTEGER NOT NULL PRIMARY KEY, "
            "project_id INTEGER NOT NULL, "
            "status VARCHAR(20) NOT NULL, "
            "started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, "
            "finished_at DATETIME, "
            "target_path VARCHAR, "
            "photo_count INTEGER NOT NULL DEFAULT 0, "
            "exported_count INTEGER NOT NULL DEFAULT 0, "
            "failed_count INTEGER NOT NULL DEFAULT 0, "
            "error_message VARCHAR, "
            "last_progress_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, "
            "cancel_requested_at DATETIME)"
        )
    )
    # `export_photos.photo_id` zeigt darauf; Alembics Batch-Modus reflektiert die Tabelle und
    # braucht sie im Nachbau.
    connection.execute(
        text(
            "CREATE TABLE photos ("
            "id INTEGER NOT NULL PRIMARY KEY, "
            "project_id INTEGER NOT NULL, "
            "relative_path VARCHAR NOT NULL)"
        )
    )
    connection.execute(
        text(
            "CREATE TABLE export_photos ("
            "id INTEGER NOT NULL PRIMARY KEY, "
            "export_run_id INTEGER NOT NULL, "
            "photo_id INTEGER, "
            "relative_path VARCHAR NOT NULL, "
            "error VARCHAR, "
            "CONSTRAINT fk_export_photos_export_run_id "
            "FOREIGN KEY(export_run_id) REFERENCES export_runs (id), "
            "CONSTRAINT fk_export_photos_photo_id "
            "FOREIGN KEY(photo_id) REFERENCES photos (id) ON DELETE SET NULL)"
        )
    )


def _columns(connection: Connection, table: str) -> dict[str, dict[str, object]]:
    return {column["name"]: column for column in inspect(connection).get_columns(table)}


def _rows(connection: Connection) -> list[tuple[int, str, object, object]]:
    return [
        (row[0], row[1], row[2], row[3])
        for row in connection.execute(
            text(
                "SELECT id, relative_path, destination_path, copied FROM export_photos ORDER BY id"
            )
        )
    ]


def test_revision_chains_onto_the_current_head() -> None:
    module = load_migration_module(_MIGRATION_PATH)

    assert module.down_revision == "d5f455e276c7"


def test_the_upgrade_adds_exactly_the_two_columns(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)

        columns = _columns(connection, _PHOTO_TABLE)

    assert set(columns) == _BASE_COLUMNS | {"destination_path", "copied"}


def test_destination_path_and_copied_are_not_null_after_the_upgrade(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)

        columns = _columns(connection, _PHOTO_TABLE)

    assert not columns["destination_path"]["nullable"]
    assert not columns["copied"]["nullable"]


def test_copied_keeps_the_server_default_false(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)

        columns = _columns(connection, _PHOTO_TABLE)
        # Ein INSERT ohne die Spalte belegt die Vorgabe wirklich - ein nur im Modell gesetzter
        # Default liefe an Zeilen vorbei, die die Migration selbst anlegt.
        connection.execute(
            text(
                "INSERT INTO export_photos (id, export_run_id, relative_path, destination_path) "
                "VALUES (99, 1, 'a.jpg', '2026-11-01/a.jpg')"
            )
        )
        inserted = connection.execute(
            text("SELECT copied FROM export_photos WHERE id = 99")
        ).scalar_one()

    assert columns["copied"]["default"] is not None
    assert inserted in (0, False)


def _seed(connection: Connection) -> None:
    """Zwei Laeufe je Status und vier Zeilen mit der Backfill-Matrix."""
    statuses = [(1, "success"), (2, "failed"), (3, "cancelled")]
    for run_id, status in statuses:
        connection.execute(
            text("INSERT INTO export_runs (id, project_id, status) VALUES (:id, 1, :status)"),
            {"id": run_id, "status": status},
        )
    rows = [
        # id, run, path, error
        (10, 1, "Tag1/a.jpg", None),
        (11, 1, "Tag1/b.jpg", "COPY kaputt"),
        (12, 2, "Tag2/c.jpg", None),
        (13, 3, "Tag2/d.jpg", None),
    ]
    for row_id, run_id, path, error in rows:
        connection.execute(
            text(
                "INSERT INTO export_photos (id, export_run_id, relative_path, error) "
                "VALUES (:id, :run, :path, :error)"
            ),
            {"id": row_id, "run": run_id, "path": path, "error": error},
        )


def test_the_backfill_copies_relative_path_and_sets_copied_only_for_a_clean_success(
    tmp_path: Path,
) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        _seed(connection)
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)

        rows = _rows(connection)

    assert rows == [
        (10, "Tag1/a.jpg", "Tag1/a.jpg", True),
        (11, "Tag1/b.jpg", "Tag1/b.jpg", False),
        (12, "Tag2/c.jpg", "Tag2/c.jpg", False),
        (13, "Tag2/d.jpg", "Tag2/d.jpg", False),
    ]


def test_the_upgrade_prints_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        _seed(connection)
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_the_downgrade_drops_both_columns_and_keeps_the_rows(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        _seed(connection)
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)
        apply_migration(connection, "downgrade", path=_MIGRATION_PATH)

        columns = _columns(connection, _PHOTO_TABLE)
        remaining = connection.execute(text("SELECT count(*) FROM export_photos")).scalar_one()

    assert set(columns) == _BASE_COLUMNS
    assert remaining == 4
