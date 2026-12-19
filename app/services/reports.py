from sqlalchemy.exc import IntegrityError

from app.repositories import queries
from app.repositories.db import engine, reports
from app.services.errors import DomainError


async def create(data):
    if data.starts_at >= data.ends_at:
        raise DomainError("VALIDATION_ERROR", "Проверьте период", [
            {"field": "ends_at", "issue": "business_rule", "message": "Конец должен быть позже начала"}
        ])
    async with engine.begin() as conn:
        rooms = await queries.room_hours(conn, data.starts_at, data.ends_at)
        try:
            return await queries.create(conn, reports, dict(data.model_dump(), rooms=rooms))
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise DomainError("REPORT_EXISTS", "Отчёт за этот период уже сохранён") from exc
            raise


async def get(report_id):
    async with engine.connect() as conn:
        report = await queries.by_id(conn, reports, report_id)
    if report is None:
        raise DomainError("NOT_FOUND", "Отчёт не найден")
    return report
