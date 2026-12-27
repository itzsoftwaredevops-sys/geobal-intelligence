# GEOBAL INTELLIGENCE — Performance Methodology (`28C`)

## Scope & Classification

All benchmarks produced by `scripts/verify_phase28_performance_benchmark.py` are strictly classified as:

- `MEASURED_SYNTHETIC`
- `ENVIRONMENT_SPECIFIC`
- `NOT_PRODUCTION_VALIDATED`

No synthetic latency, throughput, or memory figure represents a production SLO, SLA, capacity ceiling, or scalability proof.

## Controls & Measurement Protocol

- **Timing:** Monotonic `time.perf_counter()` per request and per measured window.
- **Warm-up Separation:** `--warmup 10` warm-up iterations executed and discarded prior to measurement.
- **Bounded Workload:** `--requests 60` (hard-capped at `200`, concurrency `1`, local in-process disposable SQLite + local temp storage + in-memory admission).
- **Percentile Method:** Nearest-rank (`ceil(p/100 * n) - 1`). Because `n = 60 < 100`, `p99` is explicitly flagged `LIMITED_SAMPLE (n < 100; p99 approximates max observed sample)`.
- **Memory Measurement:** Python `tracemalloc` peak traced allocation (`python_tracemalloc_peak_kb`) per workload. Does not capture OS RSS outside Python heaps.
- **Distinct Workloads (never aggregated):** `api_health_live`, `api_meta`, `api_farms_list_auth`, `api_observations_list_auth`, `api_ml_status`, `storage_integrity_read`, `image_validate_128px_png`.
- **Error Accounting:** Every failed request is counted in `failure_count` and `error_rate_pct`; any non-zero failure exits non-zero.
