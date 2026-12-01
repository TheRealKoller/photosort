"""export: Begleitdatei-Art je Zeile und RAW-Wahl samt Zaehlern am Lauf

`export_photos.kind` (NOT NULL, Vorgabe `photo`) unterscheidet Foto-, RAW- und
Bearbeitungsdatei-Zeile. Bestandszeilen sind Fotos: Vor dieser Revision gab es keine andere Art,
und `photo` ist deshalb der einzige richtige Backfill.

`export_runs.include_raw` (NOT NULL, Vorgabe `false`) haelt die Wahl des Ausloesers am Lauf, den
der Worker liest. `raw_count` und `raw_exported_count` (NOT NULL, Vorgabe `0`) zaehlen nur
`kind=raw`; ein Bestandslauf hat nie gelistet und behauptet deshalb keine Zahl.

Die Migration schreibt keine Zeile ins Log - Pfade gehoeren nicht in das CI-Protokoll.

Revision ID: 3b988c63b6cd
Revises: 9bd6dbcb9784
Create Date: 2026-12-01 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3b988c63b6cd"
down_revision: Union[str, Sequence[str], None] = "9bd6dbcb9784"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema - vier Spalten mit Server-Vorgaben, keine Datenwanderung."""
    with op.batch_alter_table("export_photos") as batch:
        batch.add_column(
            sa.Column("kind", sa.String(length=10), nullable=False, server_default="photo")
        )
    with op.batch_alter_table("export_runs") as batch:
        batch.add_column(
            sa.Column("include_raw", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch.add_column(sa.Column("raw_count", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(
            sa.Column("raw_exported_count", sa.Integer(), nullable=False, server_default="0")
        )


def downgrade() -> None:
    """Downgrade schema.

    Alle vier Spalten entfallen; die Zeilen und damit der Nachweis, welche Auswahl einst zu
    welchem Lauf gehoerte, bleiben. Auf OpenCloud liegende Kopien sind davon unberuehrt.
    """
    with op.batch_alter_table("export_runs") as batch:
        batch.drop_column("raw_exported_count")
        batch.drop_column("raw_count")
        batch.drop_column("include_raw")
    with op.batch_alter_table("export_photos") as batch:
        batch.drop_column("kind")
