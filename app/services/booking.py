from datetime import datetime, time, timedelta, timezone

from sqlalchemy.exc import IntegrityError

from app.repositories import queries
from app.repositories.db import bookings, engine, rooms, users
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


def validate_interval(data):
    start = data.starts_at.astimezone(timezone.utc)
    duration = data.ends_at.astimezone(timezone.utc) - start
    errors = []
    if start <= datetime.now(timezone.utc):
        errors.append(("starts_at", "Начало брони должно быть в будущем"))
    if start.minute % 15 or start.second or start.microsecond:
        errors.append(("starts_at", "Начало брони должно быть кратно 15 минутам"))
    if not timedelta(minutes=15) <= duration <= timedelta(hours=8):
        errors.append(("ends_at", "Длительность брони должна быть от 15 минут до 8 часов"))
    if errors:
        raise DomainError("VALIDATION_ERROR", "Проверьте интервал брони", [
            {"field": field, "issue": "business_rule", "message": message}
            for field, message in errors
        ])


async def replay_booking(conn, user_id, key, fields):
    existing = await queries.booking_by_key(conn, user_id, key)
    if existing is None:
        return None
    if any(existing[name] != value for name, value in fields.items()):
        raise DomainError("IDEMPOTENCY_MISMATCH", "Ключ использован с другими данными")
    return dict(existing, status="pending")


async def check_calendar(data, calendar):
    moscow = timezone(timedelta(hours=3))
    first = data.starts_at.astimezone(moscow).date()
    last = (data.ends_at.astimezone(moscow) - timedelta(microseconds=1)).date()
    stale = False
    for offset in range((last - first).days + 1):
        day = first + timedelta(days=offset)
        working, approximate = await calendar.workday(day)
        if not working:
            field = "starts_at" if day == first else "ends_at"
            raise DomainError("NON_WORKING_DAY", "Бронь захватывает нерабочий день", [
                {"field": field, "issue": "business_rule", "message": f"{day} — нерабочий день"}
            ])
        stale = stale or approximate
    return stale


async def create_booking(user_id, data, key, calendar):
    fields = data.model_dump()
    async with engine.connect() as conn:
        replay = await replay_booking(conn, user_id, key, fields)
    if replay is not None:
        return replay

    validate_interval(data)
    stale = await check_calendar(data, calendar)

    async with engine.begin() as conn:
        await queries.by_id(conn, users, user_id, lock=True)
        # За время ожидания календаря тот же ключ мог сохранить другой запрос.
        replay = await replay_booking(conn, user_id, key, fields)
        if replay is not None:
            return replay
        validate_interval(data)
        room = await require_room(conn, data.resource_id)
        if not room.is_active:
            raise DomainError("RESOURCE_INACTIVE", "Переговорка отключена")
        if await queries.occupied(conn, room.id, data.starts_at, data.ends_at):
            raise DomainError("SLOT_TAKEN", "Это время уже занято")
        if await queries.active_count(conn, user_id) >= 5:
            raise DomainError("BOOKING_LIMIT_REACHED", "У сотрудника уже пять активных броней")

        values = dict(fields, calendar_data_stale=stale, user_id=user_id, status="pending", idempotency_key=key)
        try:
            return await queries.create(conn, bookings, values)
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23P01":
                raise DomainError("SLOT_TAKEN", "Это время уже занято") from exc
            raise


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
