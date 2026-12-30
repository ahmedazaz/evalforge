import pytest

from evalforge.datasets.hashing import content_hash
from evalforge.datasets.jsonl import parse_jsonl

BASE = b'{"id": "a", "input": {"x": 1, "y": 2}}\n{"id": "b", "input": "z"}'


def hash_of(content: bytes) -> str:
    return content_hash(parse_jsonl(content))


@pytest.mark.parametrize(
    "same",
    [
        b'{"input":{"y":2,"x":1},"id":"a"}\n\n{"input":"z","id":"b"}\n',
        b'{"id": "a", "input": {"x": 1, "y": 2}, "metadata": {}}\n{"id": "b", "input": "z"}',
    ],
)
def test_formatting_does_not_change_the_hash(same: bytes) -> None:
    assert hash_of(same) == hash_of(BASE)


@pytest.mark.parametrize(
    "different",
    [
        b'{"id": "b", "input": "z"}\n{"id": "a", "input": {"x": 1, "y": 2}}',
        b'{"id": "a", "input": {"x": 1, "y": 3}}\n{"id": "b", "input": "z"}',
        BASE.removesuffix(b"}") + b', "expected_output": null}',
    ],
)
def test_order_and_content_change_the_hash(different: bytes) -> None:
    assert hash_of(different) != hash_of(BASE)


def test_hash_is_stable_between_releases() -> None:
    # If this fails, unchanged datasets would be stored again as new versions.
    assert hash_of(BASE) == "166d79ed9f2ac9826d62bfae766e0b6933d3398a21a2cd573025260eff10b922"
