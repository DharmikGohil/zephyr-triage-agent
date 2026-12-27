"""Reads one public issue. Read-only by design: this project has no code that writes to GitHub."""

from collections.abc import Mapping

import httpx

from domain.entities.issue_entity import Issue
from domain.errors.triage_errors import IssueNotFoundError, UpstreamBusyError
from domain.interfaces.services.knowledge_services import IIssueSource

API = "https://api.github.com/repos/zephyrproject-rtos/zephyr/issues"


class GithubIssueClient(IIssueSource):
    def __init__(self, client: httpx.AsyncClient, token: str = "") -> None:
        self._client = client
        self._headers = {"Accept": "application/vnd.github+json"}
        if token:
            self._headers["Authorization"] = f"Bearer {token}"

    async def get_issue(self, number: int) -> Issue:
        try:
            response = await self._client.get(f"{API}/{number}", headers=self._headers)
        except httpx.TransportError as error:
            raise UpstreamBusyError(f"GitHub could not be reached: {error}") from error
        if response.status_code in (404, 410):
            raise IssueNotFoundError(number)
        # GitHub answers 403, not only 429, when the rate limit is used up.
        limited = response.status_code == 403 and _is_rate_limit(response.headers)
        if response.status_code == 429 or response.status_code >= 500 or limited:
            raise UpstreamBusyError(
                f"GitHub answered {response.status_code}.", _retry_after(response.headers)
            )
        response.raise_for_status()
        data = response.json()
        return Issue(data["title"], data.get("body") or "", data["number"], data["html_url"])


def _is_rate_limit(headers: Mapping[str, str]) -> bool:
    return headers.get("x-ratelimit-remaining") == "0" or "retry-after" in headers


def _retry_after(headers: Mapping[str, str]) -> float | None:
    value = headers.get("retry-after", "")
    return float(value) if value.isdigit() else None
