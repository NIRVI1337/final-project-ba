import asyncio
import logging
from contextlib import asynccontextmanager, suppress

import httpx
from sqlalchemy.exc import SQLAlchemyError
from app.config import settings
from app.repositories.queries import expire_pending
from app.services.calendar import Calendar
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.repositories.db import engine
from app.routers.api import router
from app.services.errors import DomainError


async def cleanup():
    while True:
        try:
            async with engine.begin() as conn:
                await expire_pending(conn)
        except SQLAlchemyError:
            logging.exception("Ошибка автоотмены броней")
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(base_url=settings.calendar_base_url,
                                 timeout=httpx.Timeout(1.0, connect=0.5)) as client:
        app.state.calendar = Calendar(client)
        task = asyncio.create_task(cleanup())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            await engine.dispose()


app = FastAPI(title="Бронирование переговорных", lifespan=lifespan)
app.include_router(router)

codes = {
    "INVALID_REQUEST": 400, "UNAUTHORIZED": 401, "FORBIDDEN": 403,
    "NOT_FOUND": 404, "RESOURCE_INACTIVE": 409, "INVALID_STATE": 409,
    "SLOT_TAKEN": 409, "IDEMPOTENCY_MISMATCH": 409, "BOOKING_LIMIT_REACHED": 409,
    "REPORT_EXISTS": 409, "NON_WORKING_DAY": 422,
    "VALIDATION_ERROR": 422,
}


def error_response(status, code, message, details):
    payload = {"code": code, "message": message, "details": details, "request_id": uuid4().hex}
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else {}
    return JSONResponse({"error": payload}, status_code=status, headers=headers)


@app.exception_handler(DomainError)
async def domain_error(request: Request, exc: DomainError):
    return error_response(codes[exc.code], exc.code, str(exc), exc.details)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    details = []
    issues = {"missing": "required", "greater_than_equal": "minimum", "less_than_equal": "maximum",
              "string_too_long": "maximum", "string_too_short": "minimum", "literal_error": "enum"}
    for error in exc.errors():
        path = ""
        for part in error["loc"][1:]:
            path += f"[{part}]" if isinstance(part, int) else ("." if path else "") + part
        details.append({"field": path, "issue": issues.get(error["type"], "format"),
                        "message": error["msg"]})
    return error_response(422, "VALIDATION_ERROR", "Проверьте параметры запроса", details)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    code = "NOT_FOUND" if exc.status_code == 404 else "INVALID_REQUEST"
    return error_response(exc.status_code, code, str(exc.detail), [])


@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception):
    return error_response(500, "INTERNAL_ERROR", "Внутренняя ошибка сервиса", [])
