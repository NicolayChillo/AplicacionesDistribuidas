FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py telemetry.py ./

EXPOSE 8001

# opentelemetry-instrument configura trazas, métricas y logs OTLP y carga
# automáticamente las instrumentaciones de FastAPI, httpx y logging.
CMD ["opentelemetry-instrument", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001", "--no-access-log"]
