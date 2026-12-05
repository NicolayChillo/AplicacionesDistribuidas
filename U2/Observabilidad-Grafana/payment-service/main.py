"""payment-service: procesa pagos y simula latencia o fallos.

Puerto: 8001
Endpoints:
    POST /payments -> aprueba, demora o rechaza un pago (según el payload)
    GET  /health   -> estado del servicio
"""

import asyncio
import logging
import random
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, status
from opentelemetry import metrics, trace
from opentelemetry.trace import Status, StatusCode
from pydantic import BaseModel, Field

from telemetry import SERVICE_NAME, configure_logging, get_trace_id, log_context

# Debe ejecutarse antes de crear la app para que todos los logs sean JSON.
configure_logging()
logger = logging.getLogger(SERVICE_NAME)

tracer = trace.get_tracer(SERVICE_NAME)
meter = metrics.get_meter(SERVICE_NAME)

payments_processed = meter.create_counter(
    name="payments.processed",
    description="Cantidad de pagos procesados por payment-service",
    unit="1",
)


class PaymentDeclinedError(Exception):
    """Error de negocio simulado: la tarjeta fue rechazada."""


class PaymentRequest(BaseModel):
    """Datos que envía order-service para procesar un pago."""

    order_id: str = Field(..., min_length=1, examples=["ORD-1A2B3C4D"])
    user_id: str = Field(..., min_length=1, examples=["ana"])
    amount: float = Field(..., examples=[120.50])
    fail: bool = Field(default=False, description="Simula un rechazo de tarjeta.")
    slow: bool = Field(default=False, description="Simula latencia de 1.5 a 3 s.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "Servicio iniciado",
        extra={"event": "service.started", "port": 8001},
    )
    yield
    logger.info("Servicio detenido", extra={"event": "service.stopped"})


app = FastAPI(
    title="Payment Service",
    description="Microservicio de pagos para la demo de observabilidad con Grafana LGTM.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.post("/payments")
async def process_payment(payment: PaymentRequest) -> dict:
    """Procesa un pago y simula latencia o errores según los parámetros."""
    with log_context(payment.order_id, payment.user_id):
        server_span = trace.get_current_span()
        server_span.set_attribute("order.id", payment.order_id)
        server_span.set_attribute("user.id", payment.user_id)
        server_span.set_attribute("payment.amount", payment.amount)

        logger.info(
            "Pago recibido; iniciando procesamiento",
            extra={
                "event": "payment.received",
                "amount": payment.amount,
                "fail": payment.fail,
                "slow": payment.slow,
            },
        )

        # Span manual de negocio: permite marcar el fallo como ERROR aunque la
        # respuesta HTTP sea 4xx. La instrumentación de FastAPI marca los spans
        # servidor 4xx como "unset"; este span hijo queda rojo en Tempo.
        with tracer.start_as_current_span(
            "payment.charge",
            record_exception=False,
            set_status_on_exception=False,
        ) as charge_span:
            charge_span.set_attribute("order.id", payment.order_id)
            charge_span.set_attribute("payment.amount", payment.amount)

            try:
                if payment.amount <= 0:
                    raise ValueError("El monto del pago debe ser mayor que cero")

                if payment.fail:
                    raise PaymentDeclinedError(
                        "Tarjeta rechazada por el banco emisor (simulación)"
                    )

                simulated_latency_ms = 0
                if payment.slow or payment.amount > 500:
                    # Se usa asyncio.sleep (equivalente no bloqueante a
                    # time.sleep) para no detener el event loop de FastAPI.
                    delay_seconds = round(random.uniform(1.5, 3.0), 2)
                    simulated_latency_ms = int(delay_seconds * 1000)

                    charge_span.set_attribute(
                        "payment.simulated_latency_ms", simulated_latency_ms
                    )
                    charge_span.add_event(
                        "payment.latency_simulated",
                        {"delay_seconds": delay_seconds},
                    )
                    logger.warning(
                        "Simulando latencia en el pago (monto > 500 o slow=true)",
                        extra={
                            "event": "payment.latency_simulated",
                            "delay_seconds": delay_seconds,
                            "amount": payment.amount,
                        },
                    )
                    await asyncio.sleep(delay_seconds)

                payment_id = f"PAY-{uuid.uuid4().hex[:8].upper()}"
                payments_processed.add(1, {"status": "approved"})
                logger.info(
                    "Pago aprobado",
                    extra={
                        "event": "payment.approved",
                        "payment_id": payment_id,
                        "amount": payment.amount,
                        "simulated_latency_ms": simulated_latency_ms,
                    },
                )

                return {
                    "payment_id": payment_id,
                    "order_id": payment.order_id,
                    "user_id": payment.user_id,
                    "amount": payment.amount,
                    "status": "approved",
                    "latency_ms": simulated_latency_ms,
                    "processed_at": datetime.now(timezone.utc).isoformat(),
                    "trace_id": get_trace_id(),
                }

            except PaymentDeclinedError as exc:
                payments_processed.add(1, {"status": "declined"})
                charge_span.record_exception(exc)
                charge_span.set_status(Status(StatusCode.ERROR, str(exc)))
                charge_span.add_event("payment.declined", {"reason": str(exc)})

                logger.error(
                    "Pago rechazado (fallo simulado)",
                    extra={
                        "event": "payment.declined",
                        "amount": payment.amount,
                        "reason": str(exc),
                    },
                    exc_info=True,
                )

                raise HTTPException(
                    status_code=status.HTTP_402_PAYMENT_REQUIRED,
                    detail={
                        "order_id": payment.order_id,
                        "status": "declined",
                        "error": "payment_declined",
                        "message": str(exc),
                        "trace_id": get_trace_id(),
                    },
                ) from exc

            except ValueError as exc:
                payments_processed.add(1, {"status": "invalid"})
                charge_span.record_exception(exc)
                charge_span.set_status(Status(StatusCode.ERROR, str(exc)))

                logger.error(
                    "Pago inválido: monto no permitido",
                    extra={
                        "event": "payment.invalid",
                        "amount": payment.amount,
                        "reason": str(exc),
                    },
                    exc_info=True,
                )

                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "order_id": payment.order_id,
                        "status": "invalid",
                        "error": "invalid_amount",
                        "message": str(exc),
                        "trace_id": get_trace_id(),
                    },
                ) from exc


@app.get("/health")
async def health() -> dict:
    """Health check simple para Docker Compose."""
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
