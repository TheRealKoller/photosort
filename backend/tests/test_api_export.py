"""Die Export-Endpunkte (Spec 0601): Preview, Ausloeser (202), Detail und Archiv-Liste.

Der Ausloeser nimmt KEIN `current_user` entgegen - seine Authentifizierung ist an der Signatur
nicht sichtbar. Deshalb traegt jeder Endpunkt hier seinen eigenen, pfadbenannten 401-Fall (Auflage
S1), zusaetzlich zum Eintrag in `test_auth_guard.py::_protected_router_operations()`.

Das Detail liefert JEDE Zeile des Laufs als eingefrorene Zuordnung; die Fehlerliste ist die
Teilmenge mit `error`. Beide Lesepfade sind projektgebunden und ohne Orakel.
"""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from photosort.api.deps import get_job_enqueuer, get_opencloud_client
from photosort.main import app
from photosort.models import (
    CriterionScoringRun,
    ExportPhoto,
    ExportPhotoKind,
    ExportRun,
    ExportRunStatus,
    FinalSelectionDecision,
    Photo,
    Project,
    ScanStatus,
    ScoringRun,
    User,
)
from photosort.opencloud.client import Drive, OpenCloudError
from photosort.opencloud.webdav_xml import DavEntry
from photosort.security import create_access_token, hash_password
from tests.support import FakeEnqueuer


def _photo_row(
    run_id: int,
    *,
    destination: str,
    copied: bool = True,
    error: str | None = None,
    kind: ExportPhotoKind = ExportPhotoKind.PHOTO,
) -> ExportPhoto:
    return ExportPhoto(
        export_run_id=run_id,
        photo_id=None,
        kind=kind,
        relative_path=f"Quelle/{destination.split('/', 1)[1]}",
        destination_path=destination,
        copied=copied,
        error=error,
    )


async def _project_with_one_included_photo(session: AsyncSession) -> tuple[Project, Photo]:
    project = Project(name="Costa Rica", opencloud_drive_id="drive-1", opencloud_path="/a")
    session.add(project)
    await session.flush()
    now = datetime(2023, 1, 1, tzinfo=UTC).replace(tzinfo=None)
    photo = Photo(
        project_id=project.id,
        relative_path="a.jpg",
        etag="etag-1",
        content_length=100,
        taken_at=now,
        taken_at_original=now,
        last_modified=now,
    )
    session.add(photo)
    await session.flush()
    # Ohne erfolgreichen Kriterien-Lauf gibt es weder Vorschlag noch Einigkeit - die Endauswahl
    # ist leer (dieselbe Ableitung wie `album_selection`). Deshalb der Lauf als Grundlage.
    scoring_run = ScoringRun(project_id=project.id, status=ScanStatus.SUCCESS)
    session.add(scoring_run)
    await session.flush()
    session.add(
        CriterionScoringRun(
            project_id=project.id, scoring_run_id=scoring_run.id, status=ScanStatus.SUCCESS
        )
    )
    session.add(FinalSelectionDecision(photo_id=photo.id, included=True))
    await session.commit()
    return project, photo


async def _add_export_run(
    session: AsyncSession,
    project_id: int,
    *,
    status: ExportRunStatus = ExportRunStatus.SUCCESS,
    started_at: datetime | None = None,
    rows: list[ExportPhoto] | None = None,
    include_raw: bool = False,
    raw_count: int = 0,
    raw_exported_count: int = 0,
) -> ExportRun:
    run = ExportRun(
        project_id=project_id,
        status=status,
        started_at=started_at or datetime(2026, 11, 1, 12, 0),
        target_path="PhotoSort-Export/Costa Rica 2026-11-01 12-00-00.000000",
        photo_count=len(rows or []),
        exported_count=sum(1 for row in rows or [] if row.copied),
        failed_count=sum(
            1 for row in rows or [] if row.error is not None and row.kind is ExportPhotoKind.PHOTO
        ),
        include_raw=include_raw,
        raw_count=raw_count,
        raw_exported_count=raw_exported_count,
    )
    session.add(run)
    await session.flush()
    for row in rows or []:
        row.export_run_id = run.id
        session.add(row)
    await session.commit()
    await session.refresh(run)
    return run


class TestAuth:
    @pytest.mark.parametrize(
        "method,path",
        [
            pytest.param("GET", "/projects/1/export-preview", id="preview"),
            pytest.param("GET", "/projects/1/export-preview/raw", id="raw-vorschau"),
            pytest.param("POST", "/projects/1/export", id="ausloeser"),
            pytest.param("GET", "/projects/1/exports", id="archiv"),
            pytest.param("GET", "/projects/1/exports/1", id="detail"),
        ],
    )
    async def test_each_endpoint_rejects_a_missing_token(
        self, api_client: httpx.AsyncClient, method: str, path: str
    ) -> None:
        response = await api_client.request(method, path)

        assert response.status_code == 401


async def test_export_preview_returns_the_included_count(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project, _photo = await _project_with_one_included_photo(db_session)

    response = await authenticated_api_client.get(f"/projects/{project.id}/export-preview")

    assert response.status_code == 200
    assert response.json() == {"photo_count": 1}


async def test_export_preview_returns_404_for_an_unknown_project(
    authenticated_api_client: httpx.AsyncClient,
) -> None:
    response = await authenticated_api_client.get("/projects/999999/export-preview")

    assert response.status_code == 404


async def test_trigger_export_enqueues_the_job_and_returns_202(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project, _photo = await _project_with_one_included_photo(db_session)
    enqueuer = FakeEnqueuer()
    app.dependency_overrides[get_job_enqueuer] = lambda: enqueuer

    response = await authenticated_api_client.post(
        f"/projects/{project.id}/export", json={"include_raw": False}
    )

    assert response.status_code == 202
    assert enqueuer.calls == [("export_project", (project.id,))]
    stored = (await db_session.execute(select(ExportRun))).scalar_one()
    assert stored.include_raw is False


async def test_the_trigger_stores_the_raw_choice_on_the_run(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project, _photo = await _project_with_one_included_photo(db_session)
    enqueuer = FakeEnqueuer()
    app.dependency_overrides[get_job_enqueuer] = lambda: enqueuer

    response = await authenticated_api_client.post(
        f"/projects/{project.id}/export", json={"include_raw": True}
    )

    assert response.status_code == 202
    stored = (await db_session.execute(select(ExportRun))).scalar_one()
    assert stored.include_raw is True


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(None, id="ohne-body"),
        pytest.param({}, id="leeres-objekt"),
        pytest.param({"include_raw": False, "extra": 1}, id="zusatzfeld"),
    ],
)
async def test_the_trigger_demands_exactly_the_raw_choice(
    authenticated_api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    body: dict[str, object] | None,
) -> None:
    project, _photo = await _project_with_one_included_photo(db_session)
    enqueuer = FakeEnqueuer()
    app.dependency_overrides[get_job_enqueuer] = lambda: enqueuer

    if body is None:
        response = await authenticated_api_client.post(f"/projects/{project.id}/export")
    else:
        response = await authenticated_api_client.post(f"/projects/{project.id}/export", json=body)

    assert response.status_code == 422
    assert enqueuer.calls == []


async def test_trigger_export_returns_404_for_an_unknown_project(
    authenticated_api_client: httpx.AsyncClient,
) -> None:
    enqueuer = FakeEnqueuer()
    app.dependency_overrides[get_job_enqueuer] = lambda: enqueuer

    response = await authenticated_api_client.post(
        "/projects/999999/export", json={"include_raw": False}
    )

    assert response.status_code == 404
    assert enqueuer.calls == []


async def test_the_detail_returns_every_row_ordered_by_destination(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project, _photo = await _project_with_one_included_photo(db_session)
    run = await _add_export_run(
        db_session,
        project.id,
        rows=[
            _photo_row(0, destination="2026-11-01/2026-11-01_002.jpg"),
            _photo_row(
                0,
                destination="2026-11-01/2026-11-01_003.jpg",
                copied=False,
                error="COPY kaputt",
            ),
        ],
    )

    response = await authenticated_api_client.get(f"/projects/{project.id}/exports/{run.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == run.id
    assert body["status"] == "success"
    assert body["target_path"] == "PhotoSort-Export/Costa Rica 2026-11-01 12-00-00.000000"
    # R1: JEDE Zeile, aufsteigend nach `destination_path`; `failed_photos` existiert nicht mehr.
    assert "failed_photos" not in body
    assert body["photos"] == [
        {
            "source_path": "Quelle/2026-11-01_002.jpg",
            "destination_path": "2026-11-01/2026-11-01_002.jpg",
            "copied": True,
            "error": None,
            "kind": "photo",
        },
        {
            "source_path": "Quelle/2026-11-01_003.jpg",
            "destination_path": "2026-11-01/2026-11-01_003.jpg",
            "copied": False,
            "error": "COPY kaputt",
            "kind": "photo",
        },
    ]


async def test_the_detail_carries_exactly_the_frozen_fields(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    """S6: kein Feld ueber `source_path`, `destination_path`, `copied`, `error`, `kind` hinaus."""
    project, _photo = await _project_with_one_included_photo(db_session)
    run = await _add_export_run(
        db_session, project.id, rows=[_photo_row(0, destination="2026-11-01/2026-11-01_001.jpg")]
    )

    response = await authenticated_api_client.get(f"/projects/{project.id}/exports/{run.id}")

    photo = response.json()["photos"][0]
    assert set(photo) == {"source_path", "destination_path", "copied", "error", "kind"}


async def test_the_detail_names_the_kind_of_each_row(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project, _photo = await _project_with_one_included_photo(db_session)
    run = await _add_export_run(
        db_session,
        project.id,
        rows=[
            _photo_row(0, destination="2026-11-01/2026-11-01_001.jpg"),
            _photo_row(
                0,
                destination="2026-11-01/2026-11-01_001.CR2",
                kind=ExportPhotoKind.RAW,
            ),
            _photo_row(
                0,
                destination="2026-11-01/2026-11-01_001.xmp",
                kind=ExportPhotoKind.SIDECAR,
            ),
        ],
    )

    response = await authenticated_api_client.get(f"/projects/{project.id}/exports/{run.id}")

    kinds = {
        photo["destination_path"].rsplit("/", 1)[1]: photo["kind"]
        for photo in response.json()["photos"]
    }
    assert kinds == {
        "2026-11-01_001.jpg": "photo",
        "2026-11-01_001.CR2": "raw",
        "2026-11-01_001.xmp": "sidecar",
    }


async def test_an_empty_run_returns_an_empty_photo_list(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project, _photo = await _project_with_one_included_photo(db_session)
    run = await _add_export_run(db_session, project.id)

    response = await authenticated_api_client.get(f"/projects/{project.id}/exports/{run.id}")

    assert response.status_code == 200
    assert response.json()["photos"] == []


async def test_an_unknown_run_and_a_foreign_run_answer_identically(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    """R2/S5: gleicher Status und gleicher Text - ein unterschiedlicher `404` waere eine
    Existenzauskunft."""
    project, _photo = await _project_with_one_included_photo(db_session)
    other = Project(name="Anderes", opencloud_drive_id="drive-1", opencloud_path="/b")
    db_session.add(other)
    await db_session.flush()
    foreign = await _add_export_run(db_session, other.id)

    unknown = await authenticated_api_client.get(f"/projects/{project.id}/exports/999999")
    foreign_response = await authenticated_api_client.get(
        f"/projects/{project.id}/exports/{foreign.id}"
    )

    assert unknown.status_code == foreign_response.status_code == 404
    assert unknown.json() == foreign_response.json()


async def test_the_list_returns_all_runs_newest_first_including_equal_times(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project, _photo = await _project_with_one_included_photo(db_session)
    same = datetime(2026, 11, 1, 12, 0)
    oldest = await _add_export_run(db_session, project.id, started_at=datetime(2026, 10, 1, 9, 0))
    first_tie = await _add_export_run(db_session, project.id, started_at=same)
    second_tie = await _add_export_run(db_session, project.id, started_at=same)

    response = await authenticated_api_client.get(f"/projects/{project.id}/exports")

    assert response.status_code == 200
    assert [run["id"] for run in response.json()] == [
        second_tie.id,
        first_tie.id,
        oldest.id,
    ]


async def test_the_list_is_empty_for_a_project_without_exports_but_404_for_an_unknown_project(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project, _photo = await _project_with_one_included_photo(db_session)

    known = await authenticated_api_client.get(f"/projects/{project.id}/exports")
    unknown = await authenticated_api_client.get("/projects/999999/exports")

    assert known.status_code == 200
    assert known.json() == []
    # S5: 404, keine leere Liste - sonst waere "Projekt unbekannt" von "projektlos" ununterscheidbar.
    assert unknown.status_code == 404


async def test_both_users_see_the_same_list_and_the_same_detail(
    authenticated_api_client: httpx.AsyncClient,
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
) -> None:
    """S6: beide Endpunkte sind reine Projekt-Projektionen ohne Owner-Filter; beide Nutzer
    erhalten byte-identische Antworten."""
    project, _photo = await _project_with_one_included_photo(db_session)
    run = await _add_export_run(
        db_session, project.id, rows=[_photo_row(0, destination="2026-11-01/2026-11-01_001.jpg")]
    )
    partner = User(username="partner", password_hash=hash_password("irrelevant"))
    db_session.add(partner)
    await db_session.commit()
    await db_session.refresh(partner)
    headers = {"Authorization": f"Bearer {create_access_token(partner)}"}

    detail_first = await authenticated_api_client.get(f"/projects/{project.id}/exports/{run.id}")
    detail_second = await api_client.get(
        f"/projects/{project.id}/exports/{run.id}", headers=headers
    )
    list_first = await authenticated_api_client.get(f"/projects/{project.id}/exports")
    list_second = await api_client.get(f"/projects/{project.id}/exports", headers=headers)

    assert detail_first.content == detail_second.content
    assert list_first.content == list_second.content


async def test_the_detail_returns_a_server_error_text_verbatim(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    """S8: der gespeicherte `OpenCloudError`-Text steht woertlich in der Antwort."""
    project, _photo = await _project_with_one_included_photo(db_session)
    error_text = "OpenCloud-Anfrage fehlgeschlagen: 412 Precondition Failed"
    run = await _add_export_run(
        db_session,
        project.id,
        rows=[
            _photo_row(
                0,
                destination="2026-11-01/2026-11-01_001.jpg",
                copied=False,
                error=error_text,
            )
        ],
    )

    response = await authenticated_api_client.get(f"/projects/{project.id}/exports/{run.id}")

    assert response.json()["photos"][0]["error"] == error_text


async def test_last_export_run_is_exposed_on_the_project(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project, _photo = await _project_with_one_included_photo(db_session)
    run = await _add_export_run(
        db_session, project.id, include_raw=True, raw_count=3, raw_exported_count=2
    )

    response = await authenticated_api_client.get(f"/projects/{project.id}")

    assert response.status_code == 200
    body = response.json()["last_export_run"]
    assert body["id"] == run.id
    assert body["status"] == "success"
    assert body["photo_count"] == 0
    assert body["target_path"] == "PhotoSort-Export/Costa Rica 2026-11-01 12-00-00.000000"
    assert body["include_raw"] is True
    assert body["raw_count"] == 3
    assert body["raw_exported_count"] == 2


async def test_an_export_run_without_a_user_id_is_the_rule(db_session: AsyncSession) -> None:
    """Strukturell: es gibt keine Spalte, in der ein Nutzerbezug stehen koennte."""
    assert "user_id" not in ExportRun.__table__.columns.keys()


class _FakeSourceClient:
    def __init__(
        self,
        *,
        folder_entries: dict[str, list[DavEntry]] | None = None,
        fail: bool = False,
        drive_id: str = "drive-1",
        session: AsyncSession | None = None,
    ) -> None:
        self._folder_entries = folder_entries or {}
        self._fail = fail
        self._drive_id = drive_id
        self._session = session
        self.resolve_calls = 0
        self.list_calls: list[tuple[str, str]] = []
        self.transaction_open_during_network: list[bool] = []

    async def resolve_drive(self, name: str | None) -> Drive:
        self.resolve_calls += 1
        if self._session is not None:
            self.transaction_open_during_network.append(self._session.in_transaction())
        if self._fail:
            raise OpenCloudError("geheimer Fehlertext")
        return Drive(
            id=self._drive_id,
            name="Family",
            drive_type="project",
            webdav_url="https://x/dav/spaces/drive-1",
        )

    async def list_folder(
        self, webdav_url: str, path: str = "", depth: str = "1"
    ) -> list[DavEntry]:
        self.list_calls.append((path, depth))
        if self._session is not None:
            self.transaction_open_during_network.append(self._session.in_transaction())
        if self._fail:
            raise OpenCloudError("geheimer Fehlertext")
        return list(self._folder_entries.get(path, []))


def _dav(name: str, *, is_collection: bool = False) -> DavEntry:
    return DavEntry(
        href=f"/dav/spaces/drive-1/{name}",
        name=name,
        is_collection=is_collection,
        etag=None,
        last_modified=None,
        content_length=None,
    )


async def _project_with_included_photos(session: AsyncSession, paths: list[str]) -> Project:
    project = Project(name="Costa Rica", opencloud_drive_id="drive-1", opencloud_path="/a")
    session.add(project)
    await session.flush()
    now = datetime(2023, 1, 1, tzinfo=UTC).replace(tzinfo=None)
    scoring_run = ScoringRun(project_id=project.id, status=ScanStatus.SUCCESS)
    session.add(scoring_run)
    await session.flush()
    session.add(
        CriterionScoringRun(
            project_id=project.id, scoring_run_id=scoring_run.id, status=ScanStatus.SUCCESS
        )
    )
    for path in paths:
        photo = Photo(
            project_id=project.id,
            relative_path=path,
            etag=f"etag-{path}",
            content_length=100,
            taken_at=now,
            taken_at_original=now,
            last_modified=now,
        )
        session.add(photo)
        await session.flush()
        session.add(FinalSelectionDecision(photo_id=photo.id, included=True))
    await session.commit()
    return project


async def test_the_raw_preview_counts_raw_matches_and_ignores_sidecars(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project = await _project_with_included_photos(db_session, ["Tag1/a.jpg"])
    fake = _FakeSourceClient(
        folder_entries={"Tag1": [_dav("a.CR2"), _dav("a.CR2.xmp"), _dav("a.xmp"), _dav("a.mov")]}
    )
    app.dependency_overrides[get_opencloud_client] = lambda: fake

    response = await authenticated_api_client.get(f"/projects/{project.id}/export-preview/raw")

    assert response.status_code == 200
    assert response.json() == {"raw_count": 1}
    assert fake.list_calls == [("Tag1", "1")]


async def test_the_raw_preview_counts_every_variant_and_a_shared_partner_twice(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project = await _project_with_included_photos(
        db_session, ["IMG_1.jpg", "IMG_1.heic", "IMG_2.jpg"]
    )
    fake = _FakeSourceClient(
        folder_entries={
            "": [_dav("IMG_1.CR2"), _dav("IMG_1.DNG"), _dav("IMG_1.xmp"), _dav("IMG_2.ARW")]
        }
    )
    app.dependency_overrides[get_opencloud_client] = lambda: fake

    response = await authenticated_api_client.get(f"/projects/{project.id}/export-preview/raw")

    # IMG_1: zwei Varianten, von zwei Fotos genutzt -> vier; IMG_2: eine.
    assert response.json() == {"raw_count": 5}


async def test_an_empty_selection_returns_zero_without_network(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project = Project(name="Leer", opencloud_drive_id="drive-1", opencloud_path="/a")
    db_session.add(project)
    await db_session.commit()
    fake = _FakeSourceClient(folder_entries={"": [_dav("a.CR2")]})
    app.dependency_overrides[get_opencloud_client] = lambda: fake

    response = await authenticated_api_client.get(f"/projects/{project.id}/export-preview/raw")

    assert response.status_code == 200
    assert response.json() == {"raw_count": 0}
    assert fake.resolve_calls == 0
    assert fake.list_calls == []


async def test_an_opencloud_error_is_503_with_a_fixed_sentence_and_no_error_text(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project = await _project_with_included_photos(db_session, ["a.jpg"])
    fake = _FakeSourceClient(fail=True)
    app.dependency_overrides[get_opencloud_client] = lambda: fake

    response = await authenticated_api_client.get(f"/projects/{project.id}/export-preview/raw")

    assert response.status_code == 503
    assert response.json() == {"detail": "Die RAW-Dateien konnten nicht gezählt werden."}
    assert "geheimer Fehlertext" not in response.text


async def test_a_foreign_space_answers_with_the_same_503(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project = await _project_with_included_photos(db_session, ["a.jpg"])
    fake = _FakeSourceClient(folder_entries={"": [_dav("a.CR2")]}, drive_id="fremd")
    app.dependency_overrides[get_opencloud_client] = lambda: fake

    response = await authenticated_api_client.get(f"/projects/{project.id}/export-preview/raw")

    assert response.status_code == 503
    assert response.json() == {"detail": "Die RAW-Dateien konnten nicht gezählt werden."}
    assert fake.list_calls == []


async def test_the_raw_preview_is_404_for_an_unknown_project_without_network(
    authenticated_api_client: httpx.AsyncClient,
) -> None:
    fake = _FakeSourceClient()
    app.dependency_overrides[get_opencloud_client] = lambda: fake

    response = await authenticated_api_client.get("/projects/999999/export-preview/raw")

    assert response.status_code == 404
    assert fake.resolve_calls == 0


async def test_the_run_summary_carries_the_choice_and_both_raw_counters(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project, _photo = await _project_with_one_included_photo(db_session)
    await _add_export_run(
        db_session, project.id, include_raw=True, raw_count=3, raw_exported_count=2
    )

    response = await authenticated_api_client.get(f"/projects/{project.id}/exports")

    summary = response.json()[0]
    assert summary["include_raw"] is True
    assert summary["raw_count"] == 3
    assert summary["raw_exported_count"] == 2


async def test_the_raw_preview_holds_no_transaction_while_waiting_on_opencloud(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    """M5.4: Die Netzwartezeit haelt weder Transaktion noch Verbindung - sonst blockierte ein
    langsames OpenCloud einen Pool-Platz je wartender Anfrage."""
    project = await _project_with_included_photos(db_session, ["Tag1/a.jpg", "Tag2/b.jpg"])
    fake = _FakeSourceClient(
        folder_entries={"Tag1": [_dav("a.CR2")], "Tag2": [_dav("b.CR2")]},
        session=db_session,
    )
    app.dependency_overrides[get_opencloud_client] = lambda: fake

    response = await authenticated_api_client.get(f"/projects/{project.id}/export-preview/raw")

    assert response.json() == {"raw_count": 2}
    assert fake.transaction_open_during_network == [False, False, False]
