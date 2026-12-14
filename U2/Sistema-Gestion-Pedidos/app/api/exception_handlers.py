"""Manejadores globales que convierten errores en respuestas JSON estables."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.domain.exceptions import (
    CredencialesInvalidasError,
    ErrorTransaccionError,
    ProductoNoEncontradoError,
    StockInsuficienteError,
)

logger = logging.getLogger("mini_tienda")


def registrar_manejadores(app: FastAPI) -> None:
    """Registra el manejo centralizado de excepciones del sistema."""

    @app.exception_handler(ProductoNoEncontradoError)
    async def producto_no_encontrado(request: Request, exc: ProductoNoEncontradoError):
        return JSONResponse(status_code=404, content={"error": "producto_no_encontrado", "mensaje": str(exc)})

    @app.exception_handler(StockInsuficienteError)
    async def stock_insuficiente(request: Request, exc: StockInsuficienteError):
        return JSONResponse(status_code=409, content={"error": "stock_insuficiente", "mensaje": str(exc)})

    @app.exception_handler(ErrorTransaccionError)
    async def error_transaccion(request: Request, exc: ErrorTransaccionError):
        return JSONResponse(status_code=500, content={"error": "error_transaccion", "mensaje": str(exc)})

    @app.exception_handler(CredencialesInvalidasError)
    async def credenciales_invalidas(request: Request, exc: CredencialesInvalidasError):
        return JSONResponse(status_code=401, content={"error": "credenciales_invalidas", "mensaje": str(exc)})

    @app.exception_handler(Exception)
    async def error_general(request: Request, exc: Exception):
        # MANEJO DE EXCEPCIONES: se registra el detalle interno y se devuelve un mensaje limpio.
        logger.exception("Error interno no controlado", exc_info=exc)
        return JSONResponse(status_code=500, content={"error": "error_interno", "mensaje": "Ocurrio un error interno"})
