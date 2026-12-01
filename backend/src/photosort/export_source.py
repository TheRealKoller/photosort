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
geprueft hat.

KEIN LOGGING und kein Import aus `api/` oder `worker/` - das Modul laeuft in beiden Prozessen.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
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
    client: ExportSourceClient, webdav_url: str, folders: Iterable[str]
) -> dict[str, list[str]]:
    """Der Dateiinhalt je verschiedenem Elternordner - nur Namen, keine Sammlungen.

    Die Rueckgabe ist auf die Eingabemenge beschraenkt und in sortierter Ordnerreihenfolge
    aufgebaut. `asyncio.gather` laeuft ohne `return_exceptions`: ein gescheiterter Ordner bricht
    den ganzen Aufruf ab, statt eine kleinere Zahl zu liefern."""
    unique_folders = sorted(set(folders))
    semaphore = asyncio.Semaphore(settings.opencloud_folder_count_concurrency)

    async def _names(folder: str) -> list[str]:
        async with semaphore:
            entries = await client.list_folder(webdav_url, folder, depth="1")
        return [entry.name for entry in entries if not entry.is_collection]

    results = await asyncio.gather(*(_names(folder) for folder in unique_folders))
    return dict(zip(unique_folders, results, strict=True))
