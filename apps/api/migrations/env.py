from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from app.config import Settings, psycopg_url
from app.polls.schema import metadata

settings = Settings()
database_url = psycopg_url(settings.migration_database_url or settings.database_url)

if context.is_offline_mode():
    context.configure(url=database_url, literal_binds=True, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(database_url, poolclass=NullPool, hide_parameters=True)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
