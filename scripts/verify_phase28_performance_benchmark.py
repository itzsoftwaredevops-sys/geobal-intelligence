"""Phase 28 bounded synthetic performance benchmark harness.

Collects reproducible, isolated, single-process synthetic measurements ONLY:
  - MEASURED_SYNTHETIC / ENVIRONMENT_SPECIFIC / NOT_PRODUCTION_VALIDATED.
  - Reports distinct workloads separately (never aggregates incompatible workloads).
  - Separates warm-up from measured samples using monotonic time.perf_counter().
  - Documents nearest-rank percentile calculation and tracemalloc peak Python allocation.
  - Never targets external URLs, existing PostgreSQL 19, or shared Redis services.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import platform
import sys
import tempfile
import time
import tracemalloc
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
API_ROOT = REPO_ROOT / "services" / "api"


def _nearest_rank_percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = max(0, min(len(sorted_vals) - 1, math.ceil((pct / 100.0) * len(sorted_vals)) - 1))
    return round(sorted_vals[idx], 3)


def _measure_workload(
    workload_id: str,
    fn: Callable[[], bool],
    *,
    warmup: int,
    requests: int,
) -> dict[str, Any]:
    for _ in range(warmup):
        fn()

    tracemalloc.start()
    latencies_ms: list[float] = []
    successes = 0
    failures = 0
    t_window_start = time.perf_counter()
    for _ in range(requests):
        t0 = time.perf_counter()
        ok = False
        try:
            ok = bool(fn())
        except Exception:  # noqa: BLE001
            ok = False
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)
        if ok:
            successes += 1
        else:
            failures += 1
    duration_s = max(time.perf_counter() - t_window_start, 1e-9)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    latencies_ms.sort()
    p99_note = (
        "LIMITED_SAMPLE (n < 100; p99 approximates max observed sample)"
        if requests < 100
        else "nearest_rank"
    )
    return {
        "workload_id": workload_id,
        "classification": "MEASURED_SYNTHETIC",
        "concurrency": 1,
        "warmup_requests": warmup,
        "request_count": requests,
        "success_count": successes,
        "failure_count": failures,
        "error_rate_pct": round((failures / requests) * 100.0, 2) if requests else 0.0,
        "duration_seconds": round(duration_s, 4),
        "throughput_rps": round(requests / duration_s, 2),
        "latency_min_ms": round(latencies_ms[0], 3) if latencies_ms else 0.0,
        "latency_p50_ms": _nearest_rank_percentile(latencies_ms, 50.0),
        "latency_p95_ms": _nearest_rank_percentile(latencies_ms, 95.0),
        "latency_p99_ms": _nearest_rank_percentile(latencies_ms, 99.0),
        "latency_max_ms": round(latencies_ms[-1], 3) if latencies_ms else 0.0,
        "percentile_method": "nearest_rank",
        "p99_limitation": p99_note,
        "python_tracemalloc_peak_kb": round(peak_bytes / 1024.0, 2),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Bounded Phase 28 synthetic benchmark.")
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--requests", type=int, default=60)
    args = parser.parse_args()

    warmup = max(0, min(args.warmup, 25))
    requests = max(10, min(args.requests, 200))

    sys.path.insert(0, str(API_ROOT))
    sys.path.insert(0, str(REPO_ROOT))

    import hashlib

    import pyotp
    from app.adapters.cache import InMemoryCacheAdapter
    from app.adapters.queue import InMemoryTaskQueue
    from app.adapters.storage import LocalFilesystemStorageAdapter
    from app.core.config import Settings
    from app.db.seed import seed_reference_data
    from app.db.session import create_db_engine
    from app.main import create_app
    from app.services.media import sanitize_uploaded_image
    from fastapi.testclient import TestClient
    from PIL import Image
    from sqlalchemy.orm import Session

    png_buf = io.BytesIO()
    Image.new("RGB", (128, 128), color=(40, 140, 55)).save(png_buf, format="PNG")
    png_bytes = png_buf.getvalue()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        db_url = f"sqlite:///{(tmp_path / 'p28_bench.db').as_posix()}"
        storage = LocalFilesystemStorageAdapter(tmp_path / "media", healthy=True)
        settings = Settings(
            geobal_env="development",
            database_url=db_url,
            storage_backend="local",
            local_storage_dir=str(tmp_path / "media"),
            redis_url="memory://p28-bench",
            inference_admission_backend="memory",
        )
        engine = create_db_engine(db_url)
        from app.db.base import Base

        Base.metadata.create_all(engine)
        with Session(engine) as s:
            seed_reference_data(s)

        storage_key = "synthetic/bench_leaf.png"
        storage.put_bytes(storage_key, png_bytes, "image/png")
        expected_sha256 = hashlib.sha256(png_bytes).hexdigest()

        app = create_app(
            settings=settings,
            db_engine=engine,
            cache=InMemoryCacheAdapter(healthy=True),
            storage=storage,
            queue=InMemoryTaskQueue(),
        )

        workloads: list[dict[str, Any]] = []
        try:
            with TestClient(app) as client:
                client.post(
                    "/api/v1/auth/register",
                    json={
                        "email": "bench@example.com",
                        "password": "SafePass1234",
                        "full_name": "Bench",
                    },
                )
                tok = client.post(
                    "/api/v1/auth/login",
                    json={"email": "bench@example.com", "password": "SafePass1234"},
                ).json()["access_token"]
                h = {"Authorization": f"Bearer {tok}"}
                sec = client.post("/api/v1/auth/mfa/setup", headers=h).json()["secret"]
                tok = client.post(
                    "/api/v1/auth/mfa/verify",
                    headers=h,
                    json={"totp_code": pyotp.TOTP(sec).now()},
                ).json()["access_token"]
                h = {"Authorization": f"Bearer {tok}"}
                org_id = client.post(
                    "/api/v1/organizations/",
                    headers=h,
                    json={"name": "Bench Org", "slug": "bench-org", "country_code": "NG"},
                ).json()["id"]
                farm_id = client.post(
                    "/api/v1/farms/",
                    headers=h,
                    json={
                        "organization_id": org_id,
                        "name": "Bench Farm",
                        "country_code": "NG",
                        "admin_region": "Kano",
                    },
                ).json()["id"]
                field_id = client.post(
                    "/api/v1/fields/",
                    headers=h,
                    json={"farm_id": farm_id, "name": "Bench Plot"},
                ).json()["id"]
                client.post(
                    "/api/v1/crop-health/observations",
                    headers=h,
                    json={"field_id": field_id, "symptom_notes": "Synthetic bench"},
                )

                workloads.append(
                    _measure_workload(
                        "api_health_live",
                        lambda: client.get("/health/live").status_code == 200,
                        warmup=warmup,
                        requests=requests,
                    )
                )
                workloads.append(
                    _measure_workload(
                        "api_meta",
                        lambda: client.get("/api/v1/meta").status_code == 200,
                        warmup=warmup,
                        requests=requests,
                    )
                )
                workloads.append(
                    _measure_workload(
                        "api_farms_list_auth",
                        lambda: client.get("/api/v1/farms/", headers=h).status_code == 200,
                        warmup=warmup,
                        requests=requests,
                    )
                )
                workloads.append(
                    _measure_workload(
                        "api_observations_list_auth",
                        lambda: client.get(
                            "/api/v1/crop-health/observations", headers=h
                        ).status_code
                        == 200,
                        warmup=warmup,
                        requests=requests,
                    )
                )
                workloads.append(
                    _measure_workload(
                        "api_ml_status",
                        lambda: client.get("/api/v1/ml/status").status_code == 200,
                        warmup=warmup,
                        requests=requests,
                    )
                )
                workloads.append(
                    _measure_workload(
                        "storage_integrity_read",
                        lambda: storage.get_bytes(
                            storage_key, expected_sha256=expected_sha256
                        )
                        == png_bytes,
                        warmup=warmup,
                        requests=requests,
                    )
                )
                workloads.append(
                    _measure_workload(
                        "image_validate_128px_png",
                        lambda: len(
                            sanitize_uploaded_image(
                                png_bytes, max_bytes=2 * 1024 * 1024
                            ).content
                        )
                        > 0,
                        warmup=warmup,
                        requests=requests,
                    )
                )
        finally:
            engine.dispose()

    total_requests = sum(w["request_count"] for w in workloads)
    total_failures = sum(w["failure_count"] for w in workloads)
    summary = {
        "classification": "MEASURED_SYNTHETIC_ENVIRONMENT_SPECIFIC_NOT_PRODUCTION_VALIDATED",
        "environment": {
            "os": platform.platform(),
            "python": platform.python_version(),
            "cpu_count": os.cpu_count(),
            "backend_db": "disposable_sqlite_tempfile",
            "storage_backend": "local_filesystem_tempfile",
            "admission_backend": "in_memory_synthetic",
        },
        "total_requests": total_requests,
        "total_successes": total_requests - total_failures,
        "total_failures": total_failures,
        "workloads": workloads,
    }
    print(json.dumps(summary, indent=2))
    if total_failures != 0:
        print("PHASE28_BENCHMARK_VERIFIED=false")
        return 1
    print("PHASE28_BENCHMARK_VERIFIED=true")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
