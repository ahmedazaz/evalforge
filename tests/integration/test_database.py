import psycopg
import pytest

from evalforge.config import load_settings


@pytest.mark.integration
def test_configured_database_accepts_queries() -> None:
    url = str(load_settings().database_url)

    with psycopg.connect(url, connect_timeout=5) as connection:
        row = connection.execute("SELECT current_setting('server_version_num')::int").fetchone()

    assert row is not None
    assert row[0] >= 180000
