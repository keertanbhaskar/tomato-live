"""Runtime configuration.

Secrets come from the environment. Development defaults are refused when
ENVIRONMENT=production so a published test secret cannot run a live deployment.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-only-change-me"
TEST_WEBHOOK_SECRET = "whsec_aiopen_r2_test"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: Literal["development", "test", "evaluation", "staging", "production"] = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://tomato:tomato@localhost:5433/tomato_live"
    database_url_sync: str = "postgresql+psycopg://tomato:tomato@localhost:5433/tomato_live"
    database_url_file: str | None = Field(default=None, repr=False, exclude=True)
    database_url_sync_file: str | None = Field(default=None, repr=False, exclude=True)

    # DB 0 is location and cache data. DB 1 is the job queue. DB 2 is task results.
    # A flush of the queue cannot wipe rider positions.
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"
    redis_url_file: str | None = Field(default=None, repr=False, exclude=True)
    celery_broker_url_file: str | None = Field(default=None, repr=False, exclude=True)
    celery_result_backend_file: str | None = Field(default=None, repr=False, exclude=True)

    jwt_secret: str = Field(default=DEV_JWT_SECRET, repr=False)
    jwt_secret_file: str | None = Field(default=None, repr=False, exclude=True)
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_access_token_minutes: int = 60

    payment_webhook_secret: str = Field(default=TEST_WEBHOOK_SECRET, repr=False)
    payment_webhook_secret_file: str | None = Field(default=None, repr=False, exclude=True)
    payment_webhook_tolerance_seconds: int = 300
    payment_provider: Literal["mock", "razorpay"] = "mock"
    razorpay_key_id: str = Field(default="", repr=False)
    razorpay_key_id_file: str | None = Field(default=None, repr=False, exclude=True)
    razorpay_key_secret: str = Field(default="", repr=False)
    razorpay_key_secret_file: str | None = Field(default=None, repr=False, exclude=True)
    razorpay_webhook_secret: str = Field(default="", repr=False)
    razorpay_webhook_secret_file: str | None = Field(default=None, repr=False, exclude=True)

    msg91_auth_key: str = Field(default="", repr=False)
    msg91_auth_key_file: str | None = Field(default=None, repr=False, exclude=True)
    msg91_template_id: str = ""
    phone_otp_send_cooldown_seconds: int = 60
    phone_otp_max_attempts: int = 5
    auth_login_limit_per_minute: int = 10
    auth_register_limit_per_hour: int = 5
    phone_otp_limit_per_hour: int = 5

    enable_eval_actors: bool = False
    cors_origins: str = "http://localhost:5173"
    allowed_hosts: str = "*"

    llm_provider: str = ""
    llm_api_key: str = Field(default="", repr=False)
    llm_model: str = ""

    rider_offline_after_seconds: int = 60
    offer_ttl_seconds: int = 30

    # 500 basis points is 5%. Delivery fee is ₹40, stored as paise.
    food_tax_basis_points: int = 500
    delivery_fee_paise: int = 4000

    # Dispatch retries wait 5s, 10s, 20s, then cap at 60s, for at most 8 attempts.
    dispatch_retry_base_seconds: int = 5
    dispatch_retry_max_seconds: int = 60
    dispatch_max_attempts: int = 8

    @model_validator(mode="before")
    @classmethod
    def load_secret_files(cls, values: object) -> object:
        if not isinstance(values, dict):
            return values
        for name in (
            "database_url",
            "database_url_sync",
            "redis_url",
            "celery_broker_url",
            "celery_result_backend",
            "jwt_secret",
            "payment_webhook_secret",
            "razorpay_key_id",
            "razorpay_key_secret",
            "razorpay_webhook_secret",
            "msg91_auth_key",
        ):
            path = values.get(f"{name}_file")
            if not path:
                continue
            try:
                values[name] = Path(path).read_text(encoding="utf-8").rstrip("\r\n")
            except OSError as exc:
                raise ValueError(f"Configured secret file for {name} could not be read") from exc
        return values

    @computed_field
    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @computed_field
    @property
    def allowed_host_list(self) -> list[str]:
        return [host.strip() for host in self.allowed_hosts.split(",") if host.strip()]

    @property
    def ai_configured(self) -> bool:
        return bool(self.llm_provider.strip() and self.llm_api_key.strip())

    @model_validator(mode="after")
    def refuse_unsafe_settings(self) -> Self:
        if self.food_tax_basis_points < 0 or self.delivery_fee_paise < 0:
            raise ValueError("Money settings cannot be negative")
        if self.offer_ttl_seconds <= 0 or self.rider_offline_after_seconds <= 0:
            raise ValueError("Timing settings must be positive")
        if self.phone_otp_send_cooldown_seconds <= 0 or self.phone_otp_max_attempts <= 0:
            raise ValueError("Phone verification limits must be positive")
        if min(
            self.auth_login_limit_per_minute,
            self.auth_register_limit_per_hour,
            self.phone_otp_limit_per_hour,
        ) <= 0:
            raise ValueError("Authentication rate limits must be positive")
        if self.environment not in {"production", "staging"}:
            if self.enable_eval_actors and self.environment != "evaluation":
                raise ValueError("ENABLE_EVAL_ACTORS is available only in the evaluation environment")
            return self
        if self.jwt_secret == DEV_JWT_SECRET or len(self.jwt_secret) < 32:
            raise ValueError(
                "JWT_SECRET must be at least 32 characters and must not be the development default"
            )
        if self.payment_webhook_secret == TEST_WEBHOOK_SECRET or len(self.payment_webhook_secret) < 32:
            raise ValueError("PAYMENT_WEBHOOK_SECRET must be a private production secret")
        if self.enable_eval_actors:
            raise ValueError("ENABLE_EVAL_ACTORS must be false in staging and production")
        if self.payment_provider != "razorpay":
            raise ValueError("PAYMENT_PROVIDER must be razorpay in staging and production")
        if not all((self.razorpay_key_id, self.razorpay_key_secret, self.razorpay_webhook_secret)):
            raise ValueError("Razorpay API and webhook secrets are required in staging and production")
        if len(self.razorpay_webhook_secret) < 32:
            raise ValueError("RAZORPAY_WEBHOOK_SECRET must be at least 32 characters")
        if self.payment_webhook_tolerance_seconds <= 0 or self.payment_webhook_tolerance_seconds > 600:
            raise ValueError("PAYMENT_WEBHOOK_TOLERANCE_SECONDS must be between 1 and 600")
        if not self.msg91_auth_key or not self.msg91_template_id:
            raise ValueError("MSG91 credentials and template are required in staging and production")
        if not self.cors_origin_list or any(not origin.startswith("https://") for origin in self.cors_origin_list):
            raise ValueError("CORS_ORIGINS must contain HTTPS origins in staging and production")
        if not self.allowed_host_list or "*" in self.allowed_host_list:
            raise ValueError("ALLOWED_HOSTS must contain explicit host names in staging and production")

        database_host = urlsplit(self.database_url).hostname
        database_sync_host = urlsplit(self.database_url_sync).hostname
        redis_urls = (
            self.redis_url,
            self.celery_broker_url,
            self.celery_result_backend,
        )
        if not database_host or database_host in {"localhost", "127.0.0.1"}:
            raise ValueError("DATABASE_URL must point to a non-local production database")
        if database_sync_host != database_host:
            raise ValueError("DATABASE_URL and DATABASE_URL_SYNC must target the same database")
        for name, url in zip(
            ("REDIS_URL", "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND"),
            redis_urls,
        ):
            parsed = urlsplit(url)
            if not parsed.hostname or parsed.hostname in {"localhost", "127.0.0.1"}:
                raise ValueError(f"{name} must point to a non-local production Redis service")
            if not parsed.password:
                raise ValueError(f"{name} must use Redis authentication in staging and production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
