from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from photosort.api import (
    album_decisions,
    album_draft_days,
    auth,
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
    photos,
    project_overview,
    projects,
    ratings,
    stats,
)
from photosort.config import settings
from photosort.logging_config import configure_logging
from photosort.rate_limit import limiter

# Muss-Kriterium: ein Signing-Secret, das dem oeffentlich bekannten Platzhalter entspricht oder zu
# kurz ist, erlaubt beliebige JWT-Faelschung - vollen Zugriff auf beide Accounts und damit transitiv
# auf alle Familienfotos. Bricht in tests/test_main_secret_key_guard.py (drei Faelle).
MIN_SECRET_KEY_LENGTH = 32
PLACEHOLDER_SECRET_KEY = "change-me"


class HealthOut(BaseModel):
    """Lebendigkeit des API-Prozesses - die Antwort des unauthentifizierten Probeaufrufs.

    Benannt statt anonym, damit auch dieser 2xx-Koerper ein Schema in der
    Schnittstellenbeschreibung traegt; der Koerper selbst bleibt `{"status": "ok"}`."""

    status: Literal["ok"]


def _handle_rate_limit_exceeded(request: Request, exc: Exception) -> Response:
    # Duenner, typgenauer Wrapper: FastAPIs add_exception_handler erwartet einen Handler fuer
    # Exception, slowapis eigener Handler ist praeziser auf RateLimitExceeded typisiert (mypy
    # --strict wuerde die direkte Uebergabe sonst als Signatur-Mismatch ablehnen).
    assert isinstance(exc, RateLimitExceeded)
    return _rate_limit_exceeded_handler(request, exc)


def create_app() -> FastAPI:
    # Einer der beiden Prozess-Einstiegspunkte (API-Prozess) - derselbe Aufruf sitzt fuer den
    # Worker-Prozess in worker/__init__.py::WorkerSettings.on_startup.
    configure_logging()

    if (
        settings.secret_key == PLACEHOLDER_SECRET_KEY
        or len(settings.secret_key) < MIN_SECRET_KEY_LENGTH
    ):
        raise RuntimeError(
            "settings.secret_key muss gesetzt sein: darf nicht dem Platzhalter 'change-me' "
            f"entsprechen und muss mindestens {MIN_SECRET_KEY_LENGTH} Zeichen lang sein "
            "(siehe .env.example)."
        )

    app = FastAPI(title="PhotoSort API")
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _handle_rate_limit_exceeded)
    app.add_middleware(SlowAPIMiddleware)
    # Muss-Kriterium gegen Cross-Origin-Zugriff: ohne diese Middleware koennte jede Website im
    # selben Netzwerksegment Anfragen an die API stellen, sobald ein Browser-Frontend existiert.
    # Nur die konfigurierten Frontend-Origins, kein Wildcard "*". allow_credentials bleibt False
    # (Default) - Token-Transport laeuft ueber den Authorization-Header, nie ueber Cookies, daher
    # nicht noetig. Bricht in tests/test_cors.py::test_cors_does_not_allow_credentials und
    # ::test_disallowed_origin_does_not_receive_access_control_allow_origin_header.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins_list(),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", response_model=HealthOut)
    def health() -> HealthOut:
        return HealthOut(status="ok")

    app.include_router(album_decisions.router)
    app.include_router(album_draft_days.router)
    app.include_router(auth.router)
    app.include_router(cameras.router)
    app.include_router(classification_reviews.router)
    app.include_router(duplicate_decisions.router)
    app.include_router(export.router)
    app.include_router(feedback.router)
    app.include_router(model_choice.router)
    app.include_router(motifs.router)
    app.include_router(opencloud.router)
    app.include_router(operations.router)
    app.include_router(projects.router)
    app.include_router(project_overview.router)
    app.include_router(persons.router)
    app.include_router(photos.router)
    app.include_router(ratings.router)
    app.include_router(stats.router)

    return app


app = create_app()
