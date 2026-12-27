"""Guards the evaluation itself: a leak or a changed baseline would make every score a lie."""

import json
from pathlib import Path

from scripts.evaluate import regressions

from domain.use_cases.evaluation.evaluate_triage_usecase import EvaluationReport
from infrastructure.repository.implementation.jsonl_corpus_repo_impl import JsonlCorpusRepository

ROOT = Path(__file__).parents[2]
CORPUS = JsonlCorpusRepository(ROOT / "data")


def test_no_test_issue_is_known_to_the_agent():
    train = CORPUS.past_issues()
    dev, test = CORPUS.golden_issues("dev"), CORPUS.golden_issues("test")
    assert max(i.number for i in train) < min(i.number for i in dev)
    assert max(i.number for i in dev) < min(i.number for i in test)


def test_every_label_exists():
    known = {p.label for p in CORPUS.area_profiles()}
    issues = [*CORPUS.past_issues(), *CORPUS.golden_issues("dev"), *CORPUS.golden_issues("test")]
    assert {a for i in issues for a in i.areas} <= known


def test_the_saved_report_matches_the_test_split():
    report = json.loads((ROOT.parent / "docs/benchmarks/triage_test.json").read_text())
    assert report["issues"] == len(CORPUS.golden_issues("test"))
    assert len(report["misses"]) == round((1 - report["top1"]) * report["issues"])


def test_a_drop_beyond_the_tolerance_is_reported():
    worse = EvaluationReport(10, 0.50, 0.70, 0.1, 0.5, {}, ())
    found = regressions(worse, {"top1": 0.60, "top3": 0.71, "docs_hit": 0.5})
    assert found == ["top1 fell from 0.600 to 0.500"]
