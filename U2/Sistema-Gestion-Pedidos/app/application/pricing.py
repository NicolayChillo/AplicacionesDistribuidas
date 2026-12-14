"""Estrategias intercambiables para calcular precios de pedidos."""

from abc import ABC, abstractmethod


# PRINCIPIO O (OCP): se agregan estrategias nuevas sin modificar las existentes.
class PricingStrategy(ABC):
    """Contrato comun de calculo de total para cualquier tipo de precio."""

    @abstractmethod
    def calcular_total(self, precio_unitario: float, cantidad: int) -> float:
        raise NotImplementedError


# PRINCIPIO L (LSP): ambas estrategias respetan el mismo contrato y retorno float.
class RegularPricing(PricingStrategy):
    """Calcula el total sin descuento."""

    def calcular_total(self, precio_unitario: float, cantidad: int) -> float:
        return round(precio_unitario * cantidad, 2)


class VipPricing(PricingStrategy):
    """Calcula el total aplicando un descuento del diez por ciento."""

    def calcular_total(self, precio_unitario: float, cantidad: int) -> float:
        return round(precio_unitario * cantidad * 0.90, 2)
