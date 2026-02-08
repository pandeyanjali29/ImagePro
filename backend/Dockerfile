FROM python:3.12-slim

WORKDIR /app

# Install system dependencies for Pillow
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    libjpeg62-turbo-dev \
    libwebp-dev \
    zlib1g-dev \
    libtiff-dev && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Create temp directories
RUN mkdir -p /tmp/imagepro_uploads /tmp/imagepro_processed

# Run as non-root user
RUN useradd -m appuser && chown -R appuser:appuser /app /tmp/imagepro_uploads /tmp/imagepro_processed
USER appuser

EXPOSE 8000

# Production: gunicorn with uvicorn workers
# WORKERS and ENV are set via env_file in docker-compose
CMD ["sh", "-c", "gunicorn app.main:app --bind 0.0.0.0:8000 --workers ${WORKERS:-4} --worker-class uvicorn.workers.UvicornWorker --access-logfile - --error-logfile -"]
