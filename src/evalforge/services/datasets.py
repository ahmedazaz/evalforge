"""Dataset use cases shared by the CLI and the API."""

import re

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from evalforge.datasets.hashing import content_hash
from evalforge.datasets.jsonl import parse_jsonl
from evalforge.errors import EvalForgeError
from evalforge.models import DatasetVersion, TestCase
from evalforge.storage.datasets import DatasetRepository

_NAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")


class InvalidDatasetNameError(EvalForgeError):
    """The dataset name is not allowed."""


class DatasetNotFoundError(EvalForgeError):
    """The dataset or version does not exist."""


class DatasetService:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def import_jsonl(self, name: str, content: bytes) -> tuple[DatasetVersion, bool]:
        """Import a dataset; return its version and whether it was created now."""
        if not _NAME_PATTERN.fullmatch(name):
            raise InvalidDatasetNameError(
                "Invalid dataset name: use 1 to 100 letters, digits, '.', '_' or '-', "
                "starting with a letter or digit."
            )
        cases = parse_jsonl(content)
        with Session(self._engine) as session, session.begin():
            return DatasetRepository(session).add_version(name, cases, content_hash(cases))

    def list_latest(self) -> list[DatasetVersion]:
        with Session(self._engine) as session:
            return DatasetRepository(session).list_latest()

    def get(self, name: str, version: int | None = None) -> tuple[DatasetVersion, list[TestCase]]:
        with Session(self._engine) as session:
            found = DatasetRepository(session).find(name, version)
        if found is None:
            wanted = f"'{name}'" if version is None else f"'{name}' version {version}"
            raise DatasetNotFoundError(f"Dataset {wanted} was not found.")
        return found
