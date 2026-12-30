# /// script
# requires-python = ">=3.13"
# dependencies = ["pyyaml>=6,<7"]
# ///
"""Convert the ai-recruiter-assistant labels to EvalForge datasets, one case per requirement.

uv run examples/ai-recruiter/build_dataset.py PATH_TO_AI_RECRUITER_ASSISTANT
"""

import csv
import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

KINDS = {"required": "R", "preferred": "P"}


def build_cases(cv: str, labels: dict[str, Any], jobs: dict[str, Any]) -> Iterator[dict[str, Any]]:
    for job, requirements in jobs.items():
        for kind, letter in KINDS.items():
            texts = [item["text"] for item in requirements if item["type"] == kind]
            labelled = labels[job].get(kind) or {}
            for number, text in enumerate(texts, 1):
                label = labelled.get(f"{letter}{number}")
                if label is None and kind == "required":
                    raise ValueError(f"{cv} {job} {letter}{number} has no label")
                yield {
                    "id": f"{cv}-{job}-{letter}{number}",
                    "input": {
                        "cv": cv,
                        "job": job,
                        "kind": kind,
                        "number": number,
                        "count": len(texts),
                    },
                    # The labels leave out a preferred item when the CV does not mention it.
                    "expected_output": label["verdict"] if label else "unknown",
                    "metadata": {"requirement": text},
                }


def main(source: Path) -> None:
    gold = source / "eval" / "gold"
    jobs = {
        path.stem: json.loads(path.read_text(encoding="utf-8"))["requirements"]
        for path in sorted((gold / "job_requirements").glob("J*.json"))
    }
    cases: dict[str, list[dict[str, Any]]] = {"dev": [], "test": []}
    with (gold / "assignment.csv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            cv = row["cv_id"]
            label_file = source / "eval" / "labels" / "claude" / f"{cv}.yaml"
            labels = yaml.safe_load(label_file.read_text(encoding="utf-8"))
            cases[row["split"]].extend(build_cases(cv, labels, jobs))
    for split, items in cases.items():
        target = Path(__file__).with_name(f"{split}.jsonl")
        lines = [json.dumps(item, ensure_ascii=False) + "\n" for item in items]
        target.write_text("".join(lines), encoding="utf-8")
        print(f"{target.name}: {len(items)} cases")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))
