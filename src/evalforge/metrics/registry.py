"""All available metrics. Adding a metric means adding it to this list."""

from evalforge.metrics.base import Metric
from evalforge.metrics.exact_match import ExactMatch
from evalforge.metrics.json_schema import JsonSchema
from evalforge.metrics.keyword import Keyword

_ALL: list[type[Metric]] = [ExactMatch, JsonSchema, Keyword]
METRICS: dict[str, type[Metric]] = {metric.name: metric for metric in _ALL}
