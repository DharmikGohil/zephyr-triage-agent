from domain.errors.base_error import DomainError


class ToolUnavailableError(DomainError):
    """The tool may work if called again: a timeout, a dropped connection, a busy upstream."""

    def __init__(self, tool: str, reason: str) -> None:
        super().__init__(f"{tool} is unavailable: {reason}", "TOOL_UNAVAILABLE", {"tool": tool})


class ToolRejectedError(DomainError):
    """The tool answered and said no. Calling it again with the same input cannot help."""

    def __init__(self, tool: str, reason: str) -> None:
        super().__init__(f"{tool} rejected the call: {reason}", "TOOL_REJECTED", {"tool": tool})


class IssueNotFoundError(DomainError):
    def __init__(self, number: int) -> None:
        super().__init__(f"Issue #{number} was not found.", "ISSUE_NOT_FOUND")


class UpstreamBusyError(DomainError):
    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message, "UPSTREAM_BUSY", {"retry_after": retry_after})


class LanguageModelError(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__(message, "LANGUAGE_MODEL_FAILED")


class TriageNotFoundError(DomainError):
    def __init__(self, triage_id: str) -> None:
        super().__init__(f"Triage {triage_id} was not found.", "TRIAGE_NOT_FOUND")


class InvalidReviewError(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__(message, "INVALID_REVIEW")
