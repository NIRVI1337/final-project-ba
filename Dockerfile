FROM python:3.12.12-slim AS build
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.12.12-slim
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
RUN useradd --system --no-create-home api
COPY --from=build /opt/venv /opt/venv
COPY app app
COPY stub_calendar stub_calendar
COPY migrations migrations
COPY alembic.ini .
USER api
CMD ["sh", "-ec", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
