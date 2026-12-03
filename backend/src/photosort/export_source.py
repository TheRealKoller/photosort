"""Der OpenCloud-Zugriff des Exports: Space-Abgleich und ein Listing je Elternordner.

DIE EINZIGE LESESTELLE des Exports. Vorschau (`api/export.py`) und Worker (`worker/export.py`)
rufen dieselben beiden Funktionen; eine zweite Abfrage lieferte still eine andere Zahl vor dem
Lauf als Zeilen danach.

SPACE-ABGLEICH: Der Export gehoert auf die WebDAV-URL des am PROJEKT persistierten
`opencloud_drive_id`, nie auf den globalen Config-Namen. Ein abweichender Space faellt VOR dem
ersten `PROPFIND` aus - ein Lesezugriff auf einen fremden Space waere ein Vertraulichkeitsbruch.

LISTING: je verschiedenem Ordner genau ein `list_folder` mit `Depth: 1`, begrenzt parallel ueber
`settings.opencloud_folder_count_concurrency`; zurueck kommen nur Namen von Nicht-Sammlungen. Eine
Sammlung namens `<Stamm>.CR2` wuerde per `COPY` ohne `Depth` einen ganzen Baum kopieren. Jeder
Fehler bricht den ganzen Aufruf ab: eine Teilmenge waere eine Vollstaendigkeit, die niemand
geprueft hat. Abgebrochen heisst dabei auch: laufende und am Semaphor wartende Listings enden,
bevor der Aufruf zurueckkehrt - sonst fragte ein Rest nach dem Schliessen des Clients weiter an.

KEIN LOGGING und kein Import aus `api/` oder `worker/` - das Modul laeuft in beiden Prozessen.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from typing import Protocol

from photosort.config import settings
from photosort.models import Project
from photosort.opencloud.client import Drive, OpenCloudError
from photosort.opencloud.webdav_xml import DavEntry


class ExportSourceClient(Protocol):
    """Der schmale Ausschnitt des OpenCloud-Clients, den die Quellpruefung braucht."""

    async def resolve_drive(self, name: str | None) -> Drive: ...

    async def list_folder(
        self, webdav_url: str, path: str = "", depth: str = "1"
    ) -> list[DavEntry]: ...


async def resolve_project_drive(client: ExportSourceClient, project: Project) -> Drive:
    """Der Space des Projekts samt Abgleich gegen die Konfiguration.

    Weicht die Konfiguration zwischen Scan und Export ab, faellt der Aufruf hier aus, bevor
    irgendein Pfad gelesen oder geschrieben wird."""
    drive = await client.resolve_drive(settings.opencloud_drive_name or None)
    if drive.id != project.opencloud_drive_id:
        raise OpenCloudError(
            f"OpenCloud-Space der Konfiguration ({drive.id!r}) weicht vom Projekt "
            f"({project.opencloud_drive_id!r}) ab."
        )
    return drive


async def list_parent_folders(
    client: ExportSourceClient,
    webdav_url: str,
    folders: Iterable[str],
    *,
    on_folder_listed: Callable[[str], Awaitable[None]] | None = None,
) -> dict[str, list[str]]:
    """Der Dateiinhalt je verschiedenem Elternordner - nur Namen, keine Sammlungen.

    Die Rueckgabe ist auf die Eingabemenge beschraenkt und in sortierter Ordnerreihenfolge
    aufgebaut. Ein gescheiterter Ordner bricht ueber die `TaskGroup` alle uebrigen ab, wartet sie
    vollstaendig ab und reicht den URSPRUENGLICHEN Fehler weiter - nie eine kleinere Zahl.

    `on_folder_listed` laeuft nach jedem fertigen Ordner, nacheinander statt parallel und noch
    innerhalb seines Parallelitaetsplatzes: der Worker schreibt darin Fortschritt in seine eine
    Sitzung, und ein dort erkannter Abbruch soll vor dem naechsten Listing greifen. Ein Fehler des
    Rueckrufs bricht wie ein Listing-Fehler alles ab."""
    unique_folders = sorted(set(folders))
    semaphore = asyncio.Semaphore(settings.opencloud_folder_count_concurrency)
    callback_lock = asyncio.Lock()
    results: dict[str, list[str]] = {}
    failed = asyncio.Event()

    async def _names(folder: str) -> None:
        async with semaphore:
            # Der Fehler wird markiert, SOLANGE der Platz noch belegt ist: Die Freigabe des
            # Semaphors weckt sonst einen wartenden Ordner, der sein `PROPFIND` absetzt, bevor der
            # Abbruch der `TaskGroup` ihn erreicht.
            if failed.is_set():
                return
            try:
                entries = await client.list_folder(webdav_url, folder, depth="1")
                results[folder] = [entry.name for entry in entries if not entry.is_collection]
                if on_folder_listed is not None:
                    async with callback_lock:
                        await on_folder_listed(folder)
            except BaseException:
                failed.set()
                raise

    try:
        async with asyncio.TaskGroup() as group:
            for folder in unique_folders:
                group.create_task(_names(folder))
    except BaseExceptionGroup as failure:
        raise failure.exceptions[0] from None
    return {folder: results[folder] for folder in unique_folders}
