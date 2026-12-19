from sqlalchemy import func, insert, select, update

from app.repositories.db import bookings, rooms, users


async def find_user(conn, username):
    result = await conn.execute(select(users).where(users.c.username == username))
    return result.mappings().one_or_none()


async def by_id(conn, table, row_id, lock=False):
    query = select(table).where(table.c.id == row_id)
    if lock:
        query = query.with_for_update()
    return (await conn.execute(query)).mappings().one_or_none()


async def create(conn, table, values):
    query = insert(table).values(**values).returning(table)
    return (await conn.execute(query)).mappings().one()


async def change_status(conn, booking_id, new_status):
    query = (update(bookings).where(bookings.c.id == booking_id)
             .values(status=new_status).returning(bookings))
    return (await conn.execute(query)).mappings().one()


async def page(conn, query, order, limit, offset):
    limit = min(limit, 100)
    total = await conn.scalar(select(func.count()).select_from(query.subquery()))
    result = await conn.execute(query.order_by(*order).limit(limit).offset(offset))
    data = result.mappings().all()
    return {"data": data, "pagination": {"total": total, "limit": limit,
            "offset": offset, "has_more": offset + len(data) < total}}


async def room_page(conn, active, limit, offset):
    query = select(rooms)
    if active is not None:
        query = query.where(rooms.c.is_active == active)
    return await page(conn, query, [rooms.c.id], limit, offset)


async def booking_page(conn, user_id, room_id, state, since, until, sort, limit, offset):
    query = select(bookings).where(bookings.c.user_id == user_id)
    if room_id is not None:
        query = query.where(bookings.c.resource_id == room_id)
    if state is not None:
        query = query.where(bookings.c.status == state)
    if since is not None:
        query = query.where(bookings.c.starts_at >= since)
    if until is not None:
        query = query.where(bookings.c.starts_at < until)
    column = bookings.c[sort.lstrip("-")]
    order = column.desc() if sort.startswith("-") else column.asc()
    return await page(conn, query, [order, bookings.c.id], limit, offset)


async def occupied(conn, room_id, start, end):
    query = select(bookings.c.starts_at, bookings.c.ends_at).where(
        bookings.c.resource_id == room_id, bookings.c.status != "cancelled",
        bookings.c.starts_at < end, bookings.c.ends_at > start,
    ).order_by(bookings.c.starts_at)
    return (await conn.execute(query)).all()


async def booking_by_key(conn, user_id, key):
    query = select(bookings).where(bookings.c.user_id == user_id,
                                   bookings.c.idempotency_key == key)
    return (await conn.execute(query)).mappings().one_or_none()


async def active_count(conn, user_id):
    query = select(func.count()).select_from(bookings).where(
        bookings.c.user_id == user_id, bookings.c.status != "cancelled",
        bookings.c.ends_at > func.clock_timestamp(),
    )
    return await conn.scalar(query)
