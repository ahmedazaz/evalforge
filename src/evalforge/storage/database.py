"""Database connections."""

from sqlalchemy import Engine, create_engine, make_url


def create_database_engine(url: str) -> Engine:
    """Create an engine that always uses the psycopg driver."""
    return create_engine(
        make_url(url).set(drivername="postgresql+psycopg"),
        connect_args={"connect_timeout": 5},
        hide_parameters=True,  # Keeps dataset content out of error messages.
    )
