"""Run migrations against the configured database."""

from alembic import context

from evalforge.config import load_settings
from evalforge.storage.database import create_database_engine
from evalforge.storage.tables import Base

if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported.")

# Tests pass their own temporary database here.
url = context.config.attributes.get("database_url") or str(load_settings().database_url)
engine = create_database_engine(url)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
