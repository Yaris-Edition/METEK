"""Sprint 2: durable callback orders

Revision ID: 0002_callback_orders
Revises: 0001_catalog
"""
from alembic import op
import sqlalchemy as sa
revision = '0002_callback_orders'
down_revision = '0001_catalog'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('callback_orders',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('name', sa.String(60), nullable=False),
        sa.Column('phone', sa.String(20), nullable=False),
        sa.Column('created_at', sa.String(40), nullable=False),
        sa.Column('mail_status', sa.String(16), nullable=False),
        sa.Column('mail_error', sa.String(100), nullable=True),
    )

def downgrade():
    op.drop_table('callback_orders')
