"""traffic theo duong dan de quy ve tac gia bai (F-G-01)

Revision ID: 7a1f3c9d2b10
Revises: 2664a05a9784
Create Date: 2026-12-07 15:00:00
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = '7a1f3c9d2b10'
down_revision: str | None = '2664a05a9784'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('traffic_page_daily',
    sa.Column('website_id', sa.Integer(), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('host', sa.String(length=255), nullable=False),
    sa.Column('page_path', sa.String(length=500), nullable=False),
    sa.Column('ga4_sessions', sa.Integer(), nullable=False),
    sa.Column('ga4_users', sa.Integer(), nullable=False),
    sa.Column('page_views', sa.Integer(), nullable=False),
    sa.Column('post_id', sa.Integer(), nullable=True),
    sa.Column('fanpage_id', sa.Integer(), nullable=True),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('match', sa.String(length=12), nullable=False),
    sa.Column('synced_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['website_id'], ['websites.id'], name=op.f('fk_traffic_page_daily_website_id_websites'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['post_id'], ['posts.id'], name=op.f('fk_traffic_page_daily_post_id_posts'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['fanpage_id'], ['fanpages.id'], name=op.f('fk_traffic_page_daily_fanpage_id_fanpages'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_traffic_page_daily_user_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('website_id', 'date', 'host', 'page_path', name=op.f('pk_traffic_page_daily'))
    )
    with op.batch_alter_table('traffic_page_daily', schema=None) as batch_op:
        batch_op.create_index('ix_tpd_date', ['date'], unique=False)
        batch_op.create_index('ix_tpd_user_date', ['user_id', 'date'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('traffic_page_daily', schema=None) as batch_op:
        batch_op.drop_index('ix_tpd_user_date')
        batch_op.drop_index('ix_tpd_date')

    op.drop_table('traffic_page_daily')
