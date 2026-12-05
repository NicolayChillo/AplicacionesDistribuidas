#!/usr/bin/env python3
"""Genera tráfico de prueba contra order-service.

Solo usa la librería estándar de Python, así que no requiere instalar nada.
Cada ronda envía los tres escenarios pedidos en el taller:

* éxito          -> HTTP 201, logs INFO
* latencia       -> amount > 500 (automático) y slow=true (explícito), logs WARNING
* error          -> fail=true (tarjeta rechazada) y amount negativo, logs ERROR

Uso:
    python simulate_traffic.py
    python simulate_traffic.py --rounds 3
    python simulate_traffic.py --base-url http://localhost:8000 --pause 0.5
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

# (categoría esperada, nombre, payload)
SCENARIOS = (
    ("success", "Pago exitoso", {"user_id": "ana", "amount": 120.50}),
    (
        "slow",
        "Latencia automática (amount > 500)",
        {"user_id": "luis", "amount": 750.00},
    ),
    (
        "slow",
        "Latencia forzada (slow=true)",
        {"user_id": "maria", "amount": 99.90, "slow": True},
    ),
    (
        "error",
        "Pago rechazado (fail=true)",
        {"user_id": "pedro", "amount": 49.99, "fail": True},
    ),
    (
        "error",
        "Monto inválido (amount negativo)",
        {"user_id": "sofia", "amount": -10.00},
    ),
    ("success", "Pago exitoso", {"user_id": "carlos", "amount": 250.00}),
)

LABELS = {"success": "OK", "slow": "LENTO", "error": "ERROR"}


def post_order(
    base_url: str, payload: dict, timeout: float
) -> tuple[int | None, dict, float, str | None]:
    """Envía POST /orders y devuelve (status, body, duración, error de red)."""
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/orders",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            return response.status, json.loads(raw or "{}"), time.perf_counter() - started, None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            parsed = json.loads(raw or "{}")
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return exc.code, parsed, time.perf_counter() - started, None
    except urllib.error.URLError as exc:
        return None, {}, time.perf_counter() - started, str(exc.reason)
    except TimeoutError:
        return None, {}, time.perf_counter() - started, f"timeout después de {timeout}s"


def extract_trace_id(body: dict) -> str | None:
    """El trace_id viene en la respuesta o dentro de detail en los errores."""
    trace_id = body.get("trace_id")
    if trace_id:
        return trace_id
    detail = body.get("detail")
    if isinstance(detail, dict):
        return detail.get("trace_id")
    return None


def classify(status: int | None, elapsed: float) -> str:
    if status is None or status >= 400:
        return "error"
    if elapsed >= 1.5:
        return "slow"
    return "success"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Genera tráfico de éxito, latencia y error contra order-service."
    )
    parser.add_argument(
        "--base-url",
        default="http://localhost:8000",
        help="URL de order-service (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--rounds", type=int, default=1, help="Cantidad de rondas a enviar (default: 1)"
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=20.0,
        help="Timeout por petición en segundos (default: 20)",
    )
    parser.add_argument(
        "--pause",
        type=float,
        default=0.3,
        help="Pausa entre peticiones en segundos (default: 0.3)",
    )
    args = parser.parse_args()

    if args.rounds < 1:
        parser.error("--rounds debe ser mayor o igual a 1")

    total = len(SCENARIOS) * args.rounds
    counts = {"success": 0, "slow": 0, "error": 0}
    interrupted = False

    print("=" * 78)
    print(" Simulador de tráfico - Observabilidad con Grafana LGTM")
    print(f" Destino: {args.base_url}")
    print(f" Rondas: {args.rounds} | Peticiones totales: {total}")
    print("=" * 78)

    try:
        number = 0
        for round_number in range(1, args.rounds + 1):
            if args.rounds > 1:
                print(f"\n--- Ronda {round_number}/{args.rounds} ---")

            for expected, name, payload in SCENARIOS:
                number += 1
                status, body, elapsed, network_error = post_order(
                    args.base_url, payload, args.timeout
                )
                actual = classify(status, elapsed)
                counts[actual] += 1
                trace_id = extract_trace_id(body)
                status_text = str(status) if status is not None else "sin conexión"

                print(
                    f"[{number:02d}/{total:02d}] [{LABELS[actual]:5s}] "
                    f"{name:<40s} HTTP {status_text:<13s} {elapsed:6.2f}s"
                )

                if network_error:
                    print(f"           Error de red: {network_error}")
                elif actual == "error":
                    detail = body.get("detail", body)
                    if isinstance(detail, dict):
                        message = detail.get("message") or detail.get("payment_error") or detail
                    else:
                        message = detail
                    print(f"           Detalle: {message}")
                elif actual == "slow":
                    print("           Latencia simulada por payment-service (> 1.5 s)")

                if trace_id:
                    print(f"           trace_id: {trace_id}")
                    print(f"           Grafana -> Explore -> Tempo -> Trace ID: {trace_id}")

                if args.pause > 0 and number < total:
                    time.sleep(args.pause)
    except KeyboardInterrupt:
        interrupted = True
        print("\nInterrumpido por el usuario.")

    print("\n" + "=" * 78)
    print(
        " Resumen: "
        f"{counts['success']} exitosas | "
        f"{counts['slow']} lentas (>1.5 s) | "
        f"{counts['error']} con error"
    )
    print("=" * 78)
    print("Abre Grafana en http://localhost:3000 (admin / admin).")
    print("Trazas: Explore -> Tempo | Logs: Explore -> Loki | Métricas: Explore -> Prometheus")
    print("Espera 5-10 segundos si acabas de enviar el tráfico.")

    return 130 if interrupted else 0


if __name__ == "__main__":
    sys.exit(main())
