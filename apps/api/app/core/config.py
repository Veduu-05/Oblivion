from typing import Literal, Self

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: Literal["development", "test", "production"] = "production"
    database_url: str
    web_origin: str
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    mail_from: str = "OBLIVION <no-reply@oblivion.example>"
    seed_password: str = ""
    admin_email: str = ""
    client_ip_header: str = ""
    google_api_key: str = ""
    assistant_model: str = "gemini-helium"
    assistant_daily_limit: int = 500

    @field_validator("database_url")
    @classmethod
    def psycopg_driver(cls, url: str) -> str:
        """Hosts hand out plain postgres:// addresses, for which SQLAlchemy would look for another driver."""
        scheme, separator, rest = url.partition("://")
        return f"postgresql+psycopg://{rest}" if separator and scheme in ("postgres", "postgresql") else url

    @field_validator("web_origin")
    @classmethod
    def no_trailing_slash(cls, origin: str) -> str:
        return origin.rstrip("/")

    @property
    def production(self) -> bool:
        return self.environment == "production"

    @model_validator(mode="after")
    def safe_in_production(self) -> Self:
        if self.production and not (self.smtp_host and self.web_origin.startswith("https://")):
            raise ValueError("Production needs SMTP_HOST and an https WEB_ORIGIN")
        return self


settings = Settings()  # type: ignore[call-arg]  # values come from the environment
