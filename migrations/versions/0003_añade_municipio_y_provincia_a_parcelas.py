"""añade municipio y provincia a parcelas

Revisión: 0003 (anterior: 0002)
Creada: 2026-11-27 13:42:48.522475
"""
from typing import Sequence, Union

import sqlalchemy as sa
import sqlmodel
from alembic import op


revision: str = '0003'
down_revision: Union[str, None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('parcels', schema=None) as batch_op:
        batch_op.add_column(sa.Column('province', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
        batch_op.add_column(sa.Column('municipality', sqlmodel.sql.sqltypes.AutoString(), nullable=True))

    # Conserva las parcelas antiguas sin inventar su municipio ni provincia.
    op.execute("UPDATE parcels SET province = '' WHERE province IS NULL")
    op.execute("UPDATE parcels SET municipality = '' WHERE municipality IS NULL")

    with op.batch_alter_table('parcels', schema=None) as batch_op:
        batch_op.alter_column('province', existing_type=sqlmodel.sql.sqltypes.AutoString(), nullable=False)
        batch_op.alter_column('municipality', existing_type=sqlmodel.sql.sqltypes.AutoString(), nullable=False)


def downgrade() -> None:
    with op.batch_alter_table('parcels', schema=None) as batch_op:
        batch_op.drop_column('municipality')
        batch_op.drop_column('province')
