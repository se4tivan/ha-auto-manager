FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first so Docker can cache this layer.
COPY pyproject.toml README.md ./
COPY backend/app ./backend/app
RUN pip install --no-cache-dir .

# Runtime data is mounted as a volume in docker-compose.yml.
RUN mkdir -p /app/data/exports /app/data/backups /app/data/documents

EXPOSE 8650

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8650/api/v1/health', timeout=4)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8650"]
