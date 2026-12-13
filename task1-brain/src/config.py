import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = str(Path(__file__).resolve().parents[2] / ".env")


def _default_sqlite_url() -> str:
    base_dir = Path(__file__).parent.parent
    data_dir = base_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return f"sqlite+aiosqlite:///{(data_dir / 'brain.db').as_posix()}"


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DATABASE_", env_file=_ROOT_ENV, env_file_encoding="utf-8", extra="ignore"
    )

    url: str = Field(default_factory=_default_sqlite_url)


class AnthropicSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ANTHROPIC_", env_file=_ROOT_ENV, env_file_encoding="utf-8", extra="ignore"
    )

    api_key: str = Field(default="")
    base_url: str = Field(default="https://api.anthropic.com")


class GroqSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="GROQ_", env_file=_ROOT_ENV, env_file_encoding="utf-8", extra="ignore"
    )

    api_key: str = Field(default="")
    base_url: str = Field(default="https://api.groq.com/openai/v1")


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="APP_", env_file=_ROOT_ENV, env_file_encoding="utf-8", extra="ignore"
    )

    environment: str = Field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))
    brain_api_key: str = Field(default_factory=lambda: os.getenv("BRAIN_API_KEY", "dev-key"))
    require_api_key: bool = Field(default=False)
    llm_provider: str = Field(default_factory=lambda: os.getenv("LLM_PROVIDER", "auto"))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ROOT_ENV, env_file_encoding="utf-8", extra="ignore")

    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    anthropic: AnthropicSettings = Field(default_factory=AnthropicSettings)
    groq: GroqSettings = Field(default_factory=GroqSettings)
    app: AppSettings = Field(default_factory=AppSettings)

    # Project paths
    base_dir: Path = Field(default_factory=lambda: Path(__file__).parent.parent)
    prompts_dir: Path = Field(default_factory=lambda: Path(__file__).parent.parent / "prompts")
    config_dir: Path = Field(default_factory=lambda: Path(__file__).parent.parent.parent / "config")

    # Crawler settings
    crawl_concurrency: int = Field(default=2)
    crawl_rate_limit: float = Field(default=1.0)
    crawl_timeout: int = Field(default=30)
    crawl_backoff_max: int = Field(default=60)
    daily_sync_interval_hours: int = Field(default=24)

    @property
    def models(self) -> dict[str, Any]:
        models_file = self.config_dir / "models.yaml"
        if models_file.exists():
            with open(models_file, encoding="utf-8") as f:
                return dict(yaml.safe_load(f) or {})
        return {}

    @property
    def tenant(self) -> dict[str, Any]:
        tenant_file = self.config_dir / "tenant.yaml"
        if tenant_file.exists():
            with open(tenant_file, encoding="utf-8") as f:
                return dict(yaml.safe_load(f) or {})
        return {}

    @property
    def sitemap_url(self) -> str:
        return str(
            self.tenant.get(
                "sitemap_url",
                "https://support.brilliantdirectories.com/support/sitemap.xml",
            )
        )

    def get_active_provider(self) -> str:
        pref = self.app.llm_provider.lower().strip()
        if pref == "anthropic" and self.anthropic.api_key:
            return "anthropic"
        if pref == "groq" and self.groq.api_key:
            return "groq"
        if self.anthropic.api_key:
            return "anthropic"
        if self.groq.api_key:
            return "groq"
        return "offline"

    def get_model_id(self, role: str, provider: str | None = None) -> str:
        """Resolve a task1 model role ('search', 'answer', 'vision', 'extraction') to a model ID."""
        active = provider or self.get_active_provider()
        models_cfg = self.models
        assignments = models_cfg.get("task_assignments", {}).get("task1", {})
        tier = str(assignments.get(role, "standard"))
        group = "groq_models" if active == "groq" else "models"
        tier_cfg = models_cfg.get(group, {}).get(tier, {})
        default_id = "openai/gpt-oss-120b" if active == "groq" else "claude-sonnet-5-5"
        return str(tier_cfg.get("id", default_id))

    def get_model_max_tokens(self, role: str, provider: str | None = None) -> int:
        active = provider or self.get_active_provider()
        models_cfg = self.models
        assignments = models_cfg.get("task_assignments", {}).get("task1", {})
        tier = str(assignments.get(role, "standard"))
        group = "groq_models" if active == "groq" else "models"
        tier_cfg = models_cfg.get(group, {}).get(tier, {})
        return int(tier_cfg.get("max_tokens", 2048))


settings = Settings()


def get_settings() -> Settings:
    return settings
