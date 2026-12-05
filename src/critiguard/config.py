"""Environment-based settings. Original implementation."""
from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated settings; secrets come only from the environment or .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    google_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"  # model names change; override in .env

    @field_validator("google_api_key", mode="before")
    @classmethod
    def _blank_key_is_none(cls, value: object) -> object:
        """An empty GOOGLE_API_KEY= line means 'no key'."""
        return None if isinstance(value, str) and not value.strip() else value

    llm_timeout_s: int = 30
    llm_max_retries: int = 4
    max_input_chars: int = 2000
    rate_limit: str = "10/minute"
    offline_mode: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
