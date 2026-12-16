"""personen_markierung: beliebig viele Personen, Markierung `consider_in_album`, Indizes auf `person_id`

`persons.consider_in_album` (BOOLEAN NOT NULL DEFAULT false) wird angelegt und fuer alle bei der
Migration vorhandenen Personen auf `true` gesetzt. Danach entfallen `slot`, `ck_persons_slot` und
`uq_persons_slot`; `UNIQUE(name_key)` bleibt. Drei Indizes auf `person_id` beschleunigen
Entfernen, Personenfilter und Schwerpunktbildung. Kein anderer Spaltensatz aendert sich; Namen,
Referenzen, Erkennungen und Korrekturen bleiben unangetastet. Kein Datenwert erscheint in der
Ausgabe.

Der Downgrade bricht laut ab, sobald mehr als zwei Personen vorhanden sind, bevor er etwas
aendert. Bei hoechstens zwei Personen vergibt er `slot` in `id`-Reihenfolge als 1..n, stellt die
alten Regeln wieder her und entfernt Spalte und Indizes. Die Markierung geht dabei verloren.

Revision ID: 38a3149713d5
Revises: 3b988c63b6cd
Create Date: 2026-12-16 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "38a3149713d5"
down_revision: Union[str, Sequence[str], None] = "3b988c63b6cd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_INDEXES = (
    ("ix_person_references_person_id", "person_references"),
    ("ix_photo_person_detections_person_id", "photo_person_detections"),
    ("ix_photo_person_corrections_person_id", "photo_person_corrections"),
)


def upgrade() -> None:
    """Upgrade schema: Markierung anlegen und backfillen, Slot entfernen, Indizes anlegen."""
    with op.batch_alter_table("persons") as batch:
        batch.add_column(
            sa.Column(
                "consider_in_album",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
    op.execute(sa.text("UPDATE persons SET consider_in_album = true"))
    with op.batch_alter_table("persons") as batch:
        batch.drop_constraint("ck_persons_slot", type_="check")
        batch.drop_constraint("uq_persons_slot", type_="unique")
        batch.drop_column("slot")
    for index_name, table in _INDEXES:
        op.create_index(index_name, table, ["person_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema: nur bei hoechstens zwei Personen; sonst lauter Abbruch ohne Aenderung."""
    bind = op.get_bind()
    count = bind.execute(sa.text("SELECT COUNT(*) FROM persons")).scalar_one()
    if count > 2:
        raise RuntimeError(
            "Downgrade abgebrochen: mehr als zwei Personen vorhanden, der Slot wuerde Personen "
            "verlieren."
        )

    for index_name, table in reversed(_INDEXES):
        op.drop_index(index_name, table_name=table)

    rows = bind.execute(sa.text("SELECT id FROM persons ORDER BY id")).scalars().all()
    with op.batch_alter_table("persons") as batch:
        batch.add_column(sa.Column("slot", sa.SmallInteger(), nullable=True))
    for slot, person_id in enumerate(rows, start=1):
        bind.execute(
            sa.text("UPDATE persons SET slot = :slot WHERE id = :person_id"),
            {"slot": slot, "person_id": person_id},
        )
    with op.batch_alter_table("persons") as batch:
        batch.alter_column("slot", existing_type=sa.SmallInteger(), nullable=False)
        batch.create_check_constraint("ck_persons_slot", "slot IN (1, 2)")
        batch.create_unique_constraint("uq_persons_slot", ["slot"])
        batch.drop_column("consider_in_album")
