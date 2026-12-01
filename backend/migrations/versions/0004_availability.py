"""Horarios de disponibilidade para agendamento.

Revision ID: 0004_availability
Revises: 0003_meeting_guests
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_availability"
down_revision = "0003_meeting_guests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "availabilities" in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "availabilities",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.String(5), nullable=False),
        sa.Column("end_time", sa.String(5), nullable=False),
        sa.Column("slot_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.UniqueConstraint("user_id", "weekday", name="uq_availability_user_day"),
    )


def downgrade() -> None:
    op.drop_table("availabilities")
