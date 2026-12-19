from datetime import datetime, time, timedelta, timezone

from app.repositories import queries
from app.repositories.db import bookings, engine, rooms
from app.services.errors import DomainError


async def require_room(conn, room_id):
    room = await queries.by_id(conn, rooms, room_id)
    if room is None:
        raise DomainError("NOT_FOUND", "Переговорка не найдена")
    return room


async def get_room(room_id):
    async with engine.connect() as conn:
        return await require_room(conn, room_id)


async def list_rooms(active, limit, offset):
    async with engine.connect() as conn:
        return await queries.room_page(conn, active, limit, offset)


async def create_room(is_admin, data):
    if not is_admin:
        raise DomainError("FORBIDDEN", "Создать переговорку может только администратор")
    async with engine.begin() as conn:
        return await queries.create(conn, rooms, data.model_dump())


async def create_booking(user_id, data):
    if data.starts_at >= data.ends_at:
        message = "Конец брони должен быть позже начала"
        raise DomainError("VALIDATION_ERROR", message, [
            {"field": "ends_at", "issue": "business_rule", "message": message}
        ])
    async with engine.begin() as conn:
        room = await require_room(conn, data.resource_id)
        if not room.is_active:
            raise DomainError("RESOURCE_INACTIVE", "Переговорка отключена")
        values = dict(data.model_dump(), user_id=user_id, status="pending")
        return await queries.create(conn, bookings, values)


async def owned_booking(conn, user_id, booking_id, lock=False):
    booking = await queries.by_id(conn, bookings, booking_id, lock)
    if booking is None:
        raise DomainError("NOT_FOUND", "Бронь не найдена")
    if booking.user_id != user_id:
        raise DomainError("FORBIDDEN", "Операция доступна только владельцу брони")
    return booking


async def get_booking(user_id, booking_id):
    async with engine.connect() as conn:
        return await owned_booking(conn, user_id, booking_id)


async def change_status(user_id, booking_id, new_status):
    async with engine.begin() as conn:
        booking = await owned_booking(conn, user_id, booking_id, lock=True)
        if booking.status == "cancelled" or booking.status == new_status:
            raise DomainError("INVALID_STATE", "Бронь уже находится в конечном или запрошенном состоянии")
        return await queries.change_status(conn, booking_id, new_status)


async def list_bookings(user_id, room_id, state, since, until, sort, limit, offset):
    if sort not in ("starts_at", "-starts_at", "created_at", "-created_at"):
        raise DomainError("INVALID_REQUEST", "Недопустимое значение sort")
    async with engine.connect() as conn:
        return await queries.booking_page(conn, user_id, room_id, state, since, until, sort, limit, offset)


async def availability(room_id, day):
    start = datetime.combine(day, time.min, timezone(timedelta(hours=3)))
    end = start + timedelta(days=1)
    async with engine.connect() as conn:
        room = await require_room(conn, room_id)
        slots = []
        if room.is_active:
            cursor = start
            for left, right in await queries.occupied(conn, room_id, start, end):
                if cursor < left:
                    slots.append({"starts_at": cursor, "ends_at": left})
                cursor = max(cursor, right)
            if cursor < end:
                slots.append({"starts_at": cursor, "ends_at": end})
    return {"resource_id": room_id, "date": day, "slots": slots}
