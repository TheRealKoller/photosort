"""Der Export-Lauf: Zielordner, eingefrorener Plan, COPY je Foto.

Der Plan (Tag, Nummer, Event-Teil, Zielpfad) steht FEST, bevor der erste Schreibzugriff laeuft:
er wird in den Schnappschuss committet, und ab dort ist er unveraenderlich. Kopiert wird
ausschliesslich nach `destination_path`; ein gescheitertes Foto laesst seine Nummer frei.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import photosort.worker._runs as runs
from photosort.config import settings
from photosort.db import async_session_factory
from photosort.events import EventSpan
from photosort.export_plan import (
    EventFacts,
    ExportEntry,
    PlannedPhoto,
    parent_folder,
    plan_companions,
    plan_export,
)
from photosort.export_source import list_parent_folders, resolve_project_drive
from photosort.final_selection import IncludedSelection, included_photos
from photosort.models import (
    Event,
    ExportPhoto,
    ExportPhotoKind,
    ExportRun,
    ExportRunStatus,
    Project,
)
from photosort.opencloud.client import OpenCloudClient, OpenCloudError, join_remote_path
from photosort.opencloud.webdav_xml import DavEntry
from photosort.run_cancel import cancel_requested


class ExportClient(Protocol):
    """The subset of OpenCloudClient that export needs — narrow, so tests can fake it and record
    which write operation went where."""

    async def resolve_drive(self, name: str | None) -> Any: ...

    async def mkcol(self, webdav_url: str, path: str) -> None: ...

    async def copy(self, webdav_url: str, source_path: str, dest_url: str) -> None: ...

    async def list_folder(
        self, webdav_url: str, path: str = "", depth: str = "1"
    ) -> list[DavEntry]: ...


# Der feste Wurzelordner des Exports - eine Modulkonstante, KEIN Env-Parameter. Er begrenzt den
# ersten Schreibpfad der Anwendung auf OpenCloud strukturell: Jede Schreiboperation (MKCOL/COPY)
# liegt unter diesem einen Ordner.
EXPORT_ROOT_FOLDER = "PhotoSort-Export"


# Obergrenze der Ordnernamen-Laenge nach der Bereinigung - begrenzt einen Freitext (`Project.name`)
# als Pfadbestandteil eines HTTP-Headers, nicht die Benutzung.
EXPORT_FOLDER_NAME_MAX_LENGTH = 200


# Checkpoint-Granularitaet der je-Foto-Ergebnisse: je Block werden `exported_count`/`failed_count`,
# `last_progress_at` und die bereits geschriebenen `export_photos.error`-Zeilen committet. Ein
# Abbruch mitten im Lauf verliert so hoechstens die Ergebnisse des letzten Blocks statt des ganzen
# Laufs.
EXPORT_COMMIT_BATCH_SIZE = 50


class _ListingCancelled(Exception):
    """Abbruchwunsch waehrend der Ordnerermittlung. Bricht ueber die `TaskGroup` des Listings die
    uebrigen Ordner ab; der Lauf endet `cancelled`, bevor irgendetwas geschrieben wurde."""


# Die C0/C1-Steuerzeichen, die aus dem Ordnernamen entfernt werden. U+007F (DEL) ist C0, U+0080-
# U+009F sind C1. Ein Steuerzeichen im `Destination`-Header waere eine Header-Injection; sie
# gehoeren deshalb nicht in den Ordnernamen (Security Muss).
_CONTROL_CHARS = frozenset(
    [chr(c) for c in range(0x20)] + [chr(0x7F)] + [chr(c) for c in range(0x80, 0xA0)]
)


def sanitize_project_name(name: str) -> str:
    """Bereinigt den Projektnamen fuer den Zielordnernamen (Security Muss).

    Entfernt werden C0/C1-Steuerzeichen sowie Schraeg- und Rueckwaertsschraegstrich; anschliessend
    wird Leerraum zusammengezogen und die Laenge begrenzt. Reine Punkt-Namen (`.`, `..`) werden
    geleert, damit kein `..`-Segment entsteht - die Rueckfallebene ist `join_remote_path`'s
    `..`-Ablehnung, nicht der alleinige Schutz."""
    cleaned = "".join(ch for ch in name if ch not in _CONTROL_CHARS)
    cleaned = cleaned.replace("/", " ").replace("\\", " ")
    cleaned = " ".join(cleaned.split())
    if cleaned.strip(".") == "":
        cleaned = ""
    return cleaned[:EXPORT_FOLDER_NAME_MAX_LENGTH].rstrip()


def build_export_folder_name(project_name: str, now: datetime) -> str:
    """`<bereinigter Projektname> <YYYY-MM-DD HH-MM-SS.ffffff>` - dateisystem-/WebDAV-sicher, ohne
    `:` im Zeitstempel, mit Mikrosekunden fuer strukturelle Eindeutigkeit."""
    timestamp = now.strftime("%Y-%m-%d %H-%M-%S.%f")
    name = sanitize_project_name(project_name)
    return f"{name} {timestamp}".strip()


async def _plan_for(session: AsyncSession, selection: IncludedSelection) -> list[PlannedPhoto]:
    """Der Zielplan des Laufs - Endauswahl UND Eventzeilen aus DEMSELBEN Lauf.

    Gelesen werden genau sechs Spalten (`id`, `started_at`, `ended_at`, `place_kind`,
    `landmark_name`, `place_name`), kein `SELECT *`: Der Plan braucht weder Koordinaten noch
    Position."""
    if selection.run_id is None:
        return []
    rows = (
        await session.execute(
            select(
                Event.id,
                Event.started_at,
                Event.ended_at,
                Event.place_kind,
                Event.landmark_name,
                Event.place_name,
            ).where(Event.criterion_scoring_run_id == selection.run_id)
        )
    ).all()
    facts = [
        EventFacts(
            event_id=row.id,
            started_at=row.started_at,
            ended_at=row.ended_at,
            place_kind=row.place_kind,
            landmark_name=row.landmark_name,
            place_name=row.place_name,
        )
        for row in rows
    ]
    spans = [
        EventSpan(event_id=fact.event_id, started_at=fact.started_at, ended_at=fact.ended_at)
        for fact in facts
    ]
    entries = [
        ExportEntry(
            photo_id=photo.photo_id,
            relative_path=photo.relative_path,
            taken_at=photo.taken_at,
            ranked_event_id=photo.ranked_event_id,
        )
        for photo in selection.photos
    ]
    return plan_export(entries, spans, facts)


def _export_overlaps_scan_root(opencloud_path: str) -> bool:
    """Der Export-Wurzelordner `PhotoSort-Export` liegt am Drive-Root. Er liegt damit im Scan-Baum,
    wenn der Scan die Drive-Wurzel selbst ist (`opencloud_path` leer oder `/`) - der naechste Scan
    importierte die exportierten Kopien sonst als neue Fotos."""
    return opencloud_path.strip("/") == ""


async def _plan_companion_rows(
    session: AsyncSession,
    client: ExportClient,
    run: ExportRun,
    webdav_url: str,
    plan: list[PlannedPhoto],
) -> dict[int, list[ExportPhoto]] | None:
    """Listet die Elternordner, legt die Begleitzeilen an und committet sie samt `raw_count` -
    der ZWEITE Plan-Commit, VOR dem ersten Schreibzugriff. `None` heisst: Abbruchwunsch waehrend
    der Ordnerermittlung.

    Jeder fertige Ordner committet `last_progress_at`: Sonst schloesse der Stillstands-Waechter eine
    lange Ordnerermittlung als haengend ab, waehrend der Lauf danach noch `MKCOL`/`COPY` absetzte.
    Derselbe Punkt liest den Abbruchwunsch."""

    async def note_listing_progress(_folder: str) -> None:
        run.last_progress_at = runs.now_utc()
        await session.commit()
        if await cancel_requested(session, run):
            raise _ListingCancelled

    try:
        folder_names = await list_parent_folders(
            client,
            webdav_url,
            (parent_folder(planned.relative_path) for planned in plan),
            on_folder_listed=note_listing_progress,
        )
    except _ListingCancelled:
        return None
    companions = plan_companions(plan, folder_names)
    rows_by_photo: dict[int, list[ExportPhoto]] = {}
    for companion in companions:
        row = ExportPhoto(
            export_run_id=run.id,
            photo_id=companion.photo_id,
            kind=ExportPhotoKind(companion.kind),
            relative_path=companion.relative_path,
            destination_path=companion.destination_path,
            copied=False,
        )
        session.add(row)
        rows_by_photo.setdefault(companion.photo_id, []).append(row)
    run.raw_count = sum(1 for companion in companions if companion.kind == "raw")
    await session.commit()
    return rows_by_photo


async def run_export(
    session: AsyncSession,
    client: ExportClient,
    project: Project,
    *,
    run_id: int | None = None,
) -> ExportRun | None:
    """Der Export-Lauf. Ein leeres Projekt erzeugt KEINEN Lauf (None).

    Mit `run_id` uebernimmt er den von der API angelegten, wartenden Lauf; wurde der in der
    Warteschlange abgebrochen, endet er ohne jede Arbeit (None). Ohne `run_id` legt er die Zeile
    selbst an.

    Einzelfehler je `COPY` schreiben in die Schnappschusszeile (`export_photos.error`) und lassen
    den Lauf weiterlaufen - er endet trotz Teilfehlern `success`. Nur ein fataler Fehler
    (Zielordner nicht anlegbar, OpenCloud nicht erreichbar) endet `failed`.
    Ein Abbruchwunsch wird vor jedem COPY gelesen: der Ordner und die bereits kopierten Fotos
    bleiben auf OpenCloud, der Lauf endet `cancelled`."""
    if run_id is not None:
        taken_over = await runs.take_over_queued_run(session, ExportRun, run_id)
        if taken_over is None:
            return None
        run = taken_over
        included = await included_photos(session, project.id)
    else:
        included = await included_photos(session, project.id)
        if not included.photos:
            return None
        run = ExportRun(project_id=project.id, status=ExportRunStatus.RUNNING)
        session.add(run)
        await session.commit()
        await session.refresh(run)

    # Der Zeitstempel wird HIER genommen - im nacheinander arbeitenden Worker -, damit zwei Laeufe
    # nicht in derselben Mikrosekunde beginnen: ein erneuter Export erzeugt immer einen weiteren
    # neuen Ordner.
    target_path = f"{EXPORT_ROOT_FOLDER}/{build_export_folder_name(project.name, runs.now_utc())}"
    run.target_path = target_path
    # Der Plan steht, BEVOR der erste Schreibzugriff laeuft, und wird mit EINEM Commit
    # eingefroren. Ab hier ist er unveraenderlich; ein gescheitertes Foto laesst seine Nummer frei.
    plan = await _plan_for(session, included)
    run.photo_count = len(plan)
    snapshots: dict[int, ExportPhoto] = {}
    for planned in plan:
        row = ExportPhoto(
            export_run_id=run.id,
            photo_id=planned.photo_id,
            relative_path=planned.relative_path,
            destination_path=planned.destination_path,
            copied=False,
        )
        if planned.error is not None:
            row.error = planned.error
        session.add(row)
        snapshots[planned.photo_id] = row
    await session.commit()

    # Vor dem `try`, damit beide Fehlerpfade die Zaehler-Standorte kennen. Eine Zeile, deren
    # Endung ausserhalb `IMAGE_EXTENSIONS` liegt, ist schon jetzt ein Einzelfehler - sie wird nie
    # kopiert. Foto- und Fehlerzaehler zaehlen nur `photo`, `raw_exported_count` nur `raw`.
    exported = 0
    failed = sum(1 for planned in plan if planned.error is not None)
    raw_exported = 0
    copy_count = 0
    companions_by_photo: dict[int, list[ExportPhoto]] = {}

    def note_progress() -> None:
        run.exported_count = exported
        run.failed_count = failed
        run.raw_exported_count = raw_exported
        run.last_progress_at = runs.now_utc()

    try:
        drive = await resolve_project_drive(client, project)
        if _export_overlaps_scan_root(project.opencloud_path):
            raise OpenCloudError(
                "Das Projekt scannt die Drive-Wurzel; ein Export dorthin wuerde die Kopien beim "
                "naechsten Scan als neue Fotos importieren."
            )
        webdav_url = drive.webdav_url

        if run.include_raw:
            planned_rows = await _plan_companion_rows(session, client, run, webdav_url, plan)
            if planned_rows is None:
                await runs.finish_cancelled(session, run)
                return run
            companions_by_photo = planned_rows

        await client.mkcol(webdav_url, EXPORT_ROOT_FOLDER)
        await client.mkcol(webdav_url, target_path)

        # Je ZIELTAG genau ein Ordner, aufsteigend. Die Ordner entstehen aus dem Plan, nicht aus
        # dem Kopiererfolg: ein Tag, dessen einziges Foto spaeter scheitert, behaelt seinen Ordner.
        day_folders: list[str] = []
        seen_days: set[str] = set()
        for planned in plan:
            day = planned.day.isoformat()
            if day not in seen_days:
                seen_days.add(day)
                day_folders.append(day)
        for day in day_folders:
            await client.mkcol(webdav_url, f"{target_path}/{day}")

        for planned in plan:
            if await cancel_requested(session, run):
                break
            snapshot = snapshots[planned.photo_id]
            if planned.error is None:
                try:
                    # Das Ziel laeuft AUSSCHLIESSLICH ueber `join_remote_path` - nie manuelle
                    # Konkatenation roher Namen (Security Muss gegen Header-Injection und
                    # `..`-Ausbruch). Der Aufruf steht INNERHALB des je-Zeile-try: eine Quelle,
                    # deren Pfad die Regeln verletzt, scheitert als Einzelfehler in
                    # `export_photos.error`, nie bricht sie den Lauf ab.
                    dest_url = join_remote_path(
                        webdav_url, f"{target_path}/{planned.destination_path}"
                    )
                    await client.copy(webdav_url, planned.relative_path, dest_url)
                    snapshot.copied = True
                    exported += 1
                except OpenCloudError as exc:
                    failed += 1
                    snapshot.error = str(exc)
                copy_count += 1
                note_progress()
                if copy_count % EXPORT_COMMIT_BATCH_SIZE == 0:
                    await session.commit()

            # Foto fuer Foto: erst das Foto, dann seine RAW-Partner, dann seine
            # Bearbeitungsdateien. Jede Zeile hat ihr eigenes `COPY` und ihren eigenen Fehler;
            # die Abbruchpruefung steht vor JEDEM `COPY`, weil RAW-Kopien gross sind.
            for companion_snapshot in companions_by_photo.get(planned.photo_id, []):
                if await cancel_requested(session, run):
                    break
                try:
                    dest_url = join_remote_path(
                        webdav_url, f"{target_path}/{companion_snapshot.destination_path}"
                    )
                    await client.copy(webdav_url, companion_snapshot.relative_path, dest_url)
                    companion_snapshot.copied = True
                    if companion_snapshot.kind is ExportPhotoKind.RAW:
                        raw_exported += 1
                except OpenCloudError as exc:
                    companion_snapshot.error = str(exc)
                copy_count += 1
                note_progress()
                if copy_count % EXPORT_COMMIT_BATCH_SIZE == 0:
                    await session.commit()

        note_progress()
        if await cancel_requested(session, run):
            # Der bis hierher erzielte Stand wird committet, BEVOR finish_cancelled zurueckrollt -
            # Zielpfad, Kopierzahl und RAW-Zaehler bleiben sichtbar.
            await session.commit()
            await runs.finish_cancelled(session, run)
            return run
        run.status = ExportRunStatus.SUCCESS
        run.finished_at = runs.now_utc()
        await session.commit()
    except asyncio.CancelledError:
        # Persistiert den bis hierher erzielten Stand, BEVOR fail_export_run zurueckrollt - der
        # failed-Bericht bildet so die real erfolgten COPYs ab.
        run.exported_count = exported
        run.failed_count = failed
        run.raw_exported_count = raw_exported
        run.last_progress_at = runs.now_utc()
        await session.commit()
        await runs.fail_export_run(
            session, run, "Lauf abgebrochen (Job-Timeout oder Worker-Shutdown)."
        )
        raise
    except Exception as exc:
        run.exported_count = exported
        run.failed_count = failed
        run.raw_exported_count = raw_exported
        run.last_progress_at = runs.now_utc()
        await session.commit()
        await runs.fail_export_run(session, run, str(exc))
        return run
    return run


async def export_project(
    ctx: dict[str, Any], project_id: int, run_id: int | None = None
) -> int | None:
    async with async_session_factory() as session:
        project = await session.get(Project, project_id)
        if project is None:
            raise ValueError(f"Project {project_id} not found")

        async with OpenCloudClient(
            settings.opencloud_base_url, settings.opencloud_username, settings.opencloud_app_token
        ) as client:
            run = await run_export(session, client, project, run_id=run_id)
        return run.id if run is not None else None
