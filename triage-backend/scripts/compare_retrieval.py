"""Compare search methods and chunk sizes on the dev split.

A result counts as right when it belongs to an area the issue's fix touched.

    PYTHONPATH=src uv run python -m scripts.compare_retrieval --out retrieval.json
"""

import argparse
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bootstrap.env import get_settings
from domain.entities.issue_entity import PastIssue
from infrastructure.registry import InfrastructureRegistry
from infrastructure.search.hybrid_index import SearchMode
from infrastructure.search.knowledge_search import DocSearch, IssueSearch

TOP = 5
CHUNKS = ((100, 20), (200, 40), (400, 80))


def score(
    golden: list[PastIssue], search: Callable[[str], list[tuple[str, ...]]]
) -> dict[str, float]:
    """hit: any of the top five is right. mrr: how near the top the first right one is."""
    hits, reciprocal = 0, 0.0
    for issue in golden:
        truth = set(issue.areas)
        ranks = [r for r, areas in enumerate(search(issue.title), 1) if truth & set(areas)]
        hits += bool(ranks)
        reciprocal += 1 / ranks[0] if ranks else 0.0
    return {"hit_at_5": round(hits / len(golden), 4), "mrr": round(reciprocal / len(golden), 4)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    corpus = InfrastructureRegistry(get_settings().infrastructure()).corpus
    golden = corpus.golden_issues("dev")
    rows: list[dict[str, Any]] = []

    for mode in SearchMode:
        issues = IssueSearch(corpus.past_issues(), mode)
        result = score(golden, lambda q, s=issues: [i.areas for i in s.search(q, TOP)])  # type: ignore[misc]
        rows.append({"index": "issues", "method": mode.value, **result})
        print(rows[-1])
    for words, overlap in CHUNKS:
        for mode in SearchMode:
            docs = DocSearch(corpus.doc_pages(), mode, words, overlap)
            result = score(golden, lambda q, s=docs: [d.areas for d in s.search(q, TOP)])  # type: ignore[misc]
            rows.append(
                {
                    "index": "docs",
                    "method": mode.value,
                    "chunk_words": words,
                    "overlap": overlap,
                    "chunks": docs.chunk_count,
                    **result,
                }
            )
            print(rows[-1])
    if args.out:
        args.out.write_text(json.dumps({"split": "dev", "rows": rows}, indent=2) + "\n")


if __name__ == "__main__":
    main()
