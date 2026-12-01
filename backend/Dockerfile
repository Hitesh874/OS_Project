# ==============================================================================
# AI-OS Doctor - Backend Service Container Image
# Multi-stage production build on lightweight Python 3.12 slim
# ==============================================================================

FROM python:3.12-slim AS runtime

# 1. System dependencies for compilation, PostgreSQL drivers, and container health checks
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# 2. Environment variables for deterministic execution and Python pathing
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PORT=8000

WORKDIR /app

# 3. Layer cache: install backend and ML dependencies first
COPY backend/requirements.txt /app/backend/requirements.txt
COPY ml/requirements.txt /app/ml/requirements.txt

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /app/backend/requirements.txt -r /app/ml/requirements.txt

# 4. Copy application source trees
COPY backend /app/backend
COPY ml /app/ml
COPY simulations /app/simulations
COPY agent /app/agent

# 5. Non-root least-privilege security principle
RUN useradd --create-home --shell /bin/bash appuser && \
    chown -R appuser:appuser /app

USER appuser

# 6. Expose default service port
EXPOSE 8000

# 7. Automated container health check
HEALTHCHECK --interval=15s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

# 8. Service execution entrypoint
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]

