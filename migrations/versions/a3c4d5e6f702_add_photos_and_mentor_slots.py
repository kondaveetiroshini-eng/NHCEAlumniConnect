"""add profile photos and mentoring session slots

Revision ID: a3c4d5e6f702
Revises: 9b2e3d4f5a61
Create Date: 2026-11-14 19:14:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a3c4d5e6f702'
down_revision = '9b2e3d4f5a61'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('profiles', schema=None) as batch_op:
        batch_op.add_column(sa.Column('photo', sa.String(length=64), server_default='', nullable=False))

    op.create_table('mentor_slots',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('alumni_id', sa.Integer(), nullable=False),
    sa.Column('starts_at', sa.DateTime(), nullable=False),
    sa.Column('duration_minutes', sa.Integer(), nullable=False),
    sa.Column('place', sa.String(length=200), nullable=False),
    sa.Column('meet_url', sa.String(length=300), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('student_id', sa.Integer(), nullable=True),
    sa.Column('topic', sa.String(length=300), nullable=False),
    sa.Column('booked_at', sa.DateTime(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['alumni_id'], ['users.id'], name=op.f('fk_mentor_slots_alumni_id_users'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['student_id'], ['users.id'], name=op.f('fk_mentor_slots_student_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_mentor_slots'))
    )
    with op.batch_alter_table('mentor_slots', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_mentor_slots_alumni_id'), ['alumni_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_mentor_slots_starts_at'), ['starts_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_mentor_slots_student_id'), ['student_id'], unique=False)


def downgrade():
    with op.batch_alter_table('mentor_slots', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_mentor_slots_student_id'))
        batch_op.drop_index(batch_op.f('ix_mentor_slots_starts_at'))
        batch_op.drop_index(batch_op.f('ix_mentor_slots_alumni_id'))
    op.drop_table('mentor_slots')
    with op.batch_alter_table('profiles', schema=None) as batch_op:
        batch_op.drop_column('photo')
