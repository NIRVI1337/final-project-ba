from alembic import op

revision = "0002_booking_rules"
down_revision = "0001_base"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute("""
        ALTER TABLE bookings
        ADD COLUMN idempotency_key uuid,
        ADD CONSTRAINT uq_booking_user_key UNIQUE (user_id, idempotency_key),
        ADD CONSTRAINT no_room_overlap EXCLUDE USING gist (
            resource_id WITH =, tstzrange(starts_at, ends_at, '[)') WITH &&
        ) WHERE (status <> 'cancelled')
    """)


def downgrade():
    op.drop_constraint("no_room_overlap", "bookings")
    op.drop_constraint("uq_booking_user_key", "bookings")
    op.drop_column("bookings", "idempotency_key")
