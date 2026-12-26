"""Environment-validated application configuration."""

from __future__ import annotations

import math
import re
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_INSECURE_SECRET = "dev-only-insecure-placeholder-replace-before-staging-or-prod"  # noqa: S105

# Intentional API/ML runtime boundary (Phase 24A.2.2.2): keep CropVision URL/token
# validation self-contained here so standalone API/Alembic execution does not require
# the monorepo root (ml.*) on sys.path. Behavioral parity with ml.inference.engine is
# enforced by services/api/tests/test_config_security.py.
_CROPVISION_MIN_TOKEN_LEN = 24
_CROPVISION_MAX_TOKEN_LEN = 512
_CROPVISION_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
_SAFE_S3_BUCKET_RE = re.compile(r"^[a-z0-9][a-z0-9.\-]{1,61}[a-z0-9]$")
_PLACEHOLDER_SECRETS = frozenset(
    {
        DEFAULT_INSECURE_SECRET,
        "minio_dev_only",
        "minio_dev_secret_change_me",
        "dev_only_change_me",
    }
)


def validate_cropvision_service_token(token: str) -> bytes:
    """Validate an opaque CropVision service credential without echoing its value."""
    if not isinstance(token, str):
        raise ValueError("CROPVISION_SERVICE_TOKEN must be a string.")
    if len(token) < _CROPVISION_MIN_TOKEN_LEN or len(token) > _CROPVISION_MAX_TOKEN_LEN:
        raise ValueError(
            "CROPVISION_SERVICE_TOKEN length must be between "
            f"{_CROPVISION_MIN_TOKEN_LEN} and {_CROPVISION_MAX_TOKEN_LEN} characters."
        )
    for ch in token:
        code = ord(ch)
        if code < 0x21 or code > 0x7E or ch == ",":
            raise ValueError(
                "CROPVISION_SERVICE_TOKEN must contain only printable ASCII characters "
                "without whitespace, control characters, or commas."
            )
    return token.encode("ascii")


def validate_cropvision_service_url(raw_url: str, *, allow_loopback_http: bool = False) -> str:
    """Validate CropVision base URL strictly; forbid userinfo, query, fragment, and unsafe HTTP."""
    if not isinstance(raw_url, str) or not raw_url:
        raise ValueError("CROPVISION_SERVICE_URL must be a non-empty URL.")
    for ch in raw_url:
        code = ord(ch)
        if code <= 0x20 or code == 0x7F:
            raise ValueError(
                "CROPVISION_SERVICE_URL must not contain whitespace or control characters."
            )
    if "\\" in raw_url or "%" in raw_url or ";" in raw_url:
        raise ValueError("CROPVISION_SERVICE_URL contains disallowed or ambiguous characters.")
    if "@" in raw_url:
        raise ValueError("CROPVISION_SERVICE_URL must not contain embedded credentials.")
    if "?" in raw_url or "#" in raw_url:
        raise ValueError("CROPVISION_SERVICE_URL must not contain query strings or fragments.")
    if not (raw_url.startswith("https://") or raw_url.startswith("http://")):
        raise ValueError("CROPVISION_SERVICE_URL must use lowercase https:// or http:// scheme.")

    try:
        parsed = urlsplit(raw_url)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("CROPVISION_SERVICE_URL is malformed or has an invalid port.") from exc

    if parsed.scheme not in {"https", "http"}:
        raise ValueError("CROPVISION_SERVICE_URL scheme must be https or http.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("CROPVISION_SERVICE_URL must not contain embedded credentials.")
    if parsed.query or parsed.fragment:
        raise ValueError("CROPVISION_SERVICE_URL must not contain query strings or fragments.")
    hostname = parsed.hostname
    if not hostname:
        raise ValueError("CROPVISION_SERVICE_URL must include a valid hostname.")
    if port is not None and not (1 <= port <= 65535):
        raise ValueError("CROPVISION_SERVICE_URL port must be between 1 and 65535.")

    path = parsed.path
    if "//" in path or "/./" in path or path.endswith("/.") or ".." in path.split("/"):
        raise ValueError("CROPVISION_SERVICE_URL path contains disallowed traversal segments.")

    if parsed.scheme == "http" and (
        not allow_loopback_http or hostname.lower() not in _CROPVISION_LOOPBACK_HOSTS
    ):
        raise ValueError(
            "CROPVISION_SERVICE_URL must use https:// outside isolated loopback development."
        )

    return raw_url.rstrip("/")

AppEnv = Literal["development", "demo", "staging", "production"]
StorageBackendKind = Literal["s3", "local"]


class Settings(BaseSettings):
    """Typed runtime settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    geobal_env: AppEnv = "development"
    service_name: str = "geobal-api"
    log_level: str = "INFO"

    secret_key: str = DEFAULT_INSECURE_SECRET

    database_url: str = "sqlite:///./geobal_dev.db"
    db_echo: bool = False

    redis_url: str = "redis://localhost:6379/0"
    redis_socket_timeout_seconds: float = 2.0

    storage_backend: StorageBackendKind = "local"
    local_storage_dir: str = "./.local_storage"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_region: str = "us-east-1"
    s3_bucket: str = "geobal-private-media"
    s3_addressing_style: Literal["path", "virtual"] = "path"
    s3_verify_tls: bool = True
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_presign_ttl_seconds: int = 900
    s3_timeout_seconds: float = 3.0

    cors_origins: str = (
        "http://localhost:3001,"
        "http://localhost:3002,"
        "http://localhost:3003,"
        "http://localhost:3004"
    )
    max_upload_bytes: int = 10 * 1024 * 1024

    # Authentication, sessions, MFA, and rate limiting (Phase 3)
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 14
    password_reset_ttl_minutes: int = 30
    auth_rate_limit_max_attempts: int = 10
    auth_rate_limit_window_seconds: int = 300
    jwt_issuer: str = "geobal-api"
    jwt_audience: str = "geobal-clients"
    cookie_secure: bool | None = None

    # Inference admission quotas (Phase 24 — NO unvalidated production numerical defaults)
    inference_rate_limit_user_max: int | None = None
    inference_rate_limit_user_window_seconds: int | None = None
    inference_rate_limit_tenant_max: int | None = None
    inference_rate_limit_tenant_window_seconds: int | None = None
    inference_admission_backend: Literal["redis", "memory"] | None = None
    # Bounded upload processing concurrency (Phase 25E — NO unvalidated production default)
    upload_max_in_flight: int | None = None

    @field_validator(
        "inference_rate_limit_user_max",
        "inference_rate_limit_user_window_seconds",
        "inference_rate_limit_tenant_max",
        "inference_rate_limit_tenant_window_seconds",
        "upload_max_in_flight",
        mode="before",
    )
    @classmethod
    def _parse_optional_strict_int(cls, value: object) -> int | None:
        if value is None:
            return None
        if isinstance(value, bool):
            raise ValueError("Inference quota settings must be positive integers, not booleans.")
        if isinstance(value, float):
            raise ValueError("Inference quota settings must be exact positive integers.")
        if isinstance(value, str):
            stripped = value.strip()
            if stripped == "":
                return None
            if (
                not stripped.isascii()
                or not stripped.isdigit()
                or stripped[0] == "0"
            ):
                raise ValueError(
                    "Inference quota settings must be canonical positive base-10 integers "
                    "without leading zeros or signs."
                )
            return int(stripped, 10)
        if isinstance(value, int):
            return value
        raise ValueError("Inference quota settings must be exact positive integers.")

    @field_validator("inference_rate_limit_user_max", "inference_rate_limit_tenant_max")
    @classmethod
    def _validate_inference_quota_max(cls, value: int | None) -> int | None:
        if value is None:
            return None
        # Technical representation safety bounds only — NOT validated production capacity defaults.
        if value < 1 or value > 1_000_000:
            raise ValueError(
                "INFERENCE_RATE_LIMIT_*_MAX must be between 1 and 1000000."
            )
        return value

    @field_validator("upload_max_in_flight")
    @classmethod
    def _validate_upload_max_in_flight(cls, value: int | None) -> int | None:
        if value is None:
            return None
        # Technical representation safety bound only — NOT a validated production capacity default.
        if value < 1 or value > 64:
            raise ValueError("UPLOAD_MAX_IN_FLIGHT must be between 1 and 64.")
        return value

    @field_validator("s3_timeout_seconds")
    @classmethod
    def _validate_s3_timeout(cls, value: float) -> float:
        if not math.isfinite(value) or value < 0.2 or value > 60.0:
            raise ValueError("S3_TIMEOUT_SECONDS must be a finite number between 0.2 and 60.0.")
        return value

    @field_validator("redis_socket_timeout_seconds")
    @classmethod
    def _validate_redis_socket_timeout(cls, value: float) -> float:
        if not math.isfinite(value) or value < 0.2 or value > 30.0:
            raise ValueError(
                "REDIS_SOCKET_TIMEOUT_SECONDS must be a finite number between 0.2 and 30.0."
            )
        return value

    @field_validator(
        "inference_rate_limit_user_window_seconds",
        "inference_rate_limit_tenant_window_seconds",
    )
    @classmethod
    def _validate_inference_quota_window(cls, value: int | None) -> int | None:
        if value is None:
            return None
        # Technical representation safety bounds only — NOT validated production capacity defaults.
        if value < 1 or value > 86_400:
            raise ValueError(
                "INFERENCE_RATE_LIMIT_*_WINDOW_SECONDS must be between 1 and 86400."
            )
        return value

    @property
    def inference_quotas_configured(self) -> bool:
        return all(
            value is not None
            for value in (
                self.inference_rate_limit_user_max,
                self.inference_rate_limit_user_window_seconds,
                self.inference_rate_limit_tenant_max,
                self.inference_rate_limit_tenant_window_seconds,
            )
        )

    @property
    def effective_inference_admission_backend(self) -> Literal["redis", "memory"]:
        if self.inference_admission_backend is not None:
            return self.inference_admission_backend
        if self.geobal_env in {"demo", "staging", "production"} or self.redis_url.startswith(
            ("redis://", "rediss://", "unix://")
        ):
            return "redis"
        return "memory"

    # CropVision inference worker (Phase 5 / 24A.2.2) — empty defaults to NOT_TRAINED backend
    cropvision_service_url: str = ""
    cropvision_service_token: SecretStr = Field(default=SecretStr(""))
    cropvision_timeout_seconds: float = 5.0

    @field_validator("cropvision_timeout_seconds")
    @classmethod
    def _validate_cropvision_timeout(cls, value: float) -> float:
        if value < 0.2 or value > 60.0:
            raise ValueError("CROPVISION_TIMEOUT_SECONDS must be between 0.2 and 60.0")
        return value

    # AgroClimate weather provider abstraction (Phase 7)
    weather_provider_primary: str = "open_meteo"
    open_meteo_forecast_url: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_archive_url: str = "https://archive-api.open-meteo.com/v1/archive"
    weather_timeout_seconds: float = 5.0
    weather_max_retries: int = 2
    weather_retry_backoff_seconds: float = 0.2
    weather_forecast_cache_ttl_seconds: int = 1800
    weather_history_cache_ttl_seconds: int = 21600
    weather_stale_max_age_seconds: int = 86400
    weather_secondary_api_url: str = ""
    weather_secondary_api_key: str = ""

    @field_validator("weather_timeout_seconds")
    @classmethod
    def _validate_weather_timeout(cls, value: float) -> float:
        if value < 0.2 or value > 30.0:
            raise ValueError("WEATHER_TIMEOUT_SECONDS must be between 0.2 and 30.0")
        return value

    @field_validator("weather_max_retries")
    @classmethod
    def _validate_weather_retries(cls, value: int) -> int:
        if value < 0 or value > 5:
            raise ValueError("WEATHER_MAX_RETRIES must be between 0 and 5")
        return value

    # GeoAgro satellite provider configuration (Phase 8)
    sentinel_stac_url: str = "https://catalogue.dataspace.copernicus.eu/stac/search"
    sentinel_client_id: str = ""
    sentinel_client_secret: str = ""
    wapor_api_url: str = ""
    geo_timeout_seconds: float = 8.0
    geo_max_retries: int = 2
    geo_retry_backoff_seconds: float = 0.2
    geo_max_cloud_cover_pct: float = 40.0
    geo_min_valid_pixel_pct: float = 70.0

    @field_validator("geo_timeout_seconds")
    @classmethod
    def _validate_geo_timeout(cls, value: float) -> float:
        if value < 0.2 or value > 60.0:
            raise ValueError("GEO_TIMEOUT_SECONDS must be between 0.2 and 60.0")
        return value

    @field_validator("geo_max_retries")
    @classmethod
    def _validate_geo_retries(cls, value: int) -> int:
        if value < 0 or value > 5:
            raise ValueError("GEO_MAX_RETRIES must be between 0 and 5")
        return value

    @field_validator("geo_max_cloud_cover_pct", "geo_min_valid_pixel_pct")
    @classmethod
    def _validate_geo_pct(cls, value: float) -> float:
        if value < 0.0 or value > 100.0:
            raise ValueError("Geo percentage thresholds must be between 0.0 and 100.0")
        return value

    # AgroAdvisor optional LLM explanation provider (Phase 11) — empty = deterministic rules only
    advisor_llm_api_url: str = ""
    advisor_llm_api_key: str = ""
    advisor_llm_model: str = ""
    advisor_llm_timeout_seconds: float = 8.0
    advisor_max_messages_per_session: int = 100

    @field_validator("advisor_llm_timeout_seconds")
    @classmethod
    def _validate_advisor_llm_timeout(cls, value: float) -> float:
        if value < 0.5 or value > 30.0:
            raise ValueError("ADVISOR_LLM_TIMEOUT_SECONDS must be between 0.5 and 30.0")
        return value

    @field_validator("advisor_max_messages_per_session")
    @classmethod
    def _validate_advisor_max_messages(cls, value: int) -> int:
        if value < 10 or value > 500:
            raise ValueError("ADVISOR_MAX_MESSAGES_PER_SESSION must be between 10 and 500")
        return value

    # FoodSecurity & institutional reporting (Phase 12)
    foodsecurity_k_anonymity_min_farms: int = 10
    report_presign_ttl_seconds: int = 300

    @field_validator("foodsecurity_k_anonymity_min_farms")
    @classmethod
    def _validate_k_anonymity_min(cls, value: int) -> int:
        if value < 5 or value > 1000:
            raise ValueError("FOODSECURITY_K_ANONYMITY_MIN_FARMS must be between 5 and 1000")
        return value

    @field_validator("report_presign_ttl_seconds")
    @classmethod
    def _validate_report_presign_ttl(cls, value: int) -> int:
        if value < 60 or value > 900:
            raise ValueError("REPORT_PRESIGN_TTL_SECONDS must be between 60 and 900")
        return value

    # Observability & production hardening (Phase 14)
    sentry_dsn: str = ""
    otel_exporter_otlp_endpoint: str = ""
    metrics_enabled: bool = True
    metrics_token: str = ""

    @field_validator("access_token_ttl_minutes")
    @classmethod
    def _validate_access_ttl(cls, value: int) -> int:
        if value < 5 or value > 60:
            raise ValueError("ACCESS_TOKEN_TTL_MINUTES must be between 5 and 60")
        return value

    @field_validator("refresh_token_ttl_days")
    @classmethod
    def _validate_refresh_ttl(cls, value: int) -> int:
        if value < 1 or value > 90:
            raise ValueError("REFRESH_TOKEN_TTL_DAYS must be between 1 and 90")
        return value

    @property
    def effective_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.is_production_like

    @field_validator("log_level")
    @classmethod
    def _normalize_log_level(cls, value: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = value.strip().upper()
        if upper not in allowed:
            raise ValueError(f"LOG_LEVEL must be one of {sorted(allowed)}")
        return upper

    @field_validator("s3_presign_ttl_seconds")
    @classmethod
    def _validate_presign_ttl(cls, value: int) -> int:
        if value < 60 or value > 3600:
            raise ValueError("S3_PRESIGN_TTL_SECONDS must be between 60 and 3600")
        return value

    @field_validator("max_upload_bytes")
    @classmethod
    def _validate_upload_limit(cls, value: int) -> int:
        if value < 1024 or value > 50 * 1024 * 1024:
            raise ValueError("MAX_UPLOAD_BYTES must be between 1024 and 52428800")
        return value

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production_like(self) -> bool:
        return self.geobal_env in {"staging", "production"}

    @model_validator(mode="after")
    def _enforce_security_invariants(self) -> Settings:
        origins = self.cors_origins_list
        if "*" in origins:
            raise ValueError("CORS_ORIGINS must not contain wildcard '*' when credentials are used")

        if self.cropvision_service_url != "":
            allow_loopback_http = self.geobal_env == "development"
            validate_cropvision_service_url(
                self.cropvision_service_url,
                allow_loopback_http=allow_loopback_http,
            )
            validate_cropvision_service_token(self.cropvision_service_token.get_secret_value())

        if self.storage_backend == "s3":
            if not _SAFE_S3_BUCKET_RE.match(self.s3_bucket) or ".." in self.s3_bucket:
                raise ValueError("S3_BUCKET must be a valid DNS-compatible bucket name.")
            if not self.s3_endpoint_url.lower().startswith(("https://", "http://")):
                raise ValueError("S3_ENDPOINT_URL must use https:// or http://.")
            if bool(self.s3_access_key_id) != bool(self.s3_secret_access_key):
                raise ValueError(
                    "S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY must both be set or both omitted."
                )

        if self.is_production_like:
            if self.secret_key == DEFAULT_INSECURE_SECRET or len(self.secret_key) < 32:
                raise ValueError(
                    "SECRET_KEY must be set to a strong value (>= 32 chars) in staging/production"
                )
            if "dev_only_change_me" in self.database_url:
                raise ValueError(
                    "DATABASE_URL must not use development placeholder credentials in "
                    "staging/production."
                )
            if self.storage_backend == "s3":
                if not self.s3_access_key_id or not self.s3_secret_access_key:
                    raise ValueError("S3 credentials must be provided in staging/production")
                if (
                    self.s3_access_key_id in _PLACEHOLDER_SECRETS
                    or self.s3_secret_access_key in _PLACEHOLDER_SECRETS
                ):
                    raise ValueError(
                        "S3 credentials must not use development placeholder values in "
                        "staging/production."
                    )
                if not self.s3_endpoint_url.lower().startswith("https://"):
                    raise ValueError(
                        "S3_ENDPOINT_URL must use https:// in staging/production"
                    )
                if not self.s3_verify_tls:
                    raise ValueError(
                        "S3_VERIFY_TLS cannot be disabled in staging/production"
                    )

        # Inference quota configuration invariants (OD-RP-02 / OD-RP-02.1)
        quota_values = (
            self.inference_rate_limit_user_max,
            self.inference_rate_limit_user_window_seconds,
            self.inference_rate_limit_tenant_max,
            self.inference_rate_limit_tenant_window_seconds,
        )
        if any(v is not None for v in quota_values) and not all(
            v is not None for v in quota_values
        ):
            raise ValueError(
                "INFERENCE_RATE_LIMIT_* configuration is partial; set all four quota settings "
                "or omit all."
            )
        if (
            self.inference_rate_limit_user_max is not None
            and self.inference_rate_limit_user_window_seconds is not None
            and self.inference_rate_limit_tenant_max is not None
            and self.inference_rate_limit_tenant_window_seconds is not None
            and self.inference_rate_limit_user_window_seconds
            >= self.inference_rate_limit_tenant_window_seconds
            and self.inference_rate_limit_user_max > self.inference_rate_limit_tenant_max
        ):
            raise ValueError(
                "INFERENCE_RATE_LIMIT_USER_MAX cannot exceed INFERENCE_RATE_LIMIT_TENANT_MAX "
                "when the user window is greater than or equal to the tenant window."
            )

        if self.geobal_env in {"demo", "staging", "production"}:
            if self.inference_admission_backend == "memory":
                raise ValueError(
                    "Memory-backed inference admission is prohibited outside development."
                )
            if not self.inference_quotas_configured:
                raise ValueError(
                    "INFERENCE_RATE_LIMIT_* settings must be explicitly configured in "
                    "demo, staging, and production."
                )
            if not self.redis_url.startswith(("redis://", "rediss://", "unix://")):
                raise ValueError(
                    "REDIS_URL must use redis://, rediss://, or unix:// in "
                    "demo, staging, and production."
                )

        return self

    def __repr__(self) -> str:
        return (
            f"Settings(geobal_env={self.geobal_env!r}, "
            f"service_name={self.service_name!r}, "
            f"storage_backend={self.storage_backend!r}, "
            f"inference_quotas_configured={self.inference_quotas_configured}, "
            f"secret_key='***', database_url='***', redis_url='***', "
            f"s3_access_key_id='***', s3_secret_access_key='***', "
            f"metrics_token='***', cropvision_service_token='***')"
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached process settings."""
    return Settings()
