"""media_files + body bai viet chuyen sang HTML (F-G-02, F-G-13)

Revision ID: b4e8d1a6c2f3
Revises: 7a1f3c9d2b10
Create Date: 2026-12-07 16:00:00

Du lieu: bai CHUA DANG ma body con la markdown / van ban tron (AI viet truoc day,
hoac go tay vao o textarea cu) duoc doi sang HTML da loc. Bai da dang thi khong
dung toi — noi dung tren WordPress da co dinh, doi trong DB chi lam lech hai ben.
Downgrade khong doi nguoc HTML ve markdown (khong co cach doi nguoc khong mat).
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = 'b4e8d1a6c2f3'
down_revision: str | None = '7a1f3c9d2b10'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('media_files',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('path', sa.String(length=255), nullable=False),
    sa.Column('original_name', sa.String(length=255), nullable=True),
    sa.Column('mime', sa.String(length=40), nullable=False),
    sa.Column('size', sa.Integer(), nullable=False),
    sa.Column('uploaded_by_id', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['uploaded_by_id'], ['users.id'], name=op.f('fk_media_files_uploaded_by_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_media_files')),
    sa.UniqueConstraint('path', name=op.f('uq_media_files_path'))
    )

    from app.services.content_html import text_word_count, to_post_html

    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT id, body FROM posts "
            "WHERE status != 'published' AND body IS NOT NULL AND body != ''"
        )
    ).all()
    for pid, body in rows:
        html = to_post_html(body)
        if html != body:
            bind.execute(
                sa.text("UPDATE posts SET body = :b, word_count = :w WHERE id = :i"),
                {"b": html, "w": text_word_count(html), "i": pid},
            )


def downgrade() -> None:
    op.drop_table('media_files')
