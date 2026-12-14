"""Errores controlados del dominio de pedidos e inventario."""


class DominioError(Exception):
    """Base de los errores esperados por las reglas del negocio."""


class ProductoNoEncontradoError(DominioError):
    """Se produce cuando no existe el producto solicitado."""


class StockInsuficienteError(DominioError):
    """Se produce cuando el inventario no alcanza para el pedido."""


class ErrorTransaccionError(DominioError):
    """Se produce cuando una transaccion no se puede confirmar."""


class CredencialesInvalidasError(DominioError):
    """Se produce cuando el usuario o la clave no son validos."""
