import json
from pathlib import Path
from typing import Any

from domain.entities.issue_entity import AreaProfile, DocPage, PastIssue
from domain.interfaces.repos.corpus_repo import ICorpusRepository


class JsonlCorpusRepository(ICorpusRepository):
    """Reads the files written by scripts/build_corpus.py."""

    def __init__(self, data_dir: Path) -> None:
        self._dir = data_dir

    def _rows(self, name: str) -> list[dict[str, Any]]:
        with (self._dir / name).open(encoding="utf-8") as file:
            return [json.loads(line) for line in file]

    def past_issues(self) -> list[PastIssue]:
        return [_past_issue(r) for r in self._rows("corpus/issues.jsonl")]

    def golden_issues(self, split: str) -> list[PastIssue]:
        return [_past_issue(r) for r in self._rows(f"golden/{split}.jsonl")]

    def doc_pages(self) -> list[DocPage]:
        return [
            DocPage(r["path"], r["title"], r["url"], r["text"], tuple(r["areas"]))
            for r in self._rows("corpus/docs.jsonl")
        ]

    def area_profiles(self) -> list[AreaProfile]:
        return [
            AreaProfile(r["label"], tuple(r["names"]), tuple(r["paths"]))
            for r in self._rows("corpus/areas.jsonl")
        ]


def _past_issue(row: dict[str, Any]) -> PastIssue:
    fix = row["fixes"][0]
    return PastIssue(
        number=row["number"],
        title=row["title"],
        areas=tuple(row["areas"]),
        platforms=tuple(row["platforms"]),
        fix_commit=fix["sha"],
        fix_subject=fix["subject"],
    )
