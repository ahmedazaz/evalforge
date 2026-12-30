"""Give integration tests their own temporary database, never the developer's data."""

from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, make_url, text

from evalforge.config import load_settings
from evalforge.storage.database import create_database_engine

ROOT = Path(__file__).parents[2]


@pytest.fixture
def empty_database_url() -> Iterator[str]:
    configured = make_url(str(load_settings().database_url))
    name = f"evalforge_test_{uuid4().hex}"
    admin = create_database_engine(configured.render_as_string(hide_password=False))
    with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
        try:
            yield configured.set(database=name).render_as_string(hide_password=False)
        finally:
            connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
    admin.dispose()


@pytest.fixture
def alembic_config(empty_database_url: str) -> Config:
    config = Config(ROOT / "alembic.ini")
    config.attributes["database_url"] = empty_database_url
    return config


@pytest.fixture
def database_url(empty_database_url: str, alembic_config: Config) -> str:
    command.upgrade(alembic_config, "head")
    return empty_database_url


@pytest.fixture
def engine(database_url: str) -> Iterator[Engine]:
    engine = create_database_engine(database_url)
    yield engine
    engine.dispose()
