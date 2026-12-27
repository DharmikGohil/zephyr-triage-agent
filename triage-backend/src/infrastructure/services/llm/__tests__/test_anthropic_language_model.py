import json

import anthropic
import httpx2
import pytest

from domain.errors.triage_errors import LanguageModelError
from infrastructure.services.llm.anthropic_language_model import AnthropicLanguageModel


def model(status=200, text="{}", stop="end_turn", seen=None):
    def handler(request):
        if seen is not None:
            seen.append(json.loads(request.content))
        body = {
            "id": "m", "type": "message", "role": "assistant", "model": "x",
            "content": [{"type": "text", "text": text}], "stop_reason": stop,
            "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1},
        }  # fmt: skip
        return httpx2.Response(status, json=body)

    http = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    client = anthropic.AsyncAnthropic(api_key="k", http_client=http, max_retries=0)
    return AnthropicLanguageModel(client, "claude-test")


async def test_returns_the_object_and_sends_the_schema():
    seen = []
    answer = await model(text='{"reply": "hi"}', seen=seen).complete_json("s", "u", {"type": "x"})
    assert answer == {"reply": "hi"}
    assert seen[0]["output_config"]["format"]["schema"] == {"type": "x"}


@pytest.mark.parametrize(
    "case",
    [{"status": 500}, {"text": "not json"}, {"text": "[1]"}, {"stop": "refusal"}],
)
async def test_every_failure_becomes_one_error_type(case):
    with pytest.raises(LanguageModelError):
        await model(**case).complete_json("s", "u", {})
