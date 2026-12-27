# GEOBAL INTELLIGENCE — Synthetic Benchmark Results (`28C`)

> **Classification:** `MEASURED_SYNTHETIC` | `ENVIRONMENT_SPECIFIC` | `NOT_PRODUCTION_VALIDATED`
> These figures are bounded single-process local synthetic baseline observations ONLY and must **never** be interpreted as production capacity, throughput, latency guarantees, or SLA/SLO compliance.

## Local Measurement Environment

- **Script:** `scripts/verify_phase28_performance_benchmark.py --warmup 10 --requests 60`
- **Database / Storage / Admission:** Disposable SQLite tempfile, local filesystem tempfile, in-memory synthetic admission.
- **Totals:** `420` requests, `420` successes, `0` failures (`0.0%` error rate), concurrency `1`, warm-up `10` per workload.
- **Percentile Method:** Nearest-rank (`n = 60 < 100`, so `p99` carries `LIMITED_SAMPLE` caveat — approximates max observed sample).
- **Status:** `PHASE28_BENCHMARK_VERIFIED=true`

## Per-Workload Measurements (Reported Separately — Never Aggregated)

| Workload | `n` | Fail | `p50` (ms) | `p95` (ms) | `p99` (ms)* | Throughput (rps) | Peak Python KB (`tracemalloc`) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `api_health_live` | `60` | `0` | `28.346` | `35.022` | `36.944` | `34.77` | `410.61` |
| `api_meta` | `60` | `0` | `28.263` | `49.608` | `64.588` | `33.47` | `404.31` |
| `api_farms_list_auth` | `60` | `0` | `41.429` | `69.768` | `82.403` | `21.66` | `679.38` |
| `api_observations_list_auth` | `60` | `0` | `66.107` | `86.333` | `103.046` | `15.34` | `693.67` |
| `api_ml_status` | `60` | `0` | `27.230` | `50.267` | `58.980` | `31.73` | `651.63` |
| `storage_integrity_read` | `60` | `0` | `2.119` | `7.715` | `13.648` | `348.16` | `195.00` |
| `image_validate_128px_png` | `60` | `0` | `3.621` | `15.644` | `80.244` | `132.01` | `75.09` |

\*`p99` is `LIMITED_SAMPLE (n < 100; approximates max observed sample)`. `tracemalloc` measures Python heap allocations only, not total OS RSS.

## Limitations

- Single-threaded in-process `TestClient` (no TLS, network hop, Nginx, Gunicorn multi-worker, PostgreSQL, or Redis network latency).
- Production CPU/memory/concurrency capacity remains **`NOT_VERIFIED`** (`RR-INT-08`, `RR-INT-09`).
- CI runner measurements are reported separately in the IDE closure report from the exact-final-commit GitHub Actions run.
