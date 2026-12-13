import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import firebase_admin
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from firebase_admin import auth
from firebase_admin.exceptions import FirebaseError


BASE_DIR = Path(__file__).resolve().parent
load_dotenv()
logger = logging.getLogger(__name__)
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


# Inicia la conexion con Firebase usando el archivo de credenciales del servidor
def initialize_firebase() -> None:
    """Inicia la conexion con Firebase usando la llave privada configurada."""
    try:
        firebase_admin.get_app()
    except ValueError:
        try:
            firebase_admin.initialize_app()
            logger.info("Conexion con Firebase iniciada correctamente")
        except Exception:
            logger.exception("No se pudo iniciar Firebase. Revisa el archivo de credenciales.")


initialize_firebase()


# Revisa que Firebase este listo antes de usarlo en las rutas
def firebase_auth() -> Any:
    try:
        firebase_admin.get_app()
        return auth
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase no esta configurado. Revisa el archivo de credenciales.",
        ) from exc


# Valida que el usuario haya iniciado sesion y le asigna su rol
def get_current_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Revisa el pase de acceso del usuario y actualiza su rol en el servidor."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Se necesita iniciar sesion con un pase valido.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="El pase de acceso esta vacio.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    firebase_auth()
    try:
        decoded_token = auth.verify_id_token(token)
    except (FirebaseError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="La sesion no es valida o ya expiro.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    uid = decoded_token.get("uid")
    if not uid:
        raise HTTPException(status_code=401, detail="La cuenta no tiene un identificador valido.")

    email = (decoded_token.get("email") or "").strip()
    admin_email = os.getenv("ADMIN_EMAIL", "admin@espe.edu.ec").strip()

    # El servidor decide si es administrador segun el correo configurado
    role = "admin" if email and email.casefold() == admin_email.casefold() else "user"
    claims = {key: value for key, value in decoded_token.items() if key not in {
        "iss", "aud", "auth_time", "user_id", "sub", "iat", "exp", "firebase",
        "uid", "email", "email_verified", "name", "picture", "phone_number",
        "phone_number_verified",
    }}
    if claims.get("role") != role:
        claims["role"] = role
        try:
            auth.set_custom_user_claims(uid, claims)
        except FirebaseError as exc:
            logger.exception("No se pudo guardar el rol para el usuario %s", uid)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No se pudo actualizar el rol del usuario en Firebase.",
            ) from exc

    # Devuelve los datos de la cuenta junto con el rol asignado para esta consulta
    return {**decoded_token, "uid": uid, "email": email, "role": role}


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(title="Autenticacion Firebase", version="1.0.0", lifespan=lifespan)


# Carga la pagina principal y le envia la configuracion publica de Firebase
@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    firebase_config = {
        "apiKey": os.getenv("FIREBASE_API_KEY", ""),
        "authDomain": os.getenv("FIREBASE_AUTH_DOMAIN", ""),
        "projectId": os.getenv("FIREBASE_PROJECT_ID", ""),
        "storageBucket": os.getenv("FIREBASE_STORAGE_BUCKET", ""),
        "messagingSenderId": os.getenv("FIREBASE_MESSAGING_SENDER_ID", ""),
        "appId": os.getenv("FIREBASE_APP_ID", ""),
    }
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "firebase_config": firebase_config,
            "admin_email": os.getenv("ADMIN_EMAIL", "admin@espe.edu.ec"),
        },
    )


# Devuelve los datos basicos de cualquier usuario que haya iniciado sesion
@app.get("/api/me")
async def get_me(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {
        "email": user.get("email"),
        "uid": user["uid"],
        "nombre": user.get("name") or user.get("display_name") or "",
        "rol": user["role"],
    }


# Ruta privada que solo deja entrar a usuarios con rol de administrador
@app.get("/api/admin/dashboard")
async def admin_dashboard(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acceso denegado. Esta seccion es solo para administradores.",
        )

    firebase_auth()
    users = []
    page_token = None
    try:
        # Obtiene todos los usuarios registrados en el proyecto de Firebase
        while True:
            page = auth.list_users(page_token=page_token)
            users.extend(
                {
                    "uid": record.uid,
                    "email": record.email,
                    "nombre": record.display_name,
                    "deshabilitado": record.disabled,
                }
                for record in page.users
            )
            page_token = page.next_page_token
            if not page_token:
                break
    except FirebaseError as exc:
        logger.exception("No se pudo obtener la lista de usuarios de Firebase")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No se pudo obtener la lista de usuarios de Firebase.",
        ) from exc

    return {
        "mensaje": "Panel privado de administracion.",
        "datos_confidenciales": {
            "proyecto": os.getenv("FIREBASE_PROJECT_ID", "no-configurado"),
            "nota": "Informacion de prueba visible unicamente para administradores.",
        },
        "total_usuarios": len(users),
        "usuarios": users,
    }