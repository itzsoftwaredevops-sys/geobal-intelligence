"""Lightweight Prometheus metrics registry and honest telemetry integration hooks."""

from __future__ import annotations

import importlib.util
import re
import threading
from dataclasses import dataclass

from app.core.config import Settings

_LATENCY_BUCKETS: tuple[float, ...] = (0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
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
        self._duration_sum: dict[str, float] = {}
        self._duration_count: dict[str, int] = {}
        self._duration_buckets: dict[tuple[str, float], int] = {}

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
