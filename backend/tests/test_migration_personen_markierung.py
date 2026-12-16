"""Migration 0689: Personen-Markierung, Slot-Entfall, Indizes und bedingter Downgrade."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import Connection, Engine, create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from tests.support.migration import apply_migration, load_migration_module

_MIGRATION_PATH = (
    Path(__file__).resolve().parent.parent
    / "alembic"
    / "versions"
    / "38a3149713d5_personen_markierung.py"
)
_SECRET_NAME = "Geheimname-Annabell"


def _create_pre_migration_schema(connection: Connection) -> None:
    connection.execute(
        text(
            "CREATE TABLE persons ("
            "id INTEGER NOT NULL PRIMARY KEY, "
            "slot SMALLINT NOT NULL, "
            "name VARCHAR NOT NULL, "
            "name_key VARCHAR NOT NULL, "
            "created_at DATETIME, "
            "CONSTRAINT ck_persons_slot CHECK (slot IN (1, 2)), "
            "CONSTRAINT uq_persons_slot UNIQUE (slot), "
            "CONSTRAINT uq_persons_name_key UNIQUE (name_key))"
        )
    )
    for table in (
        "person_references",
        "photo_person_detections",
        "photo_person_corrections",
    ):
        connection.execute(
            text(
                f"CREATE TABLE {table} ("
                "id INTEGER NOT NULL PRIMARY KEY, person_id INTEGER NOT NULL)"
            )
        )


def _upgraded(tmp_path: Path, rows: list[tuple[int, int, str]] | None = None) -> Engine:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    with engine.begin() as connection:
        _create_pre_migration_schema(connection)
        for person_id, slot, name in rows or []:
            connection.execute(
                text(
                    "INSERT INTO persons (id, slot, name, name_key) "
                    "VALUES (:id, :slot, :name, :key)"
                ),
                {"id": person_id, "slot": slot, "name": name, "key": name.casefold()},
            )
        apply_migration(connection, "upgrade", path=_MIGRATION_PATH)
    engine.dispose()
    return engine


def test_the_revision_chains_onto_the_previous_head() -> None:
    module = load_migration_module(_MIGRATION_PATH)

    assert module.revision == "38a3149713d5"
    assert module.down_revision == "3b988c63b6cd"


def test_upgrade_keeps_rows_sets_the_marking_and_replaces_the_slot(tmp_path: Path) -> None:
    engine = _upgraded(tmp_path, [(1, 1, _SECRET_NAME), (2, 2, "Berta")])
    with engine.connect() as connection:
        inspector = inspect(connection)
        columns = {column["name"] for column in inspector.get_columns("persons")}
        rows = connection.execute(
            text("SELECT id, name, consider_in_album FROM persons ORDER BY id")
        ).all()
        indexes = {
            table: {index["name"] for index in inspector.get_indexes(table)}
            for table in (
                "person_references",
                "photo_person_detections",
                "photo_person_corrections",
            )
        }
        unique = {
            (entry["name"], tuple(entry["column_names"]))
            for entry in inspector.get_unique_constraints("persons")
        }
        checks = {entry["name"] for entry in inspector.get_check_constraints("persons")}

    assert columns == {"id", "name", "name_key", "consider_in_album", "created_at"}
    assert [tuple(row) for row in rows] == [
        (1, _SECRET_NAME, 1),
        (2, "Berta", 1),
    ]
    assert indexes == {
        "person_references": {"ix_person_references_person_id"},
        "photo_person_detections": {"ix_photo_person_detections_person_id"},
        "photo_person_corrections": {"ix_photo_person_corrections_person_id"},
    }
    assert unique == {("uq_persons_name_key", ("name_key",))}
    assert checks == set()

    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO persons (id, name, name_key) VALUES (3, 'Neu', 'neu')")
        )
        new_row = connection.execute(
            text("SELECT consider_in_album FROM persons WHERE id = 3")
        ).scalar_one()
    assert new_row == 0


def test_the_unique_name_survives_the_upgrade(tmp_path: Path) -> None:
    engine = _upgraded(tmp_path, [(1, 1, "Anna")])
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text("INSERT INTO persons (id, name, name_key) VALUES (2, 'ANNA', 'anna')")
        )


def test_downgrade_refuses_above_two_persons_without_changing_anything(tmp_path: Path) -> None:
    engine = _upgraded(tmp_path, [(1, 1, "Anna"), (2, 2, "Berta")])
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO persons (id, name, name_key) VALUES (3, 'Clara', 'clara')")
        )
        before_columns = {column["name"] for column in inspect(connection).get_columns("persons")}
        before_rows = connection.execute(
            text("SELECT id, name, consider_in_album FROM persons ORDER BY id")
        ).all()

    with pytest.raises(RuntimeError), engine.begin() as connection:
        apply_migration(connection, "downgrade", path=_MIGRATION_PATH)

    with engine.connect() as connection:
        after_columns = {column["name"] for column in inspect(connection).get_columns("persons")}
        after_rows = connection.execute(
            text("SELECT id, name, consider_in_album FROM persons ORDER BY id")
        ).all()
        indexes = {
            index["name"]
            for table in (
                "person_references",
                "photo_person_detections",
                "photo_person_corrections",
            )
            for index in inspect(connection).get_indexes(table)
        }
    assert after_columns == before_columns
    assert [tuple(row) for row in after_rows] == [tuple(row) for row in before_rows]
    assert len(indexes) == 3


def test_downgrade_restores_slots_in_id_order_for_at_most_two(tmp_path: Path) -> None:
    engine = _upgraded(tmp_path, [(4, 1, "Anna"), (7, 2, "Berta")])
    with engine.begin() as connection:
        apply_migration(connection, "downgrade", path=_MIGRATION_PATH)

    with engine.connect() as connection:
        inspector = inspect(connection)
        columns = {column["name"] for column in inspector.get_columns("persons")}
        rows = connection.execute(text("SELECT id, slot FROM persons ORDER BY id")).all()
        indexes = {
            index["name"]
            for table in (
                "person_references",
                "photo_person_detections",
                "photo_person_corrections",
            )
            for index in inspector.get_indexes(table)
        }
    assert columns == {"id", "slot", "name", "name_key", "created_at"}
    assert [tuple(row) for row in rows] == [(4, 1), (7, 2)]
    assert indexes == set()

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text("INSERT INTO persons (id, slot, name, name_key) VALUES (8, 1, 'Clara', 'clara')")
        )
