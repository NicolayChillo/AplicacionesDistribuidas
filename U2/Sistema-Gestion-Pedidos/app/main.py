"""Punto de entrada de Mini-Tienda API."""

from fastapi import FastAPI

from app.api.exception_handlers import registrar_manejadores
from app.api.routes import router
from app.domain.models import Product
from app.infrastructure.database import Base, SessionLocal, engine
from app.infrastructure.observability import configurar_observabilidad

app = FastAPI(
    title="Mini-Tienda API",
    description="API REST para gestion de pedidos e inventario con principios SOLID y propiedades ACID.",
    version="1.0.0",
)

registrar_manejadores(app)
app.include_router(router)

try:
    configurar_observabilidad(app, engine)
except Exception:
    # OBSERVABILIDAD: un fallo de telemetria no debe impedir iniciar la API.
    pass


@app.on_event("startup")
def inicializar_base_de_datos() -> None:
    """Crea tablas y agrega productos de muestra solo en una base vacia."""
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.query(Product).count() == 0:
            db.add_all(
                [
                    Product(nombre="Laptop", descripcion="Laptop para trabajo y estudio", precio=899.99, stock=5),
                    Product(nombre="Teclado Mecanico", descripcion="Teclado mecanico retroiluminado", precio=79.90, stock=10),
                    Product(nombre="Mouse Inalambrico", descripcion="Mouse ergonomico inalambrico", precio=29.50, stock=15),
                ]
            )
            db.commit()
