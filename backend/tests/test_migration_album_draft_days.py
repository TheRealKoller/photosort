"""Die Migration des Tagesstands im Album-Entwurf: `album_draft_collapsed_days` und
`album_draft_done_days`.

Je Tabelle traegt eine Zeile die ganze Aussage `(Person, Projekt, Kalendertag)`; ihre Abwesenheit
heisst "aufgeklappt" bzw. "nicht erledigt". Die Migration schreibt keine Zeile - bestehende
Projekte starten damit aufgeklappt und unmarkiert.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import Connection, create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from tests.support.migration import apply_migration, load_migration_module

_MIGRATION_FILENAME = "d5f455e276c7_album_entwurf_tagesstand.py"
_MIGRATION_PATH = (
    Path(__file__).resolve().parent.parent / "alembic" / "versions" / _MIGRATION_FILENAME
)

_COLLAPSED = "album_draft_collapsed_days"
_DONE = "album_draft_done_days"
_TABLES = (_COLLAPSED, _DONE)


def _create_pre_migration_schema(connection: Connection) -> None:
    """Minimaler Nachbau des Schema-Stands unmittelbar VOR dieser Migration - nur die beiden
    Tabellen, auf die die Fremdschluessel zeigen."""
    connection.execute(
        text(
            "CREATE TABLE users (id INTEGER NOT NULL PRIMARY KEY, username VARCHAR NOT NULL, "
            "password_hash VARCHAR NOT NULL)"
        )
    )
    connection.execute(
        text("CREATE TABLE projects (id INTEGER NOT NULL PRIMARY KEY, name VARCHAR NOT NULL)")
    )


def _migrated(tmp_path: Path) -> tuple[object, Connection]:
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    connection = engine.connect()
    _create_pre_migration_schema(connection)
    apply_migration(connection, "upgrade", path=_MIGRATION_PATH)
    return engine, connection


def test_revision_chains_onto_the_current_head() -> None:
    """`down_revision` gegen den zum Umsetzungszeitpunkt TATSAECHLICHEN Head. Die Kette selbst
    prueft `test_migration_chain.py`."""
    module = load_migration_module(_MIGRATION_PATH)

    assert module.revision == "d5f455e276c7"
    assert module.down_revision == "2be43c4b5fb7"


@pytest.mark.parametrize("table", _TABLES)
def test_the_upgrade_creates_the_table_with_exactly_three_columns(
    tmp_path: Path, table: str
) -> None:
    """GLEICHHEIT der Spaltenmenge: Kein Zeitstempel, keine weitere Spalte - es gibt nichts, was
    verfallen koennte."""
    _, connection = _migrated(tmp_path)
    with connection:
        columns = {column["name"] for column in inspect(connection).get_columns(table)}

    assert columns == {"user_id", "project_id", "day"}


@pytest.mark.parametrize("table", _TABLES)
def test_the_day_is_a_date_column_of_the_primary_key(tmp_path: Path, table: str) -> None:
    """Der Tag ist ein Kalendertag als `DATE`, nicht ein String und nicht ein Event-Verweis."""
    _, connection = _migrated(tmp_path)
    with connection:
        inspector = inspect(connection)
        day = next(column for column in inspector.get_columns(table) if column["name"] == "day")
        primary_key = inspector.get_pk_constraint(table)

    assert day["type"].__class__.__name__.upper() == "DATE"
    assert sorted(primary_key["constrained_columns"]) == ["day", "project_id", "user_id"]


@pytest.mark.parametrize("table", _TABLES)
def test_both_columns_carry_named_foreign_keys(tmp_path: Path, table: str) -> None:
    _, connection = _migrated(tmp_path)
    with connection:
        foreign_keys = {fk["name"]: fk for fk in inspect(connection).get_foreign_keys(table)}

    assert set(foreign_keys) == {f"fk_{table}_user_id", f"fk_{table}_project_id"}
    assert foreign_keys[f"fk_{table}_user_id"]["referred_table"] == "users"
    assert foreign_keys[f"fk_{table}_user_id"]["constrained_columns"] == ["user_id"]
    assert foreign_keys[f"fk_{table}_project_id"]["referred_table"] == "projects"
    assert foreign_keys[f"fk_{table}_project_id"]["constrained_columns"] == ["project_id"]


@pytest.mark.parametrize("table", _TABLES)
def test_the_upgrade_writes_no_row(tmp_path: Path, table: str) -> None:
    """Bestehende Projekte starten aufgeklappt und unmarkiert: Die Migration legt keine Zeile an."""
    _, connection = _migrated(tmp_path)
    with connection:
        count = connection.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()  # noqa: S608

    assert count == 0


@pytest.mark.parametrize("table", _TABLES)
def test_a_second_row_for_the_same_triple_is_structurally_impossible(
    tmp_path: Path, table: str
) -> None:
    _, connection = _migrated(tmp_path)
    with connection:
        connection.execute(
            text(f"INSERT INTO {table} (user_id, project_id, day) VALUES (1, 1, '2026-07-20')")  # noqa: S608
        )
        with pytest.raises(IntegrityError):
            connection.execute(
                text(f"INSERT INTO {table} (user_id, project_id, day) VALUES (1, 1, '2026-07-20')")  # noqa: S608
            )


@pytest.mark.parametrize("table", _TABLES)
def test_the_same_day_is_free_for_two_persons_and_two_days_for_one_person(
    tmp_path: Path, table: str
) -> None:
    """Der Tag ist je Person und Projekt eigen - die eine Zeile der anderen Person ist keine
    Kollision."""
    _, connection = _migrated(tmp_path)
    with connection:
        connection.execute(
            text(f"INSERT INTO {table} (user_id, project_id, day) VALUES (1, 1, '2026-07-20')")  # noqa: S608
        )
        connection.execute(
            text(f"INSERT INTO {table} (user_id, project_id, day) VALUES (2, 1, '2026-07-20')")  # noqa: S608
        )
        connection.execute(
            text(f"INSERT INTO {table} (user_id, project_id, day) VALUES (1, 1, '2026-07-21')")  # noqa: S608
        )
        count = connection.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()  # noqa: S608

    assert count == 3


def test_the_downgrade_drops_both_tables(tmp_path: Path) -> None:
    _, connection = _migrated(tmp_path)
    with connection:
        apply_migration(connection, "downgrade", path=_MIGRATION_PATH)
        tables = set(inspect(connection).get_table_names())

    assert not (set(_TABLES) & tables)
