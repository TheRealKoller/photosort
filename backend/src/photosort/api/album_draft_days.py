"""Der Tagesstand des Album-Entwurfs: zugeklappte und erledigte Kalendertage je Person und Projekt.

SICHERHEIT: Der Torwaechter haengt am ROUTER, und der Router steht in
`tests/test_auth_guard.py::_protected_router_operations()`; jeder der vier Endpunkte hat in
`tests/test_api_album_draft_days.py` einen eigenen, pfadbenannten 401-Fall. Ohne die
Router-Dependency waere ein spaeter ergaenzter Endpunkt dieses Routers still oeffentlich.

SICHERHEIT: Die Person kommt AUSSCHLIESSLICH aus `get_current_user` - kein Body, kein Pfad, kein
Query-Parameter. `user_id` wird einmal am Anfang gelesen, vor jedem `commit`/`rollback`, und jede
lesende wie schreibende Anweisung traegt `(user_id, project_id)`. Der Zustand der anderen Person
verlaesst den Server auf keinem Weg; er steht deshalb auch nicht an `ProjectOut` oder
`AlbumDraftOut`.

SICHERHEIT: Die gueltige Tagesmenge ist projektgebunden (`_reads.py::album_draft_valid_days`) und
gilt nur fuer SETZENDE Wege. Ein Tag ausserhalb ergibt `422` und schreibt nichts; `DELETE` gilt fuer
jeden Tag, weil es nur die eigene Zeile loescht. Der Mengenersatz fasst ausschliesslich eigene
Zeilen innerhalb der gueltigen Menge an - Zeilen ruhender Tage und der anderen Person bleiben
unberuehrt.

SICHERHEIT: Gefangen wird nur `IntegrityError`, nie `Exception`. Nach dem `rollback` folgt eine
erneute Projektpruefung; beim Mengenersatz wird der eigene Ist-Stand gelesen, der Abgleich genau
einmal wiederholt und erst nach dessen `commit` mit `204` geantwortet - sonst `409`. Es gibt keine
Logzeile und keine Fehlermeldung mit dem Tag.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from photosort.api.deps import get_current_user, get_session
from photosort.api.photos._reads import album_draft_valid_days
from photosort.models import AlbumDraftCollapsedDay, AlbumDraftDoneDay, Project, User

router = APIRouter(
    prefix="/projects", tags=["album-draft-days"], dependencies=[Depends(get_current_user)]
)

# Fester Satz ohne den Tag: Der angenommene Wert wird nicht gespiegelt.
_DAY_OUTSIDE_DRAFT = "Dieser Tag gehört nicht zum aktuellen Album-Entwurf."

# Der Mengenersatz behauptet keinen Erfolg, den der Server nicht hat.
_REPLACEMENT_FAILED = "Der Tagesstand konnte nicht gespeichert werden."


class AlbumDraftDaysOut(BaseModel):
    """Der gespeicherte Tagesstand der angemeldeten Person in diesem Projekt.

    Ausdrueckliche Projektion auf zwei Datumslisten - nie die Serialisierung einer Modellzeile:
    `user_id`, `project_id` und ein Zeilen-Primaerschluessel kommen in keiner Antwort vor. Beide
    Listen sind aufsteigend sortiert und tragen `YYYY-MM-DD`.
    """

    collapsed: list[date] = Field(
        description="Zugeklappte Kalendertage dieser Person, aufsteigend.",
        examples=[["2026-07-20", "2026-07-21"]],
    )
    done: list[date] = Field(
        description="Als erledigt markierte Kalendertage dieser Person, aufsteigend.",
        examples=[["2026-07-20"]],
    )


class CollapsedDaysIn(BaseModel):
    """Der vollstaendige Zuklapp-Zustand dieser Person als Mengenersatz.

    Genau ein Feld: Ein mitgeschicktes `user_id` ist `422` und nicht still unwirksam.
    """

    model_config = ConfigDict(extra="forbid")

    days: list[date] = Field(
        description=(
            "Alle Kalendertage, die zugeklappt sein sollen. Die leere Liste klappt alles auf. "
            "Jeder Tag muss zum aktuellen Entwurf gehören."
        ),
        examples=[["2026-07-20", "2026-07-21"]],
    )


async def _ensure_project(session: AsyncSession, project_id: int) -> None:
    """`404` wortgleich mit `api/projects.py::_get_project_or_404`. Ueber eine Abfrage statt
    `session.get`: Nach einem `rollback` darf kein abgelaufenes Objekt der Identity-Map die
    Antwort bestimmen."""
    found = (
        await session.execute(select(Project.id).where(Project.id == project_id))
    ).scalar_one_or_none()
    if found is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Projekt nicht gefunden.")


def _require_days_within(valid: set[date], requested: set[date]) -> None:
    """S7: Die Pruefung laeuft ueber ALLE Elemente, bevor die erste Zeile angefasst wird."""
    if not requested <= valid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=_DAY_OUTSIDE_DRAFT
        )


async def _own_collapsed_days(session: AsyncSession, user_id: int, project_id: int) -> set[date]:
    """Die zugeklappten Tage DIESER Person in diesem Projekt - ohne Nebenwirkung."""
    return set(
        (
            await session.execute(
                select(AlbumDraftCollapsedDay.day).where(
                    AlbumDraftCollapsedDay.user_id == user_id,
                    AlbumDraftCollapsedDay.project_id == project_id,
                )
            )
        ).scalars()
    )


async def _replace_collapsed(
    session: AsyncSession,
    user_id: int,
    project_id: int,
    existing: set[date],
    requested: set[date],
    valid: set[date],
) -> None:
    """Gleicht die eigenen Zeilen innerhalb der gueltigen Menge ab und committet genau einmal.

    Geloescht wird nur `(user_id, project_id, day)` mit `day` in der gueltigen Menge - Zeilen
    ruhender Tage ausserhalb und Zeilen der anderen Person bleiben unberuehrt. Die Mengen stammen
    aus der Datenbank, nicht aus der Payload: kein `IN` ueber eine Nutzereingabe.
    """
    to_delete = (existing & valid) - requested
    to_insert = requested - existing
    if to_delete:
        await session.execute(
            delete(AlbumDraftCollapsedDay).where(
                AlbumDraftCollapsedDay.user_id == user_id,
                AlbumDraftCollapsedDay.project_id == project_id,
                AlbumDraftCollapsedDay.day.in_(to_delete),
            )
        )
    if to_insert:
        session.add_all(
            AlbumDraftCollapsedDay(user_id=user_id, project_id=project_id, day=day)
            for day in to_insert
        )
    await session.commit()


@router.get("/{project_id}/album-draft/days", response_model=AlbumDraftDaysOut)
async def get_album_draft_days(
    project_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> AlbumDraftDaysOut:
    """Der gespeicherte Tagesstand der angemeldeten Person: zugeklappte und erledigte Tage.

    Ohne Nebenwirkung: Lesen legt nie eine Zeile an (auch nicht fuer einen Tag ohne Eintrag). Der
    Stand gilt je Person und Projekt; die Antwort enthaelt nur die eigenen Zeilen, auch fuer Tage,
    die der aktuelle Entwurf nicht mehr zeigt.
    """
    user_id = current_user.id
    await _ensure_project(session, project_id)
    collapsed = sorted(await _own_collapsed_days(session, user_id, project_id))
    done = sorted(
        (
            await session.execute(
                select(AlbumDraftDoneDay.day).where(
                    AlbumDraftDoneDay.user_id == user_id,
                    AlbumDraftDoneDay.project_id == project_id,
                )
            )
        ).scalars()
    )
    return AlbumDraftDaysOut(collapsed=collapsed, done=done)


@router.put("/{project_id}/album-draft/days/collapsed", status_code=status.HTTP_204_NO_CONTENT)
async def replace_collapsed_days(
    project_id: int,
    payload: CollapsedDaysIn,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    """Ersetzt den Zuklapp-Zustand dieser Person vollstaendig durch die uebergebenen Tage.

    Duplikate werden zur Menge gefaltet. Ein Tag ausserhalb des aktuellen Entwurfs ergibt `422` und
    schreibt nichts. Nach einem `IntegrityError` ist `204` eine zu pruefende Behauptung: Der eigene
    Ist-Stand wird gelesen, der Abgleich genau einmal wiederholt und erst nach dessen `commit` mit
    `204` geantwortet - ist der Stand danach ein anderer, folgt `409`.
    """
    user_id = current_user.id
    await _ensure_project(session, project_id)
    valid = await album_draft_valid_days(session, project_id)
    requested = set(payload.days)
    _require_days_within(valid, requested)

    existing = await _own_collapsed_days(session, user_id, project_id)
    try:
        await _replace_collapsed(session, user_id, project_id, existing, requested, valid)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except IntegrityError:
        await session.rollback()
        await _ensure_project(session, project_id)

    existing = await _own_collapsed_days(session, user_id, project_id)
    if existing == requested:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    try:
        await _replace_collapsed(session, user_id, project_id, existing, requested, valid)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except IntegrityError:
        await session.rollback()
        await _ensure_project(session, project_id)

    if await _own_collapsed_days(session, user_id, project_id) == requested:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=_REPLACEMENT_FAILED)


@router.put("/{project_id}/album-draft/days/done/{day}", status_code=status.HTTP_204_NO_CONTENT)
async def mark_done_day(
    project_id: int,
    day: date,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    """Markiert einen Kalendertag als erledigt - idempotent, nie `500`.

    Ein Tag ausserhalb des aktuellen Entwurfs ergibt `422` und schreibt nichts. Zwischen Pruefung
    und Einfuegen kann ein zweiter Tab derselben Person dieselbe Zeile oder eine Projektloeschung
    das Projekt wegnehmen; beides endet im `IntegrityError` des `commit`. Gefangen wird nur dieser:
    `rollback`, dann erneute Projektpruefung - `404`, wenn das Projekt fort ist, sonst `204`, weil
    die Zeile dann bereits steht.
    """
    user_id = current_user.id
    await _ensure_project(session, project_id)
    valid = await album_draft_valid_days(session, project_id)
    _require_days_within(valid, {day})
    if await session.get(AlbumDraftDoneDay, (user_id, project_id, day)) is None:
        session.add(AlbumDraftDoneDay(user_id=user_id, project_id=project_id, day=day))
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            await _ensure_project(session, project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{project_id}/album-draft/days/done/{day}", status_code=status.HTTP_204_NO_CONTENT)
async def unmark_done_day(
    project_id: int,
    day: date,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    """Nimmt die Erledigt-Markierung eines Kalendertags zurueck - idempotent, nie `404`.

    Geloescht wird genau `(user_id, project_id, day)`; ein Tag ohne bestehende Zeile ist `204`. Der
    Tag darf ausserhalb des aktuellen Entwurfs liegen: Es wird nur die eigene Zeile entfernt.
    """
    user_id = current_user.id
    await _ensure_project(session, project_id)
    await session.execute(
        delete(AlbumDraftDoneDay).where(
            AlbumDraftDoneDay.user_id == user_id,
            AlbumDraftDoneDay.project_id == project_id,
            AlbumDraftDoneDay.day == day,
        )
    )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        await _ensure_project(session, project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
