from typing import Self

from pydantic import BaseModel, Field, model_validator

from domain.entities.triage_entity import ReviewAction


class StartTriageRequest(BaseModel):
    """Either a live issue number, or the text of an issue."""

    issue_number: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=5, max_length=300)
    body: str = Field(default="", max_length=65_536)

    @model_validator(mode="after")
    def one_source(self) -> Self:
        if (self.issue_number is None) == (self.title is None):
            raise ValueError("Send either issue_number or title, not both.")
        return self


class ReviewRequest(BaseModel):
    action: ReviewAction
    reviewer: str = Field(min_length=1, max_length=100)
    edited_body: str | None = Field(default=None, max_length=10_000)
    corrected_area: str | None = Field(default=None, pattern=r"^area: .+", max_length=100)
