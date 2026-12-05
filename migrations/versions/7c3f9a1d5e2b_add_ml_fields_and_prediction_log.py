"""add ML profile fields and prediction_log

Revision ID: 7c3f9a1d5e2b
Revises: 230154df0ee0
Create Date: 2026-11-13 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7c3f9a1d5e2b'
down_revision = '230154df0ee0'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('profiles', schema=None) as batch_op:
        batch_op.add_column(sa.Column('cgpa', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('internships', sa.Integer(), server_default='0', nullable=False))
        batch_op.add_column(sa.Column('projects', sa.Integer(), server_default='0', nullable=False))
        batch_op.add_column(sa.Column('certifications', sa.Integer(), server_default='0', nullable=False))

    op.create_table('prediction_log',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('model_name', sa.String(length=40), nullable=False),
    sa.Column('model_version', sa.String(length=20), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('features', sa.JSON(), nullable=False),
    sa.Column('output', sa.JSON(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_prediction_log_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_prediction_log'))
    )
    with op.batch_alter_table('prediction_log', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_prediction_log_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_prediction_log_model_name'), ['model_name'], unique=False)


def downgrade():
    with op.batch_alter_table('prediction_log', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_prediction_log_model_name'))
        batch_op.drop_index(batch_op.f('ix_prediction_log_created_at'))

    op.drop_table('prediction_log')
    with op.batch_alter_table('profiles', schema=None) as batch_op:
        batch_op.drop_column('certifications')
        batch_op.drop_column('projects')
        batch_op.drop_column('internships')
        batch_op.drop_column('cgpa')
