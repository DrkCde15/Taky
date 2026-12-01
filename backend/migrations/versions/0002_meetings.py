"""Reunioes do calendario.

Revision ID: 0002_meetings
Revises: 0001_initial
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_meetings"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A revisao 0001 usa create_all: em bancos ja existentes as tabelas de
    # reunioes podem ja ter sido criadas por main.py.
    existing = set(sa.inspect(op.get_bind()).get_table_names())
    if "meetings" in existing:
        return

    op.create_table(
        "meetings",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("starts_at", sa.DateTime(), nullable=False, index=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("creator_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("team_id", sa.Integer(), sa.ForeignKey("teams.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_table(
        "meeting_participants",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column(
            "meeting_id",
            sa.Integer(),
            sa.ForeignKey("meetings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.UniqueConstraint("meeting_id", "user_id", name="uq_meeting_user"),
    )


def downgrade() -> None:
    op.drop_table("meeting_participants")
    op.drop_table("meetings")
