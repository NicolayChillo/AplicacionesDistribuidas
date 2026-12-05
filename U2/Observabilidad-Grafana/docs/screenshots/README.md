# Capturas de pantalla

Guarda aquí las imágenes de la demostración. Los nombres son sugeridos; si usas otros, actualiza las rutas en el `README.md` principal.

| Archivo | Contenido |
|---|---|
| `01-arquitectura.png` | Diagrama de arquitectura (puedes exportar el Mermaid del README o hacer tu propio esquema). |
| `02-docker-compose-ps.png` | Salida de `docker compose ps` con los tres contenedores en estado `healthy`. |
| `03-traza-exitosa.png` | Traza exitosa en Tempo: `POST /orders` → `POST` (httpx) → `POST /payments` → `payment.charge`. |
| `04-traza-error.png` | Traza con error: `payment.charge` en rojo, evento de excepción y `order-service` con HTTP 502. |
| `05-logs-info.png` | Logs INFO en Loki de `order-service` y `payment-service`. |
| `06-logs-warning.png` | Consulta `{service_name="payment-service"} | json | level="WARNING"` con `payment.latency_simulated`. |
| `07-logs-error.png` | Consulta `{service_name="payment-service"} | json | level="ERROR"` con `trace_id`, `order_id` y `user_id`. |
| `08-metricas.png` | Prometheus con `orders_created_total`, `payments_processed_total` y latencia HTTP. |
| `09-correlacion.png` | Un log con su `trace_id` y la traza correspondiente abierta en Tempo. |

## Cómo tomarlas

1. Levanta el stack y ejecuta `python simulate_traffic.py`.
2. Espera 5–10 segundos a que se exporte la telemetría.
3. Usa la captura de pantalla de tu sistema operativo (Windows: `Win + Shift + S`).
4. Guarda cada imagen en esta carpeta con el nombre indicado.
5. Descomenta el bloque de imágenes al final de la sección 12 del `README.md`.
