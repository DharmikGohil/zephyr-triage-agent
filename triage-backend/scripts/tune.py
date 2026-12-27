"""Choose the ranking weights on the dev split. The test split is never read here.

PYTHONPATH=src uv run python -m scripts.tune
"""

import asyncio
from itertools import product

from bootstrap.container import build_mcp_server
from bootstrap.env import get_settings
from domain.entities.issue_entity import Issue
from domain.services.area_ranker import AreaRanker, RankingWeights
from domain.use_cases.triage.gather_evidence_usecase import GatherEvidenceUseCase
from infrastructure.registry import InfrastructureRegistry
from infrastructure.services.tools.mcp_tool_gateway import McpToolGateway


async def main() -> None:
    registry = InfrastructureRegistry(get_settings().infrastructure())
    gather = GatherEvidenceUseCase(McpToolGateway(build_mcp_server(registry)))
    golden = registry.corpus.golden_issues("dev")
    issues = [Issue(title=g.title, number=g.number) for g in golden]
    evidence = [await gather.execute(issue) for issue in issues]
    profiles = registry.corpus.area_profiles()

    results = []
    for words, driver, neighbours in product((0.0, 0.5, 1, 1.5, 2), (0.0, 0.5, 1), (5, 10, 20, 30)):
        weights = RankingWeights(1.0, words, driver, neighbours)
        ranker = AreaRanker(profiles, weights)
        top1 = top3 = 0
        for past, issue, found in zip(golden, issues, evidence, strict=True):
            ranked = [s.area for s in ranker.rank(issue, found, 3)]
            top1 += bool(ranked) and ranked[0] in past.areas
            top3 += bool(set(ranked) & set(past.areas))
        results.append((top1 / len(golden), top3 / len(golden), weights))
    results.sort(key=lambda r: (-(r[0] + r[1]), r[2].neighbours))
    for top1, top3, weights in results[:12]:
        print(f"top1={top1:.3f} top3={top3:.3f} {weights}")


if __name__ == "__main__":
    asyncio.run(main())
