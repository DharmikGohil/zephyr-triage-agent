"""Rejects a drafted reply that refers to anything the tools did not return."""

import re

from domain.entities.evidence_entity import Evidence
from domain.entities.issue_entity import Issue

ISSUE_REFERENCE = re.compile(r"#(\d+)\b")
URL = re.compile(r"https?://[^\s)>\]\"']+")
COMMIT = re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b")
MENTION = re.compile(r"(?<![\w/`])@[A-Za-z0-9-]+")


def unsupported_claims(body: str, issue: Issue, evidence: Evidence) -> list[str]:
    numbers = {str(s.number) for s in evidence.similar_issues}
    if issue.number:
        numbers.add(str(issue.number))
    urls = {s.url for s in evidence.similar_issues} | {d.url for d in evidence.docs}
    commits = [s.fix_commit for s in evidence.similar_issues]

    problems = [f"issue #{n}" for n in ISSUE_REFERENCE.findall(body) if n not in numbers]
    problems += [u for u in URL.findall(body) if u.rstrip(".,;:") not in urls]
    without_urls = URL.sub(" ", body)
    problems += [
        f"commit {c}"
        for c in COMMIT.findall(without_urls)
        if not any(known.startswith(c) for known in commits)
    ]
    # A mention notifies a real person, so the agent never writes one.
    problems += [f"mention {m}" for m in MENTION.findall(without_urls)]
    return problems
