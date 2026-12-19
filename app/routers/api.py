from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Path, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import AwareDatetime

from app import schemas
from app.services import auth, booking, reports

router = APIRouter(prefix="/api/v1")
bearer = HTTPBearer(auto_error=False)


async def current_user(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    return auth.identify(credentials.credentials if credentials else "")


User = Annotated[tuple[int, bool], Depends(current_user)]
Id = Annotated[int, Path(ge=1)]
Limit = Annotated[int, Query(ge=1)]
Offset = Annotated[int, Query(ge=0)]


@router.get("/health", operation_id="healthCheck")
async def health():
    return {"status": "ok"}


@router.post("/auth/token", operation_id="issueToken")
async def token(data: schemas.TokenRequest) -> schemas.TokenResponse:
    return schemas.TokenResponse(access_token=await auth.login(data.username, data.password))


@router.get("/resources", operation_id="listResources", response_model=schemas.ResourceList)
async def rooms(user: User, limit: Limit = 20, offset: Offset = 0, is_active: bool | None = None):
    return await booking.list_rooms(is_active, limit, offset)


@router.post("/resources", operation_id="createResource", response_model=schemas.Resource, status_code=201)
async def add_room(data: schemas.CreateResourceRequest, response: Response, user: User):
    room = await booking.create_room(user[1], data)
    response.headers["Location"] = f"/api/v1/resources/{room.id}"
    return room


@router.get("/resources/{resource_id}", operation_id="getResource", response_model=schemas.Resource)
async def room(resource_id: Id, user: User):
    return await booking.get_room(resource_id)


@router.get("/resources/{resource_id}/availability", operation_id="getResourceAvailability",
            response_model=schemas.AvailabilityResponse)
async def availability(resource_id: Id, user: User, day: Annotated[date, Query(alias="date")]):
    return await booking.availability(resource_id, day)


@router.post("/bookings", operation_id="createBooking", response_model=schemas.Booking, status_code=201)
async def add_booking(request: Request, data: schemas.CreateBookingRequest, response: Response, user: User,
                      key: Annotated[UUID, Header(alias="Idempotency-Key")]):
    result = await booking.create_booking(user[0], data, key, request.app.state.calendar)
    response.headers["Location"] = f"/api/v1/bookings/{result['id']}"
    return result


@router.get("/bookings", operation_id="listBookings", response_model=schemas.BookingList)
async def bookings(user: User, limit: Limit = 20, offset: Offset = 0,
                   resource_id: int | None = None, status: schemas.BookingStatus | None = None,
                   since: Annotated[AwareDatetime | None, Query(alias="from")] = None,
                   until: Annotated[AwareDatetime | None, Query(alias="to")] = None,
                   sort: str = "starts_at"):
    return await booking.list_bookings(user[0], resource_id, status, since, until, sort, limit, offset)


@router.get("/bookings/{booking_id}", operation_id="getBooking", response_model=schemas.Booking)
async def get_booking(booking_id: Id, user: User):
    return await booking.get_booking(user[0], booking_id)


@router.post("/bookings/{booking_id}/confirm", operation_id="confirmBooking", response_model=schemas.Booking)
async def confirm(booking_id: Id, user: User):
    return await booking.change_status(user[0], booking_id, "confirmed")


@router.post("/bookings/{booking_id}/cancel", operation_id="cancelBooking", response_model=schemas.Booking)
async def cancel(booking_id: Id, user: User):
    return await booking.change_status(user[0], booking_id, "cancelled")


@router.post("/reports", operation_id="createReport", response_model=schemas.Report, status_code=201)
async def create_report(data: schemas.ReportRequest, user: User, response: Response):
    report = await reports.create(data)
    response.headers["Location"] = f"/api/v1/reports/{report.id}"
    return report


@router.get("/reports/{report_id}", operation_id="getReport", response_model=schemas.Report)
async def get_report(report_id: Id, user: User):
    return await reports.get(report_id)
