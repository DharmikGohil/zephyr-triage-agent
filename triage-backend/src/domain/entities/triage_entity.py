from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True)
class AreaSuggestion:
    area: str
    confidence: float
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class Draft:
    body: str
    written_by: str  # "template" or the model's name


class ReviewAction(StrEnum):
    APPROVE = "approve"
    EDIT = "edit"
    REJECT = "reject"


@dataclass(frozen=True)
class ReviewDecision:
    action: ReviewAction
    reviewer: str
    edited_body: str | None = None
    corrected_area: str | None = None


class TriageStatus(StrEnum):
    AWAITING_REVIEW = "awaiting_review"
    APPROVED = "approved"
    REJECTED = "rejected"
