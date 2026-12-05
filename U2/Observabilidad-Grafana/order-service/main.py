"""order-service: recibe pedidos y coordina el pago con payment-service.

Puerto: 8000
Endpoints:
    POST /orders  -> crea un pedido y llama a payment-service
    GET  /health  -> estado del servicio
"""

import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, HTTPException, status
from opentelemetry import metrics, trace
from opentelemetry.trace import Status, StatusCode
from pydantic import BaseModel, Field

from telemetry import SERVICE_NAME, configure_logging, get_trace_id, log_context

# Debe ejecutarse antes de crear la app para que todos los logs sean JSON.
configure_logging()
logger = logging.getLogger(SERVICE_NAME)

# El tracer y el meter usan los providers globales que configuró
# `opentelemetry-instrument` al arrancar el contenedor.
tracer = trace.get_tracer(SERVICE_NAME)
meter = metrics.get_meter(SERVICE_NAME)

orders_created = meter.create_counter(
    name="orders.created",
    description="Cantidad de pedidos procesados por order-service",
    unit="1",
)

PAYMENT_SERVICE_URL = os.getenv("PAYMENT_SERVICE_URL", "http://localhost:8001").rstrip("/")

# Un único cliente reutiliza conexiones. La instrumentación de httpx propaga
# automáticamente el contexto W3C (traceparent) hacia payment-service.
http_client = httpx.AsyncClient(base_url=PAYMENT_SERVICE_URL, timeout=15.0)


class OrderRequest(BaseModel):
    """Datos necesarios para crear un pedido."""

    user_id: str = Field(..., min_length=1, examples=["ana"])
    amount: float = Field(..., examples=[120.50])
    fail: bool = Field(
        default=False,
        description="Pide a payment-service simular un pago rechazado (ERROR).",
    )
    slow: bool = Field(
        default=False,
        description="Pide a payment-service simular latencia (WARNING).",
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "Servicio iniciado",
        extra={
            "event": "service.started",
            "port": 8000,
            "payment_service_url": PAYMENT_SERVICE_URL,
        },
    )
    yield
    await http_client.aclose()
    logger.info("Servicio detenido", extra={"event": "service.stopped"})


app = FastAPI(
    title="Order Service",
    description="Microservicio de pedidos para la demo de observabilidad con Grafana LGTM.",
    version="1.0.0",
    lifespan=lifespan,
)


def _safe_response_body(response: httpx.Response) -> object:
    """Devuelve el cuerpo JSON del error o el texto plano si no es JSON."""
    try:
        return response.json()
    except ValueError:
        return response.text


@app.post("/orders", status_code=status.HTTP_201_CREATED)
async def create_order(order: OrderRequest) -> dict:
    """Crea un pedido y solicita el pago al servicio downstream."""
    order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"

    # Atributos de negocio en el span servidor creado por FastAPI.
    span = trace.get_current_span()
    span.set_attribute("order.id", order_id)
    span.set_attribute("user.id", order.user_id)
    span.set_attribute("order.amount", order.amount)
    span.set_attribute("order.fail_requested", order.fail)
    span.set_attribute("order.slow_requested", order.slow)

    with log_context(order_id, order.user_id):
        logger.info(
            "Pedido recibido; consultando payment-service",
            extra={
                "event": "order.received",
                "amount": order.amount,
                "fail": order.fail,
                "slow": order.slow,
            },
        )

        payment_payload = {
            "order_id": order_id,
            "user_id": order.user_id,
            "amount": order.amount,
            "fail": order.fail,
            "slow": order.slow,
        }

        try:
            response = await http_client.post("/payments", json=payment_payload)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            payment_error = _safe_response_body(exc.response)
            orders_created.add(1, {"status": "failed"})

            # El error queda registrado en el span para verlo en Tempo.
            span.record_exception(exc)
            span.set_status(
                Status(
                    StatusCode.ERROR,
                    f"payment-service respondió con HTTP {exc.response.status_code}",
                )
            )
            logger.error(
                "Pedido rechazado: payment-service devolvió un error",
                extra={
                    "event": "order.payment_failed",
                    "payment_status": exc.response.status_code,
                    "payment_error": payment_error,
                },
                exc_info=True,
            )

            # 502: el fallo ocurrió en un servicio downstream.
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={
                    "order_id": order_id,
                    "status": "payment_failed",
                    "payment_status": exc.response.status_code,
                    "payment_error": payment_error,
                    "trace_id": get_trace_id(),
                },
            ) from exc
        except httpx.RequestError as exc:
            orders_created.add(1, {"status": "failed"})
            span.record_exception(exc)
            span.set_status(
                Status(StatusCode.ERROR, "No se pudo contactar a payment-service")
            )
            logger.error(
                "Pedido fallido: no se pudo contactar a payment-service",
                extra={
                    "event": "order.payment_unreachable",
                    "payment_service_url": PAYMENT_SERVICE_URL,
                },
                exc_info=True,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "order_id": order_id,
                    "status": "payment_unreachable",
                    "error": str(exc),
                    "trace_id": get_trace_id(),
                },
            ) from exc

        payment = response.json()
        orders_created.add(1, {"status": "success"})
        logger.info(
            "Pedido confirmado",
            extra={
                "event": "order.completed",
                "amount": order.amount,
                "payment_id": payment.get("payment_id"),
                "payment_status": payment.get("status"),
                "simulated_latency_ms": payment.get("latency_ms", 0),
            },
        )

        return {
            "order_id": order_id,
            "user_id": order.user_id,
            "amount": order.amount,
            "status": "confirmed",
            "payment": payment,
            "trace_id": get_trace_id(),
        }


@app.get("/health")
async def health() -> dict:
    """Health check simple para Docker Compose."""
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
