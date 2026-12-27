import json
from typing import Any

import anthropic

from domain.errors.triage_errors import LanguageModelError
from domain.interfaces.services.language_model import ILanguageModel

MAX_TOKENS = 2000


class AnthropicLanguageModel(ILanguageModel):
    """Claude, asked for JSON that matches a schema. The SDK retries busy and dropped requests."""

    def __init__(self, client: anthropic.AsyncAnthropic, model: str) -> None:
        self._client = client
        self.name = model

    async def complete_json(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        try:
            response = await self._client.messages.create(
                model=self.name,
                max_tokens=MAX_TOKENS,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"format": {"type": "json_schema", "schema": schema}},
            )
        except anthropic.APIError as error:
            raise LanguageModelError(f"The model request failed: {error}") from error
        if response.stop_reason != "end_turn":
            raise LanguageModelError(f"The model stopped early: {response.stop_reason}")
        text = "".join(block.text for block in response.content if block.type == "text")
        try:
            answer = json.loads(text)
        except ValueError as error:
            raise LanguageModelError("The model's answer was not JSON.") from error
        if not isinstance(answer, dict):
            raise LanguageModelError("The model's answer was not a JSON object.")
        return answer
