"""Die geteilte Ableitung der Endauswahl (`final_selection.included_photos`).

Die Regel selbst ist in `test_album_selection.py` vollstaendig prueft; hier wird die DB-gestuetzte
ANWENDUNG geprueft: dass `included_photos` exakt die `included`-Menge liefert - dieselbe Menge, die
der Export nimmt und die der Lesepfad als `in_final_selection` zeigt (Auflage S9 der Spec 0431).
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from photosort.final_selection import included_photos
from photosort.models import (
    CriterionScoringRun,
    FinalSelectionDecision,
    Photo,
    PhotoRanking,
    Project,
    ProjectCamera,
    Rating,
    RatingStatus,
    User,
)
from tests.event_rows import event_id_of_run
from tests.support import add_photo, add_successful_run, make_project, make_user


async def _user(session: AsyncSession, username: str) -> User:
    return await make_user(session, username, password_hash="irrelevant", flush=True)


async def _project(session: AsyncSession) -> Project:
    return await make_project(session, drive_id="drive-1", path="/a", flush=True)


async def _successful_run(session: AsyncSession, project: Project) -> CriterionScoringRun:
    return await add_successful_run(session, project)


async def _photo(session: AsyncSession, project: Project, path: str) -> Photo:
    return await add_photo(
        session,
        project,
        path,
        taken_at=datetime.now(UTC).replace(tzinfo=None),
        flush=True,
    )


async def _propose(session: AsyncSession, run: CriterionScoringRun, photo: Photo) -> None:
    """Eine Rangzeile MIT `selection_position` - das Foto ist vorgeschlagen."""
    session.add(
        PhotoRanking(
            criterion_scoring_run_id=run.id,
            photo_id=photo.id,
            event_id=await event_id_of_run(session, run),
            rank_score=0.9,
            rank_position=1,
            selection_position=1,
        )
    )
    await session.flush()


async def test_included_photos_returns_exactly_the_included_set(db_session: AsyncSession) -> None:
    first = await _user(db_session, "first")
    second = await _user(db_session, "second")
    project = await _project(db_session)
    run = await _successful_run(db_session, project)

    # A: vorgeschlagen, niemand streicht -> einig drin.
    a = await _photo(db_session, project, "a.jpg")
    await _propose(db_session, run, a)
    # B: vorgeschlagen, einer streicht -> strittig, NICHT drin.
    b = await _photo(db_session, project, "b.jpg")
    await _propose(db_session, run, b)
    db_session.add(Rating(photo_id=b.id, user_id=first.id, status=RatingStatus.REJECTED))
    # C: nicht vorgeschlagen, beide nehmen -> einig drin.
    c = await _photo(db_session, project, "c.jpg")
    db_session.add(Rating(photo_id=c.id, user_id=first.id, status=RatingStatus.ALBUM_WORTHY))
    db_session.add(Rating(photo_id=c.id, user_id=second.id, status=RatingStatus.ALBUM_WORTHY))
    # D: ausdruecklich herausgenommen -> NICHT drin, obwohl vorgeschlagen.
    d = await _photo(db_session, project, "d.jpg")
    await _propose(db_session, run, d)
    db_session.add(FinalSelectionDecision(photo_id=d.id, included=False))
    # E: ausdruecklich hineingenommen (ohne jeden Entwurf) -> drin.
    e = await _photo(db_session, project, "e.jpg")
    db_session.add(FinalSelectionDecision(photo_id=e.id, included=True))
    await db_session.commit()

    selection = await included_photos(db_session, project.id)

    assert selection.run_id == run.id
    assert {(entry.photo_id, entry.relative_path) for entry in selection.photos} == {
        (a.id, "a.jpg"),
        (c.id, "c.jpg"),
        (e.id, "e.jpg"),
    }


async def test_included_photos_is_sorted_by_photo_id(db_session: AsyncSession) -> None:
    await _user(db_session, "first")
    await _user(db_session, "second")
    project = await _project(db_session)
    run = await _successful_run(db_session, project)

    z = await _photo(db_session, project, "z.jpg")
    a = await _photo(db_session, project, "a.jpg")
    await _propose(db_session, run, z)
    await _propose(db_session, run, a)
    await db_session.commit()

    selection = await included_photos(db_session, project.id)

    # `z` wurde zuerst angelegt und traegt die kleinere Id - die Menge ist nach `photo_id` geordnet.
    assert [entry.photo_id for entry in selection.photos] == [z.id, a.id]


async def test_included_photos_carries_the_planning_fields(db_session: AsyncSession) -> None:
    """Der Export plant aus DIESEM Lauf: Lauf-Id, Aufnahmezeit und die Event-Id der Rangzeile."""
    await _user(db_session, "first")
    await _user(db_session, "second")
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    event_id = await event_id_of_run(db_session, run)
    proposed = await _photo(db_session, project, "proposed.jpg")
    await _propose(db_session, run, proposed)
    decided = await _photo(db_session, project, "decided.jpg")
    db_session.add(FinalSelectionDecision(photo_id=decided.id, included=True))
    await db_session.commit()

    selection = await included_photos(db_session, project.id)

    by_path = {entry.relative_path: entry for entry in selection.photos}
    assert selection.run_id == run.id
    assert by_path["proposed.jpg"].taken_at == proposed.taken_at
    assert by_path["proposed.jpg"].ranked_event_id == event_id
    # Ohne Rangzeile gibt es keine Event-Id - der Export nimmt dann `event_containing`.
    assert by_path["decided.jpg"].ranked_event_id is None


async def test_the_planning_time_is_the_corrected_taken_at_not_the_original(
    db_session: AsyncSession,
) -> None:
    """T1: Gelesen wird `photos.taken_at` - bereits kamera-korrigiert. Der Versatz verschiebt den
    Zieltag; `taken_at_original` darf hier nie durchschlagen."""
    await _user(db_session, "first")
    await _user(db_session, "second")
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    camera = ProjectCamera(project_id=project.id, make="Canon", model="EOS 5D", offset_minutes=90)
    db_session.add(camera)
    await db_session.flush()
    original = datetime(2026, 10, 31, 23, 0)
    photo = await add_photo(
        db_session,
        project,
        "camera.jpg",
        taken_at=original,
        camera=camera,
        flush=True,
    )
    await _propose(db_session, run, photo)
    await db_session.commit()

    selection = await included_photos(db_session, project.id)

    entry = selection.photos[0]
    assert entry.taken_at == photo.taken_at
    assert entry.taken_at.date() == datetime(2026, 11, 1).date()
    assert photo.taken_at_original != entry.taken_at


async def test_included_photos_is_empty_without_a_successful_run(db_session: AsyncSession) -> None:
    await _user(db_session, "first")
    await _user(db_session, "second")
    project = await _project(db_session)
    await _photo(db_session, project, "a.jpg")
    await db_session.commit()

    selection = await included_photos(db_session, project.id)

    assert selection.photos == []
    assert selection.run_id is None


async def test_included_photos_is_empty_with_zero_users(db_session: AsyncSession) -> None:
    """`user_count == 0` ist kein Konsens - ohne Konten gehoert nichts zur Endauswahl."""
    project = await _project(db_session)
    run = await _successful_run(db_session, project)
    a = await _photo(db_session, project, "a.jpg")
    await _propose(db_session, run, a)
    await db_session.commit()

    selection = await included_photos(db_session, project.id)

    assert selection.photos == []


async def test_selection_state_of_is_the_shared_rule(db_session: AsyncSession) -> None:
    """Die geteilte Regel - derselbe Einstiegspunkt, den der Lesepfad importiert (Auflage S9)."""
    from photosort.api.photos._conversion import selection_state_of as reader_selection_state_of
    from photosort.final_selection import selection_state_of

    assert reader_selection_state_of is selection_state_of
