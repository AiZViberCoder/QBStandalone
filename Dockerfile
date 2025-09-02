# Use Python 3.11 alpine for better security and smaller size
FROM python:3.11-alpine

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PORT=8000

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apk add --no-cache --virtual .build-deps \
        build-base \
        postgresql-dev \
        gcc \
        musl-dev \
        libffi-dev \
    && apk add --no-cache \
        curl \
        netcat-openbsd \
        postgresql-client \
    && rm -rf /var/cache/apk/*

# Copy requirements first to leverage Docker cache
COPY requirements.in .
COPY requirements-dev.in .
COPY requirements.txt .
COPY requirements-dev.txt .

# Install Python dependencies using pip-tools for a consistent environment
RUN pip install --no-cache-dir --upgrade pip pip-tools \
    && pip-sync requirements.txt \
    && apk del .build-deps

# Copy application code
COPY ./app /app/app
COPY ./alembic /app/alembic
COPY ./alembic.ini /app/
COPY ./main.py /app/
COPY ./main_minimal.py /app/
COPY ./main_ultra_minimal.py /app/
COPY ./main_with_auth.py /app/

# Copy validation and startup scripts
COPY ./scripts /app/scripts

# Create required directories
RUN mkdir -p /app/logs /app/backups

# Create non-root user for security
RUN adduser -D -s /bin/ash appuser \
    && chown -R appuser:appuser /app \
    && chmod -R 755 /app
USER appuser

# Expose port
EXPOSE 8000

# Health check with enhanced validation
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD python3 /app/scripts/prestart_validation.py --level basic --output json > /dev/null 2>&1 && \
        curl -f http://localhost:8000/api/v1/health || exit 1

# Run the application using the startup script
CMD ["/app/scripts/startup.sh"]