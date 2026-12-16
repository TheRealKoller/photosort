"""`GET /projects/{project_id}/photos/{photo_id}/sequence-position` - die Stelle eines Fotos in der
gefilterten Folge, die `GET /projects/{project_id}/photos` seitenweise liefert.

Das Orakel ist der Seitenabruf selbst: Fuer jedes Foto jeder Seite muss die Positionsabfrage genau
die Stelle nennen, an der der Seitenabruf es geliefert hat. Weichen beide ab, zeigt der Zaehler der
Detailseite eine falsche Stelle und das Blaettern springt.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from photosort.api.photos import MAX_QUERY_POSITION
from photosort.models import Person, Photo, PhotoPersonDetection, Project, RatingStatus
from tests.support.api_photos import _make_photo, _make_project, _make_second_user, _me, _rate

_BASE = datetime(2023, 5, 1, 12, 0, 0, tzinfo=UTC)
_NOW = datetime(2026, 9, 27, 12, 0, 0)

# Absichtlich nicht chronologisch angelegt und mit gleichen Aufnahmezeiten: Bei gleichem
# `taken_at` entscheidet allein `Photo.id`, und die Anlagereihenfolge ist nicht die Zeitreihenfolge.
_SECONDS = [30, 0, 30, 10, 0, 50, 10, 30, 20, 0, 40, 30, 10]


def _url(project_id: int, photo_id: int) -> str:
    return f"/projects/{project_id}/photos/{photo_id}/sequence-position"


async def _photos(session: AsyncSession, project: Project) -> list[Photo]:
    return [
        await _make_photo(session, project, f"p{n}.jpg", _BASE + timedelta(seconds=seconds))
        for n, seconds in enumerate(_SECONDS)
    ]


async def _person_on(session: AsyncSession, photos: list[Photo]) -> int:
    anna = Person(slot=1, name="Anna", name_key="anna")
    session.add(anna)
    await session.flush()
    for photo in photos:
        session.add(PhotoPersonDetection(photo_id=photo.id, person_id=anna.id, computed_at=_NOW))
    await session.commit()
    return anna.id


async def _all_pages(client: httpx.AsyncClient, project_id: int, params: Any) -> list[int]:
    ids: list[int] = []
    offset = 0
    while True:
        response = await client.get(
            f"/projects/{project_id}/photos",
            params=[*params, ("limit", 4), ("offset", offset)],
        )
        assert response.status_code == 200
        items = response.json()["items"]
        ids.extend(item["id"] for item in items)
        offset += len(items)
        if not items or offset >= response.json()["total"]:
            return ids


async def test_the_position_matches_the_paged_listing_for_every_filter(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project = await _make_project(db_session)
    photos = await _photos(db_session, project)
    me = await _me(db_session)
    for photo in photos[::3]:
        await _rate(db_session, photo, me, RatingStatus.ALBUM_WORTHY)
    anna = await _person_on(db_session, photos[1::2])

    params_by_filter: dict[str, list[tuple[str, Any]]] = {
        "none": [],
        "unrated": [("rating_status", "unrated")],
        "album_worthy": [("rating_status", "album_worthy")],
        "person": [("person_id", anna)],
        "person_and_rating": [("person_id", anna), ("rating_status", "album_worthy")],
    }
    for name, params in params_by_filter.items():
        listed = await _all_pages(authenticated_api_client, project.id, params)
        assert listed, name
        for photo in photos:
            response = await authenticated_api_client.get(_url(project.id, photo.id), params=params)
            assert response.status_code == 200, name
            expected = listed.index(photo.id) if photo.id in listed else None
            assert response.json() == {"index": expected}, (name, photo.id)


async def test_the_unfiltered_order_breaks_equal_capture_times_by_id(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project = await _make_project(db_session)
    photos = await _photos(db_session, project)
    expected = sorted(photos, key=lambda photo: (_SECONDS[photos.index(photo)], photo.id))

    for position, photo in enumerate(expected):
        response = await authenticated_api_client.get(_url(project.id, photo.id))
        assert response.json() == {"index": position}


async def test_a_photo_outside_the_filter_has_no_index(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project = await _make_project(db_session)
    photo = await _make_photo(db_session, project, "a.jpg", _BASE)
    await _rate(db_session, photo, await _me(db_session), RatingStatus.REJECTED)

    response = await authenticated_api_client.get(
        _url(project.id, photo.id), params={"rating_status": "unrated"}
    )

    assert response.status_code == 200
    assert response.json() == {"index": None}


# ------------------------------------------------------------------------------------------
# Sicherheit (S1-S6)
# ------------------------------------------------------------------------------------------


async def test_the_position_requires_a_token(api_client: httpx.AsyncClient) -> None:
    """EIGENER, PFADBENANNTER 401-FALL (S1). `photos.router` traegt keine router-weite
    Absicherung - ein vergessener `current_user`-Parameter waere still oeffentlich."""
    response = await api_client.get(_url(1, 1))

    assert response.status_code == 401


async def test_the_401_stands_before_any_statement_about_project_or_photo(
    api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    project = await _make_project(db_session)
    photo = await _make_photo(db_session, project, "a.jpg", _BASE)

    known = await api_client.get(_url(project.id, photo.id))
    unknown_photo = await api_client.get(_url(project.id, 999_999))
    unknown_project = await api_client.get(_url(999_999, photo.id))

    assert known.status_code == unknown_photo.status_code == unknown_project.status_code == 401
    assert known.json() == unknown_photo.json() == unknown_project.json()


async def test_a_photo_of_another_project_is_a_404_identical_to_a_missing_one(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    """S2 und S3: Die projektfremde Foto-Id ergibt nie einen `index`, und ihre 404 ist von der
    eines fehlenden Fotos nicht zu unterscheiden - sonst liessen sich fremde Ids aufzaehlen."""
    project = await _make_project(db_session)
    await _make_photo(db_session, project, "own.jpg", _BASE)
    other = await _make_project(db_session, "Anderswo")
    foreign = await _make_photo(db_session, other, "foreign.jpg", _BASE)

    foreign_response = await authenticated_api_client.get(_url(project.id, foreign.id))
    missing_response = await authenticated_api_client.get(_url(project.id, 999_999))

    assert foreign_response.status_code == missing_response.status_code == 404
    assert foreign_response.content == missing_response.content
    assert foreign_response.json() == {"detail": "Foto nicht gefunden."}


async def test_an_unknown_project_is_a_404(authenticated_api_client: httpx.AsyncClient) -> None:
    response = await authenticated_api_client.get(_url(999_999, 1))

    assert response.status_code == 404
    assert response.json() == {"detail": "Projekt nicht gefunden."}


async def test_another_users_ratings_do_not_move_the_own_index(
    authenticated_api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    """S4: Der Bewertungsfilter liest ausschliesslich die Bewertungen des Anfragenden."""
    project = await _make_project(db_session)
    first = await _make_photo(db_session, project, "a.jpg", _BASE)
    second = await _make_photo(db_session, project, "b.jpg", _BASE + timedelta(seconds=1))
    other_user = await _make_second_user(db_session)
    await _rate(db_session, first, other_user, RatingStatus.REJECTED)

    response = await authenticated_api_client.get(
        _url(project.id, second.id), params={"rating_status": "unrated"}
    )

    assert response.json() == {"index": 1}


@pytest.mark.parametrize(
    ("project_id", "photo_id", "params"),
    [
        (1, 2**63, []),
        (1, MAX_QUERY_POSITION + 1, []),
        (1, 0, []),
        (0, 1, []),
        (MAX_QUERY_POSITION + 1, 1, []),
        (1, 1, [("person_id", 0)]),
        (1, 1, [("person_id", 1), ("person_id", 2), ("person_id", 1)]),
        (1, 1, [("rating_status", "everything")]),
    ],
)
async def test_inputs_outside_the_declared_bounds_are_a_422(
    authenticated_api_client: httpx.AsyncClient,
    project_id: int,
    photo_id: int,
    params: list[tuple[str, Any]],
) -> None:
    """S5: deklarative Grenzen, 422 vor jeder Abfrage. Ein unbeschraenkter `int` jenseits von
    2^63 erreichte die Datenbank und endete in einer 500."""
    response = await authenticated_api_client.get(_url(project_id, photo_id), params=params)

    assert response.status_code == 422
