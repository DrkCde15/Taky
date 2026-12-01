"""Token publico para download do .ics das reunioes.

Revision ID: 0005_meeting_ics
Revises: 0004_availability
"""

from alembic import op
import sqlalchemy as sa
import secrets

revision = "0005_meeting_ics"
down_revision = "0004_availability"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("meetings")}
    if "ics_token" in columns:
        return
    op.add_column("meetings", sa.Column("ics_token", sa.String(64), nullable=True))
    bind = op.get_bind()
    for meeting_id in [row[0] for row in bind.execute(sa.text("SELECT id FROM meetings"))]:
        bind.execute(
            sa.text("UPDATE meetings SET ics_token=:token WHERE id=:id"),
            {"token": secrets.token_urlsafe(24), "id": meeting_id},
        )


def downgrade() -> None:
    op.drop_column("meetings", "ics_token")
