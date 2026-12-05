"""Configuración de observabilidad para payment-service.

Este módulo se encarga de dos cosas:

1. Dar formato JSON a los logs e incluir el contexto de la petición:
   trace_id, span_id, service_name, order_id y user_id.
2. Exponer helpers para propagar el contexto de negocio durante una petición.

Las trazas y métricas se configuran automáticamente con el comando
``opentelemetry-instrument`` (ver Dockerfile). El handler de logs OTLP lo
instala ``opentelemetry-instrumentation-logging``; aquí solo le aplicamos el
mismo formato JSON para que el cuerpo del log que llega a Loki sea legible y
parseable.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Iterator

from opentelemetry import trace
from opentelemetry.instrumentation.logging.handler import LoggingHandler

SERVICE_NAME = os.getenv("OTEL_SERVICE_NAME", "payment-service")

# ContextVars: cada petición asíncrona tiene su propio contexto, por lo que
# estos valores no se mezclan entre peticiones concurrentes.
_order_id: ContextVar[str | None] = ContextVar("order_id", default=None)
_user_id: ContextVar[str | None] = ContextVar("user_id", default=None)

# Atributos que logging crea por su cuenta. No queremos volcarlos todos al JSON.
_RESERVED_ATTRS = frozenset(
    {
        "args",
        "asctime",
        "color_message",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "message",
        "module",
        "msecs",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
        # Los inyecta opentelemetry-instrumentation-logging.
        "otelTraceID",
        "otelSpanID",
        "otelTraceSampled",
        "otelServiceName",
    }
)


class JsonFormatter(logging.Formatter):
    """Formatter que produce una línea JSON por cada evento de log."""

    def format(self, record: logging.LogRecord) -> str:
        span_context = trace.get_current_span().get_span_context()
        trace_id = format(span_context.trace_id, "032x") if span_context.is_valid else None
        span_id = format(span_context.span_id, "016x") if span_context.is_valid else None

        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "service_name": SERVICE_NAME,
            "logger": record.name,
            "message": record.getMessage(),
            "trace_id": trace_id,
            "span_id": span_id,
            "order_id": getattr(record, "order_id", None) or _order_id.get(),
            "user_id": getattr(record, "user_id", None) or _user_id.get(),
        }

        # Campos pasados con logger.info(..., extra={...}). Se agregan al nivel
        # superior del JSON para que Loki los pueda consultar con | json.
        for key, value in vars(record).items():
            if key not in _RESERVED_ATTRS and key not in {"order_id", "user_id"}:
                payload[key] = value

        if record.exc_info and record.exc_info[0] is not None:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging() -> None:
    """Configura logs JSON en stdout y en el exportador OTLP."""
    root = logging.getLogger()
    root.setLevel(logging.INFO)

    formatter = JsonFormatter()

    # Handler de consola: útil para `docker compose logs -f`.
    already_configured = any(
        getattr(handler, "_app_json_handler", False) for handler in root.handlers
    )
    if not already_configured:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        console_handler._app_json_handler = True  # type: ignore[attr-defined]
        root.addHandler(console_handler)

    # El handler OTLP ya fue instalado por la auto-instrumentación. Le damos el
    # mismo formato para que el cuerpo enviado a Loki también sea JSON.
    for handler in root.handlers:
        if isinstance(handler, LoggingHandler):
            handler.setFormatter(formatter)

    # Evita ruido de librerías HTTP; los spans ya muestran esas llamadas.
    logging.getLogger("httpx").setLevel(logging.WARNING)


def get_trace_id() -> str | None:
    """Devuelve el trace_id actual en formato hexadecimal de 32 caracteres."""
    span_context = trace.get_current_span().get_span_context()
    if not span_context.is_valid:
        return None
    return format(span_context.trace_id, "032x")


@contextmanager
def log_context(order_id: str, user_id: str) -> Iterator[None]:
    """Asocia order_id y user_id a todos los logs de la petición actual."""
    order_token = _order_id.set(order_id)
    user_token = _user_id.set(user_id)
    try:
        yield
    finally:
        _user_id.reset(user_token)
        _order_id.reset(order_token)
