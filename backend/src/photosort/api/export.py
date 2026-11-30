"""Der Export der Endauswahl nach OpenCloud - Preview, Ausloeser, Detail und Archiv-Liste.

Anzahl VORHER (`export-preview`, synchron), 202 + Polling WAEHREND (`export`, der Ausloeser),
die eingefrorene Zuordnung DANACH (`exports/{run_id}`) und alle Laeufe des Projekts
(`exports`). Dazu `ProjectOut.last_export_run` fuer den Polling-Zustand (Muster `last_scan`).

SICHERHEIT: Der Torwaechter haengt am ROUTER, nicht am Endpunkt - und genau das ist hier
moeglich, weil KEIN Endpunkt dieses Routers das `User`-Objekt selbst braucht. Der Ausloeser nimmt
kein `current_user` entgegen (das Ergebnis gehoert dem Projekt, `export_runs` ohne `user_id`) -
seine Authentifizierung ist an der Funktionssignatur NICHT sichtbar. Er traegt deshalb DREI
Sicherungen: die Router-Dependency hier, den Eintrag in
`tests/test_auth_guard.py::_protected_router_operations()` und einen eigenen, pfadbenannten
401-Fall in `tests/test_api_export.py`. Beide Lesepfade sind projektgebunden: ein unbekanntes
Projekt ist `404` (keine leere Liste), ein fremder Lauf antwortet wie ein unbekannter.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from photosort.api.deps import JobEnqueuer, get_current_user, get_job_enqueuer, get_session
from photosort.api.projects import ExportRunSummary
from photosort.api.responses import TriggerQueuedOut
from photosort.final_selection import included_photos
from photosort.models import ExportPhoto, ExportRun, ExportRunStatus, Project

router = APIRouter(prefix="/projects", tags=["export"], dependencies=[Depends(get_current_user)])


async def _ensure_project(session: AsyncSession, project_id: int) -> None:
    """`404` wortgleich mit `api/projects.py::_get_project_or_404`. Ueber eine Abfrage statt
    `session.get`: Nach einem `rollback` darf kein abgelaufenes Objekt der Identity-Map die
    Antwort bestimmen."""
    found = (
        await session.execute(select(Project.id).where(Project.id == project_id))
    ).scalar_one_or_none()
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Projekt nicht gefunden.")


class ExportPreviewOut(BaseModel):
    photo_count: int


class ExportPhotoOut(BaseModel):
    """Eine Zeile des eingefrorenen Schnappschusses: Quellpfad, Zielpfad, Kopierstand, Fehler.

    `source_path` ist der eingefrorene `relative_path`; der Lesepfad benennt beide Seiten
    symmetrisch, obwohl die Spalte in der Datenbank anders heisst."""

    source_path: str
    destination_path: str
    copied: bool
    error: str | None


class ExportRunDetailOut(BaseModel):
    """Der Export-Lauf samt JEDER Zeile - die Bestaetigung DANACH.

    Teilfehler enden mit Status `success`: der Lauf hat jedes Foto versucht, und die
    gescheiterten Zeilen tragen `copied=false` und `error`. `success` ist damit keine Aussage
    "jedes Foto liegt auf OpenCloud". Den Abbruchmerker traegt der Polling-Zustand
    (`ExportRunSummary.cancel_requested_at`), nicht dieses Detail."""

    id: int
    status: ExportRunStatus
    started_at: datetime
    finished_at: datetime | None
    target_path: str | None
    photo_count: int
    exported_count: int
    failed_count: int
    error_message: str | None
    photos: list[ExportPhotoOut]


@router.get("/{project_id}/export-preview", response_model=ExportPreviewOut)
async def export_preview(
    project_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ExportPreviewOut:
    """Die Anzahl der Endauswahl-Fotos - dieselbe Ableitung, die der Export gleich nimmt
    (`final_selection.included_photos`), server-autoritativ vor dem Ausloesen."""
    await _ensure_project(session, project_id)
    selection = await included_photos(session, project_id)
    return ExportPreviewOut(photo_count=len(selection.photos))


@router.post(
    "/{project_id}/export",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=TriggerQueuedOut,
)
async def trigger_export(
    project_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
    enqueuer: Annotated[JobEnqueuer, Depends(get_job_enqueuer)],
) -> TriggerQueuedOut:
    """Legt den wartenden Lauf VOR dem Einreihen an (Muster `trigger_scan`) und antwortet 202.
    Ohne Endauswahl entsteht kein Lauf - die Antwort bleibt dieselbe. Kein `current_user`: das
    Ergebnis gehoert dem Projekt."""
    await _ensure_project(session, project_id)
    if not (await included_photos(session, project_id)).photos:
        return TriggerQueuedOut(status="queued")
    run = ExportRun(project_id=project_id, status=ExportRunStatus.QUEUED)
    session.add(run)
    await session.commit()
    await session.refresh(run)
    await enqueuer.enqueue_job("export_project", project_id, run_id=run.id)
    return TriggerQueuedOut(status="queued")


@router.get("/{project_id}/exports", response_model=list[ExportRunSummary])
async def list_export_runs(
    project_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[ExportRunSummary]:
    """Jeder Lauf des Projekts, den juengsten zuerst (`started_at desc, id desc`).

    `ExportRunSummary` wird aus `api/projects.py` importiert, nicht zweitdefiniert: die
    Projektantwort und diese Liste zeigen sonst zwei Formen desselben Laufs. Ein unbekanntes
    Projekt ist `404`, keine leere Liste - sonst waere "Projekt unbekannt" von "kein Export"
    ununterscheidbar."""
    await _ensure_project(session, project_id)
    runs = (
        await session.execute(
            select(ExportRun)
            .where(ExportRun.project_id == project_id)
            .order_by(ExportRun.started_at.desc(), ExportRun.id.desc())
        )
    ).scalars()
    return [ExportRunSummary.model_validate(run) for run in runs]


@router.get("/{project_id}/exports/{run_id}", response_model=ExportRunDetailOut)
async def get_export_run(
    project_id: int,
    run_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ExportRunDetailOut:
    """Der Lauf samt JEDER Zeile, aufsteigend nach `destination_path`.

    Projekt-skopiert: ein Lauf eines anderen Projekts ist `404` und antwortet wortgleich wie ein
    unbekannter - kein Inhalts-Orakel. DB-only, ohne OpenCloud-Aufruf."""
    await _ensure_project(session, project_id)
    run = await session.get(ExportRun, run_id)
    if run is None or run.project_id != project_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Export-Lauf nicht gefunden."
        )
    rows = (
        await session.execute(
            select(ExportPhoto)
            .where(ExportPhoto.export_run_id == run.id)
            .order_by(ExportPhoto.destination_path)
        )
    ).scalars()
    return ExportRunDetailOut(
        id=run.id,
        status=run.status,
        started_at=run.started_at,
        finished_at=run.finished_at,
        target_path=run.target_path,
        photo_count=run.photo_count,
        exported_count=run.exported_count,
        failed_count=run.failed_count,
        error_message=run.error_message,
        photos=[
            ExportPhotoOut(
                source_path=row.relative_path,
                destination_path=row.destination_path,
                copied=row.copied,
                error=row.error,
            )
            for row in rows
        ],
    )
