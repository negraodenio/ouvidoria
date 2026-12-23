"""Benchmark controlado de carga e concorrência (somente GET read-only) para VOX.ia."""

from __future__ import annotations

import argparse
import collections
import concurrent.futures
import math
import sys
import time
import urllib.error
import urllib.request

MAX_REQUESTS = 100
MAX_CONCURRENCY = 20


def _percentil(valores_ordenados: list[float], pct: float) -> float:
    if not valores_ordenados:
        return 0.0
    idx = max(0, min(len(valores_ordenados) - 1, math.ceil(pct * len(valores_ordenados)) - 1))
    return valores_ordenados[idx]


def _fazer_requisicao(url: str, timeout: float) -> tuple[int | str, float]:
    t0 = time.perf_counter()
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": "VOXia-LoadProbe/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            resp.read()
            status: int | str = resp.status
    except urllib.error.HTTPError as exc:
        status = exc.code
    except Exception as exc:  # noqa: BLE001
        status = f"ERR:{type(exc).__name__}"
    lat_ms = (time.perf_counter() - t0) * 1000.0
    return status, lat_ms


def executar_probe(url: str, total: int, concorrencia: int, timeout: float) -> int:
    total = max(1, min(total, MAX_REQUESTS))
    concorrencia = max(1, min(concorrencia, MAX_CONCURRENCY))

    latencias: list[float] = []
    status_counts: collections.Counter[int | str] = collections.Counter()

    inicio = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=concorrencia) as pool:
        futuros = [pool.submit(_fazer_requisicao, url, timeout) for _ in range(total)]
        for fut in concurrent.futures.as_completed(futuros):
            status, lat_ms = fut.result()
            status_counts[status] += 1
            latencias.append(lat_ms)
    duracao_s = max(0.001, time.perf_counter() - inicio)

    latencias.sort()
    erros = sum(
        qtd for st, qtd in status_counts.items() if (isinstance(st, str) or (isinstance(st, int) and st >= 500))
    )

    print(f"URL: {url}")
    print(f"Requests: {total} | Concurrency: {concorrencia} | Duration: {duracao_s:.2f}s")
    print(f"Throughput: {total / duracao_s:.2f} req/s")
    print(f"Status codes: {dict(status_counts)}")
    print(
        f"Latency (ms): min={latencias[0]:.1f} | p50={_percentil(latencias, 0.50):.1f} | "
        f"p95={_percentil(latencias, 0.95):.1f} | p99={_percentil(latencias, 0.99):.1f} | "
        f"max={latencias[-1]:.1f}"
    )
    print(f"Errors (5xx/network): {erros}")
    return 1 if erros > 0 else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe controlado de carga GET read-only.")
    parser.add_argument("--url", required=True, help="URL alvo (apenas GET).")
    parser.add_argument("--requests", type=int, default=20, help=f"Total de requisições (máx {MAX_REQUESTS}).")
    parser.add_argument("--concurrency", type=int, default=5, help=f"Concorrência (máx {MAX_CONCURRENCY}).")
    parser.add_argument("--timeout", type=float, default=15.0, help="Timeout por requisição em segundos.")
    args = parser.parse_args()
    return executar_probe(args.url, args.requests, args.concurrency, args.timeout)


if __name__ == "__main__":
    sys.exit(main())
