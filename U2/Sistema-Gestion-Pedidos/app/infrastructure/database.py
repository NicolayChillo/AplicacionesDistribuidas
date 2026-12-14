"""Configuracion de SQLAlchemy a partir de variables de entorno."""

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./tienda_local.db")
engine_options = {"connect_args": {"check_same_thread": False}} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, pool_pre_ping=True, **engine_options)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Base compartida por los modelos SQLAlchemy."""


def get_db():
    """Entrega una sesion por solicitud y siempre la cierra al finalizar."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
