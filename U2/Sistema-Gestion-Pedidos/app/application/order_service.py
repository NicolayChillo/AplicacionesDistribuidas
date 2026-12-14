"""Caso de uso que coordina pedidos sin depender de detalles de persistencia."""

from contextlib import ExitStack

import logfire

from app.application.pricing import PricingStrategy
from app.domain.exceptions import ErrorTransaccionError, ProductoNoEncontradoError, StockInsuficienteError
from app.domain.interfaces import IOrderRepository, IProductStockWriter, IUnitOfWork
from app.domain.models import Order


class OrderService:
    """Coordina la validacion, el stock, el precio y la creacion del pedido."""

    # PRINCIPIO S (SRP): esta clase implementa unicamente el caso de uso de pedidos.
    # PRINCIPIO D (DIP): recibe contratos del dominio y no conoce SQLAlchemy.
    def __init__(
        self,
        product_stock_writer: IProductStockWriter,
        order_repository: IOrderRepository,
        pricing_strategy: PricingStrategy,
        unit_of_work: IUnitOfWork,
    ):
        self.product_stock_writer = product_stock_writer
        self.order_repository = order_repository
        self.pricing_strategy = pricing_strategy
        self.unit_of_work = unit_of_work

    def crear_pedido(
        self,
        product_id: int,
        cantidad: int,
        cliente: str,
        simular_fallo: bool = False,
        tipo_cliente: str = "regular",
    ) -> Order:
        # CONSISTENCIA ACID: una cantidad no positiva no puede cambiar el inventario.
        if cantidad <= 0:
            raise ValueError("La cantidad debe ser mayor que cero")

        stock_descontado = False
        try:
            with logfire.span(
                "transaccion_crear_pedido",
                product_id=product_id,
                cantidad=cantidad,
                cliente=cliente,
            ):
                logfire.info(
                    "Inicio de pedido",
                    product_id=product_id,
                    cantidad=cantidad,
                    cliente=cliente,
                )
                # ATOMICIDAD ACID: ExitStack confirma al cerrarse o revierte ante un error.
                with ExitStack() as transaccion:
                    transaccion.enter_context(self.unit_of_work.transaccion())
                    with logfire.span("1_validar_y_bloquear_stock"):
                        # AISLAMIENTO ACID: el repositorio obtiene el producto con bloqueo de fila.
                        product = self.product_stock_writer.obtener_para_actualizar(product_id)
                        if product is None:
                            raise ProductoNoEncontradoError(f"No existe el producto {product_id}")
                        if product.stock < cantidad:
                            logfire.warn(
                                "Stock insuficiente para el pedido",
                                product_id=product_id,
                                cantidad=cantidad,
                                stock_disponible=product.stock,
                            )
                            raise StockInsuficienteError("No hay stock suficiente para completar el pedido")

                        stock_restante = product.stock - cantidad
                        stock_descontado = True
                        self.product_stock_writer.actualizar_stock(product, stock_restante)

                    if simular_fallo:
                        raise ErrorTransaccionError("Fallo simulado despues de descontar el stock")

                    with logfire.span("2_calcular_precio_estrategia"):
                        total = self.pricing_strategy.calcular_total(product.precio, cantidad)
                        logfire.info(
                            "Estrategia de precios aplicada",
                            tipo_cliente=tipo_cliente,
                            precio_unitario=product.precio,
                            cantidad=cantidad,
                            total=total,
                        )

                    with logfire.span("3_guardar_pedido_y_commit"):
                        pedido = Order(
                            product_id=product.id,
                            cantidad=cantidad,
                            cliente=cliente,
                            tipo_cliente=tipo_cliente,
                            precio_unitario=product.precio,
                            total=total,
                        )
                        pedido = self.order_repository.crear_pedido(pedido)
                        # DURABILIDAD ACID: el COMMIT ocurre dentro del span de guardado.
                        transaccion.close()
                        if stock_restante <= 2:
                            logfire.warn(
                                "Inventario bajo detectado",
                                product_id=product_id,
                                stock_restante=stock_restante,
                            )

                # DURABILIDAD ACID: el bloque transaccional hizo COMMIT antes de este evento.
                logfire.info(
                    "COMMIT confirmado con exito",
                    order_id=pedido.id,
                    product_id=product_id,
                    total=total,
                )
                return pedido
        except ErrorTransaccionError:
            mensaje = "Fallo simulado; ROLLBACK ejecutado" if simular_fallo else "ROLLBACK de transaccion ejecutado"
            logfire.error(mensaje, product_id=product_id, cantidad=cantidad)
            raise
        except (ProductoNoEncontradoError, StockInsuficienteError):
            raise
        except Exception as exc:
            # MANEJO DE EXCEPCIONES: cualquier fallo posterior al descuento se informa como transaccional.
            logfire.error(
                "Fallo al crear pedido; se revierte la transaccion",
                product_id=product_id,
                error=str(exc),
            )
            if stock_descontado:
                raise ErrorTransaccionError("No se pudo confirmar el pedido; se revirtieron los cambios") from exc
            raise
