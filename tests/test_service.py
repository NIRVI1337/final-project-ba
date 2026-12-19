from datetime import datetime, timedelta, timezone

import pytest

from acceptance.conftest import admin, alice, anon, booking_payload, idem, resource, slot

pytestmark = pytest.mark.asyncio


def period():
    now = datetime.now(timezone.utc)
    return {"starts_at": now.isoformat(), "ends_at": (now + timedelta(hours=1)).isoformat()}


async def test_report_requires_login(anon):
    assert (await anon.post("/reports", json=period())).status_code == 401


async def test_report_period(alice):
    body = period()
    body["ends_at"] = body["starts_at"]
    assert (await alice.post("/reports", json=body)).status_code == 422


async def test_duplicate_report(alice):
    body = period()
    assert (await alice.post("/reports", json=body)).status_code == 201
    repeat = await alice.post("/reports", json=body)
    assert repeat.status_code == 409
    assert repeat.json()["error"]["code"] == "REPORT_EXISTS"


async def test_empty_room_hours(alice, resource):
    reply = await alice.post("/reports", json=period())
    assert {"resource_id": resource["id"], "hours": 0} in reply.json()["rooms"]


async def test_partial_hours_snapshot(alice, resource):
    body = slot(resource["id"], minutes=60)
    booking = await alice.post("/bookings", json=body, headers=idem())
    start = datetime.fromisoformat(body["starts_at"]) + timedelta(minutes=30)
    # Уникальная верхняя граница позволяет повторять тест на той же базе.
    end = start + timedelta(hours=1, microseconds=datetime.now().microsecond)
    report = await alice.post("/reports", json={"starts_at": start.isoformat(), "ends_at": end.isoformat()})
    assert report.status_code == 201
    assert {"resource_id": resource["id"], "hours": 0.5} in report.json()["rooms"]
    await alice.post(f"/bookings/{booking.json()['id']}/cancel")
    saved = await alice.get(f"/reports/{report.json()['id']}")
    assert saved.json() == report.json()


async def test_unknown_report(alice):
    assert (await alice.get("/reports/9223372036854775807")).status_code == 404


@pytest.mark.parametrize("minutes", [15, 480])
async def test_duration_boundaries(alice, resource, minutes):
    response = await alice.post("/bookings", json=slot(resource["id"], minutes=minutes), headers=idem())
    assert response.status_code == 201


async def test_seconds_in_start(alice, booking_payload):
    start = datetime.fromisoformat(booking_payload["starts_at"])
    booking_payload["starts_at"] = start.replace(second=1).isoformat()
    assert (await alice.post("/bookings", json=booking_payload, headers=idem())).status_code == 422


async def test_offset_equivalent_replay(alice, booking_payload):
    key = idem()
    created = await alice.post("/bookings", json=booking_payload, headers=key)
    assert created.status_code == 201
    for field in ("starts_at", "ends_at"):
        instant = datetime.fromisoformat(booking_payload[field])
        booking_payload[field] = instant.astimezone(timezone.utc).isoformat()
    replay = await alice.post("/bookings", json=booking_payload, headers=key)
    assert replay.status_code == 201
    assert replay.json() == created.json()


@pytest.mark.parametrize(("minutes", "expected"), [(30, 201), (45, 422)])
async def test_friday_midnight(alice, resource, minutes, expected):
    moscow = timezone(timedelta(hours=3))
    start = datetime.now(moscow) + timedelta(days=7)
    start += timedelta(days=(4 - start.weekday()) % 7)
    start = start.replace(hour=23, minute=30, second=0, microsecond=0)
    body = {"resource_id": resource["id"], "starts_at": start.isoformat(),
            "ends_at": (start + timedelta(minutes=minutes)).isoformat()}
    reply = await alice.post("/bookings", json=body, headers=idem())
    assert reply.status_code == expected
    if expected == 422:
        assert reply.json()["error"]["code"] == "NON_WORKING_DAY"
