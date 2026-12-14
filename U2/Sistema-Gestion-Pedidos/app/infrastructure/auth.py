"""Autenticacion JWT y validacion de usuarios de demostracion."""

import os
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
import logfire
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext

from app.domain.exceptions import CredencialesInvalidasError
from app.domain.models import LoginRequest

load_dotenv()
JWT_SECRET = os.getenv("JWT_SECRET", "clave_secreta_examen_arquitectura_2026")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
TOKEN_MINUTES = 60
password_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer(auto_error=False)

# AUTENTICACION: cuentas de demostracion; en produccion deben vivir en un proveedor seguro.
_USERS = {
    "admin": password_context.hash("admin123"),
    "cliente": password_context.hash("cliente123"),
}


def autenticar_usuario(datos: LoginRequest) -> dict[str, str]:
    """Valida las credenciales de prueba y devuelve identidad basica."""
    usuario = datos.usuario
    password_hash = _USERS.get(usuario)
    if not password_hash or not password_context.verify(datos.password, password_hash):
        logfire.warn("Intento de login fallido", usuario=usuario)
        raise CredencialesInvalidasError("Usuario o password incorrectos")
    logfire.info("Login exitoso", usuario=usuario)
    return {"username": usuario}


def crear_token_acceso(usuario: str) -> str:
    """Crea un JWT firmado con vencimiento de una hora."""
    expiracion = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    return jwt.encode({"sub": usuario, "exp": expiracion}, JWT_SECRET, algorithm=JWT_ALGORITHM)


def obtener_usuario_actual(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> dict[str, Any]:
    """Valida el Bearer Token y devuelve HTTP 401 si falta o no es valido."""
    # AUTENTICACION: toda ruta protegida valida el token firmado antes de continuar.
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token Bearer requerido")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        username = payload.get("sub")
        if not username or username not in _USERS:
            raise jwt.InvalidTokenError("Identidad invalida")
        return {"username": username}
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token invalido o vencido") from exc
