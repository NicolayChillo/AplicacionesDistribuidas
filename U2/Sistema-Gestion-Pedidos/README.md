# Mini-Tienda API

API REST para administrar un inventario pequeño y registrar pedidos. El proyecto está hecho con Python 3.11, FastAPI, SQLAlchemy y Pydantic. Usa SQLite en ejecución local y PostgreSQL 16 con Docker Compose.

## Funcionalidades

- Inicio de sesión que entrega un JWT firmado.
- Catálogo público con el stock y el precio actual de cada producto.
- Creación de pedidos protegida por Bearer Token.
- Estrategia regular o VIP, con 10 % de descuento para clientes VIP.
- Validación de cantidad y de stock disponible.
- Consulta autenticada de pedidos confirmados.
- Semilla automática de tres productos cuando la base de datos no tiene productos.
- Simulación de fallo después del descuento de inventario para comprobar el rollback.

## Estructura y principios SOLID

- `app/domain`: excepciones, contratos y modelos/esquemas.
- `app/application`: caso de uso de pedidos y estrategias de precio.
- `app/infrastructure`: SQLAlchemy, repositorios, JWT y observabilidad.
- `app/api`: rutas HTTP y conversión global de excepciones.

Aplicación de SOLID:

- **SRP (S):** `OrderService` coordina únicamente el caso de uso de crear pedidos.
- **OCP (O):** `PricingStrategy` permite añadir estrategias de precio sin cambiar el flujo del pedido.
- **LSP (L):** `RegularPricing` y `VipPricing` son intercambiables y mantienen el mismo contrato.
- **ISP (I):** lectura de productos, escritura de inventario, pedidos y transacciones usan contratos separados y pequeños.
- **DIP (D):** el servicio depende de interfaces del dominio y no de clases SQLAlchemy.

## Propiedades ACID

- **Atomicidad:** el cambio de stock y la inserción del pedido se realizan en una transacción SQLAlchemy. Ante un fallo, el contexto ejecuta rollback.
- **Consistencia:** la cantidad debe ser mayor que cero y debe existir stock suficiente antes de guardar el pedido.
- **Aislamiento:** la consulta de inventario usa `with_for_update()` para solicitar un bloqueo de fila durante la compra. PostgreSQL aplica este bloqueo; SQLite no implementa el mismo bloqueo de fila.
- **Durabilidad:** un pedido confirmado se guarda en PostgreSQL y el volumen `postgres_data` conserva la base al reiniciar los contenedores.

Para observar el rollback, envía `simular_fallo: true` en `POST /orders`. La API responde con error de transacción y el stock permanece sin cambios. Con `simular_fallo: false`, el pedido queda confirmado y aparece en `GET /orders`.

## Autenticación

Usuarios precargados para la práctica:

| Usuario | Contraseña |
| --- | --- |
| `admin` | `admin123` |
| `cliente` | `cliente123` |

Solicita un token con `POST /auth/login` y envíalo como `Authorization: Bearer <token>` en las rutas protegidas. Estas cuentas son solo de demostración; en producción se deben almacenar usuarios en un proveedor seguro y configurar un secreto JWT propio.

## Endpoints

| Método | Ruta | Acceso | Descripción |
| --- | --- | --- | --- |
| `POST` | `/auth/login` | Público | Genera un token de acceso. |
| `GET` | `/products` | Público | Lista productos y stock actual. |
| `POST` | `/orders` | JWT | Crea un pedido y descuenta stock. |
| `GET` | `/orders` | JWT | Lista pedidos confirmados. |
| `GET` | `/docs` | Público | Documentación interactiva OpenAPI. |

Ejemplo de login:

```json
{
  "usuario": "admin",
  "password": "admin123"
}
```

Ejemplo de pedido normal:

```json
{
  "product_id": 1,
  "cantidad": 2,
  "tipo_cliente": "regular",
  "simular_fallo": false
}
```

Pedido VIP con fallo simulado para demostrar atomicidad:

```json
{
  "product_id": 1,
  "cantidad": 1,
  "tipo_cliente": "vip",
  "simular_fallo": true
}
```

Los errores siguen un formato JSON con `error` y `mensaje`: producto inexistente es 404, stock insuficiente es 409, credenciales incorrectas son 401 y un fallo transaccional es 500.

## Ejecución local

Se requiere Python 3.11 o posterior. En PowerShell:

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8001
```

La aplicación inicia en <http://localhost:8001>. La documentación está en <http://localhost:8001/docs>. La base local se crea en `tienda_local.db` y recibe los tres productos iniciales. También puedes iniciar el servidor con `python -m uvicorn app.main:app --reload --port 8001`.

En Linux o macOS, la activación del entorno virtual es `source venv/bin/activate`.

## Ejecución con Docker Compose

Requiere Docker Desktop o Docker Engine con el complemento Compose:

```bash
docker compose up --build
```

Compose espera a que PostgreSQL esté saludable y después inicia la API en <http://localhost:8001>. En el contenedor se sobrescribe `DATABASE_URL` para apuntar al servicio `db`. El volumen `postgres_data` conserva los datos. Para detener los servicios, ejecuta `docker compose down`; para borrar también la base persistida, usa `docker compose down -v`.

## Observabilidad con Logfire

La aplicación configura Logfire, instrumenta FastAPI y SQLAlchemy y registra contadores para pedidos exitosos y fallidos. Los eventos relevantes del flujo de pedidos se emiten como logs estructurados. Configura `LOGFIRE_TOKEN` en `.env` para enviar telemetría a Logfire; con el valor `if-token-present`, la ejecución local continúa sin enviar datos cuando no hay un token válido. No publiques el token real.

## Configuración

`.env.example` contiene las variables disponibles:

- `DATABASE_URL`: URL de conexión local (SQLite por defecto).
- `JWT_SECRET` y `JWT_ALGORITHM`: clave y algoritmo para firmar tokens.
- `LOGFIRE_TOKEN` y `LOGFIRE_SEND_TO_LOGFIRE`: configuración de telemetría.

No se deben usar las credenciales ni el secreto de demostración en producción.
