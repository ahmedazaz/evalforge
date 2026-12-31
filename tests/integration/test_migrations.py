import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from evalforge.storage.database import create_database_engine

pytestmark = pytest.mark.integration


def table_names(url: str) -> set[str]:
    engine = create_database_engine(url)
    try:
        return set(inspect(engine).get_table_names()) - {"alembic_version"}
    finally:
        engine.dispose()


def test_migrations_apply_match_the_models_and_roll_back(
    empty_database_url: str, alembic_config: Config
) -> None:
    command.upgrade(alembic_config, "head")
    assert table_names(empty_database_url) == {"datasets", "dataset_versions", "test_cases"}
    command.check(alembic_config)

    command.downgrade(alembic_config, "base")
    assert table_names(empty_database_url) == set()
