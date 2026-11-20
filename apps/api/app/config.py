from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VOTEAX_")

    database_url: str = "postgresql+psycopg://voteax:voteax_dev@127.0.0.1:55432/voteax"
    migration_database_url: str | None = None
    revision: str = "local"
