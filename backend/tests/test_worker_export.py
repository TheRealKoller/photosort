"""Der Export-Worker (`run_export`): der erste Schreibpfad auf OpenCloud.

Der Fake ist AUFZEICHNEND - welche Schreiboperation mit welchem Zielpfad abgesetzt wurde. Das ist
das erste Mal, dass Tests pruefen, *was wohin* geschrieben wird, nicht nur *was* gelesen (Spec
0263, Teststrategie). Kein Test erreicht ein Netz (bestehende Socket-Sperre in conftest.py).
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

import photosort.worker._runs as runs_module
from photosort.config import settings
from photosort.db import make_session_factory
from photosort.export_plan import UNSUPPORTED_EXTENSION_ERROR
from photosort.models import (
    CriterionScoringRun,
    Event,
    ExportPhoto,
    ExportPhotoKind,
    ExportRun,
    ExportRunStatus,
    FinalSelectionDecision,
    Photo,
    PhotoRanking,
    Project,
    User,
)
from photosort.opencloud.client import Drive, OpenCloudError, join_remote_path
from photosort.opencloud.webdav_xml import DavEntry
from photosort.worker import (
    build_export_folder_name,
    run_export,
    sanitize_project_name,
)
from photosort.worker import export as export_module
from tests.event_rows import event_id_of_run
from tests.support import add_photo, add_successful_run, make_project, make_user

DRIVE = Drive(
    id="drive-1",
    name="Family",
    drive_type="project",
    webdav_url="https://cloud.example.com/dav/spaces/drive-1",
)


class RecordingExportClient:
    def __init__(
        self,
        *,
        fail_mkcol: set[str] | None = None,
        fail_copy: set[str] | None = None,
        fail_drive: bool = False,
        drive_id: str = DRIVE.id,
        folder_entries: dict[str, list[DavEntry]] | None = None,
        fail_folders: set[str] | None = None,
    ) -> None:
        self.mkcol_calls: list[str] = []
        self.copy_calls: list[tuple[str, str]] = []
        self.list_calls: list[tuple[str, str]] = []
        self._fail_mkcol = fail_mkcol or set()
        self._fail_copy = fail_copy or set()
        self._fail_drive = fail_drive
        self._drive_id = drive_id
        self._folder_entries = folder_entries or {}
        self._fail_folders = fail_folders or set()

    async def resolve_drive(self, name: str | None) -> Drive:
        if self._fail_drive:
            raise OpenCloudError("OpenCloud nicht erreichbar")
        return Drive(
            id=self._drive_id,
            name="Family",
            drive_type="project",
            webdav_url=DRIVE.webdav_url,
        )

    async def mkcol(self, webdav_url: str, path: str) -> None:
        self.mkcol_calls.append(path)
        if path in self._fail_mkcol:
            raise OpenCloudError("MKCOL fehlgeschlagen")

    async def copy(self, webdav_url: str, source_path: str, dest_url: str) -> None:
        # Dieselbe Quellabwehr wie `join_remote_path`: ein `..`-Segment scheitert als
        # Einzelfehler, nie als Laufabbruch.
        if ".." in source_path.split("/"):
            raise OpenCloudError("Ungültiger Pfad: enthält nicht erlaubte '..'-Segmente.")
        self.copy_calls.append((source_path, dest_url))
        if source_path in self._fail_copy:
            raise OpenCloudError("COPY fehlgeschlagen")

    async def list_folder(
        self, webdav_url: str, path: str = "", depth: str = "1"
    ) -> list[DavEntry]:
        self.list_calls.append((path, depth))
        if path in self._fail_folders:
            raise OpenCloudError("Listing kaputt")
        return list(self._folder_entries.get(path, []))


def dav(name: str, *, is_collection: bool = False) -> DavEntry:
    return DavEntry(
        href=f"/dav/spaces/drive-1/{name}",
        name=name,
        is_collection=is_collection,
        etag=None,
        last_modified=datetime(2026, 11, 1, 10, 0),
        content_length=None,
    )


async def _user(session: AsyncSession, username: str) -> User:
    return await make_user(session, username, password_hash="irrelevant", flush=True)


async def _project(
    session: AsyncSession, name: str = "Costa Rica", opencloud_path: str = "/a", **kwargs: Any
) -> Project:
    return await make_project(
        session, name, drive_id="drive-1", path=opencloud_path, flush=True, **kwargs
    )


async def _successful_run(session: AsyncSession, project: Project) -> CriterionScoringRun:
    return await add_successful_run(session, project)


async def _photo(
    session: AsyncSession,
    project: Project,
    path: str,
    taken_at: datetime | None = None,
) -> Photo:
    return await add_photo(
        session,
        project,
        path,
        taken_at=datetime.now(UTC).replace(tzinfo=None) if taken_at is None else taken_at,
        flush=True,
    )


async def _propose(session: AsyncSession, run: CriterionScoringRun, photo: Photo) -> None:
    await _propose_to(session, run, photo, await event_id_of_run(session, run))


async def _propose_to(
    session: AsyncSession, run: CriterionScoringRun, photo: Photo, event_id: int
) -> None:
    session.add(
        PhotoRanking(
            criterion_scoring_run_id=run.id,
            photo_id=photo.id,
            event_id=event_id,
            rank_score=0.9,
            rank_position=1,
            selection_position=1,
        )
    )
    await session.flush()


async def _event(
    session: AsyncSession,
    run: CriterionScoringRun,
    *,
    position: int,
    started_at: datetime,
    ended_at: datetime,
    place_kind: str | None = None,
    landmark_name: str | None = None,
    place_name: str | None = None,
) -> Event:
    event = Event(
        criterion_scoring_run_id=run.id,
        position=position,
        started_at=started_at,
        ended_at=ended_at,
        place_kind=place_kind,
        landmark_name=landmark_name,
        place_name=place_name,
    )
    session.add(event)
    await session.flush()
    return event


async def _rows(session: AsyncSession, run: ExportRun) -> dict[str, ExportPhoto]:
    rows = (
        await session.execute(select(ExportPhoto).where(ExportPhoto.export_run_id == run.id))
    ).scalars()
    return {row.relative_path: row for row in rows}


async def _two_users(session: AsyncSession) -> None:
    await _user(session, "first")
    await _user(session, "second")


async def test_export_copies_each_included_photo_to_its_planned_destination(
    db_session: AsyncSession,
) -> None:
    await _two_users(db_session)
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    a = await _photo(db_session, project, "a.jpg")
    b = await _photo(db_session, project, "b.jpg")
    await _propose(db_session, run, a)
    await _propose(db_session, run, b)
    await db_session.commit()

    client = RecordingExportClient()
    export_run = await run_export(db_session, client, project)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.SUCCESS
    assert export_run.photo_count == 2
    assert export_run.exported_count == 2
    assert export_run.failed_count == 0
    rows = await _rows(db_session, export_run)
    # Wurzel, Lauf-Ordner, danach je Zieltag genau ein Ordner.
    assert client.mkcol_calls[:2] == ["PhotoSort-Export", export_run.target_path]
    assert client.mkcol_calls[1].startswith("PhotoSort-Export/Costa Rica ")
    day = rows["a.jpg"].destination_path.split("/", 1)[0]
    assert client.mkcol_calls[2:] == [f"{export_run.target_path}/{day}"]
    assert {source for source, _ in client.copy_calls} == {"a.jpg", "b.jpg"}
    for source, dest in client.copy_calls:
        # S2: Jedes Ziel ausschliesslich ueber `join_remote_path`, nie von Hand zusammengesetzt.
        assert dest == join_remote_path(
            DRIVE.webdav_url, f"{export_run.target_path}/{rows[source].destination_path}"
        )
        assert dest.isascii()
        assert "\r" not in dest and "\n" not in dest
        assert rows[source].copied is True
        assert rows[source].error is None


async def test_day_folders_get_one_mkcol_each_in_ascending_order(
    db_session: AsyncSession,
) -> None:
    """A1: Ein Tag mit einem Foto bekommt genau einen Ordner. Der Ordner entsteht aus dem Plan,
    nicht aus dem Kopiererfolg - er steht schon, wenn alle `COPY`s noch scheitern."""
    await _two_users(db_session)
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    event = await _event(
        db_session,
        run,
        position=1,
        started_at=datetime(2026, 10, 31, 23, 30),
        ended_at=datetime(2026, 11, 1, 0, 40),
        place_kind="landmark",
        landmark_name="Mönchsberg",
        place_name="Salzburg",
    )
    midnight = await _photo(
        db_session, project, "midnight.jpg", taken_at=datetime(2026, 11, 1, 0, 20)
    )
    await _propose_to(db_session, run, midnight, event.id)
    morning = await _photo(db_session, project, "morning.jpg", taken_at=datetime(2026, 11, 1, 9, 0))
    evening = await _photo(db_session, project, "evening.jpg", taken_at=datetime(2026, 11, 2, 9, 0))
    db_session.add_all(
        [
            FinalSelectionDecision(photo_id=morning.id, included=True),
            FinalSelectionDecision(photo_id=evening.id, included=True),
        ]
    )
    await db_session.commit()

    client = RecordingExportClient()
    export_run = await run_export(db_session, client, project)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.SUCCESS
    assert export_run.exported_count == 3
    assert client.mkcol_calls[2:] == [
        f"{export_run.target_path}/2026-10-31",
        f"{export_run.target_path}/2026-11-01",
        f"{export_run.target_path}/2026-11-02",
    ]
    rows = await _rows(db_session, export_run)
    # Mitternachts-Event: der Tag des Starts, Ende-zu-Ende mit Umlaut.
    assert rows["midnight.jpg"].destination_path == (
        "2026-10-31/2026-10-31_001_Moenchsberg-Salzburg.jpg"
    )
    assert rows["morning.jpg"].destination_path == "2026-11-01/2026-11-01_001.jpg"
    assert [source for source, _ in client.copy_calls] == [
        "midnight.jpg",
        "morning.jpg",
        "evening.jpg",
    ]


async def test_a_day_whose_only_photo_fails_keeps_its_folder(db_session: AsyncSession) -> None:
    await _two_users(db_session)
    project = await _project(db_session)
    await _successful_run(db_session, project)
    only = await _photo(db_session, project, "only.jpg", taken_at=datetime(2026, 11, 3, 9, 0))
    db_session.add(FinalSelectionDecision(photo_id=only.id, included=True))
    await db_session.commit()

    client = RecordingExportClient(fail_copy={"only.jpg"})
    export_run = await run_export(db_session, client, project)

    assert export_run is not None
    assert f"{export_run.target_path}/2026-11-03" in client.mkcol_calls
    rows = await _rows(db_session, export_run)
    assert rows["only.jpg"].copied is False
    assert rows["only.jpg"].error is not None


async def test_a_failure_in_the_middle_keeps_its_number_free(db_session: AsyncSession) -> None:
    await _two_users(db_session)
    project = await _project(db_session)
    await _successful_run(db_session, project)
    first = await _photo(db_session, project, "a.jpg", taken_at=datetime(2026, 11, 1, 9, 0))
    second = await _photo(db_session, project, "b.jpg", taken_at=datetime(2026, 11, 1, 9, 1))
    third = await _photo(db_session, project, "c.jpg", taken_at=datetime(2026, 11, 1, 9, 2))
    for photo in (first, second, third):
        db_session.add(FinalSelectionDecision(photo_id=photo.id, included=True))
    await db_session.commit()

    client = RecordingExportClient(fail_copy={"b.jpg"})
    export_run = await run_export(db_session, client, project)

    assert export_run is not None
    assert export_run.exported_count == 2
    assert export_run.failed_count == 1
    rows = await _rows(db_session, export_run)
    assert rows["a.jpg"].destination_path == "2026-11-01/2026-11-01_001.jpg"
    assert rows["b.jpg"].destination_path == "2026-11-01/2026-11-01_002.jpg"
    assert rows["c.jpg"].destination_path == "2026-11-01/2026-11-01_003.jpg"
    assert rows["b.jpg"].copied is False
    assert rows["b.jpg"].error == "COPY fehlgeschlagen"


async def test_a_single_copy_failure_leaves_the_run_success_with_an_error_row(
    db_session: AsyncSession,
) -> None:
    await _two_users(db_session)
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    good = await _photo(db_session, project, "good.jpg")
    bad = await _photo(db_session, project, "bad.jpg")
    await _propose(db_session, run, good)
    await _propose(db_session, run, bad)
    await db_session.commit()
    client = RecordingExportClient(fail_copy={"bad.jpg"})
    export_run = await run_export(db_session, client, project)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.SUCCESS
    assert export_run.exported_count == 1
    assert export_run.failed_count == 1

    rows = await _rows(db_session, export_run)
    assert rows["good.jpg"].error is None
    assert rows["good.jpg"].copied is True
    assert rows["bad.jpg"].error == "COPY fehlgeschlagen"
    assert rows["bad.jpg"].copied is False


async def test_a_source_path_with_a_parent_traversal_is_a_single_failure(
    db_session: AsyncSession,
) -> None:
    """W3: Ein `..`-Segment im Quellpfad (Fremdtext aus dem OpenCloud-Scan) ist ein Einzelfehler,
    kein Laufabbruch. Der Zielpfad kommt aus dem Plan und enthaelt den Quellpfad nicht."""
    await _two_users(db_session)
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    good = await _photo(db_session, project, "good.jpg")
    bad = await _photo(db_session, project, "../ausbruch.jpg")
    await _propose(db_session, run, good)
    await _propose(db_session, run, bad)
    await db_session.commit()

    client = RecordingExportClient()
    export_run = await run_export(db_session, client, project)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.SUCCESS
    assert export_run.exported_count == 1
    assert export_run.failed_count == 1

    rows = await _rows(db_session, export_run)
    assert rows["good.jpg"].error is None
    assert rows["../ausbruch.jpg"].error is not None
    assert rows["../ausbruch.jpg"].copied is False


async def test_a_fatal_mkcol_failure_fails_the_run(db_session: AsyncSession) -> None:
    await _two_users(db_session)
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    a = await _photo(db_session, project, "a.jpg")
    await _propose(db_session, run, a)
    await db_session.commit()

    client = RecordingExportClient(fail_mkcol={"PhotoSort-Export"})
    export_run = await run_export(db_session, client, project)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.FAILED
    assert export_run.error_message == "MKCOL fehlgeschlagen"
    assert export_run.finished_at is not None
    # Der Plan wurde VOR dem Schreibzugriff committet: jede Zeile existiert, keine wurde kopiert.
    rows = await _rows(db_session, export_run)
    assert rows["a.jpg"].destination_path.startswith("2026-")
    assert rows["a.jpg"].copied is False
    assert client.copy_calls == []


async def test_a_fatal_drive_failure_fails_the_run(db_session: AsyncSession) -> None:
    await _two_users(db_session)
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    a = await _photo(db_session, project, "a.jpg")
    await _propose(db_session, run, a)
    await db_session.commit()

    client = RecordingExportClient(fail_drive=True)
    export_run = await run_export(db_session, client, project)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.FAILED


async def test_a_drive_id_mismatch_fails_before_any_write(db_session: AsyncSession) -> None:
    """ADR 0136 Punkt 2: Der Export gehoert auf die WebDAV-URL des am PROJEKT persistierten
    `opencloud_drive_id`, nie auf den globalen Config-Namen. Weicht die Konfiguration zwischen
    Scan und Export ab, faellt der Lauf vor jedem Schreibzugriff aus."""
    await _two_users(db_session)
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    a = await _photo(db_session, project, "a.jpg")
    await _propose(db_session, run, a)
    await db_session.commit()

    client = RecordingExportClient(drive_id="ein-anderer-space")
    export_run = await run_export(db_session, client, project)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.FAILED
    assert "weicht vom Projekt" in (export_run.error_message or "")
    assert client.mkcol_calls == []
    assert client.copy_calls == []


async def test_a_drive_root_project_is_rejected_without_any_write(db_session: AsyncSession) -> None:
    """Scannt ein Projekt die Drive-Wurzel (`opencloud_path` leer oder '/'), laege `PhotoSort-Export`
    im Scan-Baum und der naechste Scan importierte die Kopien. Der Export lehnt explizit ab."""
    await _two_users(db_session)
    project = await _project(db_session, opencloud_path="/")
    run = await _successful_run(db_session, project)
    a = await _photo(db_session, project, "a.jpg")
    await _propose(db_session, run, a)
    await db_session.commit()

    client = RecordingExportClient()
    export_run = await run_export(db_session, client, project)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.FAILED
    assert "Drive-Wurzel" in (export_run.error_message or "")
    assert client.mkcol_calls == []
    assert client.copy_calls == []


class CancelsAfterClient(RecordingExportClient):
    """Simuliert einen Worker-Abbruch (Timeout/Shutdown) nach einer festen Anzahl COPYs."""

    def __init__(self, cancel_after: int, **kwargs: object) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self._cancel_after = cancel_after

    async def copy(self, webdav_url: str, source_path: str, dest_url: str) -> None:
        if len(self.copy_calls) >= self._cancel_after:
            raise asyncio.CancelledError()
        await super().copy(webdav_url, source_path, dest_url)


async def test_an_abort_persists_the_exported_count_so_far(db_session: AsyncSession) -> None:
    """AK8 "nachvollziehbar": Bricht der Lauf nach N erfolgreichen COPYs ab, bildet der
    failed-Bericht die real erfolgten COPYs ab (exported_count == N), nicht 0/0."""
    await _two_users(db_session)
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    await _propose(db_session, run, await _photo(db_session, project, "a.jpg"))
    await _propose(db_session, run, await _photo(db_session, project, "b.jpg"))
    await _propose(db_session, run, await _photo(db_session, project, "c.jpg"))
    await db_session.commit()

    client = CancelsAfterClient(cancel_after=2)
    with pytest.raises(asyncio.CancelledError):
        await run_export(db_session, client, project)

    rows = list((await db_session.execute(select(ExportRun))).scalars().all())
    assert len(rows) == 1
    stalled = rows[0]
    assert stalled.status == ExportRunStatus.FAILED
    assert stalled.exported_count == 2
    assert stalled.failed_count == 0


async def test_an_empty_selection_produces_no_run(db_session: AsyncSession) -> None:
    await _two_users(db_session)
    project = await _project(db_session)
    await _photo(db_session, project, "a.jpg")
    await db_session.commit()

    client = RecordingExportClient()
    export_run = await run_export(db_session, client, project)

    assert export_run is None
    assert client.mkcol_calls == []
    assert client.copy_calls == []
    assert (await db_session.execute(select(ExportRun))).scalars().all() == []


async def test_two_runs_create_two_distinct_folders(db_session: AsyncSession) -> None:
    await _two_users(db_session)
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    a = await _photo(db_session, project, "a.jpg")
    await _propose(db_session, run, a)
    await db_session.commit()

    first = await run_export(db_session, RecordingExportClient(), project)
    first_rows = await _rows(db_session, first) if first is not None else {}
    first_counters = (
        (first.photo_count, first.exported_count, first.failed_count) if first is not None else None
    )
    second = await run_export(db_session, RecordingExportClient(), project)

    assert first is not None and second is not None
    assert first.target_path != second.target_path
    assert first.target_path is not None and second.target_path is not None
    assert first.target_path.startswith("PhotoSort-Export/Costa Rica ")
    assert second.target_path.startswith("PhotoSort-Export/Costa Rica ")
    # W2: gleiche Auswahl und gleiche Zeit -> dieselbe geordnete Zielnamensliste; nur der
    # Lauf-Ordner unterscheidet sich.
    second_rows = await _rows(db_session, second)
    assert [row.destination_path for row in first_rows.values()] == [
        row.destination_path for row in second_rows.values()
    ]
    # A3: der zweite Lauf aendert keine Zeile, keinen Zaehler und keinen Status des ersten.
    await db_session.refresh(first)
    assert (first.photo_count, first.exported_count, first.failed_count) == first_counters
    assert first.status == ExportRunStatus.SUCCESS


async def test_the_snapshot_survives_a_source_change(db_session: AsyncSession) -> None:
    """`relative_path` ist beim Anlegen des Laufs eingefroren - eine spaetere Aenderung der Quelle
    laesst den Schnappschuss unveraendert (ADR 0136 Punkt 3)."""
    await _two_users(db_session)
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    a = await _photo(db_session, project, "original.jpg")
    await _propose(db_session, run, a)
    await db_session.commit()

    export_run = await run_export(db_session, RecordingExportClient(), project)
    assert export_run is not None

    a.relative_path = "renamed.jpg"
    await db_session.commit()

    row = (
        await db_session.execute(
            select(ExportPhoto).where(ExportPhoto.export_run_id == export_run.id)
        )
    ).scalar_one()
    assert row.relative_path == "original.jpg"
    assert row.destination_path.endswith("_original.jpg") is False
    assert row.destination_path != "original.jpg"


async def test_an_unsupported_extension_is_a_single_failure_without_a_copy(
    db_session: AsyncSession,
) -> None:
    """S1: Ein Suffix ausserhalb `IMAGE_EXTENSIONS` wird nie als Ziel geschrieben - die Zeile
    traegt den festen Satz, `copied` bleibt `false`, der Lauf endet `success`."""
    await _two_users(db_session)
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    good = await _photo(db_session, project, "good.jpg")
    bad = await _photo(db_session, project, "raw.gif")
    await _propose(db_session, run, good)
    await _propose(db_session, run, bad)
    await db_session.commit()

    client = RecordingExportClient()
    export_run = await run_export(db_session, client, project)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.SUCCESS
    assert export_run.exported_count == 1
    assert export_run.failed_count == 1
    rows = await _rows(db_session, export_run)
    assert rows["raw.gif"].error == UNSUPPORTED_EXTENSION_ERROR
    assert rows["raw.gif"].copied is False
    assert [source for source, _ in client.copy_calls] == ["good.jpg"]


def test_sanitize_project_name_strips_control_chars_and_slashes() -> None:
    assert sanitize_project_name("Costa\u0007Rica/\u001bUrlaub\\2026") == "CostaRica Urlaub 2026"


def test_sanitize_project_name_empties_a_dot_segment() -> None:
    assert sanitize_project_name("..") == ""
    assert sanitize_project_name(".") == ""


def test_build_export_folder_name_has_no_colon_and_keeps_microseconds() -> None:
    name = build_export_folder_name("Costa Rica", datetime(2026, 11, 1, 12, 0, 0, 123456))

    assert name == "Costa Rica 2026-11-01 12-00-00.123456"
    assert ":" not in name


class CancelRequestingClient(RecordingExportClient):
    """Setzt nach dem n-ten COPY ueber eine ZWEITE Session den Abbruchmerker des Laufs - wie
    die API es tut. Der COPY selbst wird fertig (angefangenes Element)."""

    def __init__(self, session: AsyncSession, after: int, **kwargs: object) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self._factory = make_session_factory(session.bind)
        self._after = after

    async def copy(self, webdav_url: str, source_path: str, dest_url: str) -> None:
        await super().copy(webdav_url, source_path, dest_url)
        if len(self.copy_calls) == self._after:
            async with self._factory() as other:
                await other.execute(
                    update(ExportRun).values(cancel_requested_at=datetime(2030, 1, 1))
                )
                await other.commit()


async def _three_included(session: AsyncSession) -> Project:
    await _two_users(session)
    project = await _project(session)
    run = await _successful_run(session, project)
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        await _propose(session, run, await _photo(session, project, name))
    await session.commit()
    return project


async def _queued_export(
    session: AsyncSession, project: Project, *, include_raw: bool = False
) -> ExportRun:
    run = ExportRun(project_id=project.id, status=ExportRunStatus.QUEUED, include_raw=include_raw)
    session.add(run)
    await session.commit()
    return run


async def test_a_cancel_stops_before_the_next_copy_and_keeps_the_folder(
    db_session: AsyncSession,
) -> None:
    project = await _three_included(db_session)
    client = CancelRequestingClient(db_session, after=2)

    export_run = await run_export(db_session, client, project)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.CANCELLED
    assert export_run.error_message is None
    assert len(client.copy_calls) == 2
    assert export_run.exported_count == 2
    assert export_run.photo_count == 3
    assert client.mkcol_calls[1] == export_run.target_path
    rows = (await db_session.execute(select(ExportPhoto).order_by(ExportPhoto.id))).scalars().all()
    assert [row.copied for row in rows] == [True, True, False]
    assert all(row.error is None for row in rows)


async def test_a_queued_run_is_taken_over_and_runs(db_session: AsyncSession) -> None:
    project = await _three_included(db_session)
    queued = await _queued_export(db_session, project)

    export_run = await run_export(db_session, RecordingExportClient(), project, run_id=queued.id)

    assert export_run is not None
    assert export_run.id == queued.id
    assert export_run.status == ExportRunStatus.SUCCESS
    assert export_run.exported_count == 3
    assert len((await db_session.execute(select(ExportRun))).scalars().all()) == 1


async def test_a_run_cancelled_while_waiting_does_no_work(db_session: AsyncSession) -> None:
    project = await _three_included(db_session)
    queued = await _queued_export(db_session, project)
    queued.status = ExportRunStatus.CANCELLED
    queued.cancel_requested_at = datetime(2030, 1, 1)
    await db_session.commit()
    client = RecordingExportClient()

    result = await run_export(db_session, client, project, run_id=queued.id)

    assert result is None
    assert client.mkcol_calls == []
    assert client.copy_calls == []
    await db_session.refresh(queued)
    assert queued.status == ExportRunStatus.CANCELLED
    assert queued.target_path is None


async def test_a_worker_abort_after_a_cancel_request_ends_cancelled(
    db_session: AsyncSession,
) -> None:
    """Timeout oder Shutdown nach dem Abbruchwunsch: der Wunsch schlaegt den Fehlerpfad, der
    `CancelledError` laeuft trotzdem weiter."""
    project = await _three_included(db_session)

    class _CancelThenAbort(CancelRequestingClient):
        async def copy(self, webdav_url: str, source_path: str, dest_url: str) -> None:
            await super().copy(webdav_url, source_path, dest_url)
            raise asyncio.CancelledError()

    client = _CancelThenAbort(db_session, after=1)
    with pytest.raises(asyncio.CancelledError):
        await run_export(db_session, client, project)

    stored = (await db_session.execute(select(ExportRun))).scalar_one()
    assert stored.status == ExportRunStatus.CANCELLED
    assert stored.error_message is None
    assert len(client.copy_calls) == 1


T0 = datetime(2026, 11, 1, 9, 0)


async def _included_photos(
    session: AsyncSession, paths: list[str]
) -> tuple[Project, dict[str, Photo]]:
    """Projekt mit Endauswahl OHNE Event - der Zieltag ist damit der Aufnahmetag."""
    await _two_users(session)
    project = await _project(session)
    await _successful_run(session, project)
    photos: dict[str, Photo] = {}
    for index, path in enumerate(paths):
        photo = await _photo(session, project, path, taken_at=T0 + timedelta(minutes=index))
        session.add(FinalSelectionDecision(photo_id=photo.id, included=True))
        photos[path] = photo
    await session.commit()
    return project, photos


def _destination_base(row: ExportPhoto) -> str:
    return row.destination_path.rsplit(".", 1)[0]


class InspectingExportClient(RecordingExportClient):
    """Liest beim ERSTEN `MKCOL` ueber eine zweite Session, was bereits committet ist."""

    def __init__(self, session: AsyncSession, **kwargs: object) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self._factory = make_session_factory(session.bind)
        self.state_at_first_mkcol: tuple[int, int] | None = None

    async def mkcol(self, webdav_url: str, path: str) -> None:
        if self.state_at_first_mkcol is None:
            async with self._factory() as other:
                row_count = (
                    await other.execute(select(func.count()).select_from(ExportPhoto))
                ).scalar_one()
                raw_count = (await other.execute(select(ExportRun.raw_count))).scalar_one()
            self.state_at_first_mkcol = (row_count, raw_count)
        await super().mkcol(webdav_url, path)


class CommitWatchingClient(RecordingExportClient):
    """Liest beim n-ten `COPY`, wie viele `copied=true`-Zeilen bereits committet sind."""

    def __init__(self, session: AsyncSession, *, watch_at: int, **kwargs: object) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self._factory = make_session_factory(session.bind)
        self._watch_at = watch_at
        self.committed_copied: int | None = None

    async def copy(self, webdav_url: str, source_path: str, dest_url: str) -> None:
        if len(self.copy_calls) + 1 == self._watch_at:
            async with self._factory() as other:
                rows = (
                    await other.execute(select(ExportPhoto).where(ExportPhoto.copied.is_(True)))
                ).scalars()
                self.committed_copied = len(rows.all())
        await super().copy(webdav_url, source_path, dest_url)


async def test_include_raw_false_lists_nothing_and_keeps_the_old_call_order(
    db_session: AsyncSession,
) -> None:
    project, _photos = await _included_photos(db_session, ["a.jpg", "b.jpg", "c.jpg"])
    queued = await _queued_export(db_session, project)
    client = RecordingExportClient(folder_entries={"": [dav("a.CR2")]})

    export_run = await run_export(db_session, client, project, run_id=queued.id)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.SUCCESS
    assert client.list_calls == []
    assert [source for source, _dest in client.copy_calls] == ["a.jpg", "b.jpg", "c.jpg"]
    assert client.mkcol_calls[:2] == ["PhotoSort-Export", export_run.target_path]
    assert len(client.mkcol_calls) == 3
    rows = (
        await db_session.execute(
            select(ExportPhoto).where(ExportPhoto.export_run_id == export_run.id)
        )
    ).scalars()
    assert {row.kind for row in rows} == {ExportPhotoKind.PHOTO}
    assert export_run.raw_count == 0
    assert export_run.raw_exported_count == 0


async def test_companion_rows_and_raw_count_are_committed_before_the_first_mkcol(
    db_session: AsyncSession,
) -> None:
    project, _photos = await _included_photos(db_session, ["Tag1/a.jpg", "Tag1/b.jpg"])
    queued = await _queued_export(db_session, project, include_raw=True)
    client = InspectingExportClient(
        db_session,
        folder_entries={
            "Tag1": [
                dav("a.CR2"),
                dav("a.CR2.xmp"),
                dav("a.xmp"),
                dav("b.DNG"),
            ]
        },
    )

    export_run = await run_export(db_session, client, project, run_id=queued.id)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.SUCCESS
    assert client.list_calls == [("Tag1", "1")]
    # Zwei Foto- und vier Begleitzeilen stehen VOR dem ersten Schreibzugriff im Schnappschuss.
    assert client.state_at_first_mkcol == (6, 2)
    assert export_run.raw_count == 2
    assert export_run.raw_exported_count == 2


async def test_the_copy_order_is_photo_then_raw_then_sidecars(db_session: AsyncSession) -> None:
    project, photos = await _included_photos(db_session, ["Tag1/a.jpg"])
    queued = await _queued_export(db_session, project, include_raw=True)
    client = RecordingExportClient(
        folder_entries={
            "Tag1": [dav("a.CR2"), dav("a.CR2.xmp"), dav("a.xmp")],
        }
    )

    export_run = await run_export(db_session, client, project, run_id=queued.id)

    assert export_run is not None
    assert [source for source, _dest in client.copy_calls] == [
        "Tag1/a.jpg",
        "Tag1/a.CR2",
        "Tag1/a.CR2.xmp",
        "Tag1/a.xmp",
    ]
    rows = await _rows(db_session, export_run)
    photo_row = rows["Tag1/a.jpg"]
    base = _destination_base(photo_row)
    assert rows["Tag1/a.CR2"].destination_path == f"{base}.CR2"
    assert rows["Tag1/a.CR2.xmp"].destination_path == f"{base}.CR2.xmp"
    assert rows["Tag1/a.xmp"].destination_path == f"{base}.xmp"
    assert rows["Tag1/a.CR2"].kind == ExportPhotoKind.RAW
    assert rows["Tag1/a.CR2.xmp"].kind == ExportPhotoKind.SIDECAR
    assert rows["Tag1/a.xmp"].kind == ExportPhotoKind.SIDECAR
    assert rows["Tag1/a.CR2"].photo_id == photos["Tag1/a.jpg"].id
    assert export_run.raw_count == 1
    assert export_run.raw_exported_count == 1


async def test_a_raw_file_shared_by_two_photos_is_copied_and_counted_twice(
    db_session: AsyncSession,
) -> None:
    project, _photos = await _included_photos(db_session, ["IMG_1.jpg", "IMG_1.heic"])
    queued = await _queued_export(db_session, project, include_raw=True)
    client = RecordingExportClient(folder_entries={"": [dav("IMG_1.CR2")]})

    export_run = await run_export(db_session, client, project, run_id=queued.id)

    assert export_run is not None
    assert export_run.raw_count == 2
    assert export_run.raw_exported_count == 2
    raw_rows = (
        (
            await db_session.execute(
                select(ExportPhoto).where(
                    ExportPhoto.export_run_id == export_run.id,
                    ExportPhoto.kind == ExportPhotoKind.RAW,
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(raw_rows) == 2
    assert len({row.destination_path for row in raw_rows}) == 2


async def test_a_failing_sidecar_leaves_the_photo_counters_and_the_photo_untouched(
    db_session: AsyncSession,
) -> None:
    project, _photos = await _included_photos(db_session, ["Tag1/a.jpg"])
    queued = await _queued_export(db_session, project, include_raw=True)
    client = RecordingExportClient(
        folder_entries={"Tag1": [dav("a.CR2"), dav("a.CR2.xmp"), dav("a.xmp")]},
        fail_copy={"Tag1/a.CR2.xmp"},
    )

    export_run = await run_export(db_session, client, project, run_id=queued.id)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.SUCCESS
    assert export_run.exported_count == 1
    assert export_run.failed_count == 0
    assert export_run.raw_exported_count == 1
    rows = await _rows(db_session, export_run)
    assert rows["Tag1/a.jpg"].copied is True
    assert rows["Tag1/a.CR2.xmp"].copied is False
    assert rows["Tag1/a.CR2.xmp"].error == "COPY fehlgeschlagen"
    assert rows["Tag1/a.CR2"].copied is True
    assert rows["Tag1/a.xmp"].copied is True


async def test_a_failing_photo_still_copies_its_companions(db_session: AsyncSession) -> None:
    project, _photos = await _included_photos(db_session, ["Tag1/a.jpg"])
    queued = await _queued_export(db_session, project, include_raw=True)
    client = RecordingExportClient(
        folder_entries={"Tag1": [dav("a.CR2")]},
        fail_copy={"Tag1/a.jpg"},
    )

    export_run = await run_export(db_session, client, project, run_id=queued.id)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.SUCCESS
    assert export_run.exported_count == 0
    assert export_run.failed_count == 1
    assert export_run.raw_exported_count == 1
    rows = await _rows(db_session, export_run)
    assert rows["Tag1/a.jpg"].error == "COPY fehlgeschlagen"
    assert rows["Tag1/a.jpg"].copied is False
    assert rows["Tag1/a.CR2"].copied is True
    assert rows["Tag1/a.CR2"].error is None


async def test_a_failing_listing_fails_the_run_before_any_write(
    db_session: AsyncSession,
) -> None:
    project, _photos = await _included_photos(db_session, ["Tag1/a.jpg"])
    queued = await _queued_export(db_session, project, include_raw=True)
    client = RecordingExportClient(fail_folders={"Tag1"})

    export_run = await run_export(db_session, client, project, run_id=queued.id)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.FAILED
    assert export_run.error_message == "Listing kaputt"
    assert client.mkcol_calls == []
    assert client.copy_calls == []
    rows = await _rows(db_session, export_run)
    assert rows["Tag1/a.jpg"].copied is False
    assert export_run.raw_count == 0
    assert export_run.raw_exported_count == 0


async def test_no_partner_means_no_companion_row_and_no_error(db_session: AsyncSession) -> None:
    project, _photos = await _included_photos(db_session, ["Tag1/a.jpg"])
    queued = await _queued_export(db_session, project, include_raw=True)
    client = RecordingExportClient(folder_entries={"Tag1": [dav("a.mov"), dav("a.xmp")]})

    export_run = await run_export(db_session, client, project, run_id=queued.id)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.SUCCESS
    assert export_run.raw_count == 0
    assert export_run.raw_exported_count == 0
    rows = await _rows(db_session, export_run)
    assert set(rows) == {"Tag1/a.jpg"}
    assert rows["Tag1/a.jpg"].copied is True


async def test_a_cancel_request_after_the_photo_leaves_its_companions_unwritten(
    db_session: AsyncSession,
) -> None:
    project, _photos = await _included_photos(db_session, ["Tag1/a.jpg"])
    queued = await _queued_export(db_session, project, include_raw=True)
    client = CancelRequestingClient(
        db_session,
        after=1,
        folder_entries={"Tag1": [dav("a.CR2"), dav("a.xmp")]},
    )

    export_run = await run_export(db_session, client, project, run_id=queued.id)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.CANCELLED
    assert [source for source, _dest in client.copy_calls] == ["Tag1/a.jpg"]
    assert export_run.raw_count == 1
    assert export_run.raw_exported_count == 0
    rows = await _rows(db_session, export_run)
    assert rows["Tag1/a.CR2"].copied is False
    assert rows["Tag1/a.xmp"].copied is False
    assert rows["Tag1/a.jpg"].copied is True


async def test_the_raw_exported_count_survives_a_worker_abort(db_session: AsyncSession) -> None:
    project, _photos = await _included_photos(db_session, ["Tag1/a.jpg"])
    queued = await _queued_export(db_session, project, include_raw=True)
    client = CancelsAfterClient(
        cancel_after=2,
        folder_entries={"Tag1": [dav("a.CR2"), dav("a.CR2.xmp")]},
    )

    with pytest.raises(asyncio.CancelledError):
        await run_export(db_session, client, project, run_id=queued.id)

    stored = (await db_session.execute(select(ExportRun))).scalar_one()
    assert stored.status == ExportRunStatus.FAILED
    assert stored.exported_count == 1
    assert stored.failed_count == 0
    assert stored.raw_exported_count == 1


async def test_commit_blocks_count_copies_not_photos(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Mit Blockgroesse 2 muss nach dem zweiten COPY (dem RAW) committet sein - zaehlte der
    Block das Foto statt der COPYs, saehe die zweite Session an dieser Stelle nichts."""
    monkeypatch.setattr(export_module, "EXPORT_COMMIT_BATCH_SIZE", 2)
    project, _photos = await _included_photos(db_session, ["Tag1/a.jpg"])
    queued = await _queued_export(db_session, project, include_raw=True)
    client = CommitWatchingClient(
        db_session,
        watch_at=3,
        folder_entries={"Tag1": [dav("a.CR2"), dav("a.CR2.xmp")]},
    )

    await run_export(db_session, client, project, run_id=queued.id)

    assert client.committed_copied == 2


async def test_a_drive_mismatch_with_include_raw_lists_nothing(
    db_session: AsyncSession,
) -> None:
    project, _photos = await _included_photos(db_session, ["Tag1/a.jpg"])
    queued = await _queued_export(db_session, project, include_raw=True)
    client = RecordingExportClient(
        drive_id="ein-anderer-space",
        folder_entries={"Tag1": [dav("a.CR2")]},
    )

    export_run = await run_export(db_session, client, project, run_id=queued.id)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.FAILED
    assert client.list_calls == []
    assert client.mkcol_calls == []
    assert (await _rows(db_session, export_run)).keys() == {"Tag1/a.jpg"}


class ListingProgressClient(RecordingExportClient):
    """Liest beim zweiten Listing ueber eine ZWEITE Session, ob der erste Ordner schon als
    Fortschritt committet ist - und setzt wahlweise danach den Abbruchmerker."""

    def __init__(
        self, session: AsyncSession, *, cancel_after_first: bool = False, **kwargs: object
    ) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self._factory = make_session_factory(session.bind)
        self._cancel_after_first = cancel_after_first
        self.progress_seen: list[datetime] = []

    async def list_folder(
        self, webdav_url: str, path: str = "", depth: str = "1"
    ) -> list[DavEntry]:
        async with self._factory() as other:
            self.progress_seen.append(
                (await other.execute(select(ExportRun.last_progress_at))).scalar_one()
            )
            if self._cancel_after_first and self.list_calls:
                await other.execute(
                    update(ExportRun).values(cancel_requested_at=datetime(2030, 1, 1))
                )
                await other.commit()
        return await super().list_folder(webdav_url, path, depth)


async def test_each_finished_listing_commits_progress(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Der Watchdog sieht waehrend der Ordnerermittlung Fortschritt - sonst schloesse er einen
    langen Listing-Lauf als Stillstand ab, waehrend die Coroutine danach noch schreibt."""
    monkeypatch.setattr(settings, "opencloud_folder_count_concurrency", 1)
    moments = iter(datetime(2026, 12, 1, 10, minute) for minute in range(60))
    monkeypatch.setattr(runs_module, "now_utc", lambda: next(moments))
    project, _photos = await _included_photos(db_session, ["Tag1/a.jpg", "Tag2/b.jpg"])
    queued = await _queued_export(db_session, project, include_raw=True)
    client = ListingProgressClient(
        db_session, folder_entries={"Tag1": [dav("a.CR2")], "Tag2": [dav("b.CR2")]}
    )

    export_run = await run_export(db_session, client, project, run_id=queued.id)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.SUCCESS
    # Zwischen erstem und zweitem Listing liegt ein Commit mit neuem `last_progress_at`.
    assert len(client.progress_seen) == 2
    assert client.progress_seen[1] > client.progress_seen[0]


async def test_a_cancel_during_listing_ends_cancelled_without_any_write(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "opencloud_folder_count_concurrency", 1)
    project, _photos = await _included_photos(
        db_session, ["Tag1/a.jpg", "Tag2/b.jpg", "Tag3/c.jpg"]
    )
    queued = await _queued_export(db_session, project, include_raw=True)
    client = ListingProgressClient(
        db_session,
        cancel_after_first=True,
        folder_entries={"Tag1": [dav("a.CR2")], "Tag2": [dav("b.CR2")], "Tag3": [dav("c.CR2")]},
    )

    export_run = await run_export(db_session, client, project, run_id=queued.id)

    assert export_run is not None
    assert export_run.status == ExportRunStatus.CANCELLED
    assert client.mkcol_calls == []
    assert client.copy_calls == []
    assert len(client.list_calls) < 3
    rows = await _rows(db_session, export_run)
    assert set(rows) == {"Tag1/a.jpg", "Tag2/b.jpg", "Tag3/c.jpg"}
    assert export_run.raw_count == 0
