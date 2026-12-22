from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from app.config import Settings


@lru_cache(maxsize=1)
def database_engine() -> Engine:
    return create_engine(
        Settings().database_url,
        connect_args={"connect_timeout": 2, "options": "-c statement_timeout=1500"},
        pool_size=2,
        max_overflow=0,
        pool_timeout=1,
        pool_pre_ping=True,
        hide_parameters=True,
    )
