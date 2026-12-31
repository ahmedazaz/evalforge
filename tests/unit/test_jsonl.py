from pathlib import Path

import pytest

from evalforge.datasets.jsonl import DatasetValidationError, parse_jsonl

EXAMPLES = Path(__file__).parents[2] / "examples"


def problems(content: bytes | str) -> list[str]:
    data = content.encode() if isinstance(content, str) else content
    with pytest.raises(DatasetValidationError) as caught:
        parse_jsonl(data)
    return [str(issue) for issue in caught.value.issues]


def test_valid_example_is_parsed_in_order() -> None:
    cases = parse_jsonl((EXAMPLES / "support-questions.jsonl").read_bytes())

    assert [case.id for case in cases] == [
        "refund-time",
        "refund-used",
        "shipping-cost",
        "order-status",
        "greeting",
    ]
    assert cases[3].input == {"question": "Where is my order?", "order_id": 1042}
    assert not cases[4].has_expected_output


def test_invalid_example_reports_every_problem() -> None:
    assert problems((EXAMPLES / "invalid-dataset.jsonl").read_bytes()) == [
        "line 2: id: required field is missing",
        "line 3: id: duplicate id, first used on line 1",
        "line 4: expected: unknown field",
        "line 5: invalid JSON at column 27: Expecting value",
    ]


def test_blank_lines_windows_line_endings_and_bom_are_accepted() -> None:
    cases = parse_jsonl(
        b'\xef\xbb\xbf{"id": "a", "input": "x"}\r\n\r\n{"id": "b", "input": "y"}\r\n'
    )

    assert [case.id for case in cases] == ["a", "b"]


def test_blank_lines_count_towards_line_numbers() -> None:
    assert problems('\n\n{"id": "a"}') == ["line 3: input: required field is missing"]


def test_unicode_line_separator_inside_text_is_not_a_line_break() -> None:
    assert parse_jsonl('{"id": "a", "input": "x\u2028y"}'.encode())[0].input == "x\u2028y"


def test_null_expected_output_differs_from_missing() -> None:
    [case] = parse_jsonl(b'{"id": "a", "input": "x", "expected_output": null}')

    assert case.has_expected_output
    assert case.expected_output is None


@pytest.mark.parametrize("content", ["", "\n  \n"])
def test_empty_file_is_rejected(content: str) -> None:
    assert problems(content) == ["the file contains no test cases"]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("[]", "line 1: must be a JSON object"),
        (
            '{"id": "' + "a" * 201 + '", "input": "x"}',
            "line 1: id: String should have at most 200 characters",
        ),
        (
            '{"id": "a", "input": "x", "expected_output": ' + "9" * 5000 + "}",
            "line 1: contains a number that is not finite or is too large",
        ),
        ('{"id": 5, "input": "x"}', "line 1: id: Input should be a valid string"),
        ('{"id": " ", "input": "x"}', "line 1: id: must not be empty"),
        ('{"id": "a", "input": 5}', "line 1: input: must be a string or an object"),
        ('{"id": "a", "input": null}', "line 1: input: must be a string or an object"),
        (
            '{"id": "a", "input": "x", "metadata": []}',
            "line 1: metadata: Input should be a valid dictionary",
        ),
        ('{"id": "a", "id": "b", "input": "x"}', 'line 1: invalid JSON: duplicate key "id"'),
        (
            '{"id": "a", "input": "x", "expected_output": NaN}',
            "line 1: invalid JSON: NaN is not allowed",
        ),
        (
            '{"id": "a", "input": "x", "expected_output": 1e999}',
            "line 1: expected_output: contains a number that is not finite or is too large",
        ),
        ('{"id": "a", "input": "\\u0000"}', "line 1: input: contains a null character"),
        (
            '{"id": "a", "input": {"k": ["\\ud800"]}}',
            "line 1: input: contains an invalid Unicode character",
        ),
        (
            '{"id": "a", "input": {"k": ' + "[" * 150 + "]" * 150 + "}}",
            "line 1: input: nested deeper than 100 levels",
        ),
    ],
)
def test_invalid_line(line: str, expected: str) -> None:
    assert problems(line) == [expected]


def test_extreme_nesting_is_reported_not_raised() -> None:
    line = '{"id": "a", "input": {"k": ' + "[" * 200_000 + "]" * 200_000 + "}}"

    [problem] = problems(line)
    assert "nested deeper than 100 levels" in problem


def test_invalid_utf8_reports_its_line() -> None:
    assert problems(b'{"id": "a", "input": "x"}\n{"id": "\xff", "input": "y"}') == [
        "line 2: invalid UTF-8 at byte 9"
    ]
