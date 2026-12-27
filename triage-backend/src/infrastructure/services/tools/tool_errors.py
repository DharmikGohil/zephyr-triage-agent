"""How a tool error crosses MCP: as JSON, so the caller knows whether trying again can help."""

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class ToolFailure:
    code: str
    message: str
    retryable: bool
    retry_after: float | None = None

    def to_text(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_text(cls, text: str) -> "ToolFailure":
        """MCP libraries may put words in front of the message, so read from the first brace."""
        try:
            data = json.loads(text[text.index("{") :])
            return cls(
                str(data["code"]), str(data["message"]), data["retryable"] is True,
                data.get("retry_after"),
            )  # fmt: skip
        except (ValueError, KeyError, TypeError):
            return cls("UNKNOWN", text or "The tool failed without a message.", retryable=False)
