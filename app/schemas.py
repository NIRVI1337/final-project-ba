from datetime import date, datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

BookingStatus = Literal["pending", "confirmed", "cancelled"]


class TokenRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class CreateResourceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    capacity: int = Field(ge=1, le=500)
    is_active: bool = True


class Resource(CreateResourceRequest):
    id: int
    created_at: datetime


class CreateBookingRequest(BaseModel):
    resource_id: int = Field(ge=1)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    comment: str | None = Field(default=None, max_length=500)


class Booking(CreateBookingRequest):
    calendar_data_stale: bool
    id: int
    user_id: int
    status: BookingStatus
    created_at: datetime


class Pagination(BaseModel):
    total: int
    limit: int
    offset: int
    has_more: bool


class ResourceList(BaseModel):
    data: list[Resource]
    pagination: Pagination


class BookingList(BaseModel):
    data: list[Booking]
    pagination: Pagination


class AvailabilitySlot(BaseModel):
    starts_at: datetime
    ends_at: datetime


class AvailabilityResponse(BaseModel):
    resource_id: int
    date: date
    slots: list[AvailabilitySlot]


class ReportRequest(BaseModel):
    starts_at: AwareDatetime
    ends_at: AwareDatetime


class RoomHours(BaseModel):
    resource_id: int
    hours: float


class Report(ReportRequest):
    id: int
    rooms: list[RoomHours]
