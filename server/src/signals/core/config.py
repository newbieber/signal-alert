"""환경 변수. 검증은 Pydantic v2가 한다."""

from datetime import time
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", populate_by_name=True)

    # 시세 출처. 고를 수 있는 값은 어댑터가 있는 것만 둔다 (ADR-0016). KIS 어댑터가 생기면 "kis"를 더한다.
    market_data_source: Literal["toss"] = Field(default="toss", validation_alias="SIGNAL_MARKET_DATA")
    slack_webhook_url: str = Field(validation_alias="SLACK_WEBHOOK_URL")
    tossinvest_client_id: str = Field(validation_alias="TOSSINVEST_CLIENT_ID")
    tossinvest_client_secret: str = Field(validation_alias="TOSSINVEST_CLIENT_SECRET")
    run_at: time = Field(default=time(7, 10), validation_alias="SIGNAL_RUN_AT")
    port: int = Field(default=8010, validation_alias="SIGNAL_PORT")
    database_url: str = Field(
        default="sqlite+aiosqlite:///signal.db",
        validation_alias="SIGNAL_DATABASE_URL",
    )
    symbols_file: Path = Field(default=Path("symbols.txt"), validation_alias="SIGNAL_SYMBOLS")
    google_client_id: str = Field(default="", validation_alias="GOOGLE_CLIENT_ID")
    google_client_secret: str = Field(default="", validation_alias="GOOGLE_CLIENT_SECRET")
    privacy_contact: str = Field(default="", validation_alias="SIGNAL_PRIVACY_CONTACT")


def project_root() -> Path:
    here = Path(__file__).resolve()
    for folder in here.parents:
        if (folder / "pyproject.toml").is_file() and (folder / "symbols.txt").is_file():
            return folder
    return Path.cwd()


def resolve_database_url(url: str, root: Path) -> str:
    prefix = "sqlite+aiosqlite:///"
    if not url.startswith(prefix):
        return url
    location = url[len(prefix) :]
    if location in ("", ":memory:"):
        return url
    path = Path(location)
    if not path.is_absolute():
        path = (root / path).resolve()
    return prefix + path.as_posix()


def load_settings(root: Path) -> Settings:
    env_file = root / ".env"
    settings = Settings(_env_file=env_file if env_file.is_file() else None)
    symbols = settings.symbols_file
    if not symbols.is_absolute():
        symbols = root / symbols
    return settings.model_copy(
        update={
            "symbols_file": symbols,
            "database_url": resolve_database_url(settings.database_url, root),
        }
    )
