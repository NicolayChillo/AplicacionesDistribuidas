"""Contratos pequenos para desacoplar el dominio de la infraestructura."""

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from typing import Any, Optional, Sequence


# PRINCIPIO I (ISP): cada contrato expone solo las operaciones de su responsabilidad.
class IProductReader(ABC):
    """Contrato de solo lectura para productos."""

    @abstractmethod
    def obtener_por_id(self, product_id: int) -> Optional[Any]:
        raise NotImplementedError

    @abstractmethod
    def listar_todos(self) -> Sequence[Any]:
        raise NotImplementedError


class IProductStockWriter(ABC):
    """Contrato especifico para la lectura con bloqueo y escritura de stock."""

    @abstractmethod
    def obtener_para_actualizar(self, product_id: int) -> Optional[Any]:
        raise NotImplementedError

    @abstractmethod
    def actualizar_stock(self, product: Any, nuevo_stock: int) -> None:
        raise NotImplementedError


class IOrderRepository(ABC):
    """Contrato limitado a operaciones de pedidos."""

    @abstractmethod
    def crear_pedido(self, pedido: Any) -> Any:
        raise NotImplementedError

    @abstractmethod
    def listar_pedidos(self) -> Sequence[Any]:
        raise NotImplementedError


class IUnitOfWork(ABC):
    """Contrato para delimitar transacciones sin filtrar SQLAlchemy al servicio."""

    @abstractmethod
    def transaccion(self) -> AbstractContextManager:
        raise NotImplementedError
