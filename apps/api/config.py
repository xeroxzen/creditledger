from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    database_url: str = (
        "postgresql+asyncpg://creditledger:creditledger_dev_password@localhost:5432/creditledger"
    )
    database_url_sync: str = (
        "postgresql+psycopg://creditledger:creditledger_dev_password@localhost:5432/creditledger"
    )

    phone_hash_salt: str = "change-me-in-production-creditledger-salt"
    share_token_ttl_hours: int = 72
    public_base_url: str = "http://localhost:8000"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    llm_provider: str = "mock"  # "mock" | "caimex"
    caimex_base_url: str = "https://api.caimex.ai/v1"
    caimex_api_key: str = ""
    caimex_extract_model: str = "caimex/auto"
    caimex_audio_model: str = "google/gemini-2.5-flash"
    caimex_fallback_models: str = ""
    caimex_stt_model: str = "auto-stt"

    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_whatsapp_number: str = "whatsapp:+14155238886"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def caimex_fallback_model_list(self) -> list[str]:
        return [m.strip() for m in self.caimex_fallback_models.split(",") if m.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
