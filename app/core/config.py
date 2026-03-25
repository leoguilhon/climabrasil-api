from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(default="ClimaBrasil API", alias="APP_NAME")
    app_version: str = Field(default="1.0.0", alias="APP_VERSION")
    app_description: str = (
        "API de previsão do tempo para municípios brasileiros com ingestão diária "
        "e persistência em PostgreSQL."
    )
    app_env: str = Field(default="development", alias="APP_ENV")
    debug: bool = Field(default=True, alias="DEBUG")
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/climabrasil",
        alias="DATABASE_URL",
    )
    open_meteo_base_url: str = Field(
        default="https://api.open-meteo.com/v1",
        alias="OPEN_METEO_BASE_URL",
    )
    ingestion_enabled: bool = Field(default=False, alias="INGESTION_ENABLED")
    ingestion_hour: int = Field(default=3, alias="INGESTION_HOUR")
    ingestion_minute: int = Field(default=0, alias="INGESTION_MINUTE")
    ingestion_timezone: str = Field(default="America/Sao_Paulo", alias="INGESTION_TIMEZONE")
    forecast_cleanup_enabled: bool = Field(default=False, alias="FORECAST_CLEANUP_ENABLED")
    forecast_cleanup_hour: int = Field(default=4, alias="FORECAST_CLEANUP_HOUR")
    forecast_cleanup_minute: int = Field(default=0, alias="FORECAST_CLEANUP_MINUTE")
    forecast_retention_days: int = Field(default=0, alias="FORECAST_RETENTION_DAYS")
    ingestion_days_default: int = Field(default=16, alias="INGESTION_DAYS_DEFAULT")
    ingestion_days_max: int = Field(default=16, alias="INGESTION_DAYS_MAX")
    public_forecast_days_max: int = Field(default=14, alias="PUBLIC_FORECAST_DAYS_MAX")
    ingestion_retry_attempts: int = Field(default=3, alias="INGESTION_RETRY_ATTEMPTS")
    ingestion_retry_backoff_seconds: float = Field(default=1.0, alias="INGESTION_RETRY_BACKOFF_SECONDS")
    request_timeout_seconds: float = Field(default=20.0, alias="REQUEST_TIMEOUT_SECONDS")
    request_connect_timeout_seconds: float = Field(default=5.0, alias="REQUEST_CONNECT_TIMEOUT_SECONDS")
    request_read_timeout_seconds: float = Field(default=20.0, alias="REQUEST_READ_TIMEOUT_SECONDS")
    internal_api_key: str = Field(default="", alias="INTERNAL_API_KEY")
    api_prefix: str = "/api/v1"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("debug", mode="before")
    @classmethod
    def parse_debug(cls, value):
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"1", "true", "yes", "on", "debug", "development"}:
                return True
            if normalized in {"0", "false", "no", "off", "release", "production"}:
                return False
        return value

    @field_validator(
        "ingestion_days_default",
        "ingestion_days_max",
        "public_forecast_days_max",
        "ingestion_retry_attempts",
    )
    @classmethod
    def validate_positive_ints(cls, value: int) -> int:
        if value < 1:
            raise ValueError("Os valores inteiros de ingestao devem ser maiores que zero.")
        return value

    @field_validator("forecast_retention_days")
    @classmethod
    def validate_non_negative_ints(cls, value: int) -> int:
        if value < 0:
            raise ValueError("FORECAST_RETENTION_DAYS nao pode ser negativo.")
        return value

    @field_validator(
        "ingestion_retry_backoff_seconds",
        "request_timeout_seconds",
        "request_connect_timeout_seconds",
        "request_read_timeout_seconds",
    )
    @classmethod
    def validate_positive_floats(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("Os timeouts e backoffs devem ser maiores que zero.")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
