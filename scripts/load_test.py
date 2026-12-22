"""Reproducible latency & throughput benchmark harness for GEOBAL API.

Supports:
  - --in-process : Local ASGI TestClient benchmark (NOT a production cluster load test).
  - --base-url   : Remote/staging HTTP target benchmark.
"""

from __future__ import annotations

import argparse
import math
import sys
import tempfile
import time
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
API_ROOT = REPO_ROOT / "services" / "api"

ENDPOINTS = ("/health/live", "/api/v1/meta", "/metrics")


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    rank = max(0, min(len(sorted_vals) - 1, math.ceil((pct / 100.0) * len(sorted_vals)) - 1))
    return sorted_vals[rank]


def _run_requests(client: httpx.Client, path: str, count: int) -> tuple[list[float], int]:
    latencies_ms: list[float] = []
    errors = 0
    for _ in range(count):
        t0 = time.perf_counter()
        resp = client.get(path)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)
        if resp.status_code >= 400:
            errors += 1
    latencies_ms.sort()
    return latencies_ms, errors


def _print_report(label: str, path: str, lats: list[float], errors: int, total_s: float) -> None:
    count = len(lats)
    rps = (count / total_s) if total_s > 0 else 0.0
    err_pct = (errors / count * 100.0) if count else 0.0
    print(
        f"[{label}] {path:<14} n={count} rps={rps:7.1f} err={err_pct:4.1f}% "
        f"min={lats[0]:5.2f}ms p50={_percentile(lats, 50):5.2f}ms "
        f"p95={_percentile(lats, 95):5.2f}ms p99={_percentile(lats, 99):5.2f}ms "
        f"max={lats[-1]:5.2f}ms"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="GEOBAL API latency & throughput harness.")
    parser.add_argument("--in-process", action="store_true", help="Benchmark local ASGI app.")
    parser.add_argument("--base-url", type=str, default="", help="Target HTTP base URL.")
    parser.add_argument("--requests", type=int, default=100, help="Requests per endpoint.")
    args = parser.parse_args()

    if not args.in_process and not args.base_url:
        parser.error("Provide either --in-process or --base-url <url>.")

    if args.in_process:
        sys.path.insert(0, str(API_ROOT))
        sys.path.insert(0, str(REPO_ROOT))
        from app.adapters.cache import InMemoryCacheAdapter
        from app.adapters.queue import InMemoryTaskQueue
        from app.adapters.storage import LocalFilesystemStorageAdapter
        from app.core.config import Settings
        from app.db.session import create_db_engine
        from app.main import create_app
        from fastapi.testclient import TestClient

        print(
            "NOTE: Running --in-process ASGI benchmark (local single-thread baseline, "
            "NOT a multi-node production load test)."
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db_url = f"sqlite:///{(tmp_path / 'load.db').as_posix()}"
            settings = Settings(
                geobal_env="development",
                database_url=db_url,
                storage_backend="local",
                local_storage_dir=str(tmp_path / "storage"),
                redis_url="memory://load",
            )
            engine = create_db_engine(db_url)
            app = create_app(
                settings=settings,
                db_engine=engine,
                cache=InMemoryCacheAdapter(healthy=True),
                storage=LocalFilesystemStorageAdapter(tmp_path / "storage", healthy=True),
                queue=InMemoryTaskQueue(),
            )
            try:
                with TestClient(app) as client:
                    for ep in ENDPOINTS:
                        t_start = time.perf_counter()
                        lats, errs = _run_requests(client, ep, args.requests)
                        _print_report("in-process", ep, lats, errs, time.perf_counter() - t_start)
            finally:
                engine.dispose()
        return 0

    base = args.base_url.rstrip("/")
    print(f"Benchmarking remote target: {base}")
    with httpx.Client(base_url=base, timeout=10.0) as client:
        for ep in ENDPOINTS:
            t_start = time.perf_counter()
            lats, errs = _run_requests(client, ep, args.requests)
            _print_report("http", ep, lats, errs, time.perf_counter() - t_start)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
