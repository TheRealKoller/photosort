"""Der Tagesstand des Album-Entwurfs: `GET`/`PUT`/`DELETE` unter
`/projects/{project_id}/album-draft/days`.

Je Person und Projekt zwei Anwesenheitsmengen: zugeklappte und erledigte Kalendertage. Der Zustand
gehoert genau EINER Person, haengt am KALENDERTAG statt am Lauf, und ein gescheiterter Mengenersatz
behauptet keinen Erfolg.
"""

from __future__ import annotations

import ast
import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

import photosort
from photosort.api import album_draft_days
from photosort.db import Base
from photosort.main import app
from photosort.models import (
    AlbumDraftCollapsedDay,
    AlbumDraftDoneDay,
    CriterionScoringRun,
    Event,
    Photo,
    PhotoRanking,
    Project,
    ScanStatus,
    User,
)
from photosort.project_deletion import delete_projects
from photosort.security import create_access_token, hash_password
from tests.project_graph import build_project_graph
from tests.support import make_user
from tests.support.api_photos import (
    _make_criterion_scoring_run,
    _make_event,
    _make_project,
)

_D1 = date(2026, 7, 20)
_D2 = date(2026, 7, 21)
_D3 = date(2026, 7, 22)

_ISO_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@pytest.fixture(autouse=True)
async def _session_override(api_client: httpx.AsyncClient) -> None:
    """Die Sitzungsueberschreibung des `api_client` gilt app-weit - auch fuer die eigenen Clients
    aus `_client_for`. Ohne sie liefe `get_session` gegen die echte Datenbank."""
    return None


def _days_url(project_id: int | str) -> str:
    return f"/projects/{project_id}/album-draft/days"


def _collapsed_url(project_id: int | str) -> str:
    return f"/projects/{project_id}/album-draft/days/collapsed"


def _done_url(project_id: int | str, day: object = _D1) -> str:
    return f"/projects/{project_id}/album-draft/days/done/{day}"


async def _user(session: AsyncSession, username: str) -> User:
    return await make_user(session, username, password_hash=hash_password("irrelevant"), flush=True)


@asynccontextmanager
async def _client_for(user: User) -> AsyncIterator[httpx.AsyncClient]:
    """Ein eigener Client mit frisch ausgestelltem Token - ein zweites Geraet derselben Person
    bzw. die andere Person."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": f"Bearer {create_access_token(user)}"},
    ) as client:
        yield client


def _moment(day: date) -> datetime:
    return datetime.combine(day, time(10, 0))


async def _event_on_day(
    session: AsyncSession, run: CriterionScoringRun, position: int, day: date
) -> Event:
    started = _moment(day)
    return await _make_event(session, run, position=position, started_at=started, ended_at=started)


async def _project_with_days(
    session: AsyncSession,
    days: tuple[date, ...] = (_D1, _D2),
    *,
    name: str = "Costa Rica",
    status: ScanStatus = ScanStatus.SUCCESS,
    started_at: datetime | None = None,
) -> tuple[Project, CriterionScoringRun]:
    project = await _make_project(session, name)
    run = await _make_criterion_scoring_run(session, project, status=status, started_at=started_at)
    for position, day in enumerate(days, start=1):
        await _event_on_day(session, run, position, day)
    return project, run


async def _rows(
    session: AsyncSession, model: type[AlbumDraftCollapsedDay] | type[AlbumDraftDoneDay]
) -> set[tuple[int, int, date]]:
    rows = (await session.execute(select(model.user_id, model.project_id, model.day))).all()
    return {(user_id, project_id, day) for user_id, project_id, day in rows}


async def _state(client: httpx.AsyncClient, project_id: int) -> dict[str, list[str]]:
    response = await client.get(_days_url(project_id))
    assert response.status_code == 200, response.text
    state: dict[str, list[str]] = response.json()
    return state


# --- Zugriffsschutz ----------------------------------------------------------------------------


async def test_reading_the_days_requires_a_token(api_client: httpx.AsyncClient) -> None:
    response = await api_client.get(_days_url(1))

    assert response.status_code == 401


async def test_replacing_the_collapsed_days_requires_a_token(api_client: httpx.AsyncClient) -> None:
    response = await api_client.put(_collapsed_url(1), json={"days": []})

    assert response.status_code == 401


async def test_marking_a_day_requires_a_token(api_client: httpx.AsyncClient) -> None:
    response = await api_client.put(_done_url(1))

    assert response.status_code == 401


async def test_unmarking_a_day_requires_a_token(api_client: httpx.AsyncClient) -> None:
    response = await api_client.delete(_done_url(1))

    assert response.status_code == 401


# --- Lesen -------------------------------------------------------------------------------------


async def test_a_fresh_project_returns_two_empty_lists(db_session: AsyncSession) -> None:
    project, _ = await _project_with_days(db_session)
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        assert await _state(client, project.id) == {"collapsed": [], "done": []}


async def test_the_answer_carries_nothing_but_two_sorted_date_lists(
    db_session: AsyncSession,
) -> None:
    """S15: genau `collapsed`/`done`, jedes Element `YYYY-MM-DD` - kein Nutzer, kein Zeitstempel.
    Die Einfuegereihenfolge ist umgekehrt, die Antwort aufsteigend."""
    project, _ = await _project_with_days(db_session, (_D1, _D2, _D3))
    daniel = await _user(db_session, "daniel")
    for day in (_D3, _D1, _D2):
        db_session.add(AlbumDraftCollapsedDay(user_id=daniel.id, project_id=project.id, day=day))
        db_session.add(AlbumDraftDoneDay(user_id=daniel.id, project_id=project.id, day=day))
    await db_session.commit()

    async with _client_for(daniel) as client:
        state = await _state(client, project.id)

    assert set(state) == {"collapsed", "done"}
    assert state["collapsed"] == [day.isoformat() for day in (_D1, _D2, _D3)]
    assert state["done"] == [day.isoformat() for day in (_D1, _D2, _D3)]
    for value in state["collapsed"] + state["done"]:
        assert _ISO_DAY.match(value), value


async def test_reading_never_creates_a_row(db_session: AsyncSession) -> None:
    """S18: Oeffnen der Seite ist kein Schreibweg."""
    project, _ = await _project_with_days(db_session)
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        await _state(client, project.id)

    assert await _rows(db_session, AlbumDraftCollapsedDay) == set()
    assert await _rows(db_session, AlbumDraftDoneDay) == set()


async def test_rows_of_days_no_longer_in_the_draft_are_still_delivered(
    db_session: AsyncSession,
) -> None:
    """Der Lesepfad filtert nicht nach der aktuellen Tagesmenge: Die Oberflaeche schneidet."""
    project, _ = await _project_with_days(db_session, (_D1,), started_at=datetime(2026, 7, 1))
    daniel = await _user(db_session, "daniel")
    async with _client_for(daniel) as client:
        assert (
            await client.put(_collapsed_url(project.id), json={"days": [_D1.isoformat()]})
        ).status_code == 204
        assert (await client.put(_done_url(project.id, _D1))).status_code == 204

    # Ein spaeterer erfolgreicher Lauf kennt nur noch D2 - D1 ist aus dem Entwurf verschwunden.
    newer_run = await _make_criterion_scoring_run(
        db_session, project, started_at=datetime(2026, 7, 2)
    )
    await _event_on_day(db_session, newer_run, 1, _D2)

    async with _client_for(daniel) as client:
        state = await _state(client, project.id)

    assert state == {"collapsed": [_D1.isoformat()], "done": [_D1.isoformat()]}


async def test_the_valid_days_come_from_the_latest_successful_run(
    db_session: AsyncSession,
) -> None:
    project, _ = await _project_with_days(db_session, (_D1,), started_at=datetime(2026, 7, 1))
    failed = await _make_criterion_scoring_run(
        db_session, project, status=ScanStatus.FAILED, started_at=datetime(2026, 7, 2)
    )
    await _event_on_day(db_session, failed, 1, _D2)
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        assert (await client.put(_done_url(project.id, _D1))).status_code == 204
        assert (await client.put(_done_url(project.id, _D2))).status_code == 422

    assert await _rows(db_session, AlbumDraftDoneDay) == {(daniel.id, project.id, _D1)}


async def test_multiple_events_on_one_day_yield_one_day_key(db_session: AsyncSession) -> None:
    project, run = await _project_with_days(db_session, (_D1, _D1))
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        response = await client.put(_collapsed_url(project.id), json={"days": [_D1.isoformat()]})

    assert response.status_code == 204
    assert await _rows(db_session, AlbumDraftCollapsedDay) == {(daniel.id, project.id, _D1)}


# --- Person und Projekt ------------------------------------------------------------------------


async def test_the_state_applies_to_exactly_this_person_and_this_project(
    db_session: AsyncSession,
) -> None:
    """Matrix A/B x P/Q: A schreibt in P - niemand sonst sieht etwas."""
    project_p, _ = await _project_with_days(db_session, (_D1,), name="P")
    project_q, _ = await _project_with_days(db_session, (_D1,), name="Q")
    anna = await _user(db_session, "anna")
    bruno = await _user(db_session, "bruno")

    async with _client_for(anna) as client:
        assert (
            await client.put(_collapsed_url(project_p.id), json={"days": [_D1.isoformat()]})
        ).status_code == 204
        assert (await client.put(_done_url(project_p.id, _D1))).status_code == 204

    async with _client_for(bruno) as client:
        assert await _state(client, project_p.id) == {"collapsed": [], "done": []}
        assert await _state(client, project_q.id) == {"collapsed": [], "done": []}

    async with _client_for(anna) as client:
        assert await _state(client, project_q.id) == {"collapsed": [], "done": []}
        assert await _state(client, project_p.id) == {
            "collapsed": [_D1.isoformat()],
            "done": [_D1.isoformat()],
        }


async def test_another_device_of_the_same_person_sees_the_state(
    db_session: AsyncSession,
) -> None:
    project, _ = await _project_with_days(db_session, (_D1,))
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as phone:
        assert (await phone.put(_done_url(project.id, _D1))).status_code == 204
    async with _client_for(daniel) as laptop:
        assert await _state(laptop, project.id) == {"collapsed": [], "done": [_D1.isoformat()]}


async def test_a_smuggled_user_id_is_rejected_and_changes_nothing(
    db_session: AsyncSession,
) -> None:
    """S2: Das Eingabeschema hat genau ein Feld; ein Query-Parameter bleibt wirkungslos."""
    project, _ = await _project_with_days(db_session, (_D1,))
    anna = await _user(db_session, "anna")
    bruno = await _user(db_session, "bruno")

    async with _client_for(anna) as client:
        rejected = await client.put(
            _collapsed_url(project.id), json={"days": [], "user_id": bruno.id}
        )
        assert rejected.status_code == 422
        assert await _rows(db_session, AlbumDraftCollapsedDay) == set()

        ignored = await client.put(
            _collapsed_url(project.id),
            params={"user_id": bruno.id},
            json={"days": [_D1.isoformat()]},
        )
        assert ignored.status_code == 204

    assert await _rows(db_session, AlbumDraftCollapsedDay) == {(anna.id, project.id, _D1)}


# --- Gueltige Tagesmenge und Eingabegrenze -----------------------------------------------------


async def test_a_day_of_another_projects_run_is_not_valid_here(
    db_session: AsyncSession,
) -> None:
    """S6: Die Menge ist projektgebunden."""
    project_a, _ = await _project_with_days(db_session, (_D1,), name="A")
    project_b, _ = await _project_with_days(db_session, (_D2,), name="B")
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        assert (await client.put(_done_url(project_a.id, _D2))).status_code == 422
        assert (await client.put(_done_url(project_b.id, _D1))).status_code == 422

    assert await _rows(db_session, AlbumDraftDoneDay) == set()


async def test_a_project_without_a_successful_run_is_readable_and_every_write_is_422(
    db_session: AsyncSession,
) -> None:
    project = await _make_project(db_session, "Ohne Lauf")
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        assert await _state(client, project.id) == {"collapsed": [], "done": []}
        assert (await client.put(_done_url(project.id, _D1))).status_code == 422
        assert (
            await client.put(_collapsed_url(project.id), json={"days": [_D1.isoformat()]})
        ).status_code == 422

    assert await _rows(db_session, AlbumDraftDoneDay) == set()
    assert await _rows(db_session, AlbumDraftCollapsedDay) == set()


async def test_a_replacement_with_one_invalid_day_writes_nothing(db_session: AsyncSession) -> None:
    """S7: Beide setzenden Wege pruefen ALLE Elemente, bevor die erste Zeile angefasst wird."""
    project, _ = await _project_with_days(db_session, (_D1, _D2))
    daniel = await _user(db_session, "daniel")
    async with _client_for(daniel) as client:
        assert (
            await client.put(_collapsed_url(project.id), json={"days": [_D1.isoformat()]})
        ).status_code == 204

    async with _client_for(daniel) as client:
        response = await client.put(
            _collapsed_url(project.id),
            json={"days": [_D2.isoformat(), _D3.isoformat()]},
        )

    assert response.status_code == 422
    assert response.json()["detail"] == "Dieser Tag gehört nicht zum aktuellen Album-Entwurf."
    assert _D3.isoformat() not in response.text
    assert await _rows(db_session, AlbumDraftCollapsedDay) == {(daniel.id, project.id, _D1)}


@pytest.mark.parametrize(
    "day",
    ["20.07.2026", "2026-02-30", "2026-13-01", "not-a-day"],
)
async def test_an_invalid_day_in_the_path_is_422_before_any_database_access(
    db_session: AsyncSession, day: str
) -> None:
    project, _ = await _project_with_days(db_session, (_D1,))
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        assert (await client.put(_done_url(project.id, day))).status_code == 422
        assert (await client.delete(_done_url(project.id, day))).status_code == 422

    assert await _rows(db_session, AlbumDraftDoneDay) == set()


async def test_an_invalid_day_in_the_body_is_422(db_session: AsyncSession) -> None:
    project, _ = await _project_with_days(db_session, (_D1,))
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        response = await client.put(_collapsed_url(project.id), json={"days": ["20.07.2026"]})

    assert response.status_code == 422
    assert await _rows(db_session, AlbumDraftCollapsedDay) == set()


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda client, project: client.get(_days_url("abc")), id="get"),
        pytest.param(
            lambda client, project: client.put(_collapsed_url("abc"), json={"days": []}),
            id="put-collapsed",
        ),
        pytest.param(lambda client, project: client.put(_done_url("abc")), id="put-done"),
        pytest.param(lambda client, project: client.delete(_done_url("abc")), id="delete-done"),
    ],
)
async def test_a_non_integer_project_id_is_422(
    db_session: AsyncSession, call: Callable[[httpx.AsyncClient, int], Any]
) -> None:
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        response = await call(client, 0)

    assert response.status_code == 422


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda client, project_id: client.get(_days_url(project_id)), id="get"),
        pytest.param(
            lambda client, project_id: client.put(_collapsed_url(project_id), json={"days": []}),
            id="put-collapsed",
        ),
        pytest.param(lambda client, project_id: client.put(_done_url(project_id)), id="put-done"),
        pytest.param(
            lambda client, project_id: client.delete(_done_url(project_id)), id="delete-done"
        ),
    ],
)
async def test_an_unknown_project_is_404(
    db_session: AsyncSession, call: Callable[[httpx.AsyncClient, int], Any]
) -> None:
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        response = await call(client, 999_999)

    assert response.status_code == 404
    assert response.json()["detail"] == "Projekt nicht gefunden."


async def test_a_deleted_project_is_404(db_session: AsyncSession) -> None:
    project, _ = await _project_with_days(db_session, (_D1,))
    daniel = await _user(db_session, "daniel")
    await delete_projects(db_session, [project.id])
    await db_session.commit()

    async with _client_for(daniel) as client:
        assert (await client.get(_days_url(project.id))).status_code == 404
        assert (await client.put(_done_url(project.id))).status_code == 404


# --- Idempotenz --------------------------------------------------------------------------------


async def test_marking_twice_is_204_and_leaves_one_row(db_session: AsyncSession) -> None:
    project, _ = await _project_with_days(db_session, (_D1,))
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        assert (await client.put(_done_url(project.id, _D1))).status_code == 204
        assert (await client.put(_done_url(project.id, _D1))).status_code == 204

    assert await _rows(db_session, AlbumDraftDoneDay) == {(daniel.id, project.id, _D1)}


async def test_unmarking_twice_is_204_and_leaves_no_row(db_session: AsyncSession) -> None:
    project, _ = await _project_with_days(db_session, (_D1,))
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        assert (await client.put(_done_url(project.id, _D1))).status_code == 204
        assert (await client.delete(_done_url(project.id, _D1))).status_code == 204
        assert (await client.delete(_done_url(project.id, _D1))).status_code == 204

    assert await _rows(db_session, AlbumDraftDoneDay) == set()


async def test_unmarking_a_day_outside_the_draft_is_204(db_session: AsyncSession) -> None:
    """S4: Der Loeschpfad ist kein Auskunftspfad - ein Tag ohne Zeile ist `204`."""
    project, _ = await _project_with_days(db_session, (_D1,))
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        assert (await client.delete(_done_url(project.id, _D3))).status_code == 204

    assert await _rows(db_session, AlbumDraftDoneDay) == set()


# --- Mengenersatz ------------------------------------------------------------------------------


async def test_the_replacement_takes_effect_completely(db_session: AsyncSession) -> None:
    project, _ = await _project_with_days(db_session, (_D1, _D2, _D3))
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        assert (
            await client.put(
                _collapsed_url(project.id),
                json={"days": [_D1.isoformat(), _D2.isoformat(), _D3.isoformat()]},
            )
        ).status_code == 204
        assert (await _state(client, project.id))["collapsed"] == [
            _D1.isoformat(),
            _D2.isoformat(),
            _D3.isoformat(),
        ]

        assert (
            await client.put(_collapsed_url(project.id), json={"days": [_D2.isoformat()]})
        ).status_code == 204
        assert (await _state(client, project.id))["collapsed"] == [_D2.isoformat()]

        assert (await client.put(_collapsed_url(project.id), json={"days": []})).status_code == 204
        assert (await _state(client, project.id))["collapsed"] == []


async def test_duplicates_in_the_body_are_folded_before_the_comparison(
    db_session: AsyncSession,
) -> None:
    """S9: 10 000 Kopien eines gueltigen Tages schreiben genau eine Zeile und erzeugen keinen
    `IntegrityError`."""
    project, _ = await _project_with_days(db_session, (_D1,))
    daniel = await _user(db_session, "daniel")

    async with _client_for(daniel) as client:
        response = await client.put(
            _collapsed_url(project.id), json={"days": [_D1.isoformat()] * 10_000}
        )

    assert response.status_code == 204
    assert await _rows(db_session, AlbumDraftCollapsedDay) == {(daniel.id, project.id, _D1)}


async def test_a_resting_day_outside_the_draft_stays_untouched(db_session: AsyncSession) -> None:
    project, _ = await _project_with_days(db_session, (_D1, _D2))
    daniel = await _user(db_session, "daniel")
    resting = AlbumDraftCollapsedDay(user_id=daniel.id, project_id=project.id, day=_D3)
    db_session.add(resting)
    await db_session.commit()

    async with _client_for(daniel) as client:
        assert (await client.put(_collapsed_url(project.id), json={"days": []})).status_code == 204

    assert await _rows(db_session, AlbumDraftCollapsedDay) == {(daniel.id, project.id, _D3)}


async def test_the_replacement_never_touches_the_other_person(db_session: AsyncSession) -> None:
    """S3: A und B haben denselben Tag zugeklappt; A schickt die leere Liste, B behaelt seine."""
    project, _ = await _project_with_days(db_session, (_D1,))
    anna = await _user(db_session, "anna")
    bruno = await _user(db_session, "bruno")
    db_session.add_all(
        [
            AlbumDraftCollapsedDay(user_id=anna.id, project_id=project.id, day=_D1),
            AlbumDraftCollapsedDay(user_id=bruno.id, project_id=project.id, day=_D1),
        ]
    )
    await db_session.commit()

    async with _client_for(anna) as client:
        assert (await client.put(_collapsed_url(project.id), json={"days": []})).status_code == 204

    assert await _rows(db_session, AlbumDraftCollapsedDay) == {(bruno.id, project.id, _D1)}


# --- Neuer Lauf ---------------------------------------------------------------------------------


async def test_the_marks_survive_a_new_run(db_session: AsyncSession) -> None:
    """AC 9: Der Tag haengt am Kalenderdatum, nicht am Lauf. Kein Fremdschluessel auf Events -
    ein neuer Lauf laesst die Markierungen der weiterhin vorhandenen Tage bestehen."""
    project, old_run = await _project_with_days(
        db_session, (_D1, _D2), started_at=datetime(2026, 7, 1)
    )
    daniel = await _user(db_session, "daniel")
    async with _client_for(daniel) as client:
        assert (
            await client.put(
                _collapsed_url(project.id),
                json={"days": [_D1.isoformat()]},
            )
        ).status_code == 204
        assert (await client.put(_done_url(project.id, _D1))).status_code == 204

    # Die Artefakte des alten Laufs werden neu geschrieben; die Markierungen bleiben.
    await db_session.execute(delete(Event).where(Event.criterion_scoring_run_id == old_run.id))
    await db_session.commit()
    new_run = await _make_criterion_scoring_run(
        db_session, project, started_at=datetime(2026, 7, 2)
    )
    await _event_on_day(db_session, new_run, 1, _D2)
    await _event_on_day(db_session, new_run, 2, _D3)

    async with _client_for(daniel) as client:
        # Der weiterhin vorhandene Tag bleibt schreibbar, der verschwundene ist 422.
        assert (await client.put(_done_url(project.id, _D2))).status_code == 204
        assert (await client.put(_done_url(project.id, _D1))).status_code == 422
        state = await _state(client, project.id)

    assert state == {
        "collapsed": [_D1.isoformat()],
        "done": sorted([_D1.isoformat(), _D2.isoformat()]),
    }


# --- Nebenlaeufigkeit ---------------------------------------------------------------------------


def _interleave_before_insert(
    monkeypatch: pytest.MonkeyPatch,
    session: AsyncSession,
    write: Callable[[AsyncSession], Any],
) -> dict[str, int]:
    """Setzt zwischen der Pruefung "Zeile vorhanden?" und dem Einfuegen eine ECHTE, committete
    Zwischenschreibung ab - genau das Fenster, in dem ein zweiter Tab oder eine Projektloeschung
    zuschlaegt."""
    calls = {"count": 0}
    original_get = AsyncSession.get

    async def _get_then_write(self: AsyncSession, entity: Any, ident: Any, **kwargs: Any) -> Any:
        found = await original_get(self, entity, ident, **kwargs)
        if entity is AlbumDraftDoneDay and found is None and calls["count"] == 0:
            calls["count"] += 1
            await write(session)
            await session.commit()
        return found

    monkeypatch.setattr(AsyncSession, "get", _get_then_write)
    return calls


async def test_a_concurrent_second_tab_ends_in_204_and_one_row(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    project, _ = await _project_with_days(db_session, (_D1,))
    project_id = project.id
    daniel = await _user(db_session, "daniel")
    daniel_id = daniel.id

    async def _second_tab(session: AsyncSession) -> None:
        session.add(AlbumDraftDoneDay(user_id=daniel_id, project_id=project_id, day=_D1))

    calls = _interleave_before_insert(monkeypatch, db_session, _second_tab)
    async with _client_for(daniel) as client:
        response = await client.put(_done_url(project_id, _D1))
    monkeypatch.undo()

    assert calls["count"] == 1, "das Fenster zwischen Pruefung und Einfuegen wurde nicht betreten"
    assert response.status_code == 204
    assert await _rows(db_session, AlbumDraftDoneDay) == {(daniel_id, project_id, _D1)}


async def test_a_concurrent_project_deletion_ends_in_404(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    project, _ = await _project_with_days(db_session, (_D1,))
    daniel = await _user(db_session, "daniel")
    project_id = project.id

    async def _delete_project(session: AsyncSession) -> None:
        await delete_projects(session, [project_id])

    calls = _interleave_before_insert(monkeypatch, db_session, _delete_project)
    async with _client_for(daniel) as client:
        response = await client.put(_done_url(project_id, _D1))
    monkeypatch.undo()

    assert calls["count"] == 1, "das Fenster zwischen Pruefung und Einfuegen wurde nicht betreten"
    assert response.status_code == 404
    assert await _rows(db_session, AlbumDraftDoneDay) == set()


async def test_the_replacement_answers_409_when_the_retry_fails_too(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S11: Der Mengenersatz behauptet nach einem gescheiterten zweiten Versuch keinen Erfolg."""
    project, _ = await _project_with_days(db_session, (_D1, _D2, _D3))
    daniel = await _user(db_session, "daniel")
    daniel_id = daniel.id
    project_id = project.id
    calls = {"count": 0}
    original = album_draft_days.own_collapsed_days

    async def _read_then_race(session: AsyncSession, user_id: int, project: int) -> set[date]:
        found = await original(session, user_id, project)
        calls["count"] += 1
        if calls["count"] <= 2:
            raced = (_D1, _D2)[calls["count"] - 1]
            session.add(AlbumDraftCollapsedDay(user_id=daniel_id, project_id=project_id, day=raced))
            await session.commit()
        return found

    monkeypatch.setattr(album_draft_days, "own_collapsed_days", _read_then_race)
    async with _client_for(daniel) as client:
        response = await client.put(
            _collapsed_url(project_id),
            json={"days": [_D1.isoformat(), _D2.isoformat(), _D3.isoformat()]},
        )
    monkeypatch.undo()

    assert calls["count"] == 3, "der Abgleich wurde nicht genau einmal wiederholt"
    assert response.status_code == 409
    assert response.json()["detail"] == "Der Tagesstand konnte nicht gespeichert werden."
    stored = await _rows(db_session, AlbumDraftCollapsedDay)
    assert stored == {(daniel_id, project_id, _D1), (daniel_id, project_id, _D2)}


# --- AC 8 / AC 10 ------------------------------------------------------------------------------


async def _snapshot(session: AsyncSession) -> dict[str, list[tuple[Any, ...]]]:
    snapshot: dict[str, list[tuple[Any, ...]]] = {}
    for table in Base.metadata.sorted_tables:
        rows = (await session.execute(select(table))).all()
        snapshot[table.name] = sorted((tuple(row) for row in rows), key=repr)
    return snapshot


async def test_the_four_day_operations_change_nothing_but_the_two_day_tables(
    db_session: AsyncSession,
) -> None:
    graph = await build_project_graph(db_session, "Costa Rica")
    event_day = (
        await db_session.execute(select(Event.started_at).where(Event.id == graph.event_id))
    ).scalar_one()
    day = event_day.date()
    daniel = await _user(db_session, "daniel")
    daniel_id = daniel.id
    project_id = graph.project_id
    await db_session.commit()
    before = await _snapshot(db_session)

    async with _client_for(daniel) as client:
        assert (await client.get(_days_url(project_id))).status_code == 200
        assert (
            await client.put(_collapsed_url(project_id), json={"days": [day.isoformat()]})
        ).status_code == 204
        assert (await client.put(_done_url(project_id, day))).status_code == 204

    after = await _snapshot(db_session)
    changed = {name for name in before if before[name] != after[name]}
    assert changed == {"album_draft_collapsed_days", "album_draft_done_days"}
    assert set(after["album_draft_collapsed_days"]) - set(before["album_draft_collapsed_days"]) == {
        (daniel_id, project_id, day)
    }
    assert set(after["album_draft_done_days"]) - set(before["album_draft_done_days"]) == {
        (daniel_id, project_id, day)
    }

    async with _client_for(daniel) as client:
        assert (await client.delete(_done_url(project_id, day))).status_code == 204

    assert (daniel_id, project_id, day) not in await _rows(db_session, AlbumDraftDoneDay)


async def test_the_decision_endpoints_leave_both_day_tables_untouched(
    db_session: AsyncSession,
) -> None:
    """AC 8: Streichen, Wiederaufnehmen, Tauschen und die Endauswahl-Entscheidung laufen ueber die
    echten Endpunkte - keine davon aendert eine Zeile der Tagestabellen."""
    project = await _make_project(db_session, "Tausch")
    run = await _make_criterion_scoring_run(db_session, project)
    started = datetime(2026, 7, 20, 10, 0)
    event = await _make_event(db_session, run, position=1, started_at=started, ended_at=started)
    photos = [
        Photo(
            project_id=project.id,
            relative_path=f"tausch-{index}.jpg",
            etag=f"etag-tausch-{index}",
            content_length=100,
            taken_at=started,
            taken_at_original=started,
            last_modified=started,
        )
        for index in range(2)
    ]
    db_session.add_all(photos)
    await db_session.flush()
    for index, photo in enumerate(photos):
        db_session.add(
            PhotoRanking(
                criterion_scoring_run_id=run.id,
                photo_id=photo.id,
                event_id=event.id,
                rank_score=0.9 - index * 0.1,
                rank_position=index + 1,
            )
        )
    await db_session.commit()
    first, second = photos[0].id, photos[1].id
    user = await _user(db_session, "daniel")
    user_id = user.id
    project_id = project.id
    db_session.add_all(
        [
            AlbumDraftCollapsedDay(user_id=user_id, project_id=project_id, day=_D1),
            AlbumDraftDoneDay(user_id=user_id, project_id=project_id, day=_D1),
        ]
    )
    await db_session.commit()

    async with _client_for(user) as client:
        assert (
            await client.put(f"/photos/{first}/rating", json={"status": "rejected"})
        ).status_code == 200
        assert (
            await client.put(f"/photos/{first}/rating", json={"status": "album_worthy"})
        ).status_code == 200
        assert (
            await client.post(
                f"/projects/{project_id}/draft/exchange",
                json={"photo_id": second, "replaced_photo_id": first},
            )
        ).status_code == 200
        assert (
            await client.put(f"/photos/{first}/album-decision", json={"included": True})
        ).status_code == 200

    assert await _rows(db_session, AlbumDraftCollapsedDay) == {(user_id, project_id, _D1)}
    assert await _rows(db_session, AlbumDraftDoneDay) == {(user_id, project_id, _D1)}


# --- S12 / S19 Waechter ------------------------------------------------------------------------


_DAY_TABLE_MODELS = {"AlbumDraftCollapsedDay", "AlbumDraftDoneDay"}
_ALLOWED_DAY_TABLE_MODULES = {"api/album_draft_days.py", "project_deletion.py"}


def _mentions_day_tables(path: Path) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in _DAY_TABLE_MODELS:
            return True
        if isinstance(node, ast.Attribute) and node.attr in _DAY_TABLE_MODELS:
            return True
    return False


def test_only_the_router_and_the_project_deletion_touch_the_day_tables() -> None:
    """S19: struktureller Waechter ueber den Syntaxbaum - die Modulmenge ist GLEICHHEIT.

    Eine Aufrufstellenzaehlung saehe ein `delete()` in einem Worker nicht; ein Lauf, der erledigte
    Tage loescht, naehme eine Nutzeraussage ohne Zutun zurueck (AC 8/9). `models.py` steht
    ausserhalb der Menge: Eine Klassendefinition ist kein Schreibweg."""
    source_root = Path(photosort.__file__ or "").resolve().parent
    modules = {
        str(path.relative_to(source_root))
        for path in source_root.rglob("*.py")
        if path.name != "models.py" and _mentions_day_tables(path)
    }

    assert modules == _ALLOWED_DAY_TABLE_MODULES, (
        "Nur der Router und die Projektloeschung duerfen die beiden Tagestabellen beruehren. "
        f"Zusaetzlich: {sorted(modules - _ALLOWED_DAY_TABLE_MODULES)}; "
        f"nicht mehr gefunden: {sorted(_ALLOWED_DAY_TABLE_MODULES - modules)}"
    )
