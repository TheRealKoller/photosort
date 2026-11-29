"""album_entwurf_tagesstand: zugeklappte und erledigte Kalendertage je Person und Projekt

Zwei Anwesenheitstabellen mit dem Primaerschluessel `(user_id, project_id, day)`. Die Abwesenheit
der Zeile heisst "aufgeklappt" bzw. "nicht erledigt". Die Migration schreibt KEINE Zeile:
Bestehende Projekte starten damit fuer beide Personen aufgeklappt und unmarkiert.

Der Tag ist ein `DATE` und traegt bewusst keinen Fremdschluessel auf `events` oder
`criterion_scoring_runs`: Beide sind Lauf-Artefakte, die bei jedem Lauf geloescht und neu
geschrieben werden - eine Kaskade naehme die Nutzeraussage ueber die Tage mit.

Beide Fremdschluessel sind echt und benannt. Der echte Fremdschluessel auf `projects` haelt die
Tabellen in der Erreichbarkeitspruefung der Projektloeschung; ein unbenannter waere unter SQLite
im Rueckwaertsweg nicht droppbar (`Base.metadata` traegt keine `naming_convention`).

Revision ID: d5f455e276c7
Revises: 2be43c4b5fb7
Create Date: 2026-11-29 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "d5f455e276c7"
down_revision: Union[str, Sequence[str], None] = "2be43c4b5fb7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _create_day_table(table: str) -> None:
    op.create_table(
        table,
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=f"fk_{table}_user_id"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=f"fk_{table}_project_id"),
        sa.PrimaryKeyConstraint("user_id", "project_id", "day"),
    )


def upgrade() -> None:
    """Upgrade schema - legt beide Tabellen an, ohne eine einzige Zeile zu schreiben."""
    _create_day_table("album_draft_collapsed_days")
    _create_day_table("album_draft_done_days")


def downgrade() -> None:
    """Downgrade schema.

    Mit den Tabellen sind alle Zuklapp-Positionen und Markierungen verloren: Danach startet der
    Album-Entwurf in jedem Projekt fuer beide Personen aufgeklappt und unmarkiert."""
    op.drop_table("album_draft_done_days")
    op.drop_table("album_draft_collapsed_days")
