from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "GitHub Repo Explorer"
    github_token: str | None = None
    redis_url: str = "redis://localhost:6379/0"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "gemma4:26b"
    cache_ttl_seconds: int = 60 * 60 * 24
    max_files_to_fetch: int = 35
    max_tree_items: int = 450

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
