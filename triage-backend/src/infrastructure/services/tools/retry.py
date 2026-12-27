import asyncio
import random
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from domain.errors.triage_errors import ToolUnavailableError
from infrastructure.utils.logger import logger


@dataclass(frozen=True)
class RetryPolicy:
    attempts: int = 3
    first_wait: float = 0.5
    max_wait: float = 8.0

    def wait_before(self, attempt: int, asked_for: float | None) -> float:
        """Doubles each time, with jitter so many clients do not return at the same moment."""
        backoff = min(self.max_wait, self.first_wait * 2.0 ** (attempt - 1))
        jittered = backoff * random.uniform(0.5, 1.0)
        return max(jittered, asked_for or 0.0)


class RetryableError(Exception):
    def __init__(self, reason: str, retry_after: float | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.retry_after = retry_after


async def with_retries[T](
    tool: str,
    call: Callable[[], Awaitable[T]],
    policy: RetryPolicy,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> T:
    """Retries RetryableError only. Any other error is an answer, and goes straight up."""
    for attempt in range(1, policy.attempts + 1):
        try:
            return await call()
        except RetryableError as failure:
            too_long = (failure.retry_after or 0.0) > policy.max_wait
            if attempt == policy.attempts or too_long:
                raise ToolUnavailableError(tool, failure.reason) from failure
            wait = policy.wait_before(attempt, failure.retry_after)
            logger.warning("%s failed (%s), retry %d in %.1fs", tool, failure.reason, attempt, wait)
            await sleep(wait)
    raise ToolUnavailableError(tool, "no attempts were allowed")
