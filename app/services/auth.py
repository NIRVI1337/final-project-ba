import asyncio
from datetime import datetime, timedelta, timezone

import jwt
from werkzeug.security import check_password_hash

from app.config import settings
from app.repositories import queries
from app.repositories.db import engine
from app.services.errors import DomainError


async def login(username, password):
    async with engine.connect() as conn:
        user = await queries.find_user(conn, username)
    if user is None or not await asyncio.to_thread(check_password_hash, user.password_hash, password):
        raise DomainError("UNAUTHORIZED", "Неверный логин или пароль")
    expires = datetime.now(timezone.utc) + timedelta(hours=1)
    return jwt.encode({"sub": str(user.id), "admin": user.is_admin, "exp": expires},
                      settings.jwt_secret, algorithm="HS256")


def identify(token):
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"],
                            options={"require": ["sub", "admin", "exp"]})
        return int(claims["sub"]), claims["admin"]
    except (jwt.InvalidTokenError, ValueError):
        raise DomainError("UNAUTHORIZED", "Требуется действующий токен") from None
