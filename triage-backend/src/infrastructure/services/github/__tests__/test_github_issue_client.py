import httpx
import pytest

from domain.errors.triage_errors import IssueNotFoundError, UpstreamBusyError
from infrastructure.services.github.github_issue_client import GithubIssueClient


def client(handler, token=""):
    return GithubIssueClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), token)


async def test_reads_an_issue_with_an_empty_body():
    def handler(request):
        assert request.headers["authorization"] == "Bearer t"
        return httpx.Response(200, json={"title": "T", "body": None, "number": 5, "html_url": "u"})

    issue = await client(handler, "t").get_issue(5)
    assert (issue.title, issue.body, issue.number) == ("T", "", 5)


@pytest.mark.parametrize(
    ("status", "headers", "wait"),
    [
        (503, {}, None),
        (429, {"retry-after": "7"}, 7.0),
        (403, {"x-ratelimit-remaining": "0"}, None),
    ],
)
async def test_busy_answers_may_be_retried(status, headers, wait):
    with pytest.raises(UpstreamBusyError) as error:
        await client(lambda _: httpx.Response(status, headers=headers)).get_issue(5)
    assert error.value.details == {"retry_after": wait}


async def test_a_missing_issue_is_final():
    with pytest.raises(IssueNotFoundError):
        await client(lambda _: httpx.Response(404)).get_issue(5)


async def test_a_dropped_connection_may_be_retried():
    def handler(request):
        raise httpx.ConnectError("no route")

    with pytest.raises(UpstreamBusyError):
        await client(handler).get_issue(5)
