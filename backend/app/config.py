"""Application settings, loaded from environment variables or a .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # repo root


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Apartment Activity Hub"
    environment: str = "local"
    api_prefix: str = "/api/v1"

    # SQLite by default; set DATABASE_URL=postgresql+psycopg://... for Postgres.
    database_url: str = f"sqlite:///{BASE_DIR / 'storage' / 'activity_hub.db'}"

    jwt_secret: str = "dev-only-secret-change-me-in-production-0000"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 24

    storage_dir: Path = BASE_DIR / "storage"
    max_upload_mb: int = 8

    # OCR engine: "auto" tries paddle, then tesseract, then none.
    # "none" means the caller must provide ocr_text (useful for dev/tests).
    ocr_engine: str = "auto"

    # Optional LLM (any OpenAI-compatible endpoint: OpenAI, Azure, Ollama, vLLM...).
    # With no key set, the assistant uses the deterministic intent router.
    llm_api_key: str | None = None
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 30.0

    # WhatsApp reminders. "log" = demo outbox only (nothing leaves the machine);
    # "meta" = WhatsApp Cloud API (needs an approved business number and templates).
    timezone: str = "Asia/Kolkata"  # class times are local to the society
    whatsapp_provider: str = "log"
    whatsapp_token: str | None = None
    whatsapp_phone_number_id: str | None = None
    reminder_interval_minutes: int = 15  # background reminder sweep; 0 disables
    class_reminder_lead_minutes: int = 120

    # OTP login. "log" = demo: the code is shown on screen and in the server log, nothing is sent.
    # "whatsapp" = sent with the WhatsApp Cloud API settings below (needs an approved authentication template).
    otp_provider: str = "log"
    otp_ttl_minutes: int = 5
    otp_max_attempts: int = 5
    otp_max_requests_per_10_min: int = 3

    support_email: str = "support@example.com"  # set SUPPORT_EMAIL to your real support inbox

    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    @property
    def screenshots_dir(self) -> Path:
        return self.storage_dir / "payment_screenshots"


@lru_cache
def get_settings() -> Settings:
    return Settings()
