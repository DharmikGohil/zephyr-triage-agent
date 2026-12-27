"""Environment configuration. The only place that reads environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from infrastructure.registry import InfrastructureConfig
from infrastructure.search.hybrid_index import SearchMode

PRODUCTION = "production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    data_dir: Path = Path("data")
    checkpoint_path: Path = Path("var/triages.sqlite")

    api_token: str = ""

    # "keyword" leaves out the documentation vectors and saves about 200 MB of memory.
    doc_search_mode: SearchMode = SearchMode.HYBRID

    # A public demo: no sign-in, no paid model, no live GitHub calls, and a cap on use.
    public_demo: bool = False

    # Leave the URL empty to run the tools inside the API process.
    mcp_url: str = ""
    mcp_token: str = ""
    mcp_host: str = "127.0.0.1"
    mcp_port: int = 8001

    github_token: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"

    @model_validator(mode="after")
    def tokens_in_production(self) -> Self:
        if self.public_demo:
            return self
        if self.app_env == PRODUCTION and not (self.api_token and self.mcp_token):
            raise ValueError("API_TOKEN and MCP_TOKEN are required in production.")
        return self

    def infrastructure(self) -> InfrastructureConfig:
        return InfrastructureConfig(
            data_dir=self.data_dir,
            doc_search_mode=self.doc_search_mode,
            github_token=self.github_token,
            # Strangers must not be able to spend the owner's credit.
            anthropic_api_key="" if self.public_demo else self.anthropic_api_key,
            anthropic_model=self.anthropic_model,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
