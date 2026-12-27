"""What the tools found. Every claim in a drafted reply must trace back to one of these."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SimilarIssue:
    number: int
    title: str
    url: str
    areas: tuple[str, ...]
    fix_commit: str
    fix_subject: str
    score: float  # word overlap with the new issue, 0 to 1


@dataclass(frozen=True)
class DocPassage:
    title: str
    url: str
    text: str
    areas: tuple[str, ...]
    score: float


@dataclass(frozen=True)
class HardwareMatch:
    """A board, chip or driver named in the issue, with what the ontology knows about it."""

    name: str
    kind: str
    vendors: tuple[str, ...]
    socs: tuple[str, ...]
    labels: tuple[str, ...]


@dataclass(frozen=True)
class Evidence:
    similar_issues: tuple[SimilarIssue, ...] = ()
    docs: tuple[DocPassage, ...] = ()
    hardware: tuple[HardwareMatch, ...] = ()
    unavailable: tuple[str, ...] = ()  # sources that failed, so the reviewer knows what is missing
