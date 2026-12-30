from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import Engine, event, func, select
from sqlalchemy.orm import Session

from evalforge.datasets.jsonl import DatasetValidationError
from evalforge.services.datasets import (
    DatasetNotFoundError,
    DatasetService,
    InvalidDatasetNameError,
)
from evalforge.storage.tables import Base, DatasetRow

pytestmark = pytest.mark.integration

FIRST = (
    b'{"id": "b", "input": "x", "expected_output": null, "metadata": {"tag": "t"}}\n'
    b'{"id": "a", "input": {"n": [1, 2.5]}, "expected_output": {"ok": true}}\n'
    b'{"id": "c", "input": "\xd9\x85\xd8\xb1\xd8\xad\xd8\xa8\xd8\xa7"}'
)
SECOND = b'{"id": "a", "input": "changed"}'


@pytest.fixture
def service(engine: Engine) -> DatasetService:
    return DatasetService(engine)


def row_counts(engine: Engine) -> dict[str, int | None]:
    with Session(engine) as session:
        return {
            table.name: session.scalar(select(func.count()).select_from(table))
            for table in Base.metadata.sorted_tables
        }


def test_cases_are_stored_without_loss_and_in_order(service: DatasetService) -> None:
    service.import_jsonl("demo", FIRST)

    _, cases = service.get("demo")

    assert [case.id for case in cases] == ["b", "a", "c"]
    assert [case.has_expected_output for case in cases] == [True, True, False]
    assert cases[0].expected_output is None
    assert cases[0].metadata == {"tag": "t"}
    assert cases[1].input == {"n": [1, 2.5]}
    assert cases[1].expected_output == {"ok": True}
    assert cases[2].input == "مرحبا"


def test_longest_allowed_id_can_be_stored(service: DatasetService) -> None:
    # Four-byte characters give the largest possible index entry.
    case_id = "".join(chr(0x1F300 + number) for number in range(200))

    service.import_jsonl("demo", f'{{"id": "{case_id}", "input": "x"}}'.encode())

    assert service.get("demo")[1][0].id == case_id


def test_new_content_creates_a_version_and_old_content_returns_its_own(
    service: DatasetService,
) -> None:
    first, first_created = service.import_jsonl("demo", FIRST)
    second, second_created = service.import_jsonl("demo", SECOND)
    repeated, repeated_created = service.import_jsonl("demo", FIRST)

    assert (first.version, first_created) == (1, True)
    assert (second.version, second_created) == (2, True)
    assert (repeated, repeated_created) == (first, False)
    assert service.get("demo")[0] == second
    assert service.get("demo", version=1)[0] == first


def test_versions_are_counted_per_dataset(service: DatasetService) -> None:
    service.import_jsonl("one", FIRST)
    service.import_jsonl("one", SECOND)
    service.import_jsonl("two", FIRST)

    assert [(item.name, item.version) for item in service.list_latest()] == [("one", 2), ("two", 1)]


def test_invalid_file_stores_nothing(service: DatasetService, engine: Engine) -> None:
    with pytest.raises(DatasetValidationError):
        service.import_jsonl("demo", FIRST + b"\nbroken")

    assert set(row_counts(engine).values()) == {0}


def test_database_failure_during_import_stores_nothing(
    service: DatasetService, engine: Engine
) -> None:
    @event.listens_for(engine, "before_cursor_execute")
    def fail_on_cases(*args: object) -> None:
        if "INSERT INTO test_cases" in str(args[2]):
            raise RuntimeError("simulated failure")

    with pytest.raises(RuntimeError, match="simulated failure"):
        service.import_jsonl("demo", FIRST)
    event.remove(engine, "before_cursor_execute", fail_on_cases)

    assert set(row_counts(engine).values()) == {0}


def test_concurrent_imports_get_different_versions(service: DatasetService) -> None:
    files = [f'{{"id": "a", "input": "{number}"}}'.encode() for number in range(8)]

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda content: service.import_jsonl("demo", content), files))

    assert sorted(dataset.version for dataset, _ in results) == list(range(1, 9))


@pytest.mark.parametrize("name", ["", "../x", "two words", "-x", "a" * 101, "a\n"])
def test_invalid_names_are_rejected(service: DatasetService, engine: Engine, name: str) -> None:
    with pytest.raises(InvalidDatasetNameError):
        service.import_jsonl(name, FIRST)

    with Session(engine) as session:
        assert session.scalar(select(func.count(DatasetRow.id))) == 0


def test_unknown_dataset_and_version(service: DatasetService) -> None:
    with pytest.raises(DatasetNotFoundError, match="'missing' was not found"):
        service.get("missing")

    service.import_jsonl("demo", FIRST)
    with pytest.raises(DatasetNotFoundError, match="'demo' version 9 was not found"):
        service.get("demo", version=9)
