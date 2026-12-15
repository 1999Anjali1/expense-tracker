# ---------- Stage 1: build the Angular app ----------
FROM node:24-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npx ng build

# ---------- Stage 2: the Python API, which also serves the Angular files ----------
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Tesseract reads receipt photos (OCR); tesseract-ocr-eng is its English language pack.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

# Install the packages first (cached unless requirements.txt changes)
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Run as a normal user, not root (safer)
RUN useradd --create-home appuser
COPY --chown=appuser:appuser backend/ ./
COPY --chown=appuser:appuser --from=frontend /frontend/dist/frontend/browser ./static
USER appuser

EXPOSE 8000
# Update the database to the latest migration, then start the server on $PORT (Render) or 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
