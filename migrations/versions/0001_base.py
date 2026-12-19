from alembic import op
import sqlalchemy as sa

revision = "0001_base"
down_revision = None


def upgrade():
    op.execute("""CREATE TABLE users (
        id bigserial PRIMARY KEY, username varchar(64) UNIQUE NOT NULL,
        password_hash text NOT NULL, is_admin boolean NOT NULL
    )""")
    op.execute("""CREATE TABLE rooms (
        id bigserial PRIMARY KEY, name varchar(120) NOT NULL,
        capacity integer NOT NULL CHECK (capacity BETWEEN 1 AND 500),
        is_active boolean NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("""CREATE TABLE bookings (
        id bigserial PRIMARY KEY, resource_id bigint NOT NULL REFERENCES rooms,
        user_id bigint NOT NULL REFERENCES users, starts_at timestamptz NOT NULL,
        ends_at timestamptz NOT NULL CHECK (ends_at > starts_at),
        status varchar(10) NOT NULL CHECK (status IN ('pending','confirmed','cancelled')),
        comment varchar(500), created_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.create_index("ix_bookings_user_start", "bookings", ["user_id", "starts_at"])
    op.create_index("ix_bookings_user_created", "bookings", ["user_id", "created_at"])
    op.create_index("ix_bookings_room_start", "bookings", ["resource_id", "starts_at"])
    accounts = sa.table("users", sa.column("username", sa.String),
                        sa.column("password_hash", sa.String), sa.column("is_admin", sa.Boolean))
    op.bulk_insert(accounts, [
        {"username": "alice", "is_admin": False,
         "password_hash": "pbkdf2:sha256:1000000$9ff7cfeb9234a788a99842994b3dccdc$5bdc8264420de3a1bf2f1f8a21e42aea835e48f35e3d6c1978931c3b1425c575"},
        {"username": "bob", "is_admin": False,
         "password_hash": "pbkdf2:sha256:1000000$3fbb1785884e1170612f37a9f605c670$fb81b8c929b346dd421206d1d72e339a4e73f26fbfaf9afdfd760a009aff1050"},
        {"username": "admin", "is_admin": True,
         "password_hash": "pbkdf2:sha256:1000000$539023a378112569c6f5b7dc5e44c542$6ad4b1069a8378546a2425a381f598cae24c4792726a29c3fd9a31731c900213"},
    ])


def downgrade():
    op.drop_table("bookings")
    op.drop_table("rooms")
    op.drop_table("users")
