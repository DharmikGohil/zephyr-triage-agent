"""A plain reply built only from evidence, for when there is no model draft to use."""

from domain.entities.evidence_entity import Evidence, SimilarIssue
from domain.entities.triage_entity import AreaSuggestion

UNSURE_BELOW = 0.2


def write_reply(
    areas: tuple[AreaSuggestion, ...], evidence: Evidence, duplicate: SimilarIssue | None
) -> str:
    lines = ["Thanks for the report."]
    if areas and areas[0].confidence >= UNSURE_BELOW:
        lines.append(f"This looks like it belongs to `{areas[0].area}`.")
    elif areas:
        names = " or ".join(f"`{a.area}`" for a in areas[:2])
        lines.append(f"The area is not clear from the report yet. It may be {names}.")
    if duplicate:
        lines.append(
            f"\nIt reads very like #{duplicate.number} ({duplicate.title}), which was fixed by "
            f"commit {duplicate.fix_commit[:10]}. Could you check whether your version has "
            "that commit?"
        )
    elif evidence.similar_issues:
        lines.append("\nEarlier issues that may help:")
        lines += [f"- #{s.number}: {s.title}" for s in evidence.similar_issues[:3]]
    if evidence.docs:
        lines.append("\nRelated documentation:")
        lines += [f"- {title}: {url}" for url, title in _pages(evidence)[:2]]
    if not evidence.hardware:
        lines.append("\nWhich board and Zephyr version are you using?")
    return "\n".join(lines)


def _pages(evidence: Evidence) -> list[tuple[str, str]]:
    """Several passages can come from one page; list each page once, best first."""
    return list({d.url: d.title for d in reversed(evidence.docs)}.items())[::-1]
