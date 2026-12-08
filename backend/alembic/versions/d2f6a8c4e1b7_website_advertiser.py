"""websites.advertiser — nha quang cao cua domain (F-04-16, loc pivot F-10-08)

Revision ID: d2f6a8c4e1b7
Revises: c7d3e5a1f9b2
Create Date: 2026-12-07 16:10:00.000000

Cot moi, nullable: site cu de trong, khong anh huong gi.
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = 'd2f6a8c4e1b7'
down_revision: str | None = 'c7d3e5a1f9b2'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table('websites', schema=None) as batch_op:
        batch_op.add_column(sa.Column('advertiser', sa.String(length=120), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('websites', schema=None) as batch_op:
        batch_op.drop_column('advertiser')
