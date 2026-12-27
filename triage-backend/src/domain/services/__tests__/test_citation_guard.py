import pytest
from tests.fakes import COMMIT, PASSAGE, similar

from domain.entities.evidence_entity import Evidence
from domain.entities.issue_entity import Issue
from domain.services.citation_guard import unsupported_claims
from domain.services.reply_template import write_reply

ISSUE = Issue("can: wrong timing", number=7)
EVIDENCE = Evidence((similar(),), (PASSAGE,))


@pytest.mark.parametrize(
    "body",
    [
        "See #100, fixed by 4f04f3d979. Docs: https://docs.zephyrproject.org/latest/can.html.",
        "This is about #7 itself.",
        "Your address is user@example.com and the value is 1234567.",
    ],
)
def test_claims_from_evidence_pass(body):
    assert unsupported_claims(body, ISSUE, EVIDENCE) == []


@pytest.mark.parametrize(
    "body",
    [
        "See #999.",
        "Read https://evil.example/fix",
        "Fixed by commit deadbeef12.",
        "cc @maintainer",
    ],
)
def test_invented_references_are_caught(body):
    assert len(unsupported_claims(body, ISSUE, EVIDENCE)) == 1


def test_the_template_always_passes_its_own_guard():
    body = write_reply((), EVIDENCE, similar(score=0.9))
    assert COMMIT[:10] in body
    assert unsupported_claims(body, ISSUE, EVIDENCE) == []
