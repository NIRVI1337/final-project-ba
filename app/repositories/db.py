from sqlalchemy import (BigInteger, Boolean, Column, DateTime, ForeignKey, Integer,
                        MetaData, String, Table, Uuid, func)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import settings

engine = create_async_engine(settings.database_url)
metadata = MetaData()
users = Table(
    "users", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("username", String(64), nullable=False, unique=True),
    Column("password_hash", String, nullable=False),
    Column("is_admin", Boolean, nullable=False),
)
rooms = Table(
    "rooms", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("name", String(120), nullable=False),
    Column("capacity", Integer, nullable=False),
    Column("is_active", Boolean, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)
bookings = Table(
    "bookings", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("resource_id", ForeignKey("rooms.id"), nullable=False),
    Column("user_id", ForeignKey("users.id"), nullable=False),
    Column("starts_at", DateTime(timezone=True), nullable=False),
    Column("ends_at", DateTime(timezone=True), nullable=False),
    Column("status", String(10), nullable=False),
    Column("idempotency_key", Uuid),
    Column("calendar_data_stale", Boolean, nullable=False, server_default="false"),
    Column("comment", String(500)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)

reports = Table(
    "reports", metadata,
    Column("id", BigInteger, primary_key=True),
    Column("starts_at", DateTime(timezone=True), nullable=False),
    Column("ends_at", DateTime(timezone=True), nullable=False),
    Column("rooms", JSONB, nullable=False),
)
