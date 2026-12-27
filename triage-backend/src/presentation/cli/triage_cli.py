"""Triage one issue in the terminal and review the draft there."""

from domain.entities.issue_entity import Issue
from domain.entities.triage_entity import ReviewAction, ReviewDecision
from domain.interfaces.dtos.triage_dto import TriageDTO
from domain.interfaces.services.triage_workflow import ITriageWorkflow
from domain.use_cases.triage.review_triage_usecase import ReviewTriageUseCase

CHOICES = {"a": ReviewAction.APPROVE, "e": ReviewAction.EDIT, "r": ReviewAction.REJECT}


def describe(triage: TriageDTO) -> str:
    lines = [f"Issue:      {triage.issue.title}", "Areas:"]
    lines += [f"  {a.confidence:>4.0%}  {a.area}  ({'; '.join(a.reasons)})" for a in triage.areas]
    lines.append(f"Platforms:  {', '.join(triage.platforms) or 'none named'}")
    lines.append(
        f"Duplicate:  {f'#{triage.duplicate_of}' if triage.duplicate_of else 'none found'}"
    )
    if triage.evidence.unavailable:
        lines.append(f"MISSING:    {', '.join(triage.evidence.unavailable)} could not be searched")
    lines += ["", f"--- draft ({triage.draft.written_by}) ---", triage.draft.body, "---"]
    return "\n".join(lines)


async def run_triage(workflow: ITriageWorkflow, issue: Issue, *, review: bool) -> None:
    triage = await workflow.start(issue)
    print(describe(triage))
    if not review:
        return
    answer = ""
    while answer not in CHOICES:
        answer = input("\n[a]pprove, [e]dit or [r]eject? ").strip().lower()[:1]
    action = CHOICES[answer]
    edited = input("New reply: ") if action is ReviewAction.EDIT else None
    decision = ReviewDecision(action, input("Your name: "), edited)
    done = await ReviewTriageUseCase(workflow).execute(triage.id, decision)
    print(f"Saved as {done.status}. Nothing was posted to GitHub.")
