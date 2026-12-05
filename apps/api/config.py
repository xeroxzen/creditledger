from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    database_url: str = "postgresql+asyncpg://bhuku:bhuku_dev_password@localhost:5432/bhuku"
    database_url_sync: str = "postgresql+psycopg://bhuku:bhuku_dev_password@localhost:5432/bhuku"

    phone_hash_salt: str = "change-me-in-production-bhuku-salt"
    share_token_ttl_hours: int = 72
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    llm_provider: str = "mock"  # "mock" | "caimex"
    caimex_base_url: str = "https://api.caimex.example/v1"
    caimex_api_key: str = ""
    caimex_model: str = "caimex-chat-1"
    caimex_stt_model: str = "caimex-whisper-1"

    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_whatsapp_number: str = "whatsapp:+14155238886"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
