from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VOTEAX_")

    database_url: str = "postgresql+psycopg://voteax:voteax_dev@127.0.0.1:55432/voteax"
    migration_database_url: str | None = None
    revision: str = "local"
    session_secret: SecretStr | None = None
    host_secret: SecretStr | None = None
    ref_secret: SecretStr | None = None
    cleanup_secret: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("VOTEAX_CLEANUP_SECRET", "CRON_SECRET"),
    )
    allowed_origins: str = ""

    def runtime_database_url(self) -> URL:
        return psycopg_url(self.database_url)


def psycopg_url(url: str) -> URL:
    parsed = make_url(url)
    if parsed.drivername in ("postgresql", "postgres"):
        return parsed.set(drivername="postgresql+psycopg")
    return parsed
