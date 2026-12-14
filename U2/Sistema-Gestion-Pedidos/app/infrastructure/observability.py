"""Configuracion de logs, trazas, metricas e instrumentacion automatica."""

import inspect
import os
from functools import wraps

import logfire
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi import routing as fastapi_routing
from fastapi.dependencies import utils as fastapi_dependency_utils
from sqlalchemy.engine import Engine

load_dotenv()

_orders_success = None
_orders_failed = None


def configurar_observabilidad(app: FastAPI, engine: Engine) -> None:
    """Configura Logfire e instrumenta solicitudes y consultas SQL."""
    global _orders_success, _orders_failed
    token = os.getenv("LOGFIRE_TOKEN")
    send_setting = os.getenv("LOGFIRE_SEND_TO_LOGFIRE", "if-token-present")
    logfire.configure(
        token=token,
        send_to_logfire=send_setting,
        service_name="mini-tienda-pedidos-api",
        environment=os.getenv("APP_ENV", "local"),
        distributed_tracing=False,
    )

   # OBSERVABILIDAD: conserva el solver original para llamadas de lifespan sin request.
    original_solve_dependencies = fastapi_dependency_utils.solve_dependencies
    logfire.instrument_fastapi(app, excluded_urls=r"/health|/favicon\.ico")
    _proteger_solver_sin_request(original_solve_dependencies)
    logfire.instrument_sqlalchemy(engine)
    # OBSERVABILIDAD: contadores separados permiten seguir pedidos exitosos y fallidos.
    _orders_success = logfire.metric_counter("mini_tienda.orders.success", unit="1", description="Pedidos confirmados")
    _orders_failed = logfire.metric_counter("mini_tienda.orders.failed", unit="1", description="Pedidos fallidos")

def _proteger_solver_sin_request(original_solver) -> None:
    """Evita acceder a request.scope en lifespan sin alterar peticiones HTTP reales."""
    original_parameters = inspect.signature(original_solver).parameters
    positional_parameters = [
        parameter.name
        for parameter in original_parameters.values()
        if parameter.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    request_position = positional_parameters.index("request") if "request" in positional_parameters else None
    modules = (fastapi_dependency_utils, fastapi_routing)
    patched_solvers = {
        getattr(module, "solve_dependencies", None)
        for module in modules
        if getattr(module, "solve_dependencies", None) is not None
        and getattr(module, "solve_dependencies", None) is not original_solver
    }

    for patched_solver in patched_solvers:
        @wraps(patched_solver)
        async def safe_solve_dependencies(*args, _patched_solver=patched_solver, **kwargs):
            request = kwargs.get("request")
            if "request" not in kwargs and request_position is not None and request_position < len(args):
                request = args[request_position]

            if request is None:
                # OBSERVABILIDAD: lifespan no es una solicitud HTTP y no necesita el parche de Logfire.
                return await original_solver(*args, **kwargs)

            # OBSERVABILIDAD: las solicitudes reales siguen pasando por el solver instrumentado.
            return await _patched_solver(*args, **kwargs)

        for module in modules:
            if getattr(module, "solve_dependencies", None) is patched_solver:
                module.solve_dependencies = safe_solve_dependencies


def registrar_pedido_exitoso() -> None:
    """Incrementa la metrica de pedidos confirmados si Logfire esta listo."""
    if _orders_success is not None:
        _orders_success.add(1)


def registrar_pedido_fallido() -> None:
    """Incrementa la metrica de pedidos fallidos si Logfire esta listo."""
    if _orders_failed is not None:
        _orders_failed.add(1)
