# Observabilidad con Grafana LGTM y OpenTelemetry

Instrucciones de instalación, configuración y ejecución del proyecto.

---

## 1. Requisitos

- **Docker Desktop** con Docker Compose v2.
- Al menos **4 GB de RAM** disponibles.
- Puertos libres: `3000`, `4317`, `4318`, `8000`, `8001`.
- **Python 3.10+** solo si vas a ejecutar `simulate_traffic.py` en tu máquina. El script usa la librería estándar y no requiere instalar dependencias.

---

## 2. Instalación

### 2.1 Clonar el repositorio

```bash
git clone https://github.com/NicolayChillo/AplicacionesDistribuidas.git
cd AplicacionesDistribuidas/U2/Observabilidad-Grafana
```

### 2.2 Construir y levantar los contenedores

```bash
docker compose up --build -d
```

La primera ejecución descarga la imagen `grafana/otel-lgtm` y construye las imágenes de `order-service` y `payment-service`. Puede tardar varios minutos.

### 2.3 Verificar que todo esté levantado

```bash
docker compose ps
```

Debes ver los tres contenedores. `order-service` y `payment-service` deben estar `healthy`. El contenedor `lgtm` puede tardar **1–2 minutos** en terminar de arrancar.

```bash
docker compose logs -f order-service payment-service
```

### 2.4 Abrir Grafana

Abre **<http://localhost:3000>** e inicia sesión con:

- **Usuario:** `admin`
- **Contraseña:** `admin`

Las fuentes de datos **Loki**, **Tempo** y **Prometheus** ya están configuradas.

---

## 3. Configuración

### 3.1 Puertos

| Servicio | Puerto host | Descripción |
|---|---:|---|
| `grafana` | `3000` | Interfaz web de Grafana. |
| `otel-lgtm` | `4317` | Recepción OTLP por gRPC. |
| `otel-lgtm` | `4318` | Recepción OTLP por HTTP. |
| `order-service` | `8000` | API de pedidos. |
| `payment-service` | `8001` | API de pagos. |

Los puertos y las variables de entorno se configuran en `docker-compose.yml`.

### 3.2 Comunicación interna

Dentro de la red Docker:

- `order-service` llama a `payment-service` en `http://payment-service:8001`.
- Ambos servicios envían telemetría a `http://lgtm:4317`.

Si cambias los puertos del host, actualiza únicamente la sección `ports` de `docker-compose.yml`. Los servicios se siguen comunicando por los puertos internos.

---

## 4. Ejecución

### 4.1 Verificar los servicios

```bash
curl http://localhost:8000/health
curl http://localhost:8001/health
```

Respuesta esperada:

```json
{"status":"ok","service":"order-service","timestamp":"..."}
```

### 4.2 Ver la documentación de FastAPI (Swagger)

FastAPI genera documentación interactiva automáticamente. Con los contenedores levantados, abre:

| Servicio | Swagger UI | ReDoc | Esquema OpenAPI |
|---|---|---|---|
| `order-service` | <http://localhost:8000/docs> | <http://localhost:8000/redoc> | <http://localhost:8000/openapi.json> |
| `payment-service` | <http://localhost:8001/docs> | <http://localhost:8001/redoc> | <http://localhost:8001/openapi.json> |

**Probar un pedido desde Swagger:**

1. Abre <http://localhost:8000/docs>.
2. Despliega `POST /orders` y pulsa **Try it out**.
3. Usa este cuerpo:

   ```json
   {
     "user_id": "ana",
     "amount": 120.5
   }
   ```

4. Pulsa **Execute**. Verás el `201 Created`, el `order_id` y el `trace_id`.
5. Para probar los otros escenarios cambia el cuerpo:
   - **Latencia:** `"amount": 750` o `"slow": true`.
   - **Error:** `"fail": true` o `"amount": -10`.

Si la página no abre, confirma que los servicios estén arriba:

```bash
docker compose ps
docker compose up -d
```

### 4.3 Generar tráfico automáticamente

```bash
python simulate_traffic.py
```

El script envía peticiones exitosas, lentas y con error, e imprime el `trace_id` de cada una.

Opciones:

```bash
python simulate_traffic.py --rounds 3
python simulate_traffic.py --base-url http://localhost:8000
```

### 4.4 Probar los escenarios manualmente

> En PowerShell usa `curl.exe` en lugar de `curl`.

**Éxito:**

```bash
curl -s -X POST http://localhost:8000/orders \
  -H "Content-Type: application/json" \
  -d '{"user_id":"ana","amount":120.50}'
```

**Latencia:** monto mayor a 500.

```bash
curl -s -X POST http://localhost:8000/orders \
  -H "Content-Type: application/json" \
  -d '{"user_id":"luis","amount":750.00}'
```

También puedes forzarla con `slow=true`:

```bash
curl -s -X POST http://localhost:8000/orders \
  -H "Content-Type: application/json" \
  -d '{"user_id":"maria","amount":99.90,"slow":true}'
```

**Error:** pago rechazado.

```bash
curl -s -X POST http://localhost:8000/orders \
  -H "Content-Type: application/json" \
  -d '{"user_id":"pedro","amount":49.99,"fail":true}'
```

**Error:** monto inválido.

```bash
curl -s -X POST http://localhost:8000/orders \
  -H "Content-Type: application/json" \
  -d '{"user_id":"sofia","amount":-10.00}'
```

**Resultados esperados:**

| Escenario | Respuesta de `order-service` |
|---|---:|
| Éxito | `201 Created` |
| Latencia | `201 Created` después de 1.5–3 s |
| Pago rechazado | `502 Bad Gateway` |
| Monto inválido | `502 Bad Gateway` |

Espera **5–10 segundos** después de enviar tráfico para que la telemetría aparezca en Grafana.

### 4.5 Detener el proyecto

```bash
docker compose stop
```

Para detener y eliminar los contenedores y la red:

```bash
docker compose down
```

---

## 5. Capturas de pantalla

Guarda las imágenes en **`docs/screenshots/`** con estos nombres:

| # | Archivo | Contenido |
|---|---|---|
| 1 | `01-docker-compose-ps.png` | Salida de `docker compose ps` con los contenedores levantados. |
| 2 | `02-traza-exitosa.png` | Traza exitosa en Tempo (`order-service` → `payment-service`). |
| 3 | `03-traza-error.png` | Traza con error en Tempo (span en rojo). |
| 4 | `04-logs-loki.png` | Logs estructurados en Loki (`INFO`, `WARNING` y `ERROR`). |
| 5 | `05-metricas.png` | Métricas en Prometheus. |

<!--
### 1. Servicios levantados
![docker compose ps](docs/screenshots/01-docker-compose-ps.png)

### 2. Traza exitosa
![Traza exitosa](docs/screenshots/02-traza-exitosa.png)

### 3. Traza con error
![Traza con error](docs/screenshots/03-traza-error.png)

### 4. Logs en Loki
![Logs en Loki](docs/screenshots/04-logs-loki.png)

### 5. Métricas en Prometheus
![Métricas](docs/screenshots/05-metricas.png)
-->
