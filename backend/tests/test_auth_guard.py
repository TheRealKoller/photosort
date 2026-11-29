import re
from datetime import UTC, datetime, timedelta

import httpx
import jwt
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from photosort.api import (
    album_decisions,
    album_draft_days,
    cameras,
    classification_reviews,
    duplicate_decisions,
    export,
    feedback,
    model_choice,
    motifs,
    opencloud,
    operations,
    persons,
    project_overview,
    projects,
    stats,
)
from photosort.config import settings
from photosort.models import User
from photosort.security import ALGORITHM, create_access_token, hash_password


async def test_protected_endpoint_rejects_missing_token(api_client: httpx.AsyncClient) -> None:
    response = await api_client.get("/projects")

    assert response.status_code == 401


async def test_protected_endpoint_accepts_valid_token(
    authenticated_api_client: httpx.AsyncClient,
) -> None:
    response = await authenticated_api_client.get("/projects")

    assert response.status_code == 200


async def test_protected_endpoint_rejects_expired_token(
    api_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    user = User(username="testuser", password_hash=hash_password("irrelevant"))
    db_session.add(user)
    await db_session.flush()
    await db_session.refresh(user)

    now = datetime.now(UTC)
    expired_token = jwt.encode(
        {
            "sub": str(user.id),
            "username": user.username,
            "iat": now - timedelta(days=31),
            "exp": now - timedelta(days=1),
        },
        settings.secret_key,
        algorithm=ALGORITHM,
    )

    response = await api_client.get(
        "/projects", headers={"Authorization": f"Bearer {expired_token}"}
    )

    assert response.status_code == 401


async def test_protected_endpoint_rejects_wrong_signature(api_client: httpx.AsyncClient) -> None:
    now = datetime.now(UTC)
    forged_token = jwt.encode(
        {"sub": "1", "username": "daniel", "iat": now, "exp": now + timedelta(days=30)},
        "totally-not-the-real-secret-key",
        algorithm=ALGORITHM,
    )

    response = await api_client.get(
        "/projects", headers={"Authorization": f"Bearer {forged_token}"}
    )

    assert response.status_code == 401


async def test_protected_endpoint_rejects_alg_none_token(api_client: httpx.AsyncClient) -> None:
    now = datetime.now(UTC)
    none_alg_token = jwt.encode(
        {"sub": "1", "username": "daniel", "iat": now, "exp": now + timedelta(days=30)},
        key="",
        algorithm="none",
    )

    response = await api_client.get(
        "/projects", headers={"Authorization": f"Bearer {none_alg_token}"}
    )

    assert response.status_code == 401


async def test_protected_endpoint_rejects_non_numeric_sub_claim(
    api_client: httpx.AsyncClient,
) -> None:
    now = datetime.now(UTC)
    malformed_token = jwt.encode(
        {"sub": "not-a-number", "username": "daniel", "iat": now, "exp": now + timedelta(days=30)},
        settings.secret_key,
        algorithm=ALGORITHM,
    )

    response = await api_client.get(
        "/projects", headers={"Authorization": f"Bearer {malformed_token}"}
    )

    assert response.status_code == 401


async def test_protected_endpoint_rejects_token_for_deleted_user(
    api_client: httpx.AsyncClient,
) -> None:
    ghost_user = User(id=999999, username="ghost", password_hash="irrelevant")
    token = create_access_token(ghost_user)

    response = await api_client.get("/projects", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


async def test_health_remains_public(api_client: httpx.AsyncClient) -> None:
    response = await api_client.get("/health")

    assert response.status_code == 200


async def test_login_remains_public(api_client: httpx.AsyncClient) -> None:
    response = await api_client.post(
        "/auth/login", json={"username": "unknown", "password": "wrong"}
    )

    assert response.status_code == 401  # nicht 401 wegen fehlendem Token, sondern falscher Login


def _protected_router_operations() -> list[tuple[str, str]]:
    # Direkt ueber die APIRouter-Objekte statt ueber app.routes iteriert - robuster gegenueber
    # FastAPI-internen Repraesentationen von eingebundenen Routern (_IncludedRouter u.ae.).
    entries: list[tuple[str, str]] = []
    # specs/features/0207-projekt-statistikseite.md: `stats.router` ist hier ergaenzt, sonst
    # gaelte die 401-Vollstaendigkeitsgarantie fuer den neuen Router nicht - und die Absicherung
    # eines kuenftigen zweiten Stats-Endpunkts haenge allein daran, dass niemand die Dependency
    # vergisst. specs/features/0426-zeitversatz-je-kamera.md: dasselbe fuer `cameras.router` -
    # DIESE Liste ist eine der zwei Registerstellen, die einen neuen Router still uebergehen.
    # specs/features/0427-motive-mit-staerke.md, Auflage S1: dasselbe fuer `motifs.router` - ohne
    # diesen Eintrag waere ein spaeter ergaenzter zweiter Endpunkt jenes Routers von keinem
    # Vollstaendigkeitstest erfasst.
    # specs/features/0431-endauswahl-gemeinsam.md, Auflage S1: dasselbe fuer
    # `album_decisions.router` - und dort wiegt es schwerer als anderswo. Sein Endpunkt nimmt kein
    # `current_user` entgegen; seine Authentifizierung ist an der Funktionssignatur NICHT sichtbar,
    # es gibt keinen Parameter, dessen Fehlen auffiele. Ein hier vergessener Router erzeugt
    # schlicht weniger Faelle, ohne rot zu werden - deshalb traegt jener Endpunkt zusaetzlich
    # seinen eigenen, pfadbenannten 401-Fall in tests/test_api_album_decisions.py.
    # specs/features/0432-diagnose-und-gewichte-aus-der-nacharbeit.md, Auflage S1: dasselbe fuer
    # `feedback.router`. Sein Endpunkt nimmt wie der der Endauswahl kein `current_user` entgegen -
    # die Diagnose ist in jedem Feld nutzerunabhaengig -, seine Authentifizierung ist an der
    # Signatur also nicht sichtbar. Ohne Torwaechter waere er ein unauthentifizierter Lesepfad auf
    # Aussagen ueber ALLE Projekte; er traegt deshalb zusaetzlich seinen eigenen, pfadbenannten
    # 401-Fall in tests/test_api_feedback.py.
    # specs/features/0374-duplikate-vergleichen.md, Auflage S8: dasselbe fuer
    # `duplicate_decisions.router`. Seine beiden Endpunkte bestimmen mit, welche Bilder den
    # Homeserver verlassen; ein vergessener Torwaechter waere dort ein unauthentifizierter
    # Schreibzugriff auf genau diese Frage. Sie tragen deshalb zusaetzlich je einen eigenen,
    # pfadbenannten 401-Fall in tests/test_api_duplicate_decisions.py.
    for router in (
        projects.router,
        opencloud.router,
        stats.router,
        cameras.router,
        motifs.router,
        album_decisions.router,
        duplicate_decisions.router,
        # specs/features/0263-export-nach-opencloud.md, Auflage S1: dasselbe fuer `export.router`.
        # Sein Ausloeser nimmt kein `current_user` entgegen; ohne Torwaechter waere er ein
        # unauthentifizierter SCHREIBZUGRIFF auf OpenCloud (der erste des Produkts) - er traegt
        # deshalb zusaetzlich seinen eigenen, pfadbenannten 401-Fall in tests/test_api_export.py.
        export.router,
        feedback.router,
        # S1: alle acht Personen-Endpunkte, auch die Auflistung "Ohne Namen".
        persons.router,
        # Der Merker "Ablaufuebersicht gesehen". `projects.router` deckt das gemeinsame Praefix
        # NICHT ab - gelaufen wird ueber Router, nicht ueber Pfade.
        project_overview.router,
        # Spec 0659, S1: der Router des Tagesstands. Jeder der vier Endpunkte traegt zusaetzlich
        # seinen eigenen, pfadbenannten 401-Fall in tests/test_api_album_draft_days.py.
        album_draft_days.router,
        # S10 der Spec 0616: jeder der acht Endpunkte, auch die reinen Lesepfade. Die Praefix-
        # Ebene von `projects.router` deckt diesen Router NICHT ab, weil gelaufen wird ueber
        # Router, nicht ueber Pfade.
        classification_reviews.router,
        # specs/features/0383-modellwahl-je-projekt.md, Auflage S2: dasselbe fuer
        # `model_choice.router`. Sein Schreibendpunkt bestimmt, welche Empfaenger kuenftige
        # Laeufe sehen - ein hier vergessener Torwaechter waere ein unauthentifizierter
        # Schreibzugriff auf genau diese Frage. Seine beiden Endpunkte tragen zusaetzlich je
        # einen eigenen, pfadbenannten 401-Fall in tests/test_api_model_choice.py.
        model_choice.router,
        # Spec 0641, S1: der Abbruch ist ein unauthentifizierter SCHREIBZUGRIFF, wenn der
        # Torwaechter fehlt - und seine Endpunkte tragen kein `current_user` in der Signatur,
        # an dem das auffiele.
        operations.router,
    ):
        for route in router.routes:
            path = getattr(route, "path", "")
            # Platzhalter durch einen harmlosen konkreten Wert ersetzen, damit die Anfrage
            # sauber geroutet wird - der 401 muss unabhaengig vom Pfadparameter kommen.
            concrete_path = re.sub(r"\{[^}]+\}", "1", path)
            methods = getattr(route, "methods", None) or set()
            for method in methods:
                if method == "HEAD":
                    continue
                entries.append((method, concrete_path))
    return entries


@pytest.mark.parametrize("method,path", _protected_router_operations())
async def test_all_project_opencloud_and_stats_routes_require_token(
    api_client: httpx.AsyncClient, method: str, path: str
) -> None:
    response = await api_client.request(method, path)

    assert response.status_code == 401
