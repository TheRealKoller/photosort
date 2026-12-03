"""Die Migration der RAW-Begleitdateien: `kind` auf `export_photos`, drei Spalten auf `export_runs`.

Die VORIGE Revision (`9bd6dbcb9784`) bleibt unveraendert - `test_migration_export_tagesordner.py`
prueft sie weiterhin auf ihrem eigenen Stand. Diese Datei prueft die ADDITIVE Revision darauf.

DIE ZUSAGEN, die hier strukturell geprueft werden:
- `export_photos.kind` ist NOT NULL mit Server-Vorgabe `photo`; Bestandszeilen lesen sich damit
  als Fotozeile, nie als Begleitdatei.
- `export_runs.include_raw` ist NOT NULL mit Server-Vorgabe `false`; die beiden RAW-Zaehler sind
  NOT NULL mit Server-Vorgabe `0`. Bestands laeufe behaupten damit weder eine Wahl noch eine Zahl.
- Der `downgrade` droppt alle vier Spalten und laesst die Zeilen stehen.
- Die Migration gibt nichts aus: Namen und Pfade gehoeren nicht ins CI-Log.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import Connection, create_engine, inspect, text

from tests.support.migration import apply_migration, load_migration_module

_MIGRATION_FILENAME = "3b988c63b6cd_export_raw_partner.py"
_MIGRATION_PATH = (
    Path(__file__).resolve().parent.parent / "alembic" / "versions" / _MIGRATION_FILENAME
)

_RUN_TABLE = "export_runs"
_PHOTO_TABLE = "export_photos"
_RUN_BASE_COLUMNS = {
    "id",
    "project_id",
    "status",
    "started_at",
    "finished_at",
    "target_path",
    "photo_count",
    "exported_count",
    "failed_count",
    "error_message",
    "last_progress_at",
    "cancel_requested_at",
}
_PHOTO_BASE_COLUMNS = {
    "id",
    "export_run_id",
    "photo_id",
    "relative_path",
    "destination_path",
    "copied",
    "error",
}
_NEW_RUN_COLUMNS = {"include_raw", "raw_count", "raw_exported_count"}


def _create_pre_migration_schema(connection: Connection) -> None:
    """Der Stand unmittelbar VOR dieser Revision - `9bd6dbcb9784`."""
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
    connection.execute(
        text(
            "CREATE TABLE export_photos ("
            "id INTEGER NOT NULL PRIMARY KEY, "
            "export_run_id INTEGER NOT NULL, "
            "photo_id INTEGER, "
            "relative_path VARCHAR NOT NULL, "
            "destination_path VARCHAR NOT NULL, "
            "copied BOOLEAN NOT NULL DEFAULT 0, "
            "error VARCHAR, "
            "CONSTRAINT fk_export_photos_export_run_id "
            "FOREIGN KEY(export_run_id) REFERENCES export_runs (id), "
            "CONSTRAINT fk_export_photos_photo_id "
            "FOREIGN KEY(photo_id) REFERENCES photos (id) ON DELETE SET NULL)"
        )
    )


def _columns(connection: Connection, table: str) -> dict[str, dict[str, object]]:
    return {column["name"]: column for column in inspect(connection).get_columns(table)}


def _seed(connection: Connection) -> None:
    connection.execute(
        text("INSERT INTO export_runs (id, project_id, status) VALUES (1, 1, 'SUCCESS')")
    )
    connection.execute(
        text(
            "INSERT INTO export_photos "
            "(id, export_run_id, relative_path, destination_path, copied) "
            "VALUES (10, 1, 'Tag1/a.jpg', '2026-11-01/2026-11-01_001.jpg', 1)"
        )
    )


def test_revision_chains_onto_the_current_head() -> None:
    module = load_migration_module(_MIGRATION_PATH)

    assert module.down_revision == "9bd6dbcb9784"


def test_the_upgrade_adds_the_kind_column_and_the_three_run_columns(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)

        run_columns = _columns(connection, _RUN_TABLE)
        photo_columns = _columns(connection, _PHOTO_TABLE)

    assert set(run_columns) == _RUN_BASE_COLUMNS | _NEW_RUN_COLUMNS
    assert set(photo_columns) == _PHOTO_BASE_COLUMNS | {"kind"}


def test_all_four_columns_are_not_null_after_the_upgrade(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)

        run_columns = _columns(connection, _RUN_TABLE)
        photo_columns = _columns(connection, _PHOTO_TABLE)

    for name in _NEW_RUN_COLUMNS:
        assert not run_columns[name]["nullable"], name
    assert not photo_columns["kind"]["nullable"]


def test_an_existing_row_reads_as_photo_false_zero_zero(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        _seed(connection)
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)

        kind = connection.execute(text("SELECT kind FROM export_photos WHERE id = 10")).scalar_one()
        include_raw, raw_count, raw_exported_count = connection.execute(
            text("SELECT include_raw, raw_count, raw_exported_count FROM export_runs WHERE id = 1")
        ).one()

    assert kind == "photo"
    assert include_raw in (0, False)
    assert raw_count == 0
    assert raw_exported_count == 0


def test_the_server_defaults_hold_for_an_insert_without_the_new_columns(tmp_path: Path) -> None:
    """Ein INSERT ohne die Spalten belegt die Vorgaben wirklich - ein nur im Modell gesetzter
    Default liefe an Zeilen vorbei, die die Migration selbst nicht anlegt."""
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)
        connection.execute(
            text("INSERT INTO export_runs (id, project_id, status) VALUES (2, 1, 'SUCCESS')")
        )
        connection.execute(
            text(
                "INSERT INTO export_photos "
                "(id, export_run_id, relative_path, destination_path) "
                "VALUES (11, 2, 'Tag1/b.jpg', '2026-11-01/2026-11-01_002.jpg')"
            )
        )
        kind = connection.execute(text("SELECT kind FROM export_photos WHERE id = 11")).scalar_one()
        include_raw, raw_count = connection.execute(
            text("SELECT include_raw, raw_count FROM export_runs WHERE id = 2")
        ).one()

    assert kind == "photo"
    assert include_raw in (0, False)
    assert raw_count == 0


def test_the_upgrade_prints_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        _seed(connection)
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_the_downgrade_drops_the_four_columns_and_keeps_the_rows(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        _seed(connection)
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)
        apply_migration(connection, "downgrade", path=_MIGRATION_PATH)

        run_columns = _columns(connection, _RUN_TABLE)
        photo_columns = _columns(connection, _PHOTO_TABLE)
        remaining = connection.execute(text("SELECT count(*) FROM export_photos")).scalar_one()

    assert set(run_columns) == _RUN_BASE_COLUMNS
    assert set(photo_columns) == _PHOTO_BASE_COLUMNS
    assert remaining == 1
