FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    ZONINGIQ_REQUIRE_API_KEY=true \
    ZONINGIQ_SEED_ON_STARTUP=false

WORKDIR /srv/zoningiq

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY templates ./templates
COPY static ./static
COPY migrations ./migrations
COPY alembic.ini pyproject.toml ./

RUN useradd --create-home --shell /bin/bash zoningiq \
    && chown -R zoningiq:zoningiq /srv/zoningiq
USER zoningiq

EXPOSE 8000

CMD ["sh", "-c", "python -m alembic upgrade head && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000"]
