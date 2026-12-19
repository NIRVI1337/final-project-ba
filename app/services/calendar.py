import asyncio
import random

import httpx


class Calendar:
    def __init__(self, client):
        self.client = client
        self.days = {}
        self.lock = asyncio.Lock()

    async def workday(self, day):
        async with self.lock:
            if day in self.days:
                return self.days[day], False
            for attempt in range(3):
                try:
                    reply = await self.client.get(day.strftime("%Y%m%d"))
                    if reply.status_code == 200 and reply.text.strip() in ("0", "1"):
                        self.days[day] = reply.text.strip() == "0"
                        return self.days[day], False
                    if reply.status_code < 500:
                        break
                except (httpx.NetworkError, httpx.TimeoutException, httpx.RemoteProtocolError):
                    pass
                if attempt < 2:
                    await asyncio.sleep(0.1 * 2**attempt + random.uniform(0, 0.05))
            return day.weekday() < 5, True
