import pytest

from domain.errors.triage_errors import ToolUnavailableError
from infrastructure.services.tools.retry import RetryableError, RetryPolicy, with_retries
from infrastructure.services.tools.tool_errors import ToolFailure


class Recorder:
    def __init__(self, failures, retry_after=None):
        self.failures, self.retry_after = failures, retry_after
        self.calls, self.waits = 0, []

    async def call(self):
        self.calls += 1
        if self.calls <= self.failures:
            raise RetryableError("busy", self.retry_after)
        return "ok"

    async def sleep(self, seconds):
        self.waits.append(seconds)


async def test_waits_longer_each_time_then_succeeds():
    r = Recorder(failures=2)
    policy = RetryPolicy(attempts=3, first_wait=1.0)
    assert await with_retries("t", r.call, policy, r.sleep) == "ok"
    assert 0.5 <= r.waits[0] <= 1.0 <= r.waits[1] <= 2.0


async def test_gives_up_after_the_last_attempt_without_waiting_again():
    r = Recorder(failures=9)
    with pytest.raises(ToolUnavailableError):
        await with_retries("t", r.call, RetryPolicy(attempts=3), r.sleep)
    assert (r.calls, len(r.waits)) == (3, 2)


async def test_waits_as_long_as_the_server_asks():
    r = Recorder(failures=1, retry_after=6.0)
    await with_retries("t", r.call, RetryPolicy(), r.sleep)
    assert r.waits == [6.0]


async def test_does_not_wait_for_a_server_that_asks_for_too_long():
    r = Recorder(failures=1, retry_after=3600.0)
    with pytest.raises(ToolUnavailableError):
        await with_retries("t", r.call, RetryPolicy(), r.sleep)
    assert r.calls == 1


async def test_other_errors_are_not_retried():
    calls = []

    async def broken():
        calls.append(1)
        raise ValueError("bug")

    with pytest.raises(ValueError, match="bug"):
        await with_retries("t", broken, RetryPolicy())
    assert len(calls) == 1


def test_a_failure_survives_the_trip_as_text():
    failure = ToolFailure("UPSTREAM_BUSY", "try later", True, 3.0)
    assert ToolFailure.from_text("Error executing tool x: " + failure.to_text()) == failure
    assert ToolFailure.from_text("plain words").retryable is False
