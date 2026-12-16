from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import JSON as SQLJSON
from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy import false as sa_false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from photosort.db import Base


class ScanStatus(enum.StrEnum):
    """`queued` heisst angenommen, aber noch nicht begonnen: der Lauf ist eingereiht und vom
    Worker noch nicht uebernommen. `cancelled` ist der Endzustand eines Nutzer-Abbruchs - weder
    erfolgreich noch fehlgeschlagen."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ExportRunStatus(enum.StrEnum):
    """Der Endzustand eines Export-Laufs. Der Export ist ein SCHREIBPFAD auf OpenCloud und traegt
    eine eigene Semantik (Teilfehler enden `success`); ein geteilter Vorrat mit `ScanStatus`
    machte die beiden an jeder Lesestelle verwechselbar."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class CategoryMethod(enum.StrEnum):
    """Womit die Kategorisierung eines Projekts laeuft - zwei Werte, kein dritter.

    Die Sehenswuerdigkeits-Erkennung hat keine eigene Methode: sie laeuft immer ueber ein
    Cloud-Modell, weil Eye keine Namen von Sehenswuerdigkeiten liefert."""

    CLOUD = "cloud"
    EYE = "eye"


class Project(Base):
    __tablename__ = "projects"

    __table_args__ = (
        CheckConstraint(
            "category_method = 'cloud' OR category_model IS NULL",
            name="ck_projects_category_model_requires_cloud",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    opencloud_drive_id: Mapped[str]
    opencloud_path: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Projektweiter Einwilligungs-Schalter für produktive Cloud-Vision-Datenflüsse: der EINE
    # Schalter für beide Cloud-Anteile (landmark und Remote-Kategorie-Klassifizierung), nie ein
    # zweiter daneben. Default AUS. Projektweit, ohne user_id-Bezug.
    cloud_vision_detection_enabled: Mapped[bool] = mapped_column(default=False)
    # Zeitstempel, gesetzt beim Aktivieren, auf NULL zurückgesetzt beim Deaktivieren - kein
    # voller Audit-Log.
    cloud_vision_consent_at: Mapped[datetime | None] = mapped_column(default=None)
    # Der Richtwert des Auswahlvorschlags, als absolute Anzahl Bilder. `NULL` heißt NICHT "kein
    # Richtwert", sondern "nicht selbst eingestellt" - wirksam ist dann die feste Vorbelegung von
    # 150 Bildern (`selection.py::DEFAULT_TARGET`), und diese Vorbelegung wird NIE in die Spalte
    # geschrieben: ein eingeschriebener Vorgabewert wäre von einer Nutzereingabe nicht mehr zu
    # unterscheiden, und eine spätere Änderung der Vorbelegung erreichte das Projekt nicht mehr.
    # Ober- und Untergrenze werden am Endpunkt durchgesetzt (`api/projects.py`), nicht hier.
    # Projektweit, ohne user_id-Bezug.
    selection_target: Mapped[int | None] = mapped_column(default=None)
    # Die Modellwahl je Taetigkeit. `category_method` ist NOT NULL mit
    # `server_default 'cloud'`; `category_model`/`landmark_model` nullbar, wobei `NULL` die
    # Installationsvorgabe bedeutet - ein ausdruecklich gespeicherter Vorgabewert bleibt ein
    # gespeicherter Wert, damit "zur vorherigen Wahl zurueckkehren" eindeutig ist.
    # `ck_projects_category_model_requires_cloud` schliesst "Eye mit Cloud-Modell" aus.
    category_method: Mapped[CategoryMethod] = mapped_column(
        # `values_callable`: die Spalte traegt die WERTE `cloud`/`eye`, wie Migration,
        # Server-Default und Check-Constraint sie nennen - nicht die Enum-NAMEN. Ohne das
        # schriebe SQLAlchemy `CLOUD`, und `category_method = 'cloud'` im Constraint schluege
        # bei jeder Cloud-Wahl mit Modell fehl.
        SQLEnum(
            CategoryMethod,
            native_enum=False,
            length=20,
            values_callable=lambda members: [member.value for member in members],
        ),
        default=CategoryMethod.CLOUD,
        server_default="cloud",
    )
    category_model: Mapped[str | None] = mapped_column(default=None)
    landmark_model: Mapped[str | None] = mapped_column(default=None)

    photos: Mapped[list[Photo]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    scan_runs: Mapped[list[ScanRun]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    scoring_runs: Mapped[list[ScoringRun]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    criterion_scoring_runs: Mapped[list[CriterionScoringRun]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    # Kein Cascade-Ziel für fine_labels selbst (projektübergreifend): DELETE /projects/{id}
    # löscht über die photos-Kaskade oben die projekteigenen photo_fine_labels-Zeilen, lässt
    # einen weiterhin von einem ANDEREN Projekt referenzierten fine_labels-Eintrag unangetastet.
    remote_category_classification_runs: Mapped[list[RemoteCategoryClassificationRun]] = (
        relationship(back_populates="project", cascade="all, delete-orphan")
    )
    cameras: Mapped[list[ProjectCamera]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    export_runs: Mapped[list[ExportRun]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    classification_reviews: Mapped[list[ClassificationReview]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class RatingStatus(enum.StrEnum):
    """Die ALBUMENTSCHEIDUNG eines Nutzers zu einem Foto - zwei Werte, kein dritter.

    `favorite` gehoert ausdruecklich NICHT hierher: die Auszeichnung ist eine eigene,
    unabhaengige Angabe (`Rating.favorite`) und wirkt nicht auf den Album-Entwurf."""

    ALBUM_WORTHY = "album_worthy"
    REJECTED = "rejected"


class CriterionSource(enum.StrEnum):
    """Herkunft eines PhotoCriterionScore-Werts."""

    LOCAL_HEURISTIC = "local_heuristic"
    LOCAL_ML = "local_ml"
    CLOUD = "cloud"


class ProjectCamera(Base):
    """Eine Kamera, wie sie in GENAU DIESEM Projekt vorkommt, samt ihrem Zeitversatz.

    PROJEKTEIGEN, nicht projektuebergreifend: "der Versatz gilt nur in diesem
    Projekt" ist damit STRUKTURELL wahr - es gibt keine Zeile, die zwei Projekte sehen koennten,
    und kein Prädikat, das in jeder Abfrage ausgeschrieben stehen muesste. Dieselbe Kamera in zwei
    Projekten sind zwei Zeilen mit getrennten Versaetzen.

    Die Zeilen entstehen ausschliesslich beim Scan aus den Fotos selbst; der Nutzer traegt keine
    Kamera ein. Identitaet ist Hersteller UND Modell, zeichengenau und OHNE Seriennummer - zwei
    baugleiche Gehaeuse im selben Projekt sind eine Kamera und teilen einen Versatz.

    `offset_minutes` ist eine vorzeichenbehaftete Ganzzahl Minuten, kein `timedelta` und keine
    Zeitzonenzugehoerigkeit: abgebildet wird eine feste Zeitspanne, keine Regel mit Sommer-/
    Winterzeit. Ober- und Untergrenze werden am Endpunkt durchgesetzt
    (`cameras.py::MAX_TIME_OFFSET_MINUTES`), nicht hier.

    KEHRSEITE, die der eine Schreibpfad haelt und ein Test prueft: `Photo.camera_id` muss auf eine
    Zeile DESSELBEN Projekts zeigen - der Scan loest die Kamera innerhalb des Projekts des Fotos
    auf."""

    __tablename__ = "project_cameras"
    __table_args__ = (
        UniqueConstraint("project_id", "make", "model", name="uq_project_camera_make_model"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    # Beide bereits normalisiert (cameras.py::camera_identity): getrimmt, innere Leerraumfolgen
    # zusammengezogen, ohne Zeichen der Unicode-Kategorien Cc/Cf. Ein LEERER String heisst "dieses
    # Feld war nicht vorhanden"; beide leer gibt es nicht - dann bleibt `Photo.camera_id` NULL.
    make: Mapped[str]
    model: Mapped[str]
    offset_minutes: Mapped[int] = mapped_column(default=0, server_default="0")

    project: Mapped[Project] = relationship(back_populates="cameras")


class Photo(Base):
    __tablename__ = "photos"
    __table_args__ = (
        UniqueConstraint("project_id", "relative_path", name="uq_photo_project_path"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    relative_path: Mapped[str]
    etag: Mapped[str]
    content_length: Mapped[int]
    # DIE KORRIGIERTE ZEIT - "die Zeit, mit der die Anwendung arbeitet". Hier steht die um den
    # Kamera-Versatz verschobene Zeit, nicht die aufgezeichnete.
    #
    # INVARIANTE, im Schreibpfad gehalten: `taken_at == taken_at_original + offset_minutes` der
    # Kamera dieses Fotos in genau diesem Projekt; ohne Kamera oder bei `offset_minutes = 0` sind
    # beide Werte gleich. Es gibt GENAU ZWEI Schreibstellen - `worker/scan.py::_process_scan_block` und
    # `api/cameras.py` -, beide ueber die eine reine Funktion `cameras.py::shifted`. Eine dritte
    # gibt es nicht; ein struktureller Waechtertest in test_models.py haelt das fest, weil eine
    # dritte Schreibstelle keinen Verhaltenstest roeten wuerde, solange sie den Wert irgendwie
    # setzt.
    #
    # Deshalb aendert sich an KEINER Lesestelle etwas: `assign_clusters`, `build_events`,
    # `infer_locations`, die SQL-Sortierung der Fotoliste und `min`/`max` der Statistik rechnen
    # mit dem korrigierten Wert. Gruppierung, Reihenfolge und Ortsuebernahme haben KEINE eigene
    # Korrekturlogik.
    taken_at: Mapped[datetime]
    # Die AUFGEZEICHNETE Zeit: EXIF `DateTimeOriginal`, sonst der Rueckfall auf `last_modified`.
    #
    # NOT NULL und BEWUSST OHNE jeden Default, weder Python- noch server-seitig: dies ist die
    # einzige Kopie der aufgezeichneten Zeit, und ein unveraendertes, bereits geprueftes Foto wird
    # nie wieder aus EXIF gelesen - ein Schreibpfad, der die Spalte vergisst, soll LAUT an der
    # NOT-NULL-Bedingung scheitern statt still einen falschen Wert zu erben. Geschrieben wird
    # ausschliesslich aus der QUELLE, NIE aus `taken_at`, und nach dem Setzen nie verschoben.
    taken_at_original: Mapped[datetime]
    # Die Kamera dieses Fotos innerhalb DIESES Projekts. `NULL` heisst "Kamera nicht bestimmbar"
    # und ist ein regulaerer Zustand ohne Versatz, kein Fehler: die wirksame Zeit ist dann gleich
    # der aufgezeichneten, das Foto erscheint in keiner Kameraliste, und jeder Lesepfad antwortet
    # fuer es fehlerfrei.
    #
    # Der Fremdschluessel ist EXPLIZIT BENANNT: ein per `batch_alter_table` unbenannt angelegter
    # Fremdschluessel ist im `downgrade()` unter SQLite nicht droppbar, und `Base.metadata` traegt
    # keine `naming_convention`, aus der ein Name entstuende.
    camera_id: Mapped[int | None] = mapped_column(
        ForeignKey("project_cameras.id", name="fk_photos_camera_id"), default=None
    )
    # Der Merker "EXIF dieses Fotos wurde auf die Kamera-Angabe geprueft". Ein Foto ohne ihn wird
    # beim naechsten Scan trotz unveraenderten Etags erneut gelesen - nur das EXIF-Fenster, ohne
    # Voll-Download und ohne Thumbnail-Neuerzeugung. Das ist die einmalige Nachhol-Runde fuer
    # Bestandsfotos; ohne sie bliebe die Kameraliste in bestehenden Projekten leer.
    #
    # Gesetzt wird er AUCH OHNE FUND (die Datei nennt keine Kamera) - sonst laese jeder weitere
    # Scan den gesamten Bestand erneut.
    #
    # `server_default` in Migration UND Modell, damit beide dieselbe DDL lesen: fehlt die
    # Modellseite, bleibt alles gruen und der erste Schreibpfad, der die Spalte nicht nennt,
    # bricht produktiv.
    camera_probed: Mapped[bool] = mapped_column(default=False, server_default="false")
    # Dezimalgrad aus dem EXIF-GPSInfo-IFD (opencloud/exif.py::extract_gps). `None` heißt "kein
    # Ort bekannt" - es gibt NIE eine halbe Koordinate: scheitert eine Komponente, sind beide
    # Felder `None` (Paar-Invariante von extract_gps). Volle EXIF-Präzision, keine Rundung beim
    # Speichern; die Vergröberung auf zwei Nachkommastellen liegt allein in
    # places.py::place_cell (`PLACE_CELL_DIGITS`) und trifft ausschließlich
    # `events.place_lat`/`place_lon`, nie diese Spalten hier.
    #
    # KEIN server_default und kein Backfill: `0.0` ist eine gültige Koordinate, kein
    # Abwesenheitswert. Bereits gescannte Fotos bleiben ohne Koordinate, bis sich die Datei auf
    # OpenCloud ändert.
    gps_lat: Mapped[float | None] = mapped_column(default=None)
    gps_lon: Mapped[float | None] = mapped_column(default=None)
    # Breite geteilt durch Hoehe des GEZEIGTEN Bildes, also nach EXIF-Orientierung.
    # `None` heisst "nicht bekannt" und ist ein REGULAERER Zustand, kein Fehler: Jeder Lesepfad
    # antwortet dafuer fehlerfrei, und die Oberflaeche plant ein solches Foto mit 3:2 ein.
    #
    # KEIN server_default und kein Backfill. `aspect_ratio IS NULL` ist zugleich die
    # Arbeitsmenge der Nachhol-Runde zu Beginn jedes Projekt-Scans (photosort.worker) - ein Default
    # naehme ihr die Arbeitsmenge weg, und jedes Bestandsfoto zeigte dauerhaft ein erfundenes
    # Verhaeltnis.
    #
    # Gespeichert wird das Verhaeltnis, nicht Breite UND Hoehe: die Nachhol-Runde liest aus dem
    # Vorschaubild und kennt die Masse des Originals nicht, nur sein Verhaeltnis.
    aspect_ratio: Mapped[float | None] = mapped_column(default=None)
    # Aufloesung des ORIGINALS: Breite x Hoehe nach EXIF-Orientierung, geschrieben vom Scan aus
    # derselben Dekodierung wie das Seitenverhaeltnis. `None` heisst
    # "unbekannt" und ist ein REGULAERER Zustand: Eine unbekannte Aufloesung sortiert in
    # Durchgang 1 zuletzt und schliesst die automatische Entscheidung aus - eine geschaetzte Zahl
    # verschoebe die Gewinnerregel stillschweigend.
    #
    # KEIN server_default und kein Backfill: Bestandsfotos tragen den Wert erst nach einem Scan
    # mit Nachhol-Posten.
    pixel_count: Mapped[int | None] = mapped_column(default=None)
    # Der Merker "die Masse dieses Fotos wurden geprueft". Ein Foto ohne ihn wird beim naechsten
    # Scan ueber das bestehende Range-Fenster erneut gelesen - nur die Kopfdaten, ohne
    # Voll-Download und ohne Thumbnail-Neuerzeugung. Gesetzt wird er AUCH OHNE FUND, sonst laese
    # jeder Scan den Bestand erneut ueber das Netz.
    #
    # `server_default` in Migration UND Modell, damit beide dieselbe DDL lesen.
    pixel_count_probed: Mapped[bool] = mapped_column(default=False, server_default="false")
    last_modified: Mapped[datetime]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    project: Mapped[Project] = relationship(back_populates="photos")
    # Ohne `back_populates`: die Gegenrichtung (alle Fotos einer Kamera) wird nirgends gebraucht,
    # und eine Sammlung an `ProjectCamera` verleitete dazu, die Fotoanzahl im Python zu zaehlen
    # statt in der einen `group_by`-Abfrage der Kameraliste.
    camera: Mapped[ProjectCamera | None] = relationship()
    ratings: Mapped[list[Rating]] = relationship(
        back_populates="photo", cascade="all, delete-orphan"
    )
    score: Mapped[PhotoScore | None] = relationship(
        back_populates="photo",
        foreign_keys="PhotoScore.photo_id",
        uselist=False,
        cascade="all, delete-orphan",
    )
    criterion_scores: Mapped[list[PhotoCriterionScore]] = relationship(
        back_populates="photo", cascade="all, delete-orphan"
    )
    # 1:1 wie score oben, optional - nur angelegt, wenn tatsächlich ein Landmark-Name
    # identifiziert wurde.
    landmark_detection: Mapped[PhotoLandmarkDetection | None] = relationship(
        back_populates="photo", uselist=False, cascade="all, delete-orphan"
    )
    # 1:N (0-2 Zeilen pro Foto, ein freies Feinlabel je Zeile). Feinlabels sind reine
    # ZUSATZINFORMATION am Foto und bilden keine Kategorie.
    fine_labels: Mapped[list[PhotoFineLabel]] = relationship(
        back_populates="photo", cascade="all, delete-orphan"
    )
    # Höchstens zwei Zeilen pro Foto (eine je CloudVisionPhase), ausschließlich der jeweils
    # LETZTE bekannte Fehlschlag, kein Verlauf.
    cloud_vision_errors: Mapped[list[PhotoCloudVisionError]] = relationship(
        back_populates="photo", cascade="all, delete-orphan"
    )
    # 1:1 wie score/landmark_detection, optional - ihre ABWESENHEIT ist der Zustand "noch nicht
    # klassifiziert". Die acht Stärkezeilen hängen an der Kopfzeile, nicht am Foto: sie fallen mit
    # ihr über deren eigene Kaskade.
    motif_assessment: Mapped[PhotoMotifAssessment | None] = relationship(
        back_populates="photo", uselist=False, cascade="all, delete-orphan"
    )
    # 1:N (0-8 Zeilen pro Foto, eine je korrigiertem Motiv). Ausdrücklich NICHT an der Kopfzeile:
    # eine Korrektur überlebt jeden weiteren Klassifizierungslauf. Die Kaskade hängt am FOTO -
    # verschwindet das Foto, verschwindet auch seine Korrektur; der Nutzer bleibt unberührt.
    motif_corrections: Mapped[list[PhotoMotifCorrection]] = relationship(
        back_populates="photo", cascade="all, delete-orphan"
    )
    # Erkennung und Korrektur der Personen, beide am FOTO: verschwindet das
    # Foto beim Scan, verschwinden beide mit. Ohne Rueckrichtung - der Lesepfad fragt ueber
    # `persons.py::effective_person_assignments`, nie ueber diese Sammlungen.
    person_detections: Mapped[list[PhotoPersonDetection]] = relationship(
        cascade="all, delete-orphan"
    )
    person_corrections: Mapped[list[PhotoPersonCorrection]] = relationship(
        cascade="all, delete-orphan"
    )
    # 1:1 und optional wie die Motiv-Kopfzeile, aber an einer EIGENEN Tabelle: die
    # Albumtauglichkeit ist eine Aussage über die Bildgüte und gibt es nur mit Cloud-Grundlage,
    # die Motiv-Kopfzeile ist eine über den Bildinhalt und existiert auch lokal.
    album_suitability: Mapped[PhotoAlbumSuitability | None] = relationship(
        back_populates="photo", uselist=False, cascade="all, delete-orphan"
    )
    # 1:1 und optional: die Eye-Auswertung als SCHATTEN neben der Motiv-Kopfzeile.
    # Sie existiert auch dann, wenn eine Cloud-Kopfzeile gilt - deshalb ist sie keine zweite
    # Kopfzeile, sondern ein eigener Satz, der den Vergleich mit der Cloud traegt.
    eye_result: Mapped[PhotoEyeResult | None] = relationship(
        back_populates="photo", uselist=False, cascade="all, delete-orphan"
    )
    # 1:1 und optional: der lokale Vektor, den Eye verdraengt hat (Rueckbaudaten). Ohne
    # Rueckrichtung - der Lesepfad braucht sie nicht.
    local_motif_snapshot: Mapped[PhotoLocalMotifSnapshot | None] = relationship(
        uselist=False, cascade="all, delete-orphan"
    )
    # Die Foto-Seite derselben Kaskade wie bei CriterionScoringRun.rankings. Ohne sie scheitert
    # der Re-Scan unter echtem Postgres an einer Fremdschlüsselverletzung, sobald
    # worker/scan.py::run_project_scan ein auf OpenCloud verschwundenes Foto löscht, das noch in einem
    # photo_rankings-Eintrag steht.
    rankings: Mapped[list[PhotoRanking]] = relationship(cascade="all, delete-orphan")
    # 1:1 und optional; ihre ABWESENHEIT ist der Zustand "noch nicht entschieden".
    # Grundlage der Objektfassung des Überlebenden-Prädikats
    # (`duplicates.py::survives_ausschuss_for`) - ohne diese Relationship müsste jeder Lesepfad
    # die Entscheidungszeile selbst nachladen, und genau das soll die eine Stelle ersparen.
    duplicate_decision: Mapped[PhotoDuplicateDecision | None] = relationship(
        uselist=False, cascade="all, delete-orphan"
    )


class ScanRun(Base):
    __tablename__ = "scan_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    status: Mapped[ScanStatus] = mapped_column(SQLEnum(ScanStatus, native_enum=False, length=20))
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(default=None)
    files_found: Mapped[int] = mapped_column(default=0)
    photos_added: Mapped[int] = mapped_column(default=0)
    photos_updated: Mapped[int] = mapped_column(default=0)
    photos_removed: Mapped[int] = mapped_column(default=0)
    files_skipped: Mapped[int] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(default=None)
    # Fortschritts-Watchdog: server-seitig defaultet, sonst gälte ein frisch angelegter Lauf
    # sofort als Stillstand. Periodisch zwischen-committet
    # (worker/scan.py::_maybe_commit_progress_checkpoint), gelesen von worker/stall_reaper.py.
    last_progress_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Abbruchwunsch des Nutzers (`NULL` = keiner). Der Worker liest ihn an seinen Pruefpunkten
    # frisch und beendet den Lauf dort als `CANCELLED` (worker/_runs.py::finish_cancelled).
    cancel_requested_at: Mapped[datetime | None] = mapped_column(default=None)
    # default=None (nicht 0) - unterscheidet "Enumerationsphase noch nicht abgeschlossen,
    # Gesamtzahl unbekannt" von "Projekt enthält 0 Dateien". Überall mit `is not None` statt
    # truthy zu prüfen. Wird nach Abschluss von Phase 1 (worker/scan.py::run_project_scan) einmalig
    # gesetzt und danach nicht mehr verändert.
    total_files: Mapped[int | None] = mapped_column(default=None)

    project: Mapped[Project] = relationship(back_populates="scan_runs")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Rating(Base):
    """Die Aussage EINES Nutzers zu EINEM Foto: gehoert es ins Album, und ist es ein Favorit.

    `status` sagt, ob das Bild ins Album soll, und ist KEINE Aussage ueber die Bildguete: ein
    bewusst aufgenommener schlechter Schnappschuss (`ALBUM_WORTHY`) und ein gestrichenes gutes
    Bild (`REJECTED`) sind widerspruchsfreie, gewollte Zustaende. Die Bildguete steht allein in
    `PhotoAlbumSuitability`.

    `status IS NULL` heisst "keine Albumentscheidung" - dasselbe wie das Fehlen der Zeile. Beide
    Formen kommen vor, weil `favorite` eine Zeile ohne Albumentscheidung tragen kann; aus dem
    VORHANDENSEIN einer Zeile folgt deshalb nichts mehr ueber den Bewertungsstand.

    INVARIANTE, an genau einer Stelle durchgesetzt (`api/ratings.py::_drop_when_empty`) und ueber
    allen Faellen von `tests/test_api_ratings.py` geprueft: Es gibt keine Zeile mit
    `status IS NULL AND favorite IS FALSE` - sie wird geloescht. Eine solche Zeile waere auf
    keinem Lesepfad als Fehler erkennbar, unterdrueckte aber dauerhaft `PhotoOut.suggestion`.

    Toggle und Ueberschreiben laufen als Upsert ueber den Unique-Constraint (api/ratings.py).
    """

    __tablename__ = "ratings"
    __table_args__ = (UniqueConstraint("photo_id", "user_id", name="uq_rating_photo_user"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[RatingStatus | None] = mapped_column(
        SQLEnum(RatingStatus, native_enum=False, length=20), default=None
    )
    # `server_default` in Migration UND Modell, damit beide dieselbe DDL lesen: fehlt er am
    # Modell, traegt eine ueber das ORM angelegte Zeile keinen Wert, wo die migrierte Tabelle
    # einen erzwingt.
    #
    # `sa.false()` und NICHT die Zeichenkette `"false"`: letztere rendert woertlich
    # `DEFAULT 'false'` - ein TEXTliteral. Postgres wandelt das still in den Boolean um, SQLite
    # legt die Zeichenkette `'false'` ab, und die liest sich beim naechsten Zugriff als wahr.
    # Modell und Migration muessen dieselbe DDL lesen; gesichert in
    # tests/test_migration_albumentscheidung.py.
    favorite: Mapped[bool] = mapped_column(default=False, server_default=sa_false())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    photo: Mapped[Photo] = relationship(back_populates="ratings")
    user: Mapped[User] = relationship()


class ScoringRun(Base):
    """Ein Lauf des lokalen Scoring-Jobs, analog ScanRun.

    photos_total/photos_processed liefern granularen Live-Fortschritt, periodisch
    zwischen-committet (worker/scoring.py::run_project_scoring).
    """

    __tablename__ = "scoring_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    status: Mapped[ScanStatus] = mapped_column(SQLEnum(ScanStatus, native_enum=False, length=20))
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(default=None)
    photos_total: Mapped[int] = mapped_column(default=0)
    photos_processed: Mapped[int] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(default=None)
    # Anzahl der Fotos, deren PhotoScore.suggested_status in diesem Lauf gesetzt wurde
    # (Duplikat-Verlierer und zu unscharfe Fotos). Bleibt bei einem fehlgeschlagenen Lauf auf
    # dem Default 0 - kein irreführender Teilstand.
    suggestions_found: Mapped[int] = mapped_column(default=0, server_default="0")
    # Fortschritts-Watchdog, analog ScanRun.last_progress_at oben.
    last_progress_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Abbruchwunsch, analog ScanRun.cancel_requested_at.
    cancel_requested_at: Mapped[datetime | None] = mapped_column(default=None)
    # Ausschuss-Gate: projektweit, ohne user_id-Bezug wie alle Run-Tabellen - nur Rating ist
    # personenbezogen. None = Gate noch nicht bestätigt. Gesetzt über POST
    # /confirm-ausschuss-gate oder automatisch von run_project_scoring, wenn
    # suggestions_found == 0.
    gate_confirmed_at: Mapped[datetime | None] = mapped_column(default=None)

    project: Mapped[Project] = relationship(back_populates="scoring_runs")


class PhotoScore(Base):
    """Automatisch berechnete Bewertungsgrundlage eines Fotos, 1:1 zu Photo.

    Nie eine Rating-Zeile und nie ein source-Feld an Rating: ein Vorschlag wird erst durch aktive
    Nutzerbestätigung über PUT /photos/{id}/rating zu einer echten Bewertung. `photo_id` ist
    Primary Key, weil es strukturell nie mehrere Zeilen pro Foto gibt.
    """

    __tablename__ = "photo_scores"

    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"), primary_key=True)
    sharpness: Mapped[float]
    exposure: Mapped[float]
    phash: Mapped[str | None] = mapped_column(default=None)
    # Selbstreferenzierender FK auf photos.id (nicht auf photo_scores.photo_id): zeigt auf das im
    # Duplikat-/Burst-Cluster behaltene FOTO, das nicht zwingend selbst schon eine PhotoScore-Zeile
    # braucht, um referenziert werden zu können.
    duplicate_of: Mapped[int | None] = mapped_column(ForeignKey("photos.id"), default=None)
    cluster_key: Mapped[str | None] = mapped_column(default=None)
    # Gesetzt wird praktisch nur REJECTED; Positivempfehlungen sind über dasselbe Enum ohne
    # erneute Migration möglich.
    #
    # GETEILTER WERTEVORRAT mit `Rating.status` - eine Kopplung ohne Fremdschlüsselbeziehung
    # Bewusst KEIN eigenes Enum für diese Spalte: Der Vorschlag ist derselbe
    # Sprachraum wie die Albumentscheidung, und zwei Vorräte liefen auseinander. Der Preis ist
    # eine Mitführung je Enum-Änderung: Der Wegfall von `favorite` konvertiert deshalb in
    # derselben Migration (f6a7b8c9d0e1) auch diese Spalte auf `NULL`, sonst wirft eine
    # Bestandszeile beim Lesen einen `LookupError` - eine 500 auf jeder Fotoliste, die das Foto
    # enthält.
    suggested_status: Mapped[RatingStatus | None] = mapped_column(
        SQLEnum(RatingStatus, native_enum=False, length=20), default=None
    )
    computed_at: Mapped[datetime]
    # Der Lauf-Merker der automatisch entschiedenen Duplikatgruppen: steht nur
    # an Verlierern eines identischen Sterns, den der SUCCESS-Commit desselben Laufs entschieden
    # hat. `photo_duplicate_decisions` bleibt allein Nutzerentscheidung - dieser Merker traegt
    # nicht die Autoritaet eines Klicks und ist jederzeit ueber `keep` zuruecknehmbar.
    #
    # NICHT Teil des Ueberlebens-Praedikats: Die Cloud-Kandidatenmenge darf nicht davon abhaengen,
    # ob ein Lauf erfolgreich war.
    auto_decided: Mapped[bool] = mapped_column(default=False, server_default="false")

    photo: Mapped[Photo] = relationship(back_populates="score", foreign_keys=[photo_id])


class PhotoCriterionScore(Base):
    """Ein normierter Kriterien-Wert für ein Foto - generische Tabelle statt weiterer fixer
    PhotoScore-Spalten, damit ein neues Kriterium nie eine Migration erzwingt, sondern nur einen
    neuen Eintrag in criteria.py::CRITERIA_REGISTRY. `criterion_key` ist ein freier String, kein
    Enum. `value` ist immer bereits auf [0, 1] normiert, "höher = besser", zum
    Berechnungszeitpunkt und nicht erst beim Lesen. UniqueConstraint(photo_id, criterion_key):
    ein erneuter Kriterien-Lauf überschreibt den bestehenden Wert, keine Historie."""

    __tablename__ = "photo_criterion_scores"
    __table_args__ = (
        UniqueConstraint("photo_id", "criterion_key", name="uq_criterion_score_photo_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"))
    criterion_key: Mapped[str]
    value: Mapped[float]
    source: Mapped[CriterionSource] = mapped_column(
        SQLEnum(CriterionSource, native_enum=False, length=20)
    )
    computed_at: Mapped[datetime]

    photo: Mapped[Photo] = relationship(back_populates="criterion_scores")


class ClassificationPhase(enum.StrEnum):
    """Die SECHS Teilschritte eines verketteten Klassifizierungslaufs, in genau dieser
    Reihenfolge, damit die Remote-Ergebnisse noch im selben Lauf in die Kategorieableitung
    einfließen.

    REMOTE_CATEGORIES laeuft nur bei `mode='cloud'`; LANDMARK nur bei angeforderter UND
    eingewilligter Cloud-Nutzung (also auch bei `mode='eye'` mit Einwilligung). CRITERIA und
    RANKING laufen immer. PERSONS laeuft immer lokal, aber nur, wenn mindestens eine Person eine
    Referenz des geladenen Modells hat und der Adapter baubar ist. EYE laeuft nur bei `mode='eye'`
    und steht deshalb VOR CRITERIA: Rangfolge, Events und Auswahlvorschlag desselben Laufs lesen
    schon den wirksamen Vektor. Getragen von CriterionScoringRun.phase, dort NULL, sobald der
    Lauf beendet ist.

    RANKING (Kategorieableitung, rank_photos je Partition, Schreiben der PhotoRanking-Zeilen)
    gehört fachlich zur Kriterien-Phase, läuft aber NACH der Landmark-Phase und trägt deshalb
    einen eigenen Wert: die Abfolge bleibt monoton, `phase` springt nie zurück und behauptet nie
    Cloud-Aufrufe, die nicht mehr stattfinden.

    Der Wertebereich ist eine Zeichenkette in einer VARCHAR(20)-Spalte OHNE DB-seitige
    Prüfeinschränkung (SQLEnum(..., native_enum=False), create_constraint aus) - ein weiterer Wert
    braucht deshalb keine Migration."""

    REMOTE_CATEGORIES = "remote_categories"
    EYE = "eye"
    CRITERIA = "criteria"
    LANDMARK = "landmark"
    RANKING = "ranking"
    PERSONS = "persons"


class ClassificationMode(enum.StrEnum):
    """Der Weg, den der Nutzer fuer EINEN Klassifizierungslauf waehlt.

    Die drei Werte sind fachlich gleichrangig und werden nie stillschweigend auf einen anderen
    abgebildet: ein fehlender oder unbekannter Wert ist ein `422`, kein Rueckfall. Getragen von
    CriterionScoringRun.mode, dort NULL fuer Altzeilen, die keinem Weg
    nachtraeglich zugeschlagen werden."""

    CLOUD = "cloud"
    EYE = "eye"
    LOCAL = "local"


class CriterionScoringRun(Base):
    """Ein Lauf des Kriterien-/Rangfolgen-Jobs, analog ScoringRun/ScanRun. `scoring_run_id`
    bindet den Lauf explizit an den ScoringRun, dessen Ausschuss-Ergebnis (insb. cluster_key) er
    voraussetzt - Grundlage für den 409-Staleness-Guard bei einem zwischenzeitlichen
    Re-Scan/Re-Scoring.

    photos_total/photos_processed liefern granularen Live-Fortschritt, periodisch
    zwischen-committet (worker/criterion_scoring.py::run_criterion_scoring). Kein Top-N-Parameter und kein
    suggestions_found: N ist beim Scoren nicht bekannt und wird erst beim Lesen angewendet - der
    Job berechnet immer den vollen Rangfolge-Pool je Partition."""

    __tablename__ = "criterion_scoring_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    scoring_run_id: Mapped[int] = mapped_column(ForeignKey("scoring_runs.id"))
    status: Mapped[ScanStatus] = mapped_column(SQLEnum(ScanStatus, native_enum=False, length=20))
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(default=None)
    photos_total: Mapped[int] = mapped_column(default=0)
    photos_processed: Mapped[int] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(default=None)
    # Fortschritts-Watchdog, analog ScanRun.last_progress_at oben.
    last_progress_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Abbruchwunsch, analog ScanRun.cancel_requested_at.
    cancel_requested_at: Mapped[datetime | None] = mapped_column(default=None)
    # Diese Zeile ist der Run-Datensatz des GESAMTEN Klassifizierungslaufs, nicht nur seiner
    # Kriterien-Phase: angelegt von worker/classification.py, bevor die erste Phase startet,
    # nie von run_criterion_scoring selbst. Sonst zeigte `last_criterion_scoring_run` während der
    # Remote-Phase noch auf den Lauf DAVOR.
    #
    # `phase`: der gerade laufende Teilschritt; NULL heißt "läuft nicht mehr" (beendet, oder
    # Altzeile). KEIN eigener Enum-Wert "done" - der Abschluss steht in `status`, ein zweiter Ort
    # dafür liefe auseinander.
    phase: Mapped[ClassificationPhase | None] = mapped_column(
        SQLEnum(ClassificationPhase, native_enum=False, length=20), default=None
    )
    # Der Beginn GENAU DES Teilschritts, den `phase` daneben nennt - die Messgrundlage der
    # Restdauer. NICHT aus `started_at`/`last_progress_at` ableitbar:
    # `started_at` ist der Beginn des GESAMTEN Laufs, und `last_progress_at` wird in der
    # Folgephase weitergeschrieben.
    #
    # Die beiden Spalten werden AUSSCHLIESSLICH GEMEINSAM gesetzt, über worker/_runs.py::set_phase.
    # `NULL` heißt hier "kein laufender Teilschritt" (beendet, abgebrochen, oder Altzeile), nie
    # "gerade begonnen"; mit `phase = NULL` fällt auch dieser Wert auf `NULL` zurück. Bricht die
    # Bindung, rechnet die Restdauer den Beginn des VORIGEN Teilschritts gegen den Fortschritt des
    # aktuellen und ist zu groß - ohne Fehler und ohne roten Verhaltenstest. Festgehalten wird sie
    # von einem Quelltext-Wächter (tests/test_models.py) und dem Nachsatz
    # `assert_phase_binding` (tests/phase_binding.py).
    phase_started_at: Mapped[datetime | None] = mapped_column(default=None)
    # Der Weg, den der Nutzer fuer DIESEN Lauf gewaehlt hat.
    # Eingefroren beim Einreihen, damit ein spaeterer Blick auf den Lauf nicht die heute
    # eingestellte Wahl liest. `NULL` heisst "Altzeile aus der Zeit vor der Laufwahl" - ein
    # solcher Lauf wird NIE nachtraeglich einem Weg zugeschlagen.
    mode: Mapped[ClassificationMode | None] = mapped_column(
        SQLEnum(ClassificationMode, native_enum=False, length=20), default=None
    )
    # Die Quelle der ZAEHLENDEN Albumstufe dieses Laufs: `cloud` liest
    # `photo_album_suitability.level`, `eye` liest `photo_eye_results.album_level`. Eingefroren
    # beim Laufstart aus `Project.category_method`; Rangwerte, Neuberechnung, Entwurfsanzeige und
    # Feedback-Ereignisse lesen sie von HIER, nie von der heutigen Projekteinstellung - sonst
    # wechselte ein Umschalten ohne neuen Lauf still die Grundlage des bestehenden Entwurfs.
    # Altzeilen tragen `cloud`. Einzige Schreibstelle: `worker.start_criterion_scoring_run`.
    album_level_source: Mapped[CategoryMethod] = mapped_column(
        SQLEnum(
            CategoryMethod,
            native_enum=False,
            length=20,
            values_callable=lambda members: [member.value for member in members],
        ),
        default=CategoryMethod.CLOUD,
        server_default="cloud",
    )
    # War die Cloud-Nutzung für DIESEN Lauf angefordert (Checkbox am Auslöser)? Macht
    # nachträglich erkennbar, ob das Ergebnis überhaupt Cloud-Anreicherung enthalten kann. Sagt
    # NICHT, ob tatsächlich Cloud-Aufrufe stattgefunden haben - das Gate ist die Konjunktion mit
    # Project.cloud_vision_detection_enabled.
    cloud_requested: Mapped[bool] = mapped_column(default=False)
    # Menschenlesbare Zusammenfassung der Cloud-Probleme dieses Laufs, NULL = keine. Laufebene,
    # nicht Foto-Ebene: die Einzelfehler bleiben pro Foto in photo_cloud_vision_errors abrufbar.
    # Gesetzt zu werden heißt NICHT, dass der Lauf fehlgeschlagen ist - der lokale
    # Bewertungsanteil läuft trotzdem vollständig durch, der Lauf endet mit SUCCESS, das Ergebnis
    # ist nur nicht (vollständig) angereichert.
    cloud_error_message: Mapped[str | None] = mapped_column(default=None)

    # Die IST-Kosten-Buchführung des Landmark-Anteils dieses Laufs. Präfix `landmark_`, weil
    # diese Tabelle den GESAMTEN Klassifizierungslauf trägt und die Kriterien-Phase nichts kostet.
    #
    # Alle vier Spalten sind NULLABLE mit Python-seitigem Default `0`, dasselbe Idiom wie
    # `ScanRun.total_files`: `NULL` heißt "nicht erfasst" (Altzeile), `0` heißt "erfasst, es sind
    # keine Kosten angefallen". Überall mit `is None` statt truthy zu prüfen. Auf dieser
    # Unterscheidung beruht Befund (a) des Unvollständigkeits-Hinweises der Statistikseite.
    #
    # `landmark_api_calls` zählt jeden STATTGEFUNDENEN Aufruf, auch wenn dessen `usage`-Block
    # fehlte (der Tokenbeitrag ist dann 0). Ein Betrag von exakt 0 bei abgesetzten Aufrufen ist
    # deshalb Befund (b): eine Erfassungslücke.
    #
    # `landmark_cost_usd` ist der beim Laufende EINGEFRORENE Betrag - eine spätere Preisänderung
    # verändert keinen historischen Betrag. `None` trotz erfasster Tokens heißt: das Modell war in
    # `pricing.py::MODEL_PRICING` nicht hinterlegt. `float`, nicht `Numeric`; gerundet wird erst
    # bei der Ausgabe. Tokens und Aufrufzahl werden OHNE eigenen Anzeigepfad mitgespeichert - ohne
    # sie ist ein historischer Betrag nach einer Preiskorrektur nicht mehr nachrechenbar, und der
    # Verbrauch existiert nur im Moment der API-Antwort.
    landmark_api_calls: Mapped[int | None] = mapped_column(default=0)
    landmark_input_tokens: Mapped[int | None] = mapped_column(default=0)
    landmark_output_tokens: Mapped[int | None] = mapped_column(default=0)
    landmark_cost_usd: Mapped[float | None] = mapped_column(default=0)

    # Die Modell-ID der Landmark-Phase dieses Laufs - die PREISGRUNDLAGE des eingefrorenen
    # `landmark_cost_usd` daneben. Der Provider allein sagt nicht, womit ein Lauf gerechnet hat.
    #
    # Nullable mit Default `None` - `NULL` heißt "nicht erfasst" (Altzeile), NICHT "kein Modell";
    # dasselbe Idiom wie bei den vier Kostenspalten oben. Geschrieben an derselben Stelle und mit
    # demselben Commit wie der eingefrorene Betrag, aus demselben lokalen Wert.
    #
    # An der LAUF-Zeile, nie an den `provider`-Spalten der Foto-Zeilen: eine Foto-Zeile entsteht
    # nur bei einem Treffer, ein Lauf ohne Erkennung hinterließe dort keine Spur des Modells.
    # Ohne Lesepfad in der Oberfläche - Adressat ist der Betreiber, nicht der Anwender.
    landmark_model: Mapped[str | None] = mapped_column(default=None)

    # Die LIVE-Zähler der Landmark-Phase - je asyncio.gather-Block fortgeschrieben und
    # committet, gemeinsam mit `last_progress_at`.
    #
    # STRIKT GETRENNT von den vier Kosten-Buchführungsspalten oben: `landmark_api_calls` wird
    # EINMAL am Phasenende zusammen mit dem eingefrorenen Betrag geschrieben und nie laufend
    # hochgezählt - sonst erfüllte jeder laufende Cloud-Lauf die Bedingung von Befund (b) und
    # färbte die Kostenseite mitten im Betrieb mit einem Fehlalarm ein.
    #
    # Nullable mit Default `None`, dasselbe Idiom: `NULL` heißt "Phase nicht betreten" (oder
    # Altzeile), `0` heißt "betreten, nichts passiert". Gesetzt werden sie auf `0` beim BETRETEN
    # der Phase, nicht bei der Zeilenanlage.
    #
    # `landmark_photos_total` ist zugleich der MARKER, ob es diesen Teilschritt in diesem Lauf
    # überhaupt gab - die API leitet daraus ab, ob ein `cloud_phases`-Eintrag entsteht.
    # `landmark_photos_processed` zählt ABGESETZTE Aufrufe (Erfolge UND Fehlschläge), nicht
    # verwertete Antworten. Für Läufe ab der zugehörigen Migration gilt die per Test
    # festgeschriebene Invariante `landmark_photos_processed == landmark_api_calls +
    # landmark_failed_calls`.
    landmark_photos_total: Mapped[int | None] = mapped_column(default=None)
    landmark_photos_processed: Mapped[int | None] = mapped_column(default=None)
    landmark_failed_calls: Mapped[int | None] = mapped_column(default=None)

    # Die LIVE-Zaehler der Phase `persons`, je Block fortgeschrieben und committet, gemeinsam mit
    # `last_progress_at`. `NULL` heisst "die Phase lief nicht" (keine Referenz des aktuellen
    # Modells, Adapter nicht baubar, oder Altzeile) - nie "null Fotos". Gesetzt werden sie beim
    # BETRETEN der Phase; die Oberflaeche blendet den Teilschritt eines beendeten Laufs mit
    # `NULL` aus.
    persons_photos_total: Mapped[int | None] = mapped_column(default=None)
    persons_photos_processed: Mapped[int | None] = mapped_column(default=None)
    # Die LIVE-Zaehler der Phase `eye`, dasselbe Idiom wie `persons_*`: `NULL` heisst
    # "die Phase lief nicht" - gesetzt beim BETRETEN. `processed` zaehlt Fotos mit geschriebener
    # Schattenzeile; ein unlesbares Bild bleibt darunter, ein Transportfehler bricht die Phase ab.
    eye_photos_total: Mapped[int | None] = mapped_column(default=None)
    eye_photos_processed: Mapped[int | None] = mapped_column(default=None)

    # Die Kostenschätzung, mit der GENAU DIESER Lauf gestartet wurde - serverseitig im
    # Auslöse-Endpunkt berechnet und als Job-Argument durchgereicht. Festgehalten, weil die
    # Schätzung über den noch OFFENEN Kandidatenbestand rechnet: unmittelbar nach dem Lauf
    # schätzt derselbe Endpunkt nahe null.
    #
    # Ein BELEG, nie eine Eingabe: der Wert darf in keine spätere Rechnung, kein Budget-Gate und
    # keine Ableitung der Ist-Kosten eingehen - sonst würde eine Momentaufnahme autoritativ. Bei
    # `use_cloud=false` steht hier `NULL`, nicht `0.0`: ein Lauf ohne Cloud hat keine
    # Kostenschätzung, und `0.0` wäre eine Aussage, die niemand getroffen hat.
    estimated_cost_usd: Mapped[float | None] = mapped_column(default=None)

    # Der Remote-Lauf, der zu DIESEM Klassifizierungslauf gehört - gesetzt von
    # run_classification, BEVOR Phase 1 startet (die Oberfläche braucht den Anker schon während
    # der Remote-Phase). `NULL` = dieser Lauf hatte keine Remote-Phase, oder Altzeile.
    #
    # Nie über die Heuristik "die jüngste Remote-Zeile des Projekts" auflösen: ein Lauf ohne
    # Cloud-Phase erbte damit die Zahlen des Laufs davor und zeigte fremde Kosten als seine
    # eigenen.
    #
    # Die Löschreihenfolge in project_deletion.py muss criterion_scoring_runs VOR
    # remote_category_classification_runs halten; ein Test hält das fest.
    remote_category_classification_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("remote_category_classification_runs.id"), default=None
    )

    # Mit WELCHER Fassung der Qualitätsgewichte dieser Lauf gerechnet hat. `NULL`
    # heißt "Startwerte oder Altzeile" - es gibt keine Fassung, die die Startwerte enthielte, und
    # deshalb keinen Wert, auf den eine Altzeile zeigen könnte.
    #
    # Gelesen und geschrieben wird EINMAL JE LAUF, vor der Partitionsschleife: Ohne diese Zeile
    # wäre ein vergangener Rang-Score nicht mehr nachrechenbar, sobald jemand die Gewichte
    # angepasst hat.
    quality_weight_set_id: Mapped[int | None] = mapped_column(
        ForeignKey("quality_weight_sets.id"), default=None
    )

    project: Mapped[Project] = relationship(back_populates="criterion_scoring_runs")
    # PhotoRanking hängt an ZWEI Elternteilen. Ohne diese Kaskade bleiben beim Löschen eines
    # Kuratierungslaufs verwaiste photo_rankings-Zeilen zurück.
    rankings: Mapped[list[PhotoRanking]] = relationship(cascade="all, delete-orphan")
    # Das Event ist der DRITTE Elternteil von PhotoRanking (`photo_rankings.event_id`).
    # SQLAlchemy leitet die Löschreihenfolge von Tabellen aus RELATIONSHIPS ab, nicht aus
    # Fremdschlüsseln: ohne diese Kaskade löscht der Flush `events` nach `criterion_scoring_runs`
    # und läuft unter durchgesetztem `PRAGMA foreign_keys=ON` in eine Fremdschlüsselverletzung,
    # statt die Event-Zeilen mitzunehmen.
    events: Mapped[list[Event]] = relationship(cascade="all, delete-orphan")


class Event(Base):
    """Ein Abschnitt der Reise: eine zusammenhängende Folge von Kandidatenfotos EINES
    CriterionScoringRun, mit Anfang, Ende, Ort und ggf. Namen.

    Die Events eines Laufs sind chronologisch geordnet und überschneidungsfrei; `position` läuft
    lückenlos von 1 bis n. Träger ist der LAUF, nicht das Projekt - ein Projekt hat mehrere
    Lauf-Artefakte nebeneinander.

    Persistiert und nicht abgeleitet, weil Nummer und Zeitspanne Bestandteil des NAMENS sind und
    deshalb unabhängig davon feststehen müssen, welche Fotos eine Antwort gerade enthält. Ein
    Event ist ein Lauf-Artefakt wie PhotoRanking, kein reiner Funktionswert über `photos`; der
    Ortswert eines einzelnen Fotos bleibt weiterhin unpersistiert.

    FELDKOMBINATION (geprüfte Invariante, events.py::_place_of ist die einzige Schreibstelle):
    `place_kind='landmark'` ⇒ `landmark_name` gesetzt; `'coordinate'` ⇒ beide Koordinaten gesetzt;
    `'multiple'` ⇒ beide Koordinaten NULL - den einen Ort, den sie vertreten müssten, gibt es
    gerade nicht. `place_kind IS NULL` heißt "kein Ortsbezug".

    Die Koordinaten stehen GERUNDET (zwei Nachkommastellen, rund 1,1 km), nie in voller Präzision
    "für später", und entstehen ausschließlich aus GEMESSENEN Koordinaten - ein übernommener Ort
    speist sie nie.

    `landmark_name` ist freier, extern erzeugter LLM-Text und kommt ausschließlich über
    `event_inputs.py::_landmark_names` (also durch `sanitize_landmark_name`) hierher - kein direkter
    Zugriff auf `PhotoLandmarkDetection.name` an der Schreibstelle, kein Abschneiden. Beim Rendern
    gilt dieselbe Auflage wie für `FineLabel.raw_label`: ausschließlich als regulärer
    React-Textknoten."""

    __tablename__ = "events"
    __table_args__ = (
        UniqueConstraint("criterion_scoring_run_id", "position", name="uq_event_run_position"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    criterion_scoring_run_id: Mapped[int] = mapped_column(ForeignKey("criterion_scoring_runs.id"))
    # 1-basiert, chronologisch je Lauf.
    position: Mapped[int]
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime]
    landmark_name: Mapped[str | None] = mapped_column(default=None)
    # "landmark" | "coordinate" | "multiple" (events.py::PLACE_KINDS). Freier String ohne Enum wie
    # `criterion_key`: der Lesepfad prüft die Mitgliedschaft und liefert bei einem unbekannten Wert
    # "kein Ortsbezug" statt einer 500.
    place_kind: Mapped[str | None] = mapped_column(default=None)
    place_lat: Mapped[float | None] = mapped_column(default=None)
    place_lon: Mapped[float | None] = mapped_column(default=None)
    # Der aus der Ortsauskunft abgeleitete Name DIESES Events in DIESEM Lauf - "Split" oder
    # "Berlin, Kreuzberg". `NULL` heißt "kein aufgelöster Ortsname"; das Event heißt dann nach
    # Nummer und Zeitspanne.
    #
    # LAUF-ARTEFAKT, kein Ortswissen: Ob ein Event "Berlin" oder "Berlin, Kreuzberg" heißt, hängt
    # davon ab, was sonst im selben Lauf liegt - das ist keine Eigenschaft des Ortes. Die Auskunft
    # darüber, was an einer Zelle liegt, steht in `place_lookups` und ist lauf-unabhängig; beide
    # dürfen nicht zu einem werden. Ein neuer Lauf schreibt seine Events ohnehin
    # neu, damit entstehen die Namen neu.
    #
    # Freier, extern erzeugter Text wie `landmark_name` und mit derselben Auflage: er kommt
    # ausschließlich über `places.sanitize_place_name` hierher (verworfen, nie abgeschnitten), und
    # beim Rendern ausschließlich als regulärer React-Textknoten.
    place_name: Mapped[str | None] = mapped_column(default=None)

    # Die Rangzeilen DIESES Events - die zweite Kante derselben Kaskade wie
    # CriterionScoringRun.rankings. Ohne sie bliebe `session.delete(event)` an den
    # photo_rankings-Zeilen hängen (und der Flush liefe mit gesetztem Pragma in eine
    # Fremdschlüsselverletzung).
    rankings: Mapped[list[PhotoRanking]] = relationship(cascade="all, delete-orphan")


class PhotoRanking(Base):
    """Der volle, sortierte Kandidatenpool einer Partition (`event_id`) für einen
    CriterionScoringRun - NICHT nur die ausgewählten. Welche Fotos der Auswahlvorschlag zeigt,
    steht in `selection_position` und ist ein persistiertes Artefakt DIESES Laufs, kein
    Leseparameter; kein Server-Code "rückt" je aktiv nach. `rank_position` ist 1-basiert
    innerhalb der Partition.

    EIN FOTO STEHT PRO LAUF IN GENAU EINER ZEILE. Daher der Unique-Constraint über
    `(run, photo)`. Die Partition ist allein das Event; eine Kategorie-Ebene gibt es nicht, und
    ein Motiv bildet ausdrücklich keine: die Motivstärken eines Fotos sind
    acht Zahlen, keine Zugehörigkeit, und keine Schwelle macht daraus eine.

    `rank_position` ist innerhalb einer Partition monoton in `rank_score` (Tie-Break: niedrigere
    `photo_id`) - es gibt keinen zweiten, gedämpften Sortierschlüssel mehr. Gezählt wird dabei
    ausschließlich über die BEWERTETE Teilmenge: `rank_position` bleibt dort lückenlos ab 1, die
    Zeilen ohne Modellbewertung stehen mit `NULL` daneben."""

    __tablename__ = "photo_rankings"
    __table_args__ = (
        UniqueConstraint(
            "criterion_scoring_run_id",
            "photo_id",
            name="uq_photo_ranking_run_photo",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    criterion_scoring_run_id: Mapped[int] = mapped_column(ForeignKey("criterion_scoring_runs.id"))
    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"))
    # ECHTER Fremdschlüssel und NOT NULL: die Löschzusage prüft Erreichbarkeit über die Kanten in
    # `Base.metadata`, eine bloß logische Spalte fiele still heraus. Nullbarkeit ist keine
    # Testfrage, sondern eine fachliche Festlegung - die Migration entwertet die Altläufe, damit
    # "jedes Kandidatenfoto gehört zu genau einem Event" ausnahmslos gilt und weder Lesepfad noch
    # Spec einen Ausnahmezweig für einen Zustand tragen, den die Anwendung selbst nie erzeugt.
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"))
    # NULLABLE und `NULL` heisst GENAU EINES: "kein Qualitätswert, weil keine Modellbewertung" -
    # projektweit ohne Cloud-Freigabe, je Foto bei einem fehlgeschlagenen Aufruf. Es gibt keinen
    # Rückfall auf einen lokal gebildeten Wert; ein solches Foto behält
    # seine `event_id`, bleibt im einsehbaren Vorrat und erscheint nicht im Entwurf.
    rank_score: Mapped[float | None] = mapped_column(default=None)
    rank_position: Mapped[int | None] = mapped_column(default=None)
    # Der 1-basierte Platz dieses Fotos im Auswahlvorschlag INNERHALB SEINES EVENTS, in der
    # Reihenfolge, in der das Verfahren die Plätze vergeben hat. `NULL` heißt "gehört nicht zum
    # Vorschlag" - der Regelfall, und der Zustand jeder Rangzeile aus der Zeit vor dieser Spalte.
    #
    # LAUF-GLOBAL und ausdrücklich ohne Nutzerbezug: `user_id` fließt in keine Abfrage und in
    # keine Schreibanweisung des Neuaufbaus, es gibt keine je Nutzer verschiedene Position. Wäre
    # der Wert nutzerbezogen, fiele die Antwort unter dieselbe Cache-Schlüssel-Auflage wie
    # `PhotoOut.suggestion` (siehe `api/photos/_conversion.py::to_photo_out`).
    #
    # GESCHRIEBEN wird die Spalte an genau einer Stelle (`photosort.worker`); ein struktureller Wächter
    # in tests/test_models.py hält das fest. Eine zweite Vergaberegel daneben sähe im Ergebnis
    # genauso aus und röte keinen Verhaltenstest.
    selection_position: Mapped[int | None] = mapped_column(default=None)


class PhotoLandmarkDetection(Base):
    """Der vom Vision-LLM identifizierte Sehenswürdigkeit-Name, 1:1 zu Photo, analog PhotoScore.

    `photo_id` ist Primary Key, weil dies eine optionale Detail-Zeile pro Foto ist, kein
    Mehrfach-Kriterien-Fact. Nur angelegt, wenn tatsächlich ein Name identifiziert wurde - kein
    Platzhalter-"unbekannt". `confidence` dupliziert den zugehörigen
    PhotoCriterionScore(criterion_key="landmark").value und hält diese Tabelle für eine Abfrage
    ohne Join selbsttragend; beide Werte stammen atomar aus derselben API-Antwort.

    `provider` hält fest, welcher Cloud-Provider diese Zeile erzeugt hat - sonst wäre die Herkunft
    bereits gescorter Fotos nach einem Umschalten von Settings.landmark_provider unklar. Atomar im
    selben Upsert wie name/confidence gesetzt (worker/_criterion/landmark.py). Der Default
    "anthropic" deckt Zeilen aus der Zeit vor dieser Spalte ab; photosort.worker setzt den Wert im
    produktiven Pfad immer explizit."""

    __tablename__ = "photo_landmark_detections"

    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"), primary_key=True)
    name: Mapped[str]
    confidence: Mapped[float]
    computed_at: Mapped[datetime]
    provider: Mapped[str] = mapped_column(default="anthropic")
    # Der auf das projektweite Register aufgeloeste Name, gefuellt in der
    # Cloud-Phase und nur oberhalb von `landmark.LANDMARK_CONFIDENCE_THRESHOLD`: Ein unsicherer und
    # wahrscheinlich falscher Name soll nicht die Anzeigeform eines Registereintrags besetzen, dem
    # sich spaeter der richtige anschliesst.
    #
    # Eine gewoehnliche Textspalte, KEIN Fremdschluessel auf `landmark_names` - die Lesestelle
    # braucht den Namen, nicht den Eintrag, und ein Join im Gruppierungspfad waere keine Hilfe.
    # `NULL` heisst "nicht kanonisiert"; eine solche Zeile verhaelt sich exakt wie vor dem Register
    # und faellt auf ihren Rohnamen zurueck. Fruehere Erkennungslaeufe werden nicht nachgezogen.
    canonical_name: Mapped[str | None] = mapped_column(default=None)

    photo: Mapped[Photo] = relationship(back_populates="landmark_detection")


class FineLabel(Base):
    """Kanonische Registry der frei formulierten Feinlabels.

    Die Einträge bilden keine Kategorien (das tut das feste Set in categories.py), sondern dienen
    der Feinlabel-Häufigkeitsauswertung (`GET /projects/{id}/fine-labels`) - dort macht die
    Kanonisierung über Embeddings sie erst belastbar ("Hund"/"Hunde"/"dog" als ein Eintrag).

    PROJEKTÜBERGREIFEND, kein project_id-Bezug: reine Vokabular-Einträge ("hund" ist kein
    personenbezogenes Datum), keine Fotoinhalte. Die HÄUFIGKEITSABFRAGE ist deshalb zwingend über
    `photo_fine_labels -> photos.project_id` zu skopieren: ein globales SELECT auf diese Tabelle
    würde Label-Häufigkeiten ANDERER Projekte ausliefern.

    `canonical_key` ist ein URL-/Key-sicherer Slug (remote_classification.py::slugify),
    `display_name` der zuerst gesehene Roh-Label-Text in Originalschreibweise (reine Anzeigehilfe,
    keine kuratierte Übersetzung). `embedding` ist der 384-dimensionale Text-Embedding-Vektor
    (label_embedding.py) als JSON-Liste von float.
    """

    __tablename__ = "fine_labels"

    id: Mapped[int] = mapped_column(primary_key=True)
    canonical_key: Mapped[str] = mapped_column(unique=True)
    display_name: Mapped[str]
    embedding: Mapped[list[float]] = mapped_column(SQLJSON)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    photo_fine_labels: Mapped[list[PhotoFineLabel]] = relationship(back_populates="fine_label")


class PhotoFineLabel(Base):
    """Ein vom Vision-LLM frei formuliertes, auf einen kanonischen Eintrag aufgelöstes Feinlabel
    - 1:N zu Photo, 0 bis MAX_FINE_LABELS_PER_PHOTO Zeilen pro Foto. 0 Zeilen sind ausdrücklich
    zulässig: der Prompt erzwingt kein Feinlabel, die Pflichtaussage je Foto ist der
    Motivstärkevektor (PhotoMotifAssessment/PhotoMotifStrength), nicht das Label.

    `raw_label` ist der - bereits zeichensanierte (cloud_vision.py::sanitize_label_text) - vom
    Vision-LLM gelieferte Text, als Audit-/Debug-Spur, welche Formulierung auf welchen
    canonical_key gemappt wurde.

    UniqueConstraint(photo_id, fine_label_id): verhindert zwei Zeilen für dasselbe
    Foto x kanonisches-Label-Paar (relevant, falls beide Feinlabels eines Fotos auf denselben
    canonical_key clustern - dann wird nur eine Zeile geschrieben, siehe
    worker/remote_categories.py::run_remote_category_classification)."""

    __tablename__ = "photo_fine_labels"
    __table_args__ = (
        UniqueConstraint("photo_id", "fine_label_id", name="uq_fine_label_photo_label"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"))
    fine_label_id: Mapped[int] = mapped_column(ForeignKey("fine_labels.id"))
    raw_label: Mapped[str]
    provider: Mapped[str]
    computed_at: Mapped[datetime]

    photo: Mapped[Photo] = relationship(back_populates="fine_labels")
    fine_label: Mapped[FineLabel] = relationship(back_populates="photo_fine_labels")


class RemoteCategoryClassificationRun(Base):
    """Ein Lauf des Remote-Kategorie-Klassifizierungs-Jobs - Run-Tracking analog
    CriterionScoringRun/ScoringRun/ScanRun, aber OHNE scoring_run_id-FK: dieser Job schreibt
    ausschließlich in photo_motif_assessments/photo_motif_strengths/photo_fine_labels/fine_labels,
    berührt weder cluster_key noch PhotoRanking direkt - kein 409-Staleness-Guard, kein
    Ausschuss-Gate-Erfordernis."""

    __tablename__ = "remote_category_classification_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    status: Mapped[ScanStatus] = mapped_column(SQLEnum(ScanStatus, native_enum=False, length=20))
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(default=None)
    photos_total: Mapped[int] = mapped_column(default=0)
    photos_processed: Mapped[int] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(default=None)
    # Fortschritts-Watchdog, analog ScanRun.last_progress_at.
    last_progress_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Abbruchwunsch, analog ScanRun.cancel_requested_at. Die API setzt ihn zusammen mit dem des
    # zugehoerigen Klassifizierungslaufs.
    cancel_requested_at: Mapped[datetime | None] = mapped_column(default=None)

    # Die IST-Kosten-Buchführung des Remote-Kategorie-Anteils dieses Laufs. Kein Präfix - dieser
    # Lauf hat genau einen Zweck. Nullable-Semantik, Zählweise von `api_calls` und das Einfrieren
    # von `cost_usd` gelten wortgleich wie bei den vier `landmark_*`-Kostenspalten an
    # CriterionScoringRun.
    api_calls: Mapped[int | None] = mapped_column(default=0)
    input_tokens: Mapped[int | None] = mapped_column(default=0)
    output_tokens: Mapped[int | None] = mapped_column(default=0)
    cost_usd: Mapped[float | None] = mapped_column(default=0)

    # Die Modell-ID dieses Laufs, Gegenstück zu `CriterionScoringRun.landmark_model` -
    # Nullable-Semantik ("NULL = nicht erfasst") und Schreibzeitpunkt wortgleich dort.
    model: Mapped[str | None] = mapped_column(default=None)

    # Der LIVE-Zähler der fehlgeschlagenen Einzelaufrufe dieser Phase - Gegenstück zu
    # `CriterionScoringRun.landmark_failed_calls`, Nullable-Semantik wortgleich dort. Geschrieben
    # am Block-Commit-Punkt (`photos_processed`/`last_progress_at`), NICHT im `finally`: die Zahl
    # muss WÄHREND des Laufs stimmen.
    failed_calls: Mapped[int | None] = mapped_column(default=None)

    project: Mapped[Project] = relationship(back_populates="remote_category_classification_runs")


class CloudVisionPhase(enum.StrEnum):
    """Die beiden unabhängigen Cloud-Vision-Läufe, aus denen pro Foto einer von sechs Zuständen
    abgeleitet wird."""

    LANDMARK = "landmark"
    REMOTE_CATEGORY = "remote_category"


class PhotoCloudVisionError(Base):
    """Der letzte bekannte Fehlschlag eines Cloud-Vision-Laufs für ein Foto - bewusst KEIN
    Verlauf: ein erneuter Fehlschlag überschreibt (Upsert, worker/_runs.py::record_cloud_vision_error)
    die bestehende Zeile, ein erfolgreicher Retry LÖSCHT sie
    (worker/_runs.py::clear_cloud_vision_error). Composite PK (photo_id, phase) statt eines separaten
    id+UniqueConstraint-Paars: es gibt strukturell höchstens eine sinnvolle "letzter
    Fehlschlag"-Zeile je Foto x CloudVisionPhase.

    `error_type`/`error_message` sind identischer Inhalt wie der WARNING-Log-Eintrag
    (`type(exc).__name__`, `str(exc)`) - an der jeweiligen Call-Site im Worker EINMAL berechnet,
    an beide Senken (Logger, hier) weitergereicht, keine zweite Auswertung. `error_message` wird
    beim Schreiben auf worker/_runs.py::_MAX_PERSISTED_CLOUD_VISION_ERROR_MESSAGE_LENGTH (500 Zeichen)
    gekappt - defensiver Schutz gegen eine entartete Fehlermeldung. Die eigentliche Absicherung
    ist und bleibt die Sanitisierung von `str(exc)` (keine Secrets, keine Rohdaten); die Kappung
    ist nur eine Storage-/Degenerationsgrenze.

    `attempted_at`: Zeitpunkt des letzten Fehlschlags - bewusst keine weiteren Metadaten, kein
    HTTP-Statuscode und kein Provider-Feld."""

    __tablename__ = "photo_cloud_vision_errors"

    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"), primary_key=True)
    phase: Mapped[CloudVisionPhase] = mapped_column(
        SQLEnum(CloudVisionPhase, native_enum=False, length=20), primary_key=True
    )
    error_type: Mapped[str]
    error_message: Mapped[str]
    attempted_at: Mapped[datetime]

    photo: Mapped[Photo] = relationship(back_populates="cloud_vision_errors")


class MotifAssessmentSource(enum.StrEnum):
    """Welche Grundlage die Motivstaerken eines Fotos beurteilt hat.

    Die drei treten NIE gegeneinander an und werden nie gemischt: es gibt je Foto hoechstens EINE
    Kopfzeile mit EINEM Vektor. Welche Grundlage ihn bestimmt, entscheidet die Rangfolge
    `local < eye < cloud` - sie steht in `motif_strengths.py::upsert_assessment` und nirgends
    sonst. Eye verdraengt damit eine lokale Aussage, aber nie eine Cloud-Aussage; die
    verdraengte lokale wandert vorher in `photo_local_motif_snapshots`.

    `provider` ist `NULL` sowohl bei `local` als auch bei `eye` - Eye ist kein Cloud-Anbieter, ein
    Anbieterwert behauptete einen Kontakt, der nicht stattfand. Die
    Modellrevision steht in `photo_eye_results`."""

    CLOUD = "cloud"
    EYE = "eye"
    LOCAL = "local"


class PhotoMotifAssessment(Base):
    """Die Kopfzeile des Motiv-Staerkevektors eines Fotos - 1:1 zu Photo, `photo_id` ist Primary
    Key: strukturell nie mehrere Zeilen pro Foto.

    Die ABWESENHEIT dieser Zeile ist der Zustand "noch nicht klassifiziert" und damit
    unterscheidbar von "nichts erkannt" (Vektor vorhanden, alle acht Staerken niedrig). Die
    Oberflaeche zeigt dafuer einen Satz statt acht Nullzeilen.

    `provider` ist `NULL` bei einer lokalen Grundlage und traegt bei `cloud` den Anbieter, dessen
    Aussage im Vektor steht."""

    __tablename__ = "photo_motif_assessments"

    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"), primary_key=True)
    source: Mapped[MotifAssessmentSource] = mapped_column(
        SQLEnum(MotifAssessmentSource, native_enum=False, length=20)
    )
    # NOT NULL und BEWUSST OHNE jeden Default, weder Python- noch server-seitig: ein Schreibpfad,
    # der die Spalte vergisst, soll LAUT an der NOT-NULL-Bedingung scheitern statt still ein Foto
    # aus JEDER Motivauswahl zu nehmen. Der Ausschluss ist von Hand nicht korrigierbar - der
    # Rueckweg ist allein ein erneuter, kostenpflichtiger Klassifizierungslauf.
    excluded_document: Mapped[bool]
    provider: Mapped[str | None] = mapped_column(default=None)
    computed_at: Mapped[datetime]

    photo: Mapped[Photo] = relationship(back_populates="motif_assessment")
    strengths: Mapped[list[PhotoMotifStrength]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )


class PhotoMotifStrength(Base):
    """Eine Motivstaerke eines Fotos - acht Zeilen je Kopfzeile, `strength` in [0, 1].

    Der Fremdschluessel zeigt auf `photo_motif_assessments.photo_id` und NICHT auf `photos.id`:
    eine Staerke kann ohne Kopfzeile nicht existieren, und eine neue Grundlage ersetzt den
    gesamten Vektor eines Fotos.

    `motif_key` ist ein freier String ohne Fremdschluessel - der zulaessige Wertebereich ist das
    geschlossene Achter-Set aus `motifs.py::MOTIF_REGISTRY`, und die Pruefung lebt am Parser bzw.
    am Endpunkt. Der Lesepfad bleibt tolerant gegenueber einem Altwert ausserhalb des Sets."""

    __tablename__ = "photo_motif_strengths"
    __table_args__ = (
        UniqueConstraint("photo_id", "motif_key", name="uq_motif_strength_photo_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    photo_id: Mapped[int] = mapped_column(ForeignKey("photo_motif_assessments.photo_id"))
    motif_key: Mapped[str]
    strength: Mapped[float]

    assessment: Mapped[PhotoMotifAssessment] = relationship(back_populates="strengths")


class PhotoEyeResult(Base):
    """Die Kopfzeile der Eye-Auswertung eines Fotos - 1:1 zu Photo, `photo_id` ist Primary Key.

    Sie steht NEBEN `photo_motif_assessments`, nicht darin: Eye schreibt eine vollstaendige
    Schattenzeile (auch fuer Fotos mit Cloud-Kopfzeile), damit die Cloud-Ergebnisse gueltig bleiben
    und ein Ausbau ohne Datenverlust moeglich ist. Geschrieben wird sie EINMAL
    je Foto: Die Phase holt nur nach, wer noch keine Zeile hat, und laesst bestehende Zeilen samt
    `computed_at` und `mapping_version` stehen.

    `excluded_document` ist NOT NULL und BEWUSST ohne jeden Default - derselbe Grund wie bei der
    Motiv-Kopfzeile: ein Schreibpfad, der die Spalte vergisst, soll laut scheitern statt still
    ein Foto aus jeder Motivauswahl zu nehmen. `album_level` ist die Eye-Albumstufe 1..5;
    `model_revision` benennt das gerechnete Modell, weil ein Pin-Wechsel sonst still unter
    bestehenden Zeilen liefe. `mapping_version` benennt die Fassung der Uebersetzung
    (`eye_mapping.MAPPINGS`), mit der die Zeile entstand - ebenfalls NOT NULL ohne Default.

    Eye schreibt NIE in `photo_album_suitability`, `photo_fine_labels` oder `fine_labels`: Die
    Cloud-Zeilen bleiben unberuehrt, und die Eye-Feinlabels stehen in einer eigenen Tabelle - ihr
    Vokabular ist ein anderes. `album_level` ist trotzdem die ZAHLENDE Stufe, sobald ein Lauf Eye
    als Quelle eingefroren hat; gelesen wird sie dann ausschliesslich ueber
    `album_stage.load_album_levels`."""

    __tablename__ = "photo_eye_results"
    __table_args__ = (
        CheckConstraint("album_level BETWEEN 1 AND 5", name="ck_photo_eye_results_album_level"),
    )

    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"), primary_key=True)
    excluded_document: Mapped[bool]
    album_level: Mapped[int]
    model_revision: Mapped[str]
    mapping_version: Mapped[str]
    computed_at: Mapped[datetime]

    photo: Mapped[Photo] = relationship(back_populates="eye_result")
    strengths: Mapped[list[PhotoEyeMotifStrength]] = relationship(
        back_populates="result", cascade="all, delete-orphan"
    )
    fine_labels: Mapped[list[PhotoEyeFineLabel]] = relationship(
        back_populates="result", cascade="all, delete-orphan"
    )


class PhotoEyeMotifStrength(Base):
    """Eine Eye-Motivstaerke - acht Zeilen je Eye-Kopfzeile, `strength` in [0, 1].

    Der Fremdschluessel zeigt auf `photo_eye_results.photo_id`: eine Schattenstaerke kann ohne
    Kopfzeile nicht existieren, und ein neuer Eye-Lauf ersetzt den ganzen Vektor. `motif_key` ist
    ein freier String ohne Fremdschluessel - der zulaessige Wertebereich ist
    `motifs.py::MOTIF_REGISTRY`, und was Eye nicht nennt, schreibt der Lauf als `0.0`."""

    __tablename__ = "photo_eye_motif_strengths"
    __table_args__ = (
        UniqueConstraint("photo_id", "motif_key", name="uq_eye_motif_strength_photo_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    photo_id: Mapped[int] = mapped_column(ForeignKey("photo_eye_results.photo_id"))
    motif_key: Mapped[str]
    strength: Mapped[float]

    result: Mapped[PhotoEyeResult] = relationship(back_populates="strengths")


class PhotoEyeFineLabel(Base):
    """Ein Eye-Feinlabel - der ROHE Tag des Modells samt Konfidenz.

    Getrennt von `photo_fine_labels`/`fine_labels`: die dortige Registry ist geschlossen und
    dient der Cloud-Kategorieableitung; Eyes Vokabular ist ein anderes, und eine erzwungene
    Zuordnung waere eine Aussage, die das Modell nie getroffen hat. Der Text
    ist fremder Modelltext und wird am Parser mit `cloud_vision.sanitize_label_text` saniert,
    laengenbegrenzt und leer weggelassen - gerendert ausschliesslich als React-Textknoten."""

    __tablename__ = "photo_eye_fine_labels"
    __table_args__ = (UniqueConstraint("photo_id", "label", name="uq_eye_fine_label_photo_label"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    photo_id: Mapped[int] = mapped_column(ForeignKey("photo_eye_results.photo_id"))
    label: Mapped[str]
    confidence: Mapped[float]

    result: Mapped[PhotoEyeResult] = relationship(back_populates="fine_labels")


class PhotoLocalMotifSnapshot(Base):
    """Der lokale Motivvektor, den eine Eye-Kopfzeile verdraengt hat - die Rueckbaudaten.

    Trifft Eye auf eine LOKALE Kopfzeile, wandert deren vollstaendiger Vektor vorher hierher
    (Kopfzeilenfelder plus acht Staerken in `photo_local_motif_snapshot_strengths`). Ohne ihn
    faellt ein Foto nach einem Ausbau auf "noch nicht klassifiziert" zurueck, obwohl es ein
    lokales Ergebnis hatte.

    Es gibt hoechstens EINE Zeile je Foto (`photo_id` ist Primary Key); ein spaeterer lokaler
    Lauf trifft ein Foto mit Eye-Kopfzeile und schreibt seinen FRISCHEN Vektor hierher - ein
    zweiter Eye-Lauf ueberschreibt den Schnappschuss dagegen nie mit Eye-Werten."""

    __tablename__ = "photo_local_motif_snapshots"

    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"), primary_key=True)
    excluded_document: Mapped[bool]
    computed_at: Mapped[datetime]

    strengths: Mapped[list[PhotoLocalMotifSnapshotStrength]] = relationship(
        back_populates="snapshot", cascade="all, delete-orphan"
    )


class PhotoLocalMotifSnapshotStrength(Base):
    """Eine Staerkezeile des zurueckgelegten lokalen Vektors - Zeilenform wie
    `photo_motif_strengths`, gebunden an den Schnappschuss statt an die Kopfzeile."""

    __tablename__ = "photo_local_motif_snapshot_strengths"
    __table_args__ = (
        UniqueConstraint("photo_id", "motif_key", name="uq_local_snapshot_strength_photo_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    photo_id: Mapped[int] = mapped_column(ForeignKey("photo_local_motif_snapshots.photo_id"))
    motif_key: Mapped[str]
    strength: Mapped[float]

    snapshot: Mapped[PhotoLocalMotifSnapshot] = relationship(back_populates="strengths")


class PhotoMotifCorrection(Base):
    """Die Aussage eines Nutzers, dass ein Motiv auf ein Foto zutrifft oder nicht zutrifft.

    Haengt AUSSCHLIESSLICH an `photos` und `users`, an KEINEM Lauf und an keiner Kopfzeile -
    deshalb ueberlebt sie jede erneute Klassifizierung ohne Sonderfallcode, und kein Lauf loescht
    oder ueberschreibt sie. Ein Invariantentest haelt das an den Fremdschluesseln fest. Eine
    fehlende Zeile heisst "nicht korrigiert" (dasselbe Muster wie bei `Rating`), das Entfernen
    einer Korrektur ist das Loeschen der Zeile.

    Die Korrektur traegt NIE eine Zahl: die WIRKSAME Staerke entsteht im Lesepfad
    (`motif_strengths.py::effective_strength_expression`) und wird nicht in die Staerkezeile
    materialisiert - eine materialisierte Korrektur muesste nach jedem Lauf erneut angewendet
    werden, und genau dieses Nachziehen ist die Stelle, an der sie verloren geht.

    `user_id` ist ein AUDITFELD und kein Zugriffsschluessel: der Unique-Constraint lautet bewusst
    `(photo_id, motif_key)` OHNE `user_id`, weil die Korrektur eine Aussage ueber das FOTO ist und
    nicht ueber einen Geschmack. Korrigiert der zweite Nutzer dasselbe Paar, ueberschreibt er die
    Aussage des ersten; `user_id`/`updated_at` halten fest, wer zuletzt geschrieben hat. Mit
    `user_id` im Constraint entstuenden zwei widersprueckliche Zeilen fuer dasselbe Paar, und
    welche gilt, entschiede die Sortierung."""

    __tablename__ = "photo_motif_corrections"
    __table_args__ = (
        UniqueConstraint("photo_id", "motif_key", name="uq_motif_correction_photo_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    motif_key: Mapped[str]
    applies: Mapped[bool]
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    photo: Mapped[Photo] = relationship(back_populates="motif_corrections")
    user: Mapped[User] = relationship()


class Person(Base):
    """Eine ausdruecklich benannte Person - GLOBAL, ohne Projekt- und ohne Fotobezug, beliebig viele.

    "Kein Name doppelt" ist STRUKTURELL wahr, auch bei gleichzeitigen Anlagen: `UNIQUE(name_key)`
    ueber NFC + `casefold` des Namens. Ein gleichzeitiges Anlegen scheitert an diesem Constraint und
    wird `409`. `consider_in_album` ist die globale Markierung fuer den Auswahlvorschlag (Default
    `false`, Bestand nach der Migration `true`); Erkennung, Filter und Anzeige lesen sie nicht.

    Geloescht wird ausschliesslich ueber `persons.py::delete_person`, in einer Transaktion samt
    Referenzen, Erkennungen und Korrekturen. Die Phase `persons` liest nie `name`."""

    __tablename__ = "persons"
    __table_args__ = (UniqueConstraint("name_key", name="uq_persons_name_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    name_key: Mapped[str]
    consider_in_album: Mapped[bool] = mapped_column(default=False, server_default=sa_false())
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PersonReference(Base):
    """Das Merkmal eines ausdruecklich GEZEIGTEN Gesichts - biometrische Referenz einer Person.

    KEIN Bezug auf Foto oder Projekt: eine Projektloeschung beruehrt die Festlegung nicht. Die
    Kante zum Foto liegt an der Korrektur (`PhotoPersonCorrection.reference_id`), deshalb bleibt
    eine Referenz stehen, wenn ihre Korrektur mit Foto oder Projekt faellt.
    Geschrieben an genau einer Stelle (`persons.py::_store_reference`), nur fuer ein gezeigtes
    Gesicht mit 128 endlichen Werten und Norm nahe 1. Erkannte Gesichter werden nie von selbst zu
    Referenzen. Referenzen eines anderen `model_key` gehen in keinen Vergleich und keine Zaehlung
    ein."""

    __tablename__ = "person_references"
    __table_args__ = (Index("ix_person_references_person_id", "person_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", name="fk_person_references_person_id")
    )
    embedding: Mapped[list[float]] = mapped_column(SQLJSON)
    model_key: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


def _face_box_check(table: str) -> CheckConstraint:
    """Die Box ist vollstaendig oder leer, liegt in 0..1, Breite und Hoehe groesser als 0. Jede
    Spalte steht ausdruecklich mit `IS NOT NULL`: Ein Vergleich mit `NULL` ergaebe sonst
    "unbekannt", und eine unvollstaendige Box ginge durch."""
    return CheckConstraint(
        "(face_box_x IS NULL AND face_box_y IS NULL AND face_box_width IS NULL"
        " AND face_box_height IS NULL)"
        " OR (face_box_x IS NOT NULL AND face_box_y IS NOT NULL AND face_box_width IS NOT NULL"
        " AND face_box_height IS NOT NULL"
        " AND face_box_x >= 0 AND face_box_x <= 1 AND face_box_y >= 0 AND face_box_y <= 1"
        " AND face_box_width > 0 AND face_box_width <= 1"
        " AND face_box_height > 0 AND face_box_height <= 1)",
        name=f"ck_{table}_face_box",
    )


class PhotoPersonDetection(Base):
    """Die Erkennung: diese Person ist auf diesem Foto sicher erkannt. Schreibt nur die Phase
    `persons`, und nur fuer Fotos, die sie tatsaechlich verarbeitet hat.

    Die Box (auf die Display-Variante normiert) ist die des EINEN Kandidatengesichts der
    erkannten Person; eine Erkennung aus einem Lauf vor dieser Spalte traegt keine. Kein Wert,
    kein Merkmal, keine Box eines anderen Gesichts - der Spaltensatz ist per Test auf Gleichheit
    festgehalten. Eine weitere Spalte machte aus einer Zuordnung eine Wiedererkennungsgrundlage
    (fuer Dritte, wenn sie ein unbekanntes Gesicht betraefe)."""

    __tablename__ = "photo_person_detections"
    __table_args__ = (
        _face_box_check("photo_person_detections"),
        Index("ix_photo_person_detections_person_id", "person_id"),
    )

    photo_id: Mapped[int] = mapped_column(
        ForeignKey("photos.id", name="fk_photo_person_detections_photo_id"), primary_key=True
    )
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", name="fk_photo_person_detections_person_id"), primary_key=True
    )
    computed_at: Mapped[datetime]
    face_box_x: Mapped[float | None] = mapped_column(default=None)
    face_box_y: Mapped[float | None] = mapped_column(default=None)
    face_box_width: Mapped[float | None] = mapped_column(default=None)
    face_box_height: Mapped[float | None] = mapped_column(default=None)


class PhotoPersonCorrection(Base):
    """Die Korrektur eines Nutzers: diese Person ist auf diesem Foto (`applies`) oder nicht.

    Muster `PhotoMotifCorrection`: Kein Lauf schreibt oder loescht sie, deshalb kehrt ein
    entfernter Name nie von selbst zurueck. `user_id` ist AUDIT, nie Aufsuch- oder
    Zugriffsschluessel - der Unique-Constraint lautet `(photo_id, person_id)` OHNE `user_id`, und
    die zuletzt geschriebene Korrektur gilt fuer beide Nutzer. Die wirksame Zuordnung entsteht nur
    im Lesepfad (`persons.py::effective_person_assignments`), Korrektur vor Erkennung.

    Die Box ist die des ausdruecklich gewaehlten Gesichts, nur mit `applies = true`;
    `reference_id` die Referenz, die aus ihm entstand, nur zusammen mit einer Box und hoechstens
    einmal je Referenz. Der Fremdschluessel hat KEINE DB-Aktion: Wer eine Referenz loescht, ohne
    die Kante vorher zu leeren (Ruecknahme, Modellwechsel), scheitert laut statt still."""

    __tablename__ = "photo_person_corrections"
    __table_args__ = (
        UniqueConstraint("photo_id", "person_id", name="uq_photo_person_correction_photo_person"),
        UniqueConstraint("reference_id", name="uq_photo_person_corrections_reference_id"),
        Index("ix_photo_person_corrections_person_id", "person_id"),
        _face_box_check("photo_person_corrections"),
        CheckConstraint(
            "face_box_x IS NULL OR applies",
            name="ck_photo_person_corrections_face_requires_applies",
        ),
        CheckConstraint(
            "reference_id IS NULL OR face_box_x IS NOT NULL",
            name="ck_photo_person_corrections_reference_requires_face",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    photo_id: Mapped[int] = mapped_column(
        ForeignKey("photos.id", name="fk_photo_person_corrections_photo_id")
    )
    person_id: Mapped[int] = mapped_column(
        ForeignKey("persons.id", name="fk_photo_person_corrections_person_id")
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_photo_person_corrections_user_id")
    )
    applies: Mapped[bool]
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    face_box_x: Mapped[float | None] = mapped_column(default=None)
    face_box_y: Mapped[float | None] = mapped_column(default=None)
    face_box_width: Mapped[float | None] = mapped_column(default=None)
    face_box_height: Mapped[float | None] = mapped_column(default=None)
    reference_id: Mapped[int | None] = mapped_column(
        ForeignKey("person_references.id", name="fk_photo_person_corrections_reference_id"),
        default=None,
    )


class PhotoAlbumSuitability(Base):
    """Die Albumtauglichkeit eines Fotos: eine fünfstufige Modellaussage über die BILDGÜTE samt
    kurzer Begründung, 1:1 zu Photo (`photo_id` ist Primary Key).

    Sie hängt an `photos` und NICHT an `photo_motif_assessments`: die Motiv-Kopfzeile ist eine
    Aussage über den Bildinhalt und existiert auch auf lokaler Grundlage, die Albumtauglichkeit
    gibt es nur mit Cloud-Grundlage. Sie im Datenmodell zusammenzulegen hieße, sie aufzugeben.

    Persistiert wird die STUFE `1..5`, nicht zusätzlich der normierte Wert: die Normierung ist
    eine reine Funktion (`album_suitability.py::normalize_level`), eine zweite Spalte daneben wäre
    ein zweiter Ort für dieselbe Aussage.

    `reason` ist der zeichensanierte, auf MAX_ALBUM_SUITABILITY_REASON_LENGTH gekappte Fremdtext
    des Modells - oder `NULL`, nie eine leere Zeichenkette. Die ABWESENHEIT der Zeile ist der
    Zustand "noch nicht bewertet" und unterscheidbar von einer niedrigen Stufe."""

    __tablename__ = "photo_album_suitability"

    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"), primary_key=True)
    level: Mapped[int]
    reason: Mapped[str | None] = mapped_column(default=None)
    # NOT NULL und ohne Default: diese Zeile entsteht ausschließlich aus einer Cloud-Antwort, ihr
    # Anbieter ist damit immer bekannt.
    provider: Mapped[str]
    computed_at: Mapped[datetime]

    photo: Mapped[Photo] = relationship(back_populates="album_suitability")


class FinalSelectionDecision(Base):
    """Die gemeinsame Entscheidung des PROJEKTS ueber EIN Foto: gehoert es ins Album.

    Sie liegt eine Ebene UEBER den beiden Album-Entwuerfen, nicht daneben: Die Endauswahl selbst
    ist ABGELEITET (`album_selection.py::selection_state`), gespeichert wird ausschliesslich die
    ausdrueckliche Entscheidung. Daraus folgt ohne durchsetzenden Code, dass Einigkeit eine
    Vorbelegung bleibt und eine getroffene Entscheidung jede spaetere Entwurfsaenderung und jeden
    neuen Vorschlagslauf ueberlebt.

    KEIN `user_id`, KEIN `decided_by`, KEINE Lauf-Bindung: Die Entscheidung gehoert dem Projekt,
    nicht einem Nutzer - "wer angemeldet ist, spielt fuer ihre Wirkung keine Rolle". Die Trennung
    von den beiden Entwuerfen ist damit strukturell; es gibt keine Spalte, in der ein Nutzerbezug
    stehen koennte. Die Zuordenbarkeit, wer was wollte, bleibt unangetastet in den `Rating`-Zeilen.

    DIE ABWESENHEIT DER ZEILE HEISST "UNENTSCHIEDEN", und es gibt keinen Weg zurueck in diesen
    Zustand: Es entsteht kein `DELETE`-Endpunkt, aendern heisst den anderen Wert schreiben.
    "Wieder strittig werden" ist kein Zustand."""

    __tablename__ = "final_selection_decisions"

    # Primaerschluessel UND Fremdschluessel (Muster `PhotoAlbumSuitability`): "hoechstens eine
    # Entscheidung je Foto" ist damit strukturell wahr, ohne eigenen Unique-Constraint. Der
    # Fremdschluessel ist Pflicht und nicht Geschmack - die Loeschzusage in `project_deletion.py`
    # prueft Erreichbarkeit ueber die Kanten in `Base.metadata`, eine bloss logische Spalte fiele
    # still aus der Pruefung heraus. Der Name ist ausgeschrieben, weil `Base.metadata` keine
    # `naming_convention` traegt.
    photo_id: Mapped[int] = mapped_column(
        ForeignKey("photos.id", name="fk_final_selection_decisions_photo_id"), primary_key=True
    )
    # NOT NULL, KEIN `default`, KEIN `server_default`: Jede Zeile wird ausdruecklich
    # geschrieben. Ein Vorgabewert erfaende eine Entscheidung, die niemand getroffen hat - und weil
    # es keinen Weg zurueck nach "unentschieden" gibt, waere ein so entstandener Zustand nicht
    # korrigierbar, nur ueberschreibbar.
    included: Mapped[bool]
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class ExportPhotoKind(enum.StrEnum):
    """Die Art einer Zeile im Export-Schnappschuss - drei Werte, kein vierter.

    `photo` ist die Zeile des Fotos selbst, `raw` ein RAW-Partner aus seinem Quellordner,
    `sidecar` eine Bearbeitungsdatei (`.xmp`). Die Art entscheidet, welche Zaehler des Laufs sich
    bewegen: Foto- und Fehlerzaehler zaehlen nur `photo`, die RAW-Zaehler nur `raw`."""

    PHOTO = "photo"
    RAW = "raw"
    SIDECAR = "sidecar"


class ExportRun(Base):
    """Ein Export-Lauf: die Endauswahl eines Projekts als neuer Ordner auf OpenCloud.

    KEIN `user_id` - das Ergebnis gehoert dem Projekt, nicht dem ausloesenden Nutzer, wie bei
    `FinalSelectionDecision`. Der Lauf traegt den Zielpfad (`target_path`) und die Bilanz
    (`photo_count`/`exported_count`/`failed_count`); die Einzelfehler je Foto stehen in
    `export_photos.error`. Ein Lauf mit Teilfehlern endet trotzdem `success` - nur ein fataler
    Fehler (Zielordner nicht anlegbar, OpenCloud nicht erreichbar) endet `failed`.

    `include_raw` ist die Wahl des Ausloesers; der Worker liest sie von DIESER Zeile und bekommt
    sie nicht als Job-Argument. `raw_count`/`raw_exported_count` zaehlen ausschliesslich
    `kind=raw`; die drei Fotozahlen bleiben unberuehrt von Begleitdateien. Ein Lauf ohne Listing
    (`include_raw=false`) traegt in beiden RAW-Zaehlern `0`."""

    __tablename__ = "export_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    status: Mapped[ExportRunStatus] = mapped_column(
        SQLEnum(ExportRunStatus, native_enum=False, length=20)
    )
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(default=None)
    # Der vollstaendige Ziel-Unterordner dieses Laufs unter `PhotoSort-Export` (z.B.
    # `PhotoSort-Export/Costa Rica 2026-11-01 12-00-00.000000`). `NULL` heisst "Zielordner noch
    # nicht angelegt" - ein laufender Export, dessen `MKCOL` noch nicht gelaufen ist.
    target_path: Mapped[str | None] = mapped_column(default=None)
    photo_count: Mapped[int] = mapped_column(default=0, server_default="0")
    exported_count: Mapped[int] = mapped_column(default=0, server_default="0")
    failed_count: Mapped[int] = mapped_column(default=0, server_default="0")
    include_raw: Mapped[bool] = mapped_column(default=False, server_default=sa_false())
    raw_count: Mapped[int] = mapped_column(default=0, server_default="0")
    raw_exported_count: Mapped[int] = mapped_column(default=0, server_default="0")
    error_message: Mapped[str | None] = mapped_column(default=None)
    # Fortschritts-Watchdog, analog ScanRun.last_progress_at: server-seitig defaultet, sonst gaelte
    # ein frisch angelegter Lauf sofort als Stillstand. Periodisch zwischen-committet
    # (worker/export.py::run_export), gelesen von worker/stall_reaper.py::reap_stalled_runs.
    last_progress_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Abbruchwunsch, analog ScanRun.cancel_requested_at.
    cancel_requested_at: Mapped[datetime | None] = mapped_column(default=None)

    project: Mapped[Project] = relationship(back_populates="export_runs")
    photos: Mapped[list[ExportPhoto]] = relationship(
        back_populates="export_run", cascade="all, delete-orphan"
    )


class ExportPhoto(Base):
    """Der Mengen-Schnappschuss EINES Export-Laufs: je exportiertem Foto eine Zeile (Muster
    `CriterionScoringRun.rankings`).

    `relative_path` ist beim Anlegen des Laufs EINGEFROREN und ist der QUELLPFAD. `destination_path`
    traegt den eingefrorenen Zielpfad unter dem Lauf-Ordner (`JJJJ-MM-TT/Dateiname`); er steht
    fest, bevor das erste `COPY` laeuft, und wird danach nicht mehr geschrieben. `copied` sagt nur,
    was das `COPY` bewiesen hat: nur der Erfolgszweig des Workers setzt es. `photo_id` ist
    NULLABLE: ein spaeter geloeschtes Foto laesst den Schnappschuss stehen - "welche Auswahl wohin
    exportiert wurde" bleibt nachvollziehbar, auch wenn die Quelle verschwindet. `error` ist
    nullable und traegt die Fehlermeldung eines fehlgeschlagenen `COPY`; der Lauf laeuft weiter.

    `kind` unterscheidet Foto-, RAW- und Bearbeitungsdatei-Zeile. Eine Begleitzeile traegt die
    `photo_id` ihres Fotos und dieselben Felder wie eine Fotozeile; `copied` und `error` gelten
    je Zeile, nicht je Foto."""

    __tablename__ = "export_photos"

    id: Mapped[int] = mapped_column(primary_key=True)
    export_run_id: Mapped[int] = mapped_column(
        ForeignKey("export_runs.id", name="fk_export_photos_export_run_id")
    )
    # NULLABLE und `NULL` heisst "das Foto existiert nicht mehr": Der Schnappschuss ueberlebt die
    # Loeschung des Fotos, weil die Zeile am LAUF haengt, nicht am Foto.
    photo_id: Mapped[int | None] = mapped_column(
        ForeignKey("photos.id", name="fk_export_photos_photo_id", ondelete="SET NULL"),
        default=None,
    )
    relative_path: Mapped[str]
    kind: Mapped[ExportPhotoKind] = mapped_column(
        SQLEnum(
            ExportPhotoKind,
            native_enum=False,
            length=10,
            values_callable=lambda members: [member.value for member in members],
        ),
        default=ExportPhotoKind.PHOTO,
        server_default="photo",
    )
    # Nur das Anlegen der Zeile schreibt diesen Wert (worker/export.py) - ein zweiter Schreiber
    # benennt einen bestehenden Lauf um und zerstoert die Rueckverfolgbarkeit.
    destination_path: Mapped[str]
    # Erst nach erfolgreichem `COPY`; ein falsches `true` liesse die Oberflaeche eine Datei
    # behaupten, die es auf OpenCloud nie gab.
    copied: Mapped[bool] = mapped_column(default=False, server_default=sa_false())
    error: Mapped[str | None] = mapped_column(default=None)

    export_run: Mapped[ExportRun] = relationship(back_populates="photos")


class DuplicateDecision(enum.StrEnum):
    """Die Antwort des Nutzers auf die DUPLIKATFRAGE: Ueberlebt diese Aufnahme den
    Ausschuss-Schritt?

    `DISCARD` und ausdruecklich nicht `RatingStatus.REJECTED`: Jenes ist die Albumentscheidung
    eines Nutzers und keine Aussage ueber die Bildguete. Hier steht die andere Frage auf einer
    anderen Ebene. Ein geteilter Wertevorrat machte die beiden an jeder Lesestelle
    verwechselbar."""

    KEEP = "keep"
    DISCARD = "discard"


class PhotoDuplicateDecision(Base):
    """Die Entscheidung des PROJEKTS ueber EIN Foto des Ausschusses.

    DIE ABWESENHEIT DER ZEILE HEISST "NOCH NICHT ENTSCHIEDEN", und es gibt keinen Weg zurueck in
    diesen Zustand: Es entsteht kein `DELETE`-Endpunkt, aendern heisst den anderen Wert schreiben.

    KEIN `user_id`, KEINE Lauf-Bindung: Was nach dem Ausschuss weiterlaeuft, ist ein
    Projektvorgang. Zwei nutzereigene Antworten darauf waeren zwei widersprueckliche Wahrheiten
    ueber denselben Bestand, und der Kriterien-Lauf muesste eine davon waehlen.

    Die Zeile haengt am Foto und UEBERLEBT deshalb einen erneuten Lauf ohne durchsetzenden Code:
    `worker/scoring.py::run_project_scoring` setzt `duplicate_of`, `cluster_key` und `suggested_status`
    zurueck und fasst diese Tabelle nicht an."""

    __tablename__ = "photo_duplicate_decisions"

    # Primaerschluessel UND Fremdschluessel (Muster `FinalSelectionDecision`):
    # "hoechstens eine Entscheidung je Foto" ist damit strukturell wahr, ohne eigenen
    # Unique-Constraint - und genau darauf beruht, dass ein wiederholtes `PUT` ueberschreibt statt
    # in einen `IntegrityError` und damit eine 500 zu laufen. Der echte Fremdschluessel ist
    # Pflicht: Die Loeschzusage in `project_deletion.py` prueft Erreichbarkeit ueber die Kanten in
    # `Base.metadata`, eine bloss logische Spalte fiele still aus der Pruefung. Der Name ist
    # ausgeschrieben, weil `Base.metadata` keine `naming_convention` traegt.
    photo_id: Mapped[int] = mapped_column(
        ForeignKey("photos.id", name="fk_photo_duplicate_decisions_photo_id"), primary_key=True
    )
    # NOT NULL, KEIN `default`, KEIN `server_default`: Ein Vorgabewert erfaende eine
    # Entscheidung, die niemand getroffen hat - und diese Entscheidung bestimmt mit, welche
    # Bilddaten den Homeserver Richtung Cloud-Anbieter verlassen.
    #
    # `native_enum=False` wie ueberall im Datenmodell: Die Spalte ist eine Zeichenkette ohne
    # DB-seitige Pruefeinschraenkung. Der Wertevorrat wird von der Datenbank damit NICHT erzwungen,
    # und genau deshalb prueft das Ueberlebenden-Praedikat in `duplicates.py` POSITIV auf `KEEP`
    # statt negativ auf `DISCARD` - ein unerwarteter Wert faellt so zur
    # zurueckhaltenden Seite, nicht zum Abfluss.
    decision: Mapped[DuplicateDecision] = mapped_column(
        SQLEnum(DuplicateDecision, native_enum=False, length=16)
    )


class FeedbackEventKind(enum.StrEnum):
    """Die neun Arten der Nacharbeit, die aufgezeichnet werden.

    DIE AUSSAGERICHTUNG STEHT ALS EIGENER WERT, nie als nullable Boolean daneben: Eine dritte
    Bedeutung von `NULL` waere auf keinem Lesepfad als Fehler erkennbar.

    Fuer die gemeinsame Endauswahl gibt es folgerichtig KEINEN Ruecknahme-Wert - sie kennt
    kein `DELETE`, "wieder strittig werden" ist kein Zustand."""

    PHOTO_INCLUDED = "photo_included"
    PHOTO_REMOVED = "photo_removed"
    DECISION_WITHDRAWN = "decision_withdrawn"
    EXCHANGED = "exchanged"
    MOTIF_ADDED = "motif_added"
    MOTIF_DROPPED = "motif_dropped"
    MOTIF_CORRECTION_WITHDRAWN = "motif_correction_withdrawn"
    FINAL_DECISION_IN = "final_decision_in"
    FINAL_DECISION_OUT = "final_decision_out"


class FeedbackEvent(Base):
    """EIN Handgriff der Nacharbeit am Album-Entwurf, unveraenderlich festgehalten.

    APPEND-ONLY: Auf diese Tabelle laeuft ausschliesslich `INSERT`. Kein Schreibpfad der Anwendung
    aendert oder loescht je eine ihrer Zeilen; einzige Ausnahme ist die Projektloeschung. Weder
    Schema noch Datenbank erzwingen das - der strukturelle Waechter dazu steht in
    tests/test_feedback_event_model.py. Aus der Zusage folgen ohne durchsetzenden Code beide
    Aussagen: Ein Ereignis ueberlebt jede Neuklassifizierung und die Ruecknahme der
    Korrektur, und mehrere Korrekturen am selben Foto bleiben in ihrer Reihenfolge erkennbar.

    DIE REIHENFOLGE IST DIE AUFSTEIGENDE `id`, nie `occurred_at`: Zwei Schreibvorgaenge derselben
    Sekunde sind ueber eine Zeit nicht zu ordnen. `occurred_at` ist Anzeige, nie Sortierschluessel.

    DAS EREIGNIS FRIERT DIE ENTSCHEIDUNGSLAGE EIN, die lokalen Kriterienwerte nicht: Modellstufe,
    Qualitaetswert und Motivstaerke werden mitgeschrieben, weil ein neuer Lauf sie ueberschreibt
    und die Frage "zu schwach oder gar nicht genannt?" danach nicht mehr beantwortbar waere. Alle
    eingefrorenen Felder sind NULLBAR - ein Foto ohne Modellbewertung erzeugt trotzdem ein
    Ereignis.

    ES GIBT KEINE BILDDATEN UND KEINEN FREMDTEXT hier: Festgehalten werden ausschliesslich
    Verweise, Zeitpunkt, Art und die eingefrorenen Zahlen. `motif_key` stammt aus dem
    geschlossenen Motivset und nie aus einem rohen Pfadparameter.

    Die Feldmatrix je `kind` - welches Feld pflichtig, welches verboten - wird an der EINEN
    Schreibstelle gehalten (`feedback_log.py`) und dort ueber einen Fall je `kind` geprueft, nicht
    ueber neun `CheckConstraint`s."""

    __tablename__ = "feedback_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    # EIGENE Spalte, nie ueber den Foto-Join hergeleitet: Die Projektloeschung prueft
    # Erreichbarkeit ueber die Kanten in `Base.metadata`, und die Diagnose liest zwar
    # projektuebergreifend, soll eine projektweise Sicht spaeter aber ohne Aenderung am Log
    # zulassen. Indiziert, weil das Log mit der Nacharbeit waechst.
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    # NULLABLE, und `NULL` heisst "KEINE ZUSCHREIBUNG". Genau die beiden
    # `final_decision_*`-Arten tragen keinen Nutzer: Die gemeinsame Entscheidung gehoert
    # dem Projekt, und ihr Schreibendpunkt nimmt aus diesem Grund kein `current_user`
    # entgegen. Ihn dafuer um einen zu erweitern, fuehrte ein `decided_by` durch
    # die Hintertuer ein - und das Log waere der Ort, an dem man nachsieht, wer wollte, was das
    # Projekt entschieden hat.
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), default=None)
    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"))
    kind: Mapped[FeedbackEventKind] = mapped_column(
        SQLEnum(FeedbackEventKind, native_enum=False, length=32)
    )
    # ANZEIGE, nie Sortierschluessel - siehe Klassen-Docstring.
    occurred_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Der Multiplikator dieses Ereignisses in der ABLEITUNG, nie in der Anzeige: Die ausgewiesene
    # Fallzahl bleibt die ungewichtete Anzahl der Korrekturen. Eine gewichtete Zahl als Fallzahl
    # behauptete Korrekturen, die niemand vorgenommen hat. `server_default` in Migration UND
    # Modell, damit beide dieselbe DDL lesen.
    weight: Mapped[float] = mapped_column(default=1.0, server_default="1.0")
    # Der Lauf, auf dem der Entwurf beruhte. `NULL` heisst "kein erfolgreicher Lauf" - dann traegt
    # das Ereignis auch kein `event_id`, und es bildet in der Ableitung kein Paar.
    criterion_scoring_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("criterion_scoring_runs.id"), default=None
    )
    # GRUPPIERUNGSSCHLUESSEL OHNE FREMDSCHLUESSEL, und das ist keine Nachlaessigkeit: Die Spalte
    # ist gueltig allein zusammen mit dem `criterion_scoring_run_id` derselben Zeile und wird nie
    # zu einer `Event`-Zeile aufgeloest. `worker/criterion_scoring.py::rebuild_run_grouping` LOESCHT die
    # `Event`-Zeilen eines Laufs und legt sie neu an; ein echter Fremdschluessel hielte entweder
    # den Neuaufbau an oder risse Zeilen dieses Logs mit - beides braeche die Append-only-Zusage.
    #
    # Die Spalte SIEHT wie eine Referenz aus und ist keine. Vier Nachweise halten das fest, weil
    # kein einzelner traegt: am Modell und als AST-Waechter gegen jede Verbindung der beiden
    # Spalten (tests/test_feedback_event_model.py), an der gerenderten Postgres-DDL
    # (tests/test_migration_feedback_events.py) und als Verhaltensfall ueber
    # `rebuild_run_grouping` (tests/test_feedback_log.py).
    event_id: Mapped[int | None] = mapped_column(default=None)
    # Das ersetzte Bild - gesetzt genau bei `exchanged`. "B statt A" ist die Aussage; die beiden
    # Bilder fuer sich tragen sie nicht.
    replaced_photo_id: Mapped[int | None] = mapped_column(ForeignKey("photos.id"), default=None)
    motif_key: Mapped[str | None] = mapped_column(default=None)
    # Die eingefrorene GESPEICHERTE Modellstaerke (`PhotoMotifStrength.strength`), ausdruecklich
    # NIE die wirksame aus `motif_strengths.py::effective_strength_expression`: Letztere traegt
    # bereits eine fruehere Korrektur desselben Paares und beantwortete die Frage nach dem
    # Modellfehler mit der Korrektur statt mit der Modellaussage. Die zweite Korrektur eines
    # Motivs zeigte dann nie einen Fehler an.
    motif_strength: Mapped[float | None] = mapped_column(default=None)
    # Die eingefrorenen Modellstufen (`PhotoAlbumSuitability.level`) beider beteiligter Fotos.
    level: Mapped[int | None] = mapped_column(default=None)
    replaced_level: Mapped[int | None] = mapped_column(default=None)
    # Die eingefrorenen Qualitaetswerte (`PhotoRanking.rank_score` des damals juengsten
    # erfolgreichen Laufs) beider beteiligter Fotos.
    quality: Mapped[float | None] = mapped_column(default=None)
    replaced_quality: Mapped[float | None] = mapped_column(default=None)


class QualityWeightSetOrigin(enum.StrEnum):
    """Woraus eine Fassung entstanden ist.

    `REVERT` steht als EIGENER Wert und nicht als abgeleitete Aussage aus einem belegten
    `reverts_set_id`: Die Herkunft ist die Frage, die die Kette beantworten koennen muss, und eine
    aus der Belegung einer anderen Spalte hergeleitete Antwort haette eine zweite Bedeutung von
    `NULL`."""

    FEEDBACK = "feedback"
    REVERT = "revert"


class QualityWeightSet(Base):
    """EINE Fassung des global geltenden Gewichtssatzes der Qualitaetskriterien.

    ES GILT DIE FASSUNG MIT DER HOECHSTEN `id`; `id` IST die Version. Es gibt kein
    `active`-Kennzeichen, das danebentreten und mit ihr auseinanderlaufen koennte.

    OHNE EINE EINZIGE ZEILE GELTEN DIE STARTWERTE aus `quality.py`. Keine Migration schreibt sie
    ein - ein eingeschriebener Vorgabewert waere von einer uebernommenen Anpassung nicht mehr zu
    unterscheiden, und "zurueck auf die Startwerte" hiesse danach "zurueck auf eine Fassung, die
    jemand uebernommen hat".

    KEINE BINDUNG AN PROJEKT ODER NUTZER. `created_by_user_id` ist Urheberschaft, nie
    Geltungsbereich: Die Fassung wirkt auf jeden Lauf jedes Projekts.

    ZURUECKSETZEN IST EINE NEUE FASSUNG mit den Werten der Vorgaengerin, nie ein Loeschen - die
    Kette bleibt lueckenlos, und der zweite Druck fuehrt auf die Werte zurueck, von denen der
    erste zurueckgesetzt hat."""

    __tablename__ = "quality_weight_sets"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    origin: Mapped[QualityWeightSetOrigin] = mapped_column(
        SQLEnum(QualityWeightSetOrigin, native_enum=False, length=16)
    )
    # DAS ZUSTIMMUNGS-TOKEN auf den zuletzt beruecksichtigten Ereignisstand, nie ein
    # Objektverweis: Es wird nie zu einer Zeile aufgeloest, traegt keine Autorisierung und ist bei
    # leerem Log `0` - ein Wert, auf den kein Fremdschluessel zeigen koennte. Es ist das Einzige,
    # was "der Nutzer hat uebernommen, was ihm angezeigt wurde" wahr macht.
    #
    # Nullbar, weil eine Ruecknahme-Fassung keinen Ereignisstand uebernimmt: Sie rechnet nichts
    # neu, sie kopiert die Werte ihrer Vorgaengerin.
    based_on_event_id: Mapped[int | None] = mapped_column(default=None)
    # Die Fassung, die diese hier zuruecknimmt. `NULL` bei jeder aus dem Feedback abgeleiteten.
    reverts_set_id: Mapped[int | None] = mapped_column(
        ForeignKey("quality_weight_sets.id"), default=None
    )
    entries: Mapped[list[QualityWeightEntry]] = relationship(
        back_populates="weight_set", cascade="all, delete-orphan"
    )


class PlaceLookup(Base):
    """Die Auskunft darüber, was an einer vergröberten Ortszelle liegt - projektgebunden und
    LAUF-UNABHÄNGIG.

    Einmal beschafft, danach wiederverwendet: dieselbe Zelle wird in einem zweiten Lauf nicht
    erneut gefragt. Der Schlüssel ist das auf `places.PLACE_CELL_DIGITS` gerundete Zahlenpaar aus
    `places.place_cell` - nie die Koordinate eines Fotos.

    AM PROJEKT und nicht projektübergreifend wie `fine_labels`: Jede Zeile ist eine Aussage
    darüber, wo die Familie war, kein allgemeiner Begriff. Sie überdauert den einzelnen Lauf und
    ist damit die dauerhafteste Ortsspur des Systems; die Projektbindung (echter Fremdschlüssel,
    NOT NULL) hält ihre Lebensdauer an der des Projekts fest. Der Lesepfad bindet `project_id`
    ausgeschrieben und fällt nie auf die Zeile eines anderen Projekts zurück.

    VIER BENANNTE STUFEN und kein offener Beutel für alles Weitere: Straße und Hausnummer werden
    am Parser-Rand verworfen und erreichen diese Tabelle nie. Jede Stufe ist einzeln nullbar -
    eine unbrauchbare Stufe wird `NULL`, nie die ganze Antwort verworfen.

    `matched_level` ist die AUSSAGE DER QUELLE darüber, was sie getroffen hat, aus
    `places.PLACE_LEVELS` - keine Ableitung daraus, welche Stufen gefüllt sind. `NULL` heißt
    "keine Ebene, die dieses Projekt führt", und eine solche Zeile ist eine Auskunft: dieselbe
    Zelle wird nicht erneut gefragt. Eine ausgebliebene ANTWORT hinterlässt dagegen gar keine
    Zeile - sonst vergiftete eine vorübergehende Störung die Zelle dauerhaft.

    `source` stammt aus einem geschlossenen eigenen Vorrat und nie aus der Antwort."""

    __tablename__ = "place_lookups"
    __table_args__ = (
        UniqueConstraint("project_id", "cell_lat", "cell_lon", name="uq_place_lookup_project_cell"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    cell_lat: Mapped[float]
    cell_lon: Mapped[float]
    neighbourhood: Mapped[str | None] = mapped_column(default=None)
    locality: Mapped[str | None] = mapped_column(default=None)
    region: Mapped[str | None] = mapped_column(default=None)
    country: Mapped[str | None] = mapped_column(default=None)
    matched_level: Mapped[str | None] = mapped_column(default=None)
    source: Mapped[str]
    resolved_at: Mapped[datetime]


class LandmarkName(Base):
    """Das kanonische Namensregister der Sehenswürdigkeiten eines Projekts - PROJEKTGEBUNDEN.

    Es trägt die Einheitlichkeit: Zwei Schreibweisen derselben Sehenswürdigkeit lösen auf denselben
    Eintrag auf, und `photo_landmark_detections.canonical_name` bekommt dessen Anzeigeform. Das
    Register entscheidet damit, WELCHEN Namen ein Event unter `events.landmark_name` trägt und
    anzeigt - die Vereinheitlichung liegt vor der Event-Bildung.

    AM PROJEKT und ausdrücklich NICHT projektübergreifend wie `fine_labels`: Ein
    Sehenswürdigkeitsname ist ein personenbezogenes Datum - er benennt einen Ort, an dem diese
    Familie war -, während "hund" ein allgemeiner Begriff ist. Ein projektübergreifendes Register
    führte die Reisen verschiedener Projekte in einer Tabelle zusammen. Die Projektbindung ist
    deshalb ein echter Fremdschlüssel und `NOT NULL`, wie bei `place_lookups`: Ohne die Spalte wäre
    die Tabelle ein reiner Fremdschlüssel-Elternteil, fiele aus der Erreichbarkeitsprüfung der
    Projektlöschung heraus, und beide Vollständigkeitstests prüften sie stillschweigend nicht mehr.

    `normalized_name` ist der über `label_embedding.py::normalize_label_text` normalisierte Name und
    je Projekt eindeutig; `display_name` der zuerst gesehene Rohtext in Originalschreibweise (reine
    Anzeigehilfe, keine kuratierte Fassung). `locality` ist der zu diesem Eintrag aufgelöste
    Ortsname und wirkt als SPERRE gegen das Zusammenziehen zweier verschiedener Sehenswürdigkeiten
    - nie als Schlüssel, und er darf fehlen.

    `embedding` ist der 384-dimensionale Text-Embedding-Vektor (`label_embedding.py`) als
    JSON-Liste von float. Er ist eine verlustbehaftete Kodierung genau des Namens in derselben Zeile
    und erbt dessen Einstufung: dieselbe Lebensdauer, keine API-Antwort, kein Log."""

    __tablename__ = "landmark_names"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "normalized_name", name="uq_landmark_name_project_normalized"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    normalized_name: Mapped[str]
    display_name: Mapped[str]
    embedding: Mapped[list[float]] = mapped_column(SQLJSON)
    locality: Mapped[str | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class LandmarkPlaceLookup(Base):
    """Die Auskunft über die Fundorte eines gefalteten Sehenswürdigkeitsnamens - projektgebunden und
    LAUF-UNABHÄNGIG.

    Einmal nachgeschlagen, danach wiederverwendet: derselbe Name wird in einem zweiten Lauf nicht
    erneut im zweiten Auszug gesucht. Der Schlüssel ist der über
    `geonames.py::fold_landmark_name` gefaltete Name - DIESELBE Faltung auf Schreib- und Leseseite;
    zwei Fassungen liefen auseinander und die Suche schlüge still fehl.

    AM PROJEKT und nicht projektübergreifend: Der Inhalt (die Fundorte eines Namens) ist
    projektunabhängig, der NAME ist es nicht - er benennt einen Ort, an dem diese Familie war. Die
    Projektbindung (echter Fremdschlüssel, NOT NULL) hält ihre Lebensdauer an der des Projekts fest
    und lässt sie aus der Erreichbarkeitsprüfung der Projektlöschung nicht herausfallen.

    `points` ist die JSON-Liste von `[lat, lon]` der gefundenen Gazetteer-Punkte - NICHT nullbar und
    darf LEER sein. Die drei Zustände fallen sonst zusammen: **keine Zeile**
    heißt „nie nachgeschlagen" (der Name fällt am Event, fail-closed; der nächste Lauf mit Auszug
    schlägt nach), eine **leere Liste** „nachgeschlagen, ohne Fund" (der Name fällt, und es wird
    nicht erneut nachgeschlagen), eine **gefüllte Liste** „nachgeschlagen, mit Fund" (der Name
    bleibt, wenn ein Fundort im Umkreis des Aufnahmeorts liegt).

    KEINE Spalte für eine Entfernung, ein Prüfergebnis oder eine `event_id`: eine persistierte
    Entfernung machte aus einer Namensauskunft eine Aufenthaltsaussage mit feinerer Körnung, als
    `PLACE_CELL_DIGITS = 2` sie zusichert. Die Punkte selbst sind öffentlich enumerierbare
    Gazetteer-Koordinaten, keine Koordinate eines Fotos, eines Events oder einer Zelle."""

    __tablename__ = "landmark_place_lookups"
    __table_args__ = (
        UniqueConstraint("project_id", "folded_name", name="uq_landmark_place_lookup_project_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    folded_name: Mapped[str]
    points: Mapped[list[list[float]]] = mapped_column(SQLJSON)
    looked_up_at: Mapped[datetime]


class ProjectOverviewSeen(Base):
    """Diese Person hat die Ablaufuebersicht dieses Projekts geschlossen.

    DIE ABWESENHEIT DER ZEILE HEISST "NICHT GESEHEN" - die Uebersicht erscheint dann von selbst.
    Es gibt keine weitere Spalte, auch keinen Zeitstempel: Gemerkt wird nur die Tatsache, und es
    gibt nichts, was verfallen koennte.

    Der Zustand gehoert genau EINER Person und hat genau einen Lesepfad
    (`api/project_overview.py`, `user_id` allein aus dem Token). Er steht bewusst nicht an
    `ProjectOut`: Das Objekt ist fuer beide Personen gleich und traegt keine Identitaet im
    Client-Cache - dort zeigte er sonst den Zustand der anderen Person."""

    __tablename__ = "project_overview_seen"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_project_overview_seen_user_id"), primary_key=True
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", name="fk_project_overview_seen_project_id"), primary_key=True
    )


class AlbumDraftCollapsedDay(Base):
    """Diese Person hat diesen Kalendertag im Album-Entwurf dieses Projekts zugeklappt.

    DIE ABWESENHEIT DER ZEILE HEISST "AUFGEKLAPPT". Es gibt keine weitere Spalte, auch keinen
    Zeitstempel.

    DER SCHLUESSEL IST DER KALENDERTAG, NICHT DER LAUF: `events` und `criterion_scoring_runs` sind
    Lauf-Artefakte und werden bei jedem Lauf geloescht und neu geschrieben - ein Fremdschluessel
    darauf naehme die Nutzeraussage ueber die Kaskade mit, obwohl der Tag fortbesteht.

    Getrennt von `AlbumDraftDoneDay`, damit KEIN Schreibweg beide Zustaende beruehrt: Ein
    Mengenersatz auf dieser Tabelle laesst die Markierungen unberuehrt. Der Zustand gehoert genau
    EINER Person (zwei Personen mit demselben Tag sind keine Kollision) und hat genau einen
    Lesepfad (`api/album_draft_days.py`, `user_id` allein aus dem Token); an `ProjectOut` steht er
    bewusst nicht."""

    __tablename__ = "album_draft_collapsed_days"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_album_draft_collapsed_days_user_id"), primary_key=True
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", name="fk_album_draft_collapsed_days_project_id"),
        primary_key=True,
    )
    day: Mapped[date] = mapped_column(Date(), primary_key=True)


class AlbumDraftDoneDay(Base):
    """Diese Person hat diesen Kalendertag im Album-Entwurf dieses Projekts als erledigt markiert.

    DIE ABWESENHEIT DER ZEILE HEISST "NICHT ERLEDIGT". Der Tag ist ein Kalendertag ohne
    Fremdschluessel auf Events oder Laeufe (siehe `AlbumDraftCollapsedDay`).

    Die Markierung ist KEIN Abschluss des Schritts "Kuratierung": Sie oeffnet und sperrt nichts und
    aendert sich ausschliesslich durch die Person selbst."""

    __tablename__ = "album_draft_done_days"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_album_draft_done_days_user_id"), primary_key=True
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", name="fk_album_draft_done_days_project_id"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date(), primary_key=True)


class QualityWeightEntry(Base):
    """Ein Gewicht je Kriterium innerhalb EINER Fassung.

    `criterion_key` ist ein FREIER STRING OHNE FREMDSCHLUESSEL, derselbe Grund wie bei
    `photo_criterion_scores.criterion_key`: Ein neues Kriterium erzwingt nie eine Migration. Der
    Preis ist, dass eine Fassung Schluessel tragen kann, die der Startwertsatz nicht kennt - genau
    dafuer prueft `quality_weights.py::effective_weights` die Ueberlagerung in BEIDE Richtungen.

    `weight` ist STRIKT POSITIV und endlich. Weder Schema noch Datenbank erzwingen das; die
    Schreibstelle tut es, und der Lesepfad nimmt keinen anderen Wert an. Ein gespeichertes
    `NaN` vergiftete jeden Qualitaetswert aller Projekte, ohne einen Fehler zu erzeugen."""

    __tablename__ = "quality_weight_entries"
    __table_args__ = (
        UniqueConstraint("set_id", "criterion_key", name="uq_quality_weight_entries_set_criterion"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    set_id: Mapped[int] = mapped_column(ForeignKey("quality_weight_sets.id"))
    criterion_key: Mapped[str]
    weight: Mapped[float]
    weight_set: Mapped[QualityWeightSet] = relationship(back_populates="entries")


class ClassificationReviewSideKind(enum.StrEnum):
    """Das Verfahren EINER Pruefseite - geschlossener Vorrat, nie Freitext."""

    CLOUD = "cloud"
    EYE = "eye"
    LOCAL = "local"


class ClassificationReviewPurpose(enum.StrEnum):
    """Die vier Pruefzwecke. `motifs`, `excluded_document` und `album_level` zaehlen FOTOS,
    `motif_feature` zaehlt (Foto, Motiv)-PAARE."""

    MOTIFS = "motifs"
    MOTIF_FEATURE = "motif_feature"
    EXCLUDED_DOCUMENT = "excluded_document"
    ALBUM_LEVEL = "album_level"


class ReviewPhase(enum.StrEnum):
    """Der sichtbare Teilschritt eines Prueflaufs - ein ZUSTAND, kein Satz: die Oberflaeche
    formuliert ihn. `NULL`, sobald der Lauf beendet ist."""

    SIDE_A = "side_a"
    SIDE_B = "side_b"
    CASES = "cases"


class ClassificationVerdict(enum.StrEnum):
    """Die vier Urteile je Fall - genau eines, gemeinsam fuer beide Nutzer."""

    A_BETTER = "a_better"
    B_BETTER = "b_better"
    BOTH_OK = "both_ok"
    BOTH_WRONG = "both_wrong"


class ClassificationReview(Base):
    """Eine Pruefung zweier Klassifizierungsverfahren an denselben Fotos.

    EIGENER LAUF, EIGENE TABELLEN: Der Job klassifiziert die Pruefmenge fuer
    beide Seiten NEU und schreibt ausschliesslich hierher. Geltende Motiv-Kopfzeilen, Kriterien,
    Albumtauglichkeit, Rangfolge und die Kostenspalten der vier uebrigen Lauf-Tabellen bleiben
    dadurch strukturell unberuehrt - ein Verhaltenstest vergleicht den Bestand vor und nach einer
    Pruefung.

    `sample_size` gilt JE ZWECK; daraus folgt die Obergrenze von vier
    vorgelegten Fallgruppen. `seed` wird beim Anlegen gezogen und mit den Abweichungen an
    `classification_comparison.py::compare_review` gereicht, damit die Auswahl reproduzierbar ist.

    `photo_count` ist die Groesse der EINGEFRORENEN Pruefmenge, `photos_processed` der Fortschritt
    und `unclassifiable_photo_count` die Zahl der Fotos ohne Ergebnis auf mindestens einer Seite.
    Die drei sind getrennte Zahlen: ein fehlgeschlagenes Foto bleibt Teil der Pruefmenge, wird
    aber fuer keinen Zweck verglichen."""

    __tablename__ = "classification_reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    # Der anlegende Nutzer ist ein AUDITFELD, kein Zugriffsschluessel: beide Nutzer sehen und
    # beurteilen dieselben Pruefungen.
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[ScanStatus] = mapped_column(SQLEnum(ScanStatus, native_enum=False, length=20))
    phase: Mapped[ReviewPhase | None] = mapped_column(
        SQLEnum(ReviewPhase, native_enum=False, length=20), default=None
    )
    sample_size: Mapped[int]
    seed: Mapped[int]
    photo_count: Mapped[int] = mapped_column(default=0)
    photos_processed: Mapped[int] = mapped_column(default=0)
    unclassifiable_photo_count: Mapped[int] = mapped_column(default=0)
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(default=None)
    # Fortschritts-Watchdog, analog den uebrigen Lauf-Tabellen.
    last_progress_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Abbruchwunsch, analog ScanRun.cancel_requested_at.
    cancel_requested_at: Mapped[datetime | None] = mapped_column(default=None)
    # Ausschliesslich ein fester deutscher Satz aus der geschlossenen Menge in
    # classification_review.py - nie `str(exc)` eines fremden Systems.
    error_message: Mapped[str | None] = mapped_column(default=None)

    project: Mapped[Project] = relationship(back_populates="classification_reviews")


class ClassificationReviewSide(Base):
    """Die Herkunft EINER Seite und ihre Kosten.

    Die Herkunft wird beim Anlegen GESPEICHERT, nicht beim Lesen abgeleitet: eine spaeter
    hinzugefuegte Eye-Fassung aendert eine bestehende Pruefung nicht. `provider` folgt
    serverseitig aus `provider_for_vision_model(model)` - ein Anbieterfeld aus dem Client
    existiert nicht.

    `estimated_cost_usd` ist die beim Anlegen neu berechnete und eingefrorene Schaetzung; sie ist
    ein Beleg, keine Eingabe. `NULL` heisst "nicht schaetzbar", nie "kostenlos" - Eye und lokal
    tragen `0.0`. Die Ist-Kosten folgen dem Idiom der Remote-Laeufe: `NULL` = nicht erfasst."""

    __tablename__ = "classification_review_sides"

    review_id: Mapped[int] = mapped_column(
        ForeignKey("classification_reviews.id"), primary_key=True
    )
    side: Mapped[str] = mapped_column(String(1), primary_key=True)
    kind: Mapped[ClassificationReviewSideKind] = mapped_column(
        SQLEnum(ClassificationReviewSideKind, native_enum=False, length=20)
    )
    provider: Mapped[str | None] = mapped_column(default=None)
    model: Mapped[str | None] = mapped_column(default=None)
    eye_model_revision: Mapped[str | None] = mapped_column(default=None)
    eye_mapping_version: Mapped[str | None] = mapped_column(default=None)
    estimated_cost_usd: Mapped[float | None] = mapped_column(default=None)
    api_calls: Mapped[int | None] = mapped_column(default=None)
    failed_calls: Mapped[int | None] = mapped_column(default=None)
    input_tokens: Mapped[int | None] = mapped_column(default=None)
    output_tokens: Mapped[int | None] = mapped_column(default=None)
    cost_usd: Mapped[float | None] = mapped_column(default=None)


class ClassificationReviewResult(Base):
    """Die Aussage EINER Seite zu EINEM Foto.

    `excluded_document` und `album_level` sind NULLBAR, und `NULL` heisst hier "dieses Verfahren
    trifft dazu keine Aussage" - die lokale Seite hat weder Dokument-Ausschluss noch Albumstufe.
    Ein erfundenes `false` machte jede Dokumentaufnahme zur Abweichung, ein erfundenes `0` jede
    Albumstufe."""

    __tablename__ = "classification_review_results"

    review_id: Mapped[int] = mapped_column(
        ForeignKey("classification_reviews.id"), primary_key=True
    )
    side: Mapped[str] = mapped_column(String(1), primary_key=True)
    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"), primary_key=True)
    excluded_document: Mapped[bool | None] = mapped_column(default=None)
    album_level: Mapped[int | None] = mapped_column(default=None)
    computed_at: Mapped[datetime]


class ClassificationReviewResultStrength(Base):
    """Eine Motivstaerke einer Pruefseite - ALLE ACHT Motive je Ergebniszeile.

    Die Zeile ist der Rohwert, den der Export je Merkmal-Fall durchreicht: ungerundet, wie sie
    hier steht. Eine fehlende Zeile gilt beim Vergleich als "nicht vorhanden", dieselbe Regel wie
    im Lesepfad (`selection.motif_is_present`)."""

    __tablename__ = "classification_review_result_strengths"
    __table_args__ = (
        ForeignKeyConstraint(
            ["review_id", "side", "photo_id"],
            [
                "classification_review_results.review_id",
                "classification_review_results.side",
                "classification_review_results.photo_id",
            ],
            name="fk_classification_review_result_strengths_result",
        ),
    )

    review_id: Mapped[int] = mapped_column(primary_key=True)
    side: Mapped[str] = mapped_column(String(1), primary_key=True)
    photo_id: Mapped[int] = mapped_column(primary_key=True)
    motif_key: Mapped[str] = mapped_column(primary_key=True)
    strength: Mapped[float]


class ClassificationReviewCase(Base):
    """Ein VORGELGTER Fall - eine Abweichung, die die Stichprobe erwischt hat.

    `photo_position` ist die laufende Nummer des Fotos in der eingefrorenen Pruefmenge, EINMAL
    geschrieben und von Fallliste und Export gemeinsam gelesen. Ohne sie waere
    "das dritte Foto der Pruefung" in Oberflaeche und Export nicht dieselbe Stelle, denn ein Foto
    kann mehrere Faelle tragen.

    `motif_key` steht NUR bei `motif_feature`; die Eindeutigkeit schliesst den Zweck ein, damit ein
    Foto je Zweck hoechstens einen Fall traegt und je abweichendem Motiv genau einen Merkmal-Fall.

    Fuer die drei fotozzaehlenden Zwecke ist `motif_key` NULL, und ein einfaches UNIQUE behandelt
    NULL je Zeile als verschieden - die Zusage traegt deshalb zusaetzlich ein Teilindex
    `WHERE motif_key IS NULL`."""

    __tablename__ = "classification_review_cases"
    __table_args__ = (
        UniqueConstraint(
            "review_id",
            "photo_id",
            "purpose",
            "motif_key",
            name="uq_classification_review_case_review_photo_purpose_motif",
        ),
        Index(
            "uq_classification_review_case_review_photo_purpose_counted",
            "review_id",
            "photo_id",
            "purpose",
            unique=True,
            sqlite_where=text("motif_key IS NULL"),
            postgresql_where=text("motif_key IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    review_id: Mapped[int] = mapped_column(ForeignKey("classification_reviews.id"))
    photo_id: Mapped[int] = mapped_column(ForeignKey("photos.id"))
    photo_position: Mapped[int]
    purpose: Mapped[ClassificationReviewPurpose] = mapped_column(
        SQLEnum(ClassificationReviewPurpose, native_enum=False, length=20)
    )
    motif_key: Mapped[str | None] = mapped_column(default=None)


class ClassificationReviewVerdict(Base):
    """Das EINE Urteil eines Falls - nicht eines je Nutzer.

    `updated_by_user_id` ist ein AUDITFELD, nie ein Zugriffsschluessel: es wird
    ausschliesslich aus `current_user.id` geschrieben und nur zur Anzeige "von {Nutzer}" gelesen,
    nie als Aufsuch- oder Filterbedingung."""

    __tablename__ = "classification_review_verdicts"

    case_id: Mapped[int] = mapped_column(
        ForeignKey("classification_review_cases.id"), primary_key=True
    )
    verdict: Mapped[ClassificationVerdict] = mapped_column(
        SQLEnum(ClassificationVerdict, native_enum=False, length=20)
    )
    updated_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
