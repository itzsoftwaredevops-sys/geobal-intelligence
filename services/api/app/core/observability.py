"""Lightweight Prometheus metrics registry and honest telemetry integration hooks."""

from __future__ import annotations

import importlib.util
import re
import threading
from dataclasses import dataclass

from app.core.config import Settings

_LATENCY_BUCKETS: tuple[float, ...] = (0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
_ALLOWED_INFERENCE_OUTCOMES: frozenset[str] = frozenset(
    {"ADMITTED", "QUOTA_EXCEEDED", "ADMISSION_UNAVAILABLE"}
)
_ALLOWED_INFERENCE_REASONS: frozenset[str] = frozenset(
    {
        "ADMITTED",
        "USER_EXHAUSTED",
        "TENANT_EXHAUSTED",
        "BOTH_EXHAUSTED",
        "config_missing",
        "unsupported_adapter",
        "fallback_prohibited",
        "invalid_quota_keys",
        "invalid_quota_limit",
        "invalid_quota_window",
        "invalid_key_count",
        "duplicate_keys",
        "invalid_arg_count",
        "invalid_args",
        "invalid_key_type",
        "invalid_counter",
        "counter_out_of_range",
        "missing_ttl",
        "invalid_ttl",
        "invalid_script_response",
        "redis_timeout",
        "redis_auth_failed",
        "redis_connection_failed",
        "redis_command_failed",
        "cache_unhealthy",
        "memory_quota_capacity_exceeded",
        "other",
    }
)
_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


def normalize_metric_path(path: str) -> str:
    """Collapse UUID segments to avoid high-cardinality metric labels."""
    return _UUID_RE.sub("{id}", path)


class MetricsRegistry:
    """Thread-safe in-process HTTP metrics registry exporting Prometheus text format."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._requests: dict[tuple[str, str, int], int] = {}
        self._errors: dict[tuple[str, str], int] = {}
        self._rate_limit_blocks: int = 0
        self._inference_admissions: dict[tuple[str, str], int] = {}
        self._duration_sum: dict[str, float] = {}
        self._duration_count: dict[str, int] = {}
        self._duration_buckets: dict[tuple[str, float], int] = {}
        self._idempotency_conflicts: dict[tuple[str, str], int] = {}
        self._idempotency_replays: dict[str, int] = {}
        self._privacy_deletions: dict[str, int] = {}
        self._worker_jobs: dict[tuple[str, str], int] = {}
        self._worker_heartbeat_ts: float = 0.0
        self._worker_queue_depth: int = 0
        self._worker_oldest_age_s: float | None = 0.0
        self._worker_active_processing: int = 0
        self._worker_dlq_depth: int = 0
        self._worker_recoveries: int = 0
        self._worker_failures: dict[tuple[str, str], int] = {}
        self._worker_duration_sum: dict[str, float] = {}
        self._worker_duration_count: dict[str, int] = {}
        self._worker_duration_buckets: dict[tuple[str, float], int] = {}
        self._backup_verifications: dict[str, int] = {}
        self._storage_errors: dict[tuple[str, str], int] = {}
        self._storage_requests: dict[tuple[str, str], int] = {}
        self._upload_admissions: dict[str, int] = {}
        self._durable_jobs: dict[tuple[str, str], int] = {}
        self._durable_reconciliation_backlog: int = 0
        self._dependency_health_failures: dict[str, int] = {}

    def record_storage_request(self, operation: str, outcome: str) -> None:
        safe_op = (
            operation if operation in {"get_bytes", "put_bytes", "delete", "head"} else "other"
        )
        safe_out = (
            outcome
            if outcome in {"ok", "error", "integrity_rejected", "not_found"}
            else "other"
        )
        key = (safe_op, safe_out)
        with self._lock:
            self._storage_requests[key] = self._storage_requests.get(key, 0) + 1

    def record_upload_admission(self, outcome: str) -> None:
        safe_out = (
            outcome
            if outcome in {"admitted", "rejected_capacity", "rejected_unconfigured", "failed"}
            else "other"
        )
        with self._lock:
            self._upload_admissions[safe_out] = self._upload_admissions.get(safe_out, 0) + 1

    def record_durable_job(self, task_name: str, status: str) -> None:
        safe_status = (
            status
            if status
            in {
                "PENDING",
                "QUEUED",
                "PROCESSING",
                "SUCCEEDED",
                "RETRYABLE_FAILURE",
                "TERMINAL_FAILURE",
                "RECONCILED",
            }
            else "other"
        )
        safe_task = task_name[:64] if task_name else "unknown"
        key = (safe_task, safe_status)
        with self._lock:
            self._durable_jobs[key] = self._durable_jobs.get(key, 0) + 1

    def set_durable_reconciliation_backlog(self, count: int) -> None:
        with self._lock:
            self._durable_reconciliation_backlog = max(0, int(count))

    def record_storage_error(self, operation: str, error_type: str) -> None:
        key = (operation, error_type)
        with self._lock:
            self._storage_errors[key] = self._storage_errors.get(key, 0) + 1

    def record_dependency_health_failure(self, component: str) -> None:
        with self._lock:
            self._dependency_health_failures[component] = (
                self._dependency_health_failures.get(component, 0) + 1
            )

    def record_inference_admission(self, outcome: str, reason: str) -> None:
        safe_outcome = (
            outcome if outcome in _ALLOWED_INFERENCE_OUTCOMES else "ADMISSION_UNAVAILABLE"
        )
        safe_reason = reason if reason in _ALLOWED_INFERENCE_REASONS else "other"
        key = (safe_outcome, safe_reason)
        with self._lock:
            self._inference_admissions[key] = self._inference_admissions.get(key, 0) + 1

    def record_idempotency_conflict(self, route: str, reason: str) -> None:
        key = (normalize_metric_path(route), reason)
        with self._lock:
            self._idempotency_conflicts[key] = self._idempotency_conflicts.get(key, 0) + 1

    def record_idempotency_replay(self, route: str) -> None:
        norm = normalize_metric_path(route)
        with self._lock:
            self._idempotency_replays[norm] = self._idempotency_replays.get(norm, 0) + 1

    def record_privacy_deletion(self, status: str) -> None:
        with self._lock:
            self._privacy_deletions[status] = self._privacy_deletions.get(status, 0) + 1

    def record_worker_job(self, task_name: str, outcome: str) -> None:
        key = (task_name, outcome)
        with self._lock:
            self._worker_jobs[key] = self._worker_jobs.get(key, 0) + 1

    def record_worker_heartbeat(self, timestamp_s: float) -> None:
        with self._lock:
            self._worker_heartbeat_ts = max(0.0, float(timestamp_s))

    def update_worker_queue_gauges(
        self,
        *,
        queue_depth: int,
        active_processing: int,
        dlq_depth: int,
        oldest_age_seconds: float | None,
    ) -> None:
        with self._lock:
            self._worker_queue_depth = max(0, int(queue_depth))
            self._worker_active_processing = max(0, int(active_processing))
            self._worker_dlq_depth = max(0, int(dlq_depth))
            self._worker_oldest_age_s = (
                None if oldest_age_seconds is None else max(0.0, float(oldest_age_seconds))
            )

    def record_worker_job_duration(self, task_name: str, duration_s: float) -> None:
        safe_duration = max(0.0, float(duration_s))
        with self._lock:
            self._worker_duration_sum[task_name] = (
                self._worker_duration_sum.get(task_name, 0.0) + safe_duration
            )
            self._worker_duration_count[task_name] = (
                self._worker_duration_count.get(task_name, 0) + 1
            )
            for bound in _LATENCY_BUCKETS:
                if safe_duration <= bound:
                    b_key = (task_name, bound)
                    self._worker_duration_buckets[b_key] = (
                        self._worker_duration_buckets.get(b_key, 0) + 1
                    )

    def record_worker_job_failure(self, task_name: str, reason: str) -> None:
        key = (task_name, reason)
        with self._lock:
            self._worker_failures[key] = self._worker_failures.get(key, 0) + 1

    def record_worker_recovery(self, count: int) -> None:
        if count > 0:
            with self._lock:
                self._worker_recoveries += int(count)

    def record_backup_verification(self, status: str) -> None:
        with self._lock:
            self._backup_verifications[status] = self._backup_verifications.get(status, 0) + 1

    def record_request(self, method: str, path: str, status_code: int, duration_s: float) -> None:
        norm_path = normalize_metric_path(path)
        key = (method.upper(), norm_path, int(status_code))
        with self._lock:
            self._requests[key] = self._requests.get(key, 0) + 1
            if status_code >= 500:
                err_key = (method.upper(), norm_path)
                self._errors[err_key] = self._errors.get(err_key, 0) + 1
            if status_code == 429:
                self._rate_limit_blocks += 1

            self._duration_sum[norm_path] = self._duration_sum.get(norm_path, 0.0) + max(
                0.0, duration_s
            )
            self._duration_count[norm_path] = self._duration_count.get(norm_path, 0) + 1
            for bound in _LATENCY_BUCKETS:
                if duration_s <= bound:
                    b_key = (norm_path, bound)
                    self._duration_buckets[b_key] = self._duration_buckets.get(b_key, 0) + 1

    def render_prometheus_text(self) -> str:
        lines: list[str] = [
            "# HELP geobal_http_requests_total Total HTTP requests handled by GEOBAL API.",
            "# TYPE geobal_http_requests_total counter",
        ]
        with self._lock:
            for (method, path, code), count in sorted(self._requests.items()):
                lines.append(
                    f'geobal_http_requests_total{{method="{method}",path="{path}",'
                    f'status="{code}"}} {count}'
                )

            lines.extend(
                [
                    "# HELP geobal_http_errors_total Total HTTP 5xx error responses.",
                    "# TYPE geobal_http_errors_total counter",
                ]
            )
            for (method, path), count in sorted(self._errors.items()):
                lines.append(
                    f'geobal_http_errors_total{{method="{method}",path="{path}"}} {count}'
                )

            lines.extend(
                [
                    "# HELP geobal_rate_limit_blocks_total Total HTTP 429 rate-limit blocks.",
                    "# TYPE geobal_rate_limit_blocks_total counter",
                    f"geobal_rate_limit_blocks_total {self._rate_limit_blocks}",
                    "# HELP geobal_inference_admission_total Inference admission decisions.",
                    "# TYPE geobal_inference_admission_total counter",
                ]
            )
            for (outcome, reason), count in sorted(self._inference_admissions.items()):
                lines.append(
                    f'geobal_inference_admission_total{{outcome="{outcome}",'
                    f'reason="{reason}"}} {count}'
                )
            lines.extend(
                [
                    "# HELP geobal_http_request_duration_seconds Request latency histogram.",
                    "# TYPE geobal_http_request_duration_seconds histogram",
                ]
            )
            for path in sorted(self._duration_count.keys()):
                for bound in _LATENCY_BUCKETS:
                    c = self._duration_buckets.get((path, bound), 0)
                    lines.append(
                        f'geobal_http_request_duration_seconds_bucket{{path="{path}",'
                        f'le="{bound}"}} {c}'
                    )
                total = self._duration_count[path]
                total_s = self._duration_sum[path]
                lines.append(
                    f'geobal_http_request_duration_seconds_bucket{{path="{path}",'
                    f'le="+Inf"}} {total}'
                )
                lines.append(
                    f'geobal_http_request_duration_seconds_sum{{path="{path}"}} {total_s:.6f}'
                )
                lines.append(
                    f'geobal_http_request_duration_seconds_count{{path="{path}"}} {total}'
                )

            lines.extend(
                [
                    "# HELP geobal_idempotency_conflicts_total Total Idempotency-Key conflicts.",
                    "# TYPE geobal_idempotency_conflicts_total counter",
                ]
            )
            for (route, reason), count in sorted(self._idempotency_conflicts.items()):
                lines.append(
                    f'geobal_idempotency_conflicts_total{{route="{route}",'
                    f'reason="{reason}"}} {count}'
                )

            lines.extend(
                [
                    "# HELP geobal_idempotency_replays_total Total Idempotency-Key replays.",
                    "# TYPE geobal_idempotency_replays_total counter",
                ]
            )
            for route, count in sorted(self._idempotency_replays.items()):
                lines.append(f'geobal_idempotency_replays_total{{route="{route}"}} {count}')

            lines.extend(
                [
                    "# HELP geobal_privacy_deletions_total Privacy account deletion outcomes.",
                    "# TYPE geobal_privacy_deletions_total counter",
                ]
            )
            for status, count in sorted(self._privacy_deletions.items()):
                lines.append(f'geobal_privacy_deletions_total{{status="{status}"}} {count}')

            lines.extend(
                [
                    "# HELP geobal_worker_jobs_total Background worker job outcomes.",
                    "# TYPE geobal_worker_jobs_total counter",
                ]
            )
            for (task_name, outcome), count in sorted(self._worker_jobs.items()):
                lines.append(
                    f'geobal_worker_jobs_total{{task_name="{task_name}",'
                    f'outcome="{outcome}"}} {count}'
                )

            lines.extend(
                [
                    "# HELP geobal_worker_heartbeat_timestamp_seconds Last worker heartbeat epoch.",
                    "# TYPE geobal_worker_heartbeat_timestamp_seconds gauge",
                    f"geobal_worker_heartbeat_timestamp_seconds {self._worker_heartbeat_ts:.3f}",
                    "# HELP geobal_worker_queue_depth Current queued background jobs.",
                    "# TYPE geobal_worker_queue_depth gauge",
                    f"geobal_worker_queue_depth {self._worker_queue_depth}",
                    "# HELP geobal_worker_oldest_queued_job_age_seconds Age of oldest queued job.",
                    "# TYPE geobal_worker_oldest_queued_job_age_seconds gauge",
                    (
                        "geobal_worker_oldest_queued_job_age_seconds NaN"
                        if self._worker_oldest_age_s is None
                        else f"geobal_worker_oldest_queued_job_age_seconds "
                        f"{self._worker_oldest_age_s:.3f}"
                    ),
                    "# HELP geobal_worker_active_processing Jobs currently in processing state.",
                    "# TYPE geobal_worker_active_processing gauge",
                    f"geobal_worker_active_processing {self._worker_active_processing}",
                    "# HELP geobal_worker_dlq_depth Current dead-letter queue depth.",
                    "# TYPE geobal_worker_dlq_depth gauge",
                    f"geobal_worker_dlq_depth {self._worker_dlq_depth}",
                    "# HELP geobal_worker_recoveries_total Abandoned jobs recovered/requeued.",
                    "# TYPE geobal_worker_recoveries_total counter",
                    f"geobal_worker_recoveries_total {self._worker_recoveries}",
                    "# HELP geobal_worker_job_failures_total Failed worker job attempts.",
                    "# TYPE geobal_worker_job_failures_total counter",
                ]
            )
            for (task_name, reason), count in sorted(self._worker_failures.items()):
                lines.append(
                    f'geobal_worker_job_failures_total{{task_name="{task_name}",'
                    f'reason="{reason}"}} {count}'
                )
            lines.extend(
                [
                    "# HELP geobal_worker_job_duration_seconds Worker job duration histogram.",
                    "# TYPE geobal_worker_job_duration_seconds histogram",
                ]
            )
            for task_name in sorted(self._worker_duration_count.keys()):
                for bound in _LATENCY_BUCKETS:
                    c = self._worker_duration_buckets.get((task_name, bound), 0)
                    lines.append(
                        f'geobal_worker_job_duration_seconds_bucket{{task_name="{task_name}",'
                        f'le="{bound}"}} {c}'
                    )
                total = self._worker_duration_count[task_name]
                total_s = self._worker_duration_sum[task_name]
                lines.append(
                    f'geobal_worker_job_duration_seconds_bucket{{task_name="{task_name}",'
                    f'le="+Inf"}} {total}'
                )
                lines.append(
                    f'geobal_worker_job_duration_seconds_sum{{task_name="{task_name}"}} '
                    f"{total_s:.6f}"
                )
                lines.append(
                    f'geobal_worker_job_duration_seconds_count{{task_name="{task_name}"}} {total}'
                )

            lines.extend(
                [
                    "# HELP geobal_backup_verifications_total Backup verification outcomes.",
                    "# TYPE geobal_backup_verifications_total counter",
                ]
            )
            for status, count in sorted(self._backup_verifications.items()):
                lines.append(f'geobal_backup_verifications_total{{status="{status}"}} {count}')

            lines.extend(
                [
                    "# HELP geobal_storage_errors_total Object storage operation errors.",
                    "# TYPE geobal_storage_errors_total counter",
                ]
            )
            for (operation, error_type), count in sorted(self._storage_errors.items()):
                lines.append(
                    f'geobal_storage_errors_total{{operation="{operation}",'
                    f'error_type="{error_type}"}} {count}'
                )

            lines.extend(
                [
                    "# HELP geobal_dependency_health_failures_total Dependency probe failures.",
                    "# TYPE geobal_dependency_health_failures_total counter",
                ]
            )
            for component, count in sorted(self._dependency_health_failures.items()):
                lines.append(
                    f'geobal_dependency_health_failures_total{{component="{component}"}} {count}'
                )

            lines.extend(
                [
                    "# HELP geobal_storage_requests_total Object storage request outcomes.",
                    "# TYPE geobal_storage_requests_total counter",
                ]
            )
            for (operation, outcome), count in sorted(self._storage_requests.items()):
                lines.append(
                    f'geobal_storage_requests_total{{operation="{operation}",'
                    f'outcome="{outcome}"}} {count}'
                )

            lines.extend(
                [
                    "# HELP geobal_upload_admission_total Bounded upload admission decisions.",
                    "# TYPE geobal_upload_admission_total counter",
                ]
            )
            for outcome, count in sorted(self._upload_admissions.items()):
                lines.append(
                    f'geobal_upload_admission_total{{outcome="{outcome}"}} {count}'
                )

            lines.extend(
                [
                    "# HELP geobal_durable_jobs_total Durable critical job lifecycle events.",
                    "# TYPE geobal_durable_jobs_total counter",
                ]
            )
            for (task_name, j_status), count in sorted(self._durable_jobs.items()):
                lines.append(
                    f'geobal_durable_jobs_total{{task_name="{task_name}",'
                    f'status="{j_status}"}} {count}'
                )

            lines.extend(
                [
                    "# HELP geobal_durable_job_reconciliation_backlog Reconciliation backlog.",
                    "# TYPE geobal_durable_job_reconciliation_backlog gauge",
                    "geobal_durable_job_reconciliation_backlog "
                    f"{self._durable_reconciliation_backlog}",
                ]
            )

        return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class TelemetryStatus:
    sentry_status: str
    otel_status: str


def get_telemetry_status(settings: Settings) -> TelemetryStatus:
    """Report actual Sentry/OpenTelemetry hook status without claiming uninstalled SDKs."""
    if not settings.sentry_dsn:
        sentry_status = "NOT_CONFIGURED"
    elif importlib.util.find_spec("sentry_sdk") is None:
        sentry_status = "CONFIGURED_SDK_NOT_INSTALLED"
    else:
        sentry_status = "READY"

    if not settings.otel_exporter_otlp_endpoint:
        otel_status = "NOT_CONFIGURED"
    elif importlib.util.find_spec("opentelemetry") is None:
        otel_status = "CONFIGURED_SDK_NOT_INSTALLED"
    else:
        otel_status = "READY"

    return TelemetryStatus(sentry_status=sentry_status, otel_status=otel_status)
