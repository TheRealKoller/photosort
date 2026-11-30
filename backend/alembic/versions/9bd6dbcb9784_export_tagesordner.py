"""export: Zielpfad je Foto und Kopierstand auf `export_photos`

`destination_path` (NOT NULL) traegt den Zielpfad unter `export_runs.target_path`, gebildet aus
Tag, Nummer und Event-Teil - er steht fest, bevor das erste `COPY` laeuft. Bestandszeilen spiegeln
die Quellstruktur, weil das nach ADR 0136 ihr Ziel war: `destination_path = relative_path` ist
deshalb der einzige richtige Backfill, und es gibt keinen NULL-Zustand im Lesepfad.

`copied` (NOT NULL, Vorgabe `false`) sagt, ob der `COPY` dieser Zeile erfolgreich war. Fuer
`success`-Laeufe ohne Fehler war er das; fuer abgebrochene und fehlgeschlagene Laeufe ist der
Kopierstand nicht bekannt, und `false` ist dort die ehrliche Auskunft.

Die Migration schreibt keine Zeile ins Log - Pfade gehoeren nicht in das CI-Protokoll.

Revision ID: 9bd6dbcb9784
Revises: d5f455e276c7
Create Date: 2026-11-30 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9bd6dbcb9784"
down_revision: Union[str, Sequence[str], None] = "d5f455e276c7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - zwei Spalten, ein Backfill, keine Ausgabe."""
    with op.batch_alter_table("export_photos") as batch:
        batch.add_column(sa.Column("destination_path", sa.String(), nullable=True))
    op.execute("UPDATE export_photos SET destination_path = relative_path")
    with op.batch_alter_table("export_photos") as batch:
        batch.alter_column(
            "destination_path", existing_type=sa.String(), existing_nullable=True, nullable=False
        )
        batch.add_column(
            sa.Column("copied", sa.Boolean(), nullable=False, server_default=sa.false())
        )
    op.execute(
        "UPDATE export_photos SET copied = true WHERE error IS NULL "
        "AND export_run_id IN (SELECT id FROM export_runs WHERE status = 'success')"
    )


def downgrade() -> None:
    """Downgrade schema.

    Beide Spalten entfallen; die Zeilen und damit der Nachweis, welche Quellen einst zu welchem
    Lauf gehoerten, bleiben. Auf OpenCloud angelegte Ordner sind davon unberuehrt.
    """
    with op.batch_alter_table("export_photos") as batch:
        batch.drop_column("copied")
        batch.drop_column("destination_path")
