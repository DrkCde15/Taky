"""Participantes externos em reunioes e equipe opcional.

Revision ID: 0003_meeting_guests
Revises: 0002_meetings
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_meeting_guests"
down_revision = "0002_meetings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("meetings") as batch:
        batch.alter_column("team_id", existing_type=sa.Integer(), nullable=True)

    inspector = sa.inspect(op.get_bind())
    columns = {c["name"]: c for c in inspector.get_columns("meeting_participants")}
    # Cada alteracao em batch separada: o SQLite recria a tabela e o Alembic
    # detecta ciclo se duas colunas forem adicionadas no mesmo batch.
    if columns.get("user_id", {}).get("nullable") is False:
        with op.batch_alter_table("meeting_participants") as batch:
            batch.alter_column("user_id", existing_type=sa.Integer(), nullable=True)
    if "name" not in columns:
        with op.batch_alter_table("meeting_participants") as batch:
            batch.add_column(sa.Column("name", sa.String(100), nullable=True))
    if "email" not in columns:
        with op.batch_alter_table("meeting_participants") as batch:
            batch.add_column(sa.Column("email", sa.String(255), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("meeting_participants") as batch:
        batch.drop_column("email")
        batch.drop_column("name")
        batch.alter_column("user_id", existing_type=sa.Integer(), nullable=False)

    with op.batch_alter_table("meetings") as batch:
        batch.alter_column("team_id", existing_type=sa.Integer(), nullable=False)
