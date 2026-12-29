FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PANTRY_ENV=production \
    PANTRY_HOST=0.0.0.0 \
    PANTRY_DATABASE_PATH=/app/data/pantry.sqlite3 \
    PANTRY_WEB_ROOT=/app/web

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY app ./app
COPY web ./web
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir ".[server]" \
    && groupadd --system pantry \
    && useradd --system --gid pantry --home-dir /app --shell /usr/sbin/nologin pantry \
    && mkdir -p /app/data \
    && chown -R pantry:pantry /app

USER pantry
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1

CMD ["gunicorn", "--bind=0.0.0.0:8000", "--workers=2", "--threads=4", "--timeout=30", "--max-requests=1000", "--max-requests-jitter=100", "--access-logfile=-", "--error-logfile=-", "pantry_personal_and_neighbourhood_tracking_resource_yard.wsgi:application"]
