"""Application settings, read from environment variables."""

from pydantic import PostgresDsn, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from evalforge.errors import EvalForgeError

ENV_PREFIX = "EVALFORGE_"


class ConfigurationError(EvalForgeError):
    """Settings are missing or invalid."""


class Settings(BaseSettings):
    """Values come from the environment first, then from a local `.env` file."""

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=".env",
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: PostgresDsn


def load_settings() -> Settings:
    """Load settings, or raise an error that names each variable to fix.

    Rejected values are left out of the message because they may contain passwords.
    """
    try:
        return Settings()
    except ValidationError as error:
        problems = "\n".join(
            f"- {ENV_PREFIX}{'.'.join(str(part) for part in item['loc']).upper()}: {item['msg']}"
            for item in error.errors(include_input=False, include_url=False)
        )
        # `from None` keeps the original error, and any secret in it, out of tracebacks.
        raise ConfigurationError(
            f"Invalid configuration:\n{problems}\nSee .env.example for the expected values."
        ) from None
