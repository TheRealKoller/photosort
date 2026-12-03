"""specs/features/0044-projekte-loeschen.md / ADR 0062 - die beiden Metadaten-Tests.

Sie sind die tragende Zusicherung fuer Reihenfolge UND Vollstaendigkeit. Die Fremdschluessel-
Durchsetzung der Testdatenbank (Spec 0350) macht eine falsche Loeschreihenfolge zwar ebenfalls
laut, sie nennt aber nur die verletzte Zusage: welcher der beiden Saetze zu frueh lief, sagt erst
die Reihenfolgepruefung - und die greift auch dort, wo kein Datensatz die Kante verletzt.

Beide leiten ihre Erwartung aus `Base.metadata` ab und wiederholen keine Tabellenliste - auch
keine Ausnahmeliste fuer `users`/`fine_labels`: die beiden sind Fremdschluessel-ELTERN und fallen
aus der Erreichbarkeitsableitung automatisch heraus.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from sqlalchemy import event, select
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncSession

from photosort.db import Base
from photosort.models import (
    CriterionScoringRun,
    PersonReference,
    PhotoPersonCorrection,
    Project,
    ProjectOverviewSeen,
)
from photosort.persons import current_centroids
from photosort.project_deletion import collect_photo_cache_keys, delete_projects
from photosort.quality_weights import store_weights
from tests.project_graph import (
    GRAPH_MODEL_KEY,
    build_project_graph,
    count_rows,
    get_or_create_user,
    tables_reachable_from_projects,
)

_DELETE_TARGET = re.compile(r"\s*DELETE\s+FROM\s+\"?([a-z_]+)\"?", re.IGNORECASE)


@contextmanager
def _recorded_delete_targets() -> Iterator[list[str]]:
    """Die TATSAECHLICH abgesetzten DELETE-Anweisungen, in ihrer tatsaechlichen Reihenfolge.

    Bewusst ueber das `before_cursor_execute`-Ereignis der Engine und nicht ueber eine im Modul
    danebenstehende Konstante: eine Konstante und die ausgefuehrten Anweisungen driften, und
    geprueft gehoert, was das Modul tut."""
    targets: list[str] = []

    def _listener(
        conn: Any,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        executemany: bool,
    ) -> None:
        match = _DELETE_TARGET.match(statement)
        if match is not None:
            targets.append(match.group(1))

    event.listen(Engine, "before_cursor_execute", _listener)
    try:
        yield targets
    finally:
        event.remove(Engine, "before_cursor_execute", _listener)


async def test_delete_projects_issues_statements_in_metadata_foreign_key_order(
    db_session: AsyncSession,
) -> None:
    """Loeschreihenfolge == `reversed(Base.metadata.sorted_tables)`, eingeschraenkt auf die von
    `projects` erreichbaren Tabellen plus `projects` selbst."""
    graph = await build_project_graph(db_session, "Costa Rica")
    relevant = tables_reachable_from_projects() | {Project.__tablename__}
    expected = [
        table.name for table in reversed(Base.metadata.sorted_tables) if table.name in relevant
    ]

    with _recorded_delete_targets() as targets:
        await delete_projects(db_session, [graph.project_id])

    assert targets == expected, (
        "Die Loeschreihenfolge in project_deletion.py weicht von der Fremdschluessel-Reihenfolge "
        "aus Base.metadata ab."
    )


async def test_delete_projects_covers_every_table_reachable_from_projects(
    db_session: AsyncSession,
) -> None:
    """Vollstaendigkeit: keine ueber einen Fremdschluessel am Projekt haengende Tabelle fehlt."""
    graph = await build_project_graph(db_session, "Costa Rica")
    expected = tables_reachable_from_projects()

    with _recorded_delete_targets() as targets:
        await delete_projects(db_session, [graph.project_id])

    missing = expected - set(targets)
    assert not missing, (
        f"project_deletion.py loescht diese am Projekt haengenden Tabellen nicht: {sorted(missing)}"
    )
    assert set(targets) - expected == {Project.__tablename__}, (
        "project_deletion.py loescht eine Tabelle, die gar nicht am Projekt haengt."
    )


async def test_delete_projects_removes_every_row_of_the_given_project(
    db_session: AsyncSession,
) -> None:
    """Verhaltenstest gegen die echte In-Memory-DB: voller Datengraph zweier Projekte, Loeschung
    von Projekt A, danach Zeilenzaehlungen fuer beide."""
    kept = await build_project_graph(db_session, "Behalten")
    doomed = await build_project_graph(db_session, "Weg")
    await db_session.commit()

    await delete_projects(db_session, [doomed.project_id])
    await db_session.commit()

    # Spec 0600: der Graph traegt je Projekt ZWEI `export_photos` - die Fotozeile und eine
    # Begleitzeile. Beide muessen der Loeschung folgen, deshalb wird die Zahl hier erwartet.
    expected_rows = {table_name: 1 for table_name in tables_reachable_from_projects()}
    expected_rows["export_photos"] = 2
    for table_name in sorted(expected_rows):
        assert await count_rows(db_session, table_name) == expected_rows[table_name], (
            f"{table_name}: es sollte genau die Zeile von '{kept.project_name}' uebrig bleiben."
        )
    assert await count_rows(db_session, "projects") == 1
    # Projektuebergreifendes Vokabular und Nutzer bleiben unangetastet (ADR 0032).
    assert await count_rows(db_session, "fine_labels") == 1
    assert await count_rows(db_session, "users") == 1


class TestTheWeightSetsSurviveEveryProjectDeletion:
    """specs/features/0432-diagnose-und-gewichte-aus-der-nacharbeit.md, Auflage S13 in der
    GEGENRICHTUNG.

    Die beiden Metadaten-Tests oben pruefen, dass nichts VERGESSEN wird. Hier steht das
    Gegenstueck: Die beiden Gewichtstabellen duerfen ueberhaupt nicht auftauchen. Sie haengen an
    keinem Projekt, tragen sieben Zahlen und einen Nutzerverweis, keinen Foto-Bezug - und sie
    gelten global. Verschwaenden sie mit dem ersten geloeschten Projekt, rechnete jeder Lauf
    danach wieder mit den Startwerten, ohne dass irgendetwas das als Verlust auswiese."""

    _TABLES = ("quality_weight_sets", "quality_weight_entries")

    @pytest.mark.parametrize("table_name", _TABLES)
    def test_the_table_is_not_reachable_from_projects(self, table_name: str) -> None:
        assert table_name not in tables_reachable_from_projects()

    @pytest.mark.parametrize("table_name", _TABLES)
    async def test_the_deletion_issues_no_statement_against_the_table(
        self, db_session: AsyncSession, table_name: str
    ) -> None:
        graph = await build_project_graph(db_session, "Weg")

        with _recorded_delete_targets() as targets:
            await delete_projects(db_session, [graph.project_id])

        assert table_name not in targets

    async def test_a_stored_set_is_still_there_afterwards(self, db_session: AsyncSession) -> None:
        """Der Verhaltensnachweis daneben: Die Anweisungsliste allein bestuende auch gegen eine
        Kaskade, die die Zeilen ueber einen Fremdschluessel mitrisse."""
        graph = await build_project_graph(db_session, "Weg")
        user = await get_or_create_user(db_session)
        await store_weights(
            db_session,
            weights={"sharpness": 1.2},
            user_id=user.id,
            based_on_event_id=0,
        )
        await db_session.commit()

        await delete_projects(db_session, [graph.project_id])
        await db_session.commit()

        assert await count_rows(db_session, "quality_weight_sets") == 1
        assert await count_rows(db_session, "quality_weight_entries") == 1


class TestThePersonsSurviveEveryProjectDeletion:
    """S10: Die Festlegung ist GLOBAL. Die
    Projektloeschung nimmt Erkennungen und Korrekturen ihrer Fotos mit, laesst Personen und
    gezeigte Gesichter aber unberuehrt - auch wenn diese Gesichter von Fotos des geloeschten
    Projekts stammen."""

    _TABLES = ("persons", "person_references")

    @pytest.mark.parametrize("table_name", _TABLES)
    def test_the_table_is_not_reachable_from_projects(self, table_name: str) -> None:
        assert table_name not in tables_reachable_from_projects()

    async def test_detections_and_corrections_go_persons_and_references_stay(
        self, db_session: AsyncSession
    ) -> None:
        """Die Korrektur traegt Box und `reference_id` (Spec 0551): Sie faellt mit dem Foto, die
        verknuepfte Referenz bleibt stehen und wirkt weiter - jetzt ohne Fotobezug."""
        graph = await build_project_graph(db_session, "Weg")
        await db_session.commit()
        assert await count_rows(db_session, "photo_person_detections") == 1
        assert await count_rows(db_session, "photo_person_corrections") == 1
        linked = (await db_session.execute(select(PhotoPersonCorrection.reference_id))).scalar_one()
        assert linked is not None
        centroids_before = await current_centroids(db_session, model_key=GRAPH_MODEL_KEY)

        with _recorded_delete_targets() as targets:
            await delete_projects(db_session, [graph.project_id])
        await db_session.commit()

        assert "persons" not in targets
        assert "person_references" not in targets
        assert await count_rows(db_session, "photo_person_detections") == 0
        assert await count_rows(db_session, "photo_person_corrections") == 0
        assert await count_rows(db_session, "persons") == 1
        assert await count_rows(db_session, "person_references") == 2
        assert await db_session.get(PersonReference, linked) is not None
        assert await current_centroids(db_session, model_key=GRAPH_MODEL_KEY) == centroids_before


async def test_the_overview_seen_markers_of_both_persons_go_with_the_project(
    db_session: AsyncSession,
) -> None:
    """Der Merker "Ablaufuebersicht gesehen" haengt an Person UND Projekt. Mit dem Projekt
    verschwinden die Zeilen beider Personen; die Zeilen des behaltenen Projekts und die Personen
    selbst bleiben."""
    kept = await build_project_graph(db_session, "Behalten")
    doomed = await build_project_graph(db_session, "Weg")
    other = await get_or_create_user(db_session, "zweite-person")
    db_session.add_all(
        [
            ProjectOverviewSeen(user_id=other.id, project_id=kept.project_id),
            ProjectOverviewSeen(user_id=other.id, project_id=doomed.project_id),
        ]
    )
    await db_session.commit()
    assert await count_rows(db_session, "project_overview_seen") == 4

    await delete_projects(db_session, [doomed.project_id])
    await db_session.commit()

    remaining = (
        await db_session.execute(select(ProjectOverviewSeen.project_id).distinct())
    ).scalars()
    assert list(remaining) == [kept.project_id]
    assert await count_rows(db_session, "project_overview_seen") == 2
    assert await count_rows(db_session, "users") == 2


async def test_delete_projects_without_ids_deletes_nothing(db_session: AsyncSession) -> None:
    kept = await build_project_graph(db_session, "Behalten")
    await db_session.commit()

    await delete_projects(db_session, [])
    await db_session.commit()

    assert await count_rows(db_session, "projects") == 1
    assert await count_rows(db_session, "photos") == 1
    assert kept.project_id is not None


async def test_delete_projects_returns_deleted_row_counts_per_table(
    db_session: AsyncSession,
) -> None:
    """Die Rueckgabe ist die Grundlage der INFO-Logzeile des Endpunkts."""
    graph = await build_project_graph(db_session, "Weg")
    await db_session.commit()

    deleted = await delete_projects(db_session, [graph.project_id])
    await db_session.commit()

    assert deleted["projects"] == 1
    assert deleted["photos"] == 1
    assert deleted["photo_rankings"] == 1
    assert deleted["events"] == 1
    assert set(deleted) == tables_reachable_from_projects() | {"projects"}


async def test_collect_photo_cache_keys_returns_id_and_etag_of_project_photos(
    db_session: AsyncSession,
) -> None:
    kept = await build_project_graph(db_session, "Behalten")
    doomed = await build_project_graph(db_session, "Weg")
    await db_session.commit()

    keys = await collect_photo_cache_keys(db_session, [doomed.project_id])

    assert keys == [(doomed.photo_id, doomed.photo_etag)]
    assert (kept.photo_id, kept.photo_etag) not in keys


async def test_collect_photo_cache_keys_without_ids_is_empty(db_session: AsyncSession) -> None:
    await build_project_graph(db_session, "Behalten")
    await db_session.commit()

    assert await collect_photo_cache_keys(db_session, []) == []


async def test_a_project_with_a_linked_remote_run_stays_fully_deletable(
    db_session: AsyncSession,
) -> None:
    """specs/features/0348-klassifizierungs-transparenz.md, decisions/0068-klassifizierungslauf-
    vier-teilschritte-und-laufeigene-cloud-bilanz.md Punkt 3: der neue Fremdschluessel
    `criterion_scoring_runs.remote_category_classification_run_id` zieht eine KANTE ZWISCHEN zwei
    Tabellen, die bisher nur ueber `projects` verbunden waren.

    Die Loeschreihenfolge in project_deletion.py passt bereits (`criterion_scoring_runs` VOR
    `remote_category_classification_runs`) - dieser Testfall haelt fest, dass das eine Zusage ist
    und kein Zufall. Ohne ihn liesse sich die Reihenfolge spaeter umsortieren: Die Durchsetzung
    der Testdatenbank (Spec 0350) macht den Fehler zwar inzwischen laut, sie nennt aber nur die
    verletzte Kante - welcher der beiden Saetze zu frueh lief, sagt erst die REIHENFOLGE der
    abgesetzten Anweisungen, und die greift auch dann, wenn kein Datensatz die Kante verletzt."""
    graph = await build_project_graph(db_session, "Costa Rica")
    await db_session.commit()

    linked = (
        (
            await db_session.execute(
                select(CriterionScoringRun).where(
                    CriterionScoringRun.project_id == graph.project_id
                )
            )
        )
        .scalars()
        .one()
    )
    assert linked.remote_category_classification_run_id is not None, (
        "Der Testgraph muss den Fremdschluessel setzen, sonst prueft dieser Fall nichts."
    )

    with _recorded_delete_targets() as targets:
        await delete_projects(db_session, [graph.project_id])
    await db_session.commit()

    assert targets.index("criterion_scoring_runs") < targets.index(
        "remote_category_classification_runs"
    )
    assert await count_rows(db_session, "criterion_scoring_runs") == 0
    assert await count_rows(db_session, "remote_category_classification_runs") == 0
