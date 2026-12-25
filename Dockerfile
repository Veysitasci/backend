# FİKİR Backend — Hugging Face Spaces Free Tier (2 vCPU, 16 GB RAM, 50 GB Disk, $0/mo)
FROM python:3.11-slim

# Non-root user required by Hugging Face Spaces
RUN useradd -m -u 1000 user

ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    FLASK_ENV=production \
    PORT=7860 \
    GUNICORN_WORKERS=2 \
    GUNICORN_THREADS=4 \
    GUNICORN_TIMEOUT=120 \
    ENABLE_TELEGRAM_BOT=false \
    ENABLE_DB_REQUEST_LOGGING=false

WORKDIR /app

# System packages for psycopg / Pillow
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    libjpeg62-turbo \
    zlib1g \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python runtime dependencies first for Docker layer caching
COPY --chown=user:user requirements-hf.txt /app/requirements-hf.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /app/requirements-hf.txt

# Copy backend source
COPY --chown=user:user . /app

# Writable runtime directories
RUN mkdir -p /app/logs /app/data /app/uploads/profiles /app/uploads/activities /app/uploads/events && \
    chown -R user:user /app

USER user

EXPOSE 7860

HEALTHCHECK --interval=60s --timeout=10s --start-period=25s --retries=3 \
    CMD curl -fsS http://127.0.0.1:7860/api/health || exit 1

CMD ["gunicorn", "app:app", "--config", "gunicorn.conf.py"]
