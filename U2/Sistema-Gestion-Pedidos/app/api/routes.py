"""Rutas HTTP para autenticacion, inventario y pedidos."""

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.application.order_service import OrderService
from app.application.pricing import RegularPricing, VipPricing
from app.domain.models import (
    LoginRequest,
    OrderCreateRequest,
    OrderResponse,
    Product,
    ProductResponse,
    TokenResponse,
)
from app.infrastructure.auth import autenticar_usuario, crear_token_acceso, obtener_usuario_actual
from app.infrastructure.database import get_db
from app.infrastructure.observability import registrar_pedido_fallido, registrar_pedido_exitoso
from app.infrastructure.repositories import (
    SQLAlchemyOrderRepository,
    SQLAlchemyProductRepository,
    SQLAlchemyUnitOfWork,
)

router = APIRouter()


@router.post("/auth/login", response_model=TokenResponse, tags=["autenticacion"])
def login(datos: LoginRequest):
    """Intercambia credenciales validas por un JWT."""
    usuario = autenticar_usuario(datos)
    return TokenResponse(access_token=crear_token_acceso(usuario["username"]))


@router.get("/products", response_model=list[ProductResponse], tags=["productos"])
def listar_productos(db: Session = Depends(get_db)):
    """Lista productos y stock actual; esta ruta es publica."""
    return SQLAlchemyProductRepository(db).listar_todos()


@router.post("/orders", response_model=OrderResponse, tags=["pedidos"])
def crear_pedido(
    datos: OrderCreateRequest,
    usuario: dict[str, Any] = Depends(obtener_usuario_actual),
    db: Session = Depends(get_db),
):
    """Crea un pedido autenticado con estrategia regular o VIP."""
    producto_repo = SQLAlchemyProductRepository(db)
    order_repo = SQLAlchemyOrderRepository(db)
    pricing = VipPricing() if datos.tipo_cliente == "vip" else RegularPricing()
    servicio = OrderService(producto_repo, order_repo, pricing, SQLAlchemyUnitOfWork(db))
    try:
        pedido = servicio.crear_pedido(
            product_id=datos.product_id,
            cantidad=datos.cantidad,
            cliente=usuario["username"],
            simular_fallo=datos.simular_fallo,
            tipo_cliente=datos.tipo_cliente,
        )
        registrar_pedido_exitoso()
        return pedido
    except Exception:
        registrar_pedido_fallido()
        raise


@router.get("/orders", response_model=list[OrderResponse], tags=["pedidos"])
def listar_pedidos(
    usuario: dict[str, Any] = Depends(obtener_usuario_actual),
    db: Session = Depends(get_db),
):
    """Lista pedidos confirmados; esta ruta requiere JWT."""
    return SQLAlchemyOrderRepository(db).listar_pedidos()
