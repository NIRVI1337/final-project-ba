from alembic import op

revision = "0003_calendar"
down_revision = "0002_booking_rules"


def upgrade():
    op.execute("ALTER TABLE bookings ADD calendar_data_stale boolean NOT NULL DEFAULT false")


def downgrade():
    op.drop_column("bookings", "calendar_data_stale")
