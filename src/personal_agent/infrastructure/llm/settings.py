from __future__ import annotations

import sys
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

INSTALLED_RESOURCE_ROOT = Path(sys.prefix) / "share" / "bandao-personal-agent"


def _find_source_project_root() -> Path:
    """Find the repository root when running from an editable checkout.

    The settings module lives several layers below ``src`` now.  Looking for
    the manifest instead of relying on a fixed parent index keeps the resource
    lookup correct after packaging or further module moves.
    """

    module_path = Path(__file__).resolve()
    for candidate in module_path.parents:
        if (candidate / "knowledge" / "manifest.json").is_file():
            return candidate
    return module_path.parents[4]


SOURCE_PROJECT_ROOT = _find_source_project_root()


def _resource_root() -> Path:
    if (SOURCE_PROJECT_ROOT / "knowledge" / "manifest.json").is_file():
        return SOURCE_PROJECT_ROOT
    return INSTALLED_RESOURCE_ROOT


RESOURCE_ROOT = _resource_root()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="PERSONAL_AGENT_",
        extra="ignore",
    )

    api_key: SecretStr | None = None
    base_url: str = "https://www.bandao-ai.com/v1"
    model: str = "gpt-5.6-sol"
    timeout_seconds: float = Field(default=120.0, gt=0, le=600)
    max_retries: int = Field(default=0, ge=0, le=5)
    max_output_tokens: int = Field(default=900, ge=100, le=4000)

    mcp_auth_token: SecretStr | None = None
    mcp_timeout_seconds: float = Field(default=45.0, gt=0, le=120)
    pending_action_ttl_seconds: int = Field(default=300, ge=60, le=900)
    max_action_confirmations_per_minute: int = Field(default=10, ge=1, le=60)

    knowledge_dir: Path = RESOURCE_ROOT / "knowledge"
    web_dir: Path = RESOURCE_ROOT / "web"
    identity_file: Path = RESOURCE_ROOT / "agent.json"
    state_db: Path = RESOURCE_ROOT / "data" / "agent.db"
    session_retention_messages: int = Field(default=40, ge=2, le=200)
    session_ttl_days: int = Field(default=30, ge=1, le=3650)
    tool_plugins: str = ""
    knowledge_candidate_k: int = Field(default=12, ge=1, le=20)
    knowledge_max_chars: int = Field(default=12000, ge=1000, le=30000)
    agent_max_rounds: int = Field(default=3, ge=1, le=4)
    agent_max_tool_calls: int = Field(default=4, ge=1, le=8)
    max_history_messages: int = Field(default=16, ge=0, le=40)
    max_requests_per_minute: int = Field(default=60, ge=1, le=1000)
    max_concurrent_requests: int = Field(default=4, ge=1, le=32)
    concurrency_wait_seconds: float = Field(default=0.25, gt=0, le=10)
    allowed_origins: str = (
        "https://showme.bandao-ai.com,http://localhost:8000,http://127.0.0.1:8000"
    )

    @property
    def api_key_value(self) -> str | None:
        if self.api_key is None:
            return None
        value = self.api_key.get_secret_value().strip()
        return value or None

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.allowed_origins.split(",") if item.strip()]

    @property
    def mcp_auth_token_value(self) -> str | None:
        if self.mcp_auth_token is None:
            return None
        value = self.mcp_auth_token.get_secret_value().strip()
        return value or None

    @property
    def mcp_enabled(self) -> bool:
        return bool(self.mcp_auth_token_value)

    @property
    def enabled_tool_plugins(self) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(item.strip() for item in self.tool_plugins.split(",") if item.strip())
        )
