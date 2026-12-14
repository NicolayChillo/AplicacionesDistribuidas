"""Modelos persistentes y esquemas de entrada y salida de la API."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


class Product(Base):
    """Producto persistido con su precio e inventario disponible."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    nombre: Mapped[str] = mapped_column(String(120), nullable=False)
    descripcion: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    precio: Mapped[float] = mapped_column(Float, nullable=False)
    stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Order(Base):
    """Pedido confirmado junto con los datos usados para calcular su total."""

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    cantidad: Mapped[int] = mapped_column(Integer, nullable=False)
    cliente: Mapped[str] = mapped_column(String(120), nullable=False)
    tipo_cliente: Mapped[str] = mapped_column(String(20), nullable=False)
    precio_unitario: Mapped[float] = mapped_column(Float, nullable=False)
    total: Mapped[float] = mapped_column(Float, nullable=False)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class LoginRequest(BaseModel):
    usuario: str = Field(min_length=1)
    password: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    descripcion: Optional[str]
    precio: float
    stock: int


class OrderCreateRequest(BaseModel):
    product_id: int = Field(gt=0)
    cantidad: int = Field(gt=0)
    tipo_cliente: Literal["regular", "vip"] = "regular"
    simular_fallo: bool = False


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    cantidad: int
    cliente: str
    tipo_cliente: str
    precio_unitario: float
    total: float
    fecha: datetime
