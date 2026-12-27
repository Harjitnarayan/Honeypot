from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development")
    app_name: str = Field(default="TN Police Honeypot Command")
    cors_origins: str = Field(default="http://localhost:5173,http://127.0.0.1:5173")

    database_url: str = Field(
        default="postgresql+asyncpg://honeypot:change_me_strong_db_password@localhost:5432/honeypot_db"
    )
    database_sync_url: str = Field(
        default="postgresql://honeypot:change_me_strong_db_password@localhost:5432/honeypot_db"
    )
    redis_url: str = Field(default="redis://localhost:6379/0")

    jwt_secret_key: str = Field(default="")
    jwt_algorithm: str = Field(default="HS256")
    jwt_expire_minutes: int = Field(default=480)

    master_encryption_key: str = Field(default="")

    seed_admin_email: str = Field(default="")
    seed_admin_password: str = Field(default="")
    seed_admin_name: str = Field(default="Lead Investigator")

    seed_investigator_email: str = Field(default="")
    seed_investigator_password: str = Field(default="")
    seed_analyst_email: str = Field(default="")
    seed_analyst_password: str = Field(default="")
    seed_auditor_email: str = Field(default="")
    seed_auditor_password: str = Field(default="")

    # Future phase credential placeholders (checked for honest connector status)
    llm_provider: str = Field(default="gemini")
    llm_model: str = Field(default="gemini-2.5-flash")
    llm_api_key: str = Field(default="")
    ollama_base_url: str = Field(default="http://localhost:11434")
    agent_escalation_threshold: float = Field(default=0.55)
    telegram_bot_token: str = Field(default="")
    telegram_webhook_secret: str = Field(default="")
    telegram_use_polling: bool = Field(default=True)
    whatsapp_access_token: str = Field(default="")
    whatsapp_phone_number_id: str = Field(default="")
    whatsapp_business_account_id: str = Field(default="")
    whatsapp_verify_token: str = Field(default="")
    whatsapp_app_secret: str = Field(default="")
    whatsapp_api_version: str = Field(default="v21.0")
    messenger_page_access_token: str = Field(default="")
    instagram_access_token: str = Field(default="")
    x_bearer_token: str = Field(default="")

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
