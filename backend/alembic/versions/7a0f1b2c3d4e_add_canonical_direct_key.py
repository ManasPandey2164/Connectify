"""add_canonical_direct_key

Revision ID: 7a0f1b2c3d4e
Revises: 594b2bf54701
Create Date: 2026-10-30 14:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7a0f1b2c3d4e'
down_revision: Union[str, Sequence[str], None] = '594b2bf54701'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add direct_key column as nullable
    with op.batch_alter_table('conversations', schema=None) as batch_op:
        batch_op.add_column(sa.Column('direct_key', sa.String(length=75), nullable=True))

    # 2. Data migration & safe deduplication of existing conversations
    conn = op.get_bind()
    conv_participants = conn.execute(
        sa.text("SELECT conversation_id, user_id FROM conversation_participants ORDER BY joined_at ASC")
    ).fetchall()

    conv_to_users = {}
    for conv_id, user_id in conv_participants:
        conv_to_users.setdefault(conv_id, set()).add(user_id)

    seen_keys = {}  # direct_key -> canonical_conv_id
    for conv_id, users in conv_to_users.items():
        if len(users) == 2:
            u_list = sorted(list(users))
            key = f"{u_list[0]}:{u_list[1]}"
            if key not in seen_keys:
                seen_keys[key] = conv_id
                conn.execute(
                    sa.text("UPDATE conversations SET direct_key = :key WHERE id = :conv_id"),
                    {"key": key, "conv_id": conv_id},
                )
            else:
                # Merge duplicate conversation into canonical_conv_id
                canonical_id = seen_keys[key]
                conn.execute(
                    sa.text("UPDATE messages SET conversation_id = :canonical_id WHERE conversation_id = :dup_id"),
                    {"canonical_id": canonical_id, "dup_id": conv_id},
                )
                conn.execute(
                    sa.text("DELETE FROM conversation_participants WHERE conversation_id = :dup_id"),
                    {"dup_id": conv_id},
                )
                conn.execute(
                    sa.text("DELETE FROM conversations WHERE id = :dup_id"),
                    {"dup_id": conv_id},
                )

    # 3. Create unique index
    with op.batch_alter_table('conversations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_conversations_direct_key'), ['direct_key'], unique=True)


def downgrade() -> None:
    with op.batch_alter_table('conversations', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_conversations_direct_key'))
        batch_op.drop_column('direct_key')

