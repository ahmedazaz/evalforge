"""Check that the output contains required text and no forbidden text."""

import json
from pathlib import Path
from typing import Annotated, Any, ClassVar, Self

from pydantic import Field

from evalforge.metrics.base import MetricSettings, make_score
from evalforge.models import MetricKind, MetricScore, TargetResponse, TestCase

Keywords = list[Annotated[str, Field(min_length=1)]]


class KeywordSettings(MetricSettings):
    required: Keywords = Field(default_factory=list)
    forbidden: Keywords = Field(default_factory=list)
    ignore_case: bool = True


class Keyword:
    """Rules come from the settings plus `required_keywords` and `forbidden_keywords`
    in the metadata of each case. The value is the share of rules that are met.
    """

    name: ClassVar[str] = "keyword"
    version: ClassVar[str] = "1"
    kind: ClassVar[MetricKind] = "deterministic"

    def __init__(self, settings: KeywordSettings) -> None:
        self._settings = settings

    @classmethod
    def from_settings(cls, settings: dict[str, Any], base_dir: Path) -> Self:
        return cls(KeywordSettings.model_validate(settings))

    def snapshot(self) -> dict[str, Any]:
        return self._settings.model_dump()

    def missing_data(self, case: TestCase) -> str | None:
        for field in ("required_keywords", "forbidden_keywords"):
            words = case.metadata.get(field, [])
            if not isinstance(words, list) or not all(
                isinstance(word, str) and word for word in words
            ):
                return f"metadata.{field} as a list of non-empty strings"
        required, forbidden = self._rules(case)
        return None if required or forbidden else "keywords in its metadata or the metric settings"

    async def score(self, case: TestCase, response: TargetResponse) -> MetricScore:
        output = response.output
        text = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
        required, forbidden = self._rules(case)
        content = self._comparable(text)
        missing = [word for word in required if self._comparable(word) not in content]
        present = [word for word in forbidden if self._comparable(word) in content]

        problems = []
        if missing:
            problems.append(f"missing: {', '.join(missing)}")
        if present:
            problems.append(f"forbidden: {', '.join(present)}")
        rules = len(required) + len(forbidden)
        value = (rules - len(missing) - len(present)) / rules
        return make_score(self, value, not problems, "; ".join(problems))

    def _rules(self, case: TestCase) -> tuple[list[str], list[str]]:
        # dict.fromkeys removes duplicates and keeps the order.
        required = [*self._settings.required, *_words(case, "required_keywords")]
        forbidden = [*self._settings.forbidden, *_words(case, "forbidden_keywords")]
        return list(dict.fromkeys(required)), list(dict.fromkeys(forbidden))

    def _comparable(self, text: str) -> str:
        return text.casefold() if self._settings.ignore_case else text


def _words(case: TestCase, field: str) -> list[str]:
    words = case.metadata.get(field)
    return [str(word) for word in words] if isinstance(words, list) else []
