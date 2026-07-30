from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Prefer backend/.env; also accept repo-root .env when cwd is backend/
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Default is a Neon-style placeholder. Set real DATABASE_URL in .env
    # (Docker local Postgres is optional — see docs/NEON-SETUP.md).
    database_url: str = (
        "postgresql+psycopg://USER:PASSWORD@ep-xxxx.region.aws.neon.tech/neondb?sslmode=require"
    )
    jwt_secret: str = "dev-change-me-local-only"
    jwt_algorithm: str = "HS256"
    ticket_hmac_secret: str = "dev-ticket-hmac-change-me"
    razorpay_key_id: str = "rzp_test_xxxxx"
    razorpay_key_secret: str = "replace_me"
    razorpay_webhook_secret: str = "replace_me"
    admin_api_key: str = "dev-admin-key"
    google_routes_api_key: str = ""
    # google = try Routes API first; internal = skip Google (use Neon graph only)
    planner_engine: str = "google"
    # Max route changes for internal DB fallback (Google primary when key works)
    planner_max_transfers: int = 4
    boarding_radius_meters: float = 200.0
    ticket_valid_hours: int = 4
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174,"
        "http://localhost:3000,http://127.0.0.1:3000"
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
