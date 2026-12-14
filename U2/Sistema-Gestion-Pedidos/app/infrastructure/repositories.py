"""Implementaciones SQLAlchemy de los contratos del dominio."""

from typing import Optional, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.interfaces import IOrderRepository, IProductReader, IProductStockWriter, IUnitOfWork
from app.domain.models import Order, Product


class SQLAlchemyProductRepository(IProductReader, IProductStockWriter):
    """Adaptador de productos que implementa lectura y escritura de stock."""

    def __init__(self, session: Session):
        self.session = session

    def obtener_por_id(self, product_id: int) -> Optional[Product]:
        return self.session.get(Product, product_id)

    def listar_todos(self) -> Sequence[Product]:
        return list(self.session.scalars(select(Product).order_by(Product.id)).all())

    def obtener_para_actualizar(self, product_id: int) -> Optional[Product]:
        # AISLAMIENTO ACID: with_for_update bloquea la fila durante la transaccion.
        statement = select(Product).where(Product.id == product_id).with_for_update()
        return self.session.scalar(statement)

    def actualizar_stock(self, product: Product, nuevo_stock: int) -> None:
        product.stock = nuevo_stock
        self.session.add(product)


class SQLAlchemyOrderRepository(IOrderRepository):
    """Adaptador de persistencia limitado a pedidos."""

    def __init__(self, session: Session):
        self.session = session

    def crear_pedido(self, pedido: Order) -> Order:
        self.session.add(pedido)
        self.session.flush()
        return pedido

    def listar_pedidos(self) -> Sequence[Order]:
        return list(self.session.scalars(select(Order).order_by(Order.id.desc())).all())


class SQLAlchemyUnitOfWork(IUnitOfWork):
    """Adaptador que delimita begin, commit y rollback de SQLAlchemy."""

    def __init__(self, session: Session):
        self.session = session

    def transaccion(self):
        return self.session.begin()
