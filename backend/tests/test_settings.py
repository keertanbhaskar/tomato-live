import pytest
from pydantic import ValidationError

from app.core.config import DEV_JWT_SECRET, TEST_WEBHOOK_SECRET, Settings


def _production(**overrides: object) -> Settings:
    values = {
        "environment": "production",
        "jwt_secret": "p" * 32,
        "payment_webhook_secret": "w" * 32,
        "payment_provider": "razorpay",
        "razorpay_key_id": "rzp_live_public",
        "razorpay_key_secret": "r" * 32,
        "razorpay_webhook_secret": "h" * 32,
        "msg91_auth_key": "m" * 32,
        "msg91_template_id": "otp-template",
        "database_url": "postgresql+asyncpg://tomato:secret@db:5432/tomato_live",
        "database_url_sync": "postgresql+psycopg://tomato:secret@db:5432/tomato_live",
        "redis_url": "redis://:secret@redis:6379/0",
        "celery_broker_url": "redis://:secret@redis:6379/1",
        "celery_result_backend": "redis://:secret@redis:6379/2",
        "cors_origins": "https://tomato.example",
        "allowed_hosts": "tomato.example,api",
        "enable_eval_actors": False,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_development_settings_keep_the_published_test_webhook_secret() -> None:
    settings = Settings(_env_file=None, environment="development")
    assert settings.payment_webhook_secret == TEST_WEBHOOK_SECRET
    assert settings.offer_ttl_seconds == 30
    assert settings.rider_offline_after_seconds == 60
    assert settings.ai_configured is False


def test_production_rejects_the_development_jwt_secret() -> None:
    with pytest.raises(ValidationError):
        _production(jwt_secret=DEV_JWT_SECRET)


def test_production_rejects_a_short_jwt_secret() -> None:
    with pytest.raises(ValidationError):
        _production(jwt_secret="short-secret")


def test_production_rejects_the_published_webhook_secret() -> None:
    with pytest.raises(ValidationError):
        _production(payment_webhook_secret=TEST_WEBHOOK_SECRET)


def test_production_rejects_mock_payments() -> None:
    with pytest.raises(ValidationError):
        _production(payment_provider="mock")


def test_production_rejects_incomplete_provider_credentials() -> None:
    with pytest.raises(ValidationError):
        _production(razorpay_key_secret="")


def test_secret_file_values_override_environment_values(tmp_path) -> None:
    secret_path = tmp_path / "jwt_secret"
    secret_path.write_text("s" * 48, encoding="utf-8")
    settings = Settings(
        _env_file=None,
        environment="development",
        jwt_secret="short-local-value",
        jwt_secret_file=str(secret_path),
    )
    assert settings.jwt_secret == "s" * 48


def test_production_rejects_evaluation_actors() -> None:
    with pytest.raises(ValidationError):
        _production(enable_eval_actors=True)


def test_cors_origins_split_on_commas() -> None:
    settings = Settings(_env_file=None, cors_origins="http://localhost:5173, http://localhost:4173")
    assert settings.cors_origin_list == ["http://localhost:5173", "http://localhost:4173"]
