"""Settings read from environment variables (or a local .env file)."""
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-only-secret-change-me-0123456789abcdef"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    database_url: str = "postgresql+psycopg://airpool:airpool@localhost:5432/airpool"
    # Origins allowed to call the API from a browser (the static frontend).
    cors_origins: list[str] = ["http://localhost:8080", "http://127.0.0.1:8080"]
    # Address search: Photon, the free OpenStreetMap geocoder. The public server is shared
    # ("fair use": heavy use is throttled), so we cache results and limit requests.
    photon_base_url: str = "https://photon.komoot.io"
    geocoder_user_agent: str = "AirPoolAI/0.3 (portfolio project)"
    places_min_interval_seconds: float = 1.0  # at most 1 call per second, shared by all users
    places_cache_seconds: int = 86400
    places_user_limit_per_minute: int = 30
    # Road distances: OpenRouteService free plan (needs a free key from account.heigit.org).
    # Without a key the app uses a straight-line estimate and says so.
    ors_api_key: str | None = None
    ors_base_url: str = "https://api.heigit.org/openrouteservice"
    ors_per_minute_limit: int = 30  # the free plan allows 40 per minute
    ors_daily_limit: int = 1500  # the free plan allows about 2,000 directions per day
    road_factor: float = 1.3  # roads are longer than straight lines; used for the estimate
    # Used to sign login tokens. Anyone who knows it can forge a login.
    secret_key: str = DEV_SECRET
    access_token_minutes: int = 480

    @field_validator("ors_api_key")
    @classmethod
    def _blank_key_means_none(cls, value: str | None) -> str | None:
        return value.strip() or None if value else None

    @model_validator(mode="after")
    def _require_real_secret_in_production(self):
        if self.environment == "production" and self.secret_key == DEV_SECRET:
            raise ValueError("Set SECRET_KEY to a long random value in production")
        return self


settings = Settings()
