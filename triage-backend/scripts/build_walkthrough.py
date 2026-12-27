"""Record one real run, the code behind each step and every test result for the web page.

Nothing on the page is typed in by hand, so it cannot say something the code does not do.

    PYTHONPATH=src uv run python -m scripts.build_walkthrough
"""

import ast
import asyncio
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from bootstrap.container import build_classifier, build_mcp_server
from bootstrap.env import get_settings
from domain.entities.evidence_entity import Evidence
from domain.entities.issue_entity import Issue
from domain.services.area_ranker import AreaRanker
from domain.services.citation_guard import unsupported_claims
from domain.services.duplicate_policy import DUPLICATE_THRESHOLD
from domain.services.text import tokenize
from domain.use_cases.triage.draft_reply_usecase import DraftReplyUseCase
from domain.use_cases.triage.gather_evidence_usecase import (
    DOC_LIMIT,
    ISSUE_LIMIT,
    GatherEvidenceUseCase,
)
from infrastructure.registry import InfrastructureRegistry
from infrastructure.search.knowledge_search import IssueSearch, WordOverlap
from infrastructure.services.tools.mcp_tool_gateway import McpToolGateway

TITLE = "drivers: can: mcan: wrong timing on nucleo_g474re"
INVENTED = "This is the same bug as #99999, please ask @maintainer."
OUT = Path("src/presentation/web/static")
SOURCE = Path("src")
# Step name -> file and the function, method or constants shown for it.
CODE = {
    "words": ("domain/services/text.py", ["tokenize"]),
    "gather": ("domain/use_cases/triage/gather_evidence_usecase.py", ["execute"]),
    "search": ("infrastructure/search/hybrid_index.py", ["HybridIndex.search"]),
    "hardware": ("infrastructure/ontology/rdf_hardware_ontology.py", ["FACTS"]),
    "vote": ("domain/services/area_ranker.py", ["_add_votes"]),
    "duplicate": ("domain/services/duplicate_policy.py", ["DUPLICATE_THRESHOLD", "find_duplicate"]),
    "draft": ("domain/use_cases/triage/draft_reply_usecase.py", ["execute"]),
    "review": ("infrastructure/workflow/langgraph_triage_workflow.py", ["_review_node"]),
    "retry": ("infrastructure/services/tools/retry.py", ["with_retries"]),
}


def excerpt(path: str, names: list[str]) -> dict[str, Any]:
    """The lines from the first name to the last, and where they are."""
    text = (SOURCE / path).read_text()
    found: dict[str, tuple[int, int]] = {}

    def visit(body: list[ast.stmt], prefix: str = "") -> None:
        for item in body:
            if isinstance(item, ast.ClassDef):
                visit(item.body, f"{item.name}.")
            elif isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef):
                for name in (item.name, prefix + item.name):
                    found[name] = (item.lineno, item.end_lineno or item.lineno)
            elif isinstance(item, ast.Assign) and isinstance(item.targets[0], ast.Name):
                found[item.targets[0].id] = (item.lineno, item.end_lineno or item.lineno)

    visit(ast.parse(text).body)
    start, end = found[names[0]][0], found[names[-1]][1]
    lines = text.splitlines()[start - 1 : end]
    indent = min(len(x) - len(x.lstrip()) for x in lines if x.strip())
    code = "\n".join(x[indent:] for x in lines)
    return {"file": f"triage-backend/src/{path}", "start": start, "end": end, "code": code}


def excerpts() -> dict[str, dict[str, Any]]:
    return {step: excerpt(path, names) for step, (path, names) in CODE.items()}


def record_words(registry: InfrastructureRegistry) -> list[dict[str, Any]]:
    titles = [i.title for i in registry.corpus.past_issues()]
    overlap = WordOverlap(titles)
    return [
        {"word": w, "seen": overlap._seen[w], "weight": round(overlap._rarity(w), 2)}
        for w in dict.fromkeys(tokenize(TITLE))
    ]


def record_search(registry: InfrastructureRegistry) -> dict[str, Any]:
    search = registry.issue_search
    assert isinstance(search, IssueSearch)
    index = search._index
    assert index._keyword is not None
    assert index._vector is not None

    def rows(positions: list[int]) -> list[dict[str, Any]]:
        issues = [search._issues[p] for p in positions]
        return [{"number": i.number, "title": i.title, "area": i.areas[0]} for i in issues]

    return {
        "keyword": rows(index._keyword.search(TITLE, 5)),
        "vector": rows(index._vector.search(TITLE, 5)),
        "merged": rows(index.search(TITLE, 5)),
    }


def record_votes(ranker: AreaRanker, evidence: Evidence) -> list[dict[str, Any]]:
    """The same three signals as the ranker, before they are added up."""
    signals: dict[str, defaultdict[str, float]] = {}
    for name in ("votes", "words", "driver"):
        signals[name] = defaultdict(float)
    reasons: defaultdict[str, list[str]] = defaultdict(list)
    ranker._add_votes(evidence, signals["votes"], reasons)
    ranker._add_words(Issue(TITLE), signals["words"], reasons)
    ranker._add_drivers(evidence, signals["driver"], reasons)
    total = sum(sum(s.values()) for s in signals.values())
    ranked = ranker.rank(Issue(TITLE), evidence, limit=5)
    return [
        {"area": s.area, **{n: round(v[s.area] / total, 4) for n, v in signals.items()}}
        for s in ranked
    ]


async def main() -> None:
    config = get_settings().infrastructure()
    registry = InfrastructureRegistry(type(config)(data_dir=config.data_dir))
    tools = McpToolGateway(build_mcp_server(registry))
    gather = GatherEvidenceUseCase(tools)
    classify = build_classifier(registry)
    issue = Issue(TITLE)
    evidence = await gather.execute(issue)
    areas = await classify.execute(issue, evidence)
    draft = await DraftReplyUseCase(None).execute(issue, evidence, areas, None)
    closest = max(evidence.similar_issues, key=lambda s: s.score)
    hardware = evidence.hardware[0]
    walkthrough = {
        "title": TITLE,
        "words": record_words(registry),
        "calls": [
            {
                "tool": "search_issues",
                "arguments": {"query": TITLE, "limit": ISSUE_LIMIT},
                "found": len(evidence.similar_issues),
                "of": "similar bugs",
            },
            {
                "tool": "search_docs",
                "arguments": {"query": TITLE, "limit": DOC_LIMIT},
                "found": len(evidence.docs),
                "of": "documentation passages",
            },
            {
                "tool": "lookup_hardware",
                "arguments": {"text": TITLE},
                "found": len(evidence.hardware),
                "of": "board",
            },
        ],
        "search": record_search(registry),
        "hardware": {
            "name": hardware.name,
            "kind": hardware.kind,
            "socs": hardware.socs,
            "labels": hardware.labels,
        },
        "votes": record_votes(AreaRanker(registry.corpus.area_profiles()), evidence),
        "duplicate": {
            "number": closest.number,
            "title": closest.title,
            "score": closest.score,
            "threshold": DUPLICATE_THRESHOLD,
        },
        "draft": {
            "body": draft.body,
            "problems": unsupported_claims(draft.body, issue, evidence),
            "invented": INVENTED,
            "caught": unsupported_claims(INVENTED, issue, evidence),
        },
        "code": excerpts(),
    }
    write("walkthrough.json", walkthrough)

    exam = []
    for past in registry.corpus.golden_issues("test"):
        tested = Issue(past.title, number=past.number)
        guesses = await classify.execute(tested, await gather.execute(tested))
        exam.append(
            {
                "number": past.number,
                "title": past.title,
                "truth": past.areas,
                "guesses": [g.area for g in guesses],
            }
        )
    write("exam.json", exam)


def write(name: str, content: object) -> None:
    path = OUT / name
    path.write_text(json.dumps(content, ensure_ascii=False, indent=1) + "\n")
    print(f"{path}: {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    asyncio.run(main())
