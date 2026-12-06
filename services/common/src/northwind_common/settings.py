from pathlib import Path

from pydantic import AwareDatetime, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ServiceSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NW_", frozen=True)

    start_time: AwareDatetime
    admin_token_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    peer_token_hash: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    seed_dir: Path = Path("/seed")
    database_url: str = "sqlite:////tmp/northwind-state.db"
