"""Die einzige Lesestelle des Exports auf OpenCloud (`export_source.py`).

Zwei Zusagen, die hier strukturell geprueft werden:
- Der Drive-Abgleich vergleicht den konfigurierten Space mit dem am PROJEKT persistierten und
  faellt VOR dem ersten `PROPFIND` aus; ein stiller Lesezugriff auf einen fremden Space waere ein
  Vertraulichkeitsbruch.
- Je verschiedenem Elternordner genau ein `list_folder` mit `Depth: 1`, begrenzt parallel; jede
  Sammlung und jeder andere Fehler faellt aus dem Ergebnis heraus bzw. bricht den ganzen Aufruf ab.
"""

from __future__ import annotations

import ast
import asyncio
from datetime import datetime
from pathlib import Path

import pytest

import photosort
from photosort.config import settings
from photosort.export_source import list_parent_folders, resolve_project_drive
from photosort.models import Project
from photosort.opencloud.client import Drive, OpenCloudError
from photosort.opencloud.webdav_xml import DavEntry

DRIVE = Drive(
    id="drive-1",
    name="Family",
    drive_type="project",
    webdav_url="https://cloud.example.com/dav/spaces/drive-1",
)


def entry(name: str, *, is_collection: bool = False) -> DavEntry:
    return DavEntry(
        href=f"/dav/spaces/drive-1/{name}",
        name=name,
        is_collection=is_collection,
        etag=None,
        last_modified=datetime(2026, 11, 1, 10, 0),
        content_length=None,
    )


def project(drive_id: str = DRIVE.id) -> Project:
    return Project(name="Costa Rica", opencloud_drive_id=drive_id, opencloud_path="/a")


class RecordingSourceClient:
    def __init__(
        self,
        *,
        folder_entries: dict[str, list[DavEntry]] | None = None,
        fail_folders: set[str] | None = None,
        drive_id: str = DRIVE.id,
    ) -> None:
        self.list_calls: list[tuple[str, str]] = []
        self._folder_entries = folder_entries or {}
        self._fail_folders = fail_folders or set()
        self._drive_id = drive_id

    async def resolve_drive(self, name: str | None) -> Drive:
        return Drive(
            id=self._drive_id,
            name="Family",
            drive_type="project",
            webdav_url=DRIVE.webdav_url,
        )

    async def list_folder(
        self, webdav_url: str, path: str = "", depth: str = "1"
    ) -> list[DavEntry]:
        self.list_calls.append((path, depth))
        if path in self._fail_folders:
            raise OpenCloudError("Listing kaputt")
        return list(self._folder_entries.get(path, []))


class SlowSourceClient(RecordingSourceClient):
    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self.in_flight = 0
        self.max_in_flight = 0

    async def list_folder(
        self, webdav_url: str, path: str = "", depth: str = "1"
    ) -> list[DavEntry]:
        self.in_flight += 1
        self.max_in_flight = max(self.max_in_flight, self.in_flight)
        try:
            await asyncio.sleep(0.01)
            return await super().list_folder(webdav_url, path, depth)
        finally:
            self.in_flight -= 1


async def test_the_drive_of_the_project_is_returned() -> None:
    client = RecordingSourceClient()

    drive = await resolve_project_drive(client, project())

    assert drive.webdav_url == DRIVE.webdav_url


async def test_a_foreign_drive_fails_with_the_unchanged_message() -> None:
    client = RecordingSourceClient(drive_id="ein-anderer-space")

    with pytest.raises(OpenCloudError, match="weicht vom Projekt"):
        await resolve_project_drive(client, project())


async def test_each_distinct_folder_is_listed_once_with_depth_one() -> None:
    client = RecordingSourceClient(
        folder_entries={"Tag1": [entry("a.CR2")], "Tag2": [entry("b.xmp")]}
    )

    result = await list_parent_folders(client, DRIVE.webdav_url, ["Tag1", "Tag2", "Tag1"])

    assert result == {"Tag1": ["a.CR2"], "Tag2": ["b.xmp"]}
    assert sorted(client.list_calls) == [("Tag1", "1"), ("Tag2", "1")]


async def test_a_collection_named_like_a_partner_is_not_a_name() -> None:
    """Ein Ordner `<Stamm>.CR2` wuerde per `COPY` ohne `Depth` einen ganzen Baum kopieren - er
    darf deshalb nie als Dateiname zurueckkommen."""
    client = RecordingSourceClient(
        folder_entries={
            "": [
                entry("IMG_1.CR2", is_collection=True),
                entry("IMG_1.CR2.xmp"),
                entry("Unterordner", is_collection=True),
            ]
        }
    )

    result = await list_parent_folders(client, DRIVE.webdav_url, [""])

    assert result == {"": ["IMG_1.CR2.xmp"]}


async def test_an_empty_folder_set_does_no_network_access() -> None:
    client = RecordingSourceClient()

    assert await list_parent_folders(client, DRIVE.webdav_url, []) == {}
    assert client.list_calls == []


async def test_the_parallelism_stays_within_the_configured_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "opencloud_folder_count_concurrency", 2)
    client = SlowSourceClient()
    folders = [f"Tag{index}" for index in range(8)]

    await list_parent_folders(client, DRIVE.webdav_url, folders)

    assert client.max_in_flight <= 2
    assert len(client.list_calls) == 8


async def test_one_failing_folder_aborts_the_whole_listing() -> None:
    """Fail closed: eine kleinere, plausible Zahl waere eine Vollstaendigkeit, die niemand
    geprueft hat."""
    client = RecordingSourceClient(folder_entries={"Tag1": [entry("a.CR2")]}, fail_folders={"Tag2"})

    with pytest.raises(OpenCloudError):
        await list_parent_folders(client, DRIVE.webdav_url, ["Tag1", "Tag2"])


class FailFastClient(RecordingSourceClient):
    """Ein Ordner scheitert sofort, die uebrigen warten lange - der Fehler muss sie abbrechen."""

    def __init__(self, failing: str) -> None:
        super().__init__(fail_folders={failing})
        self.in_flight = 0
        self.finished: list[str] = []

    async def list_folder(
        self, webdav_url: str, path: str = "", depth: str = "1"
    ) -> list[DavEntry]:
        self.in_flight += 1
        try:
            self.list_calls.append((path, depth))
            if path in self._fail_folders:
                raise OpenCloudError("Listing kaputt")
            await asyncio.sleep(10)
            self.finished.append(path)
            return []
        finally:
            self.in_flight -= 1


async def test_a_failure_cancels_the_running_and_the_waiting_listings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nach dem Fehler startet kein weiteres `list_folder`, und beim Zurueckkehren laeuft keins
    mehr - sonst fragte ein Rest nach dem Schliessen des Clients weiter bei OpenCloud an."""
    monkeypatch.setattr(settings, "opencloud_folder_count_concurrency", 2)
    client = FailFastClient(failing="Tag0")
    folders = [f"Tag{index}" for index in range(6)]

    with pytest.raises(OpenCloudError, match="Listing kaputt"):
        await asyncio.wait_for(list_parent_folders(client, DRIVE.webdav_url, folders), 2)

    started = len(client.list_calls)
    await asyncio.sleep(0.05)
    assert client.in_flight == 0
    assert len(client.list_calls) == started
    assert started <= 2
    assert client.finished == []


async def test_each_finished_folder_is_reported_to_the_callback() -> None:
    client = RecordingSourceClient(
        folder_entries={"Tag1": [entry("a.CR2")], "Tag2": [entry("b.xmp")]}
    )
    reported: list[str] = []

    async def on_folder_listed(folder: str) -> None:
        reported.append(folder)

    await list_parent_folders(
        client, DRIVE.webdav_url, ["Tag2", "Tag1"], on_folder_listed=on_folder_listed
    )

    assert sorted(reported) == ["Tag1", "Tag2"]


SRC_DIR = Path(photosort.__file__).resolve().parent


def _imports(relative_path: str) -> set[str]:
    tree = ast.parse((SRC_DIR / relative_path).read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            modules.add(node.module)
    return modules


def test_the_source_module_imports_neither_api_nor_worker() -> None:
    """`export_source.py` wird von API UND Worker importiert; ein `worker`-Import zoegerte
    mediapipe/tensorflow in den Request-Pfad, ein `api`-Import zoege die Request-Schicht in den
    Worker."""
    modules = _imports("export_source.py")

    assert not {module for module in modules if module.startswith("photosort.api")}
    assert not {module for module in modules if module.startswith("photosort.worker")}


def test_the_source_module_adds_no_logging() -> None:
    assert "logging" not in _imports("export_source.py")
