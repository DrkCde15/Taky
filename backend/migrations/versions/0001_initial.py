"""Schema inicial (equivalente ao create_all usado ate aqui).

Revision ID: 0001_initial
Revises:
"""

from alembic import op
import sqlalchemy as sa  # noqa: F401

from core.database import Base
import models.models  # noqa: F401

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # create_all e idempotente: funciona em banco novo e no Neon ja existente.
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
