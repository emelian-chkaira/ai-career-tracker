"""Remember which job e-mails were archived in Gmail

Revision ID: 0019
Revises: 0018
"""

import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("mail_events", sa.Column("archived_at", sa.DateTime(timezone=True)))


def downgrade():
    op.drop_column("mail_events", "archived_at")
