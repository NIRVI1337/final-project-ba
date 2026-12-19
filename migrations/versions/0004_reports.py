from alembic import op

revision = "0004_reports"
down_revision = "0003_calendar"


def upgrade():
    op.execute("""CREATE TABLE reports (
        id bigserial PRIMARY KEY, starts_at timestamptz NOT NULL,
        ends_at timestamptz NOT NULL, rooms jsonb NOT NULL,
        UNIQUE(starts_at, ends_at), CHECK (ends_at > starts_at))""")


def downgrade():
    op.drop_table("reports")
