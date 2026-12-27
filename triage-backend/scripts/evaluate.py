"""Run the agent on issues it has never seen and write the scores.

PYTHONPATH=src uv run python -m scripts.evaluate                      # test split, no model
PYTHONPATH=src uv run python -m scripts.evaluate --model --limit 30   # with Claude
PYTHONPATH=src uv run python -m scripts.evaluate --check ../docs/benchmarks/triage_test.json
"""

import argparse
import asyncio
import json
import sys
from dataclasses import asdict, replace
from pathlib import Path

from bootstrap.container import build_classifier, build_mcp_server
from bootstrap.env import get_settings
from domain.use_cases.evaluation.evaluate_triage_usecase import (
    EvaluateTriageUseCase,
    EvaluationReport,
)
from domain.use_cases.triage.gather_evidence_usecase import GatherEvidenceUseCase
from infrastructure.registry import InfrastructureRegistry
from infrastructure.services.tools.mcp_tool_gateway import McpToolGateway

GUARDED = ("top1", "top3", "docs_hit")
TOLERANCE = 0.02  # about four issues of the test split


async def evaluate(split: str, limit: int | None, *, use_model: bool) -> EvaluationReport:
    config = get_settings().infrastructure()
    if not use_model:
        config = replace(config, anthropic_api_key="")
    registry = InfrastructureRegistry(config)
    if use_model and registry.language_model is None:
        sys.exit("--model needs ANTHROPIC_API_KEY.")
    # Through MCP, as in production, so a broken tool shows up in the score.
    tools = McpToolGateway(build_mcp_server(registry))
    use_case = EvaluateTriageUseCase(
        GatherEvidenceUseCase(tools).execute,
        build_classifier(registry),
        registry.corpus.past_issues(),
    )
    return await use_case.execute(registry.corpus.golden_issues(split)[:limit])


def regressions(report: EvaluationReport, baseline: dict[str, float]) -> list[str]:
    now = asdict(report)
    return [
        f"{name} fell from {baseline[name]:.3f} to {now[name]:.3f}"
        for name in GUARDED
        if now[name] < baseline[name] - TOLERANCE
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "test"), default="test")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--model", action="store_true", help="let Claude reorder the shortlist")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--check", type=Path, help="fail when worse than this saved report")
    args = parser.parse_args()

    report = asyncio.run(evaluate(args.split, args.limit, use_model=args.model))
    result = asdict(report)
    print(json.dumps({k: v for k, v in result.items() if k != "misses"}, indent=2))
    if args.out:
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    if args.check:
        problems = regressions(report, json.loads(args.check.read_text()))
        if problems:
            sys.exit("Regression: " + "; ".join(problems))
        print("No regression.")


if __name__ == "__main__":
    main()
