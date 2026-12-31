# Single container: FastAPI serves the JSON API *and* the console SPA.
FROM python:3.12-slim

ENV PYTHONPATH=/app/backend \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY backend ./backend
COPY frontend ./frontend
COPY rules ./rules
COPY data ./data
COPY docs ./docs
COPY Makefile README.md ./

# regenerate the synthetic world at build time so the image is self-contained
RUN python data/generator/generate.py

# Render (and most container hosts) assign a port at runtime and route to it.
# Shell form so ${PORT} is expanded; the default keeps `docker run -p 8000:8000` working.
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=4s --retries=3 \
  CMD python -c "import os,urllib.request;urllib.request.urlopen(f\"http://127.0.0.1:{os.environ.get('PORT','8000')}/api/health\")"

CMD ["sh", "-c", "exec uvicorn agentshield.api.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
