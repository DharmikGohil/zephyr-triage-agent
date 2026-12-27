"""Small hand-made stand-ins, so tests need no data files, network or model."""

from domain.entities.evidence_entity import DocPassage, HardwareMatch, SimilarIssue
from domain.entities.issue_entity import AreaProfile, Issue
from domain.errors.triage_errors import (
    IssueNotFoundError,
    LanguageModelError,
    ToolUnavailableError,
    UpstreamBusyError,
)
from domain.interfaces.services.knowledge_services import (
    IDocSearch,
    IHardwareOntology,
    IIssueSearch,
    IIssueSource,
)
from domain.interfaces.services.language_model import ILanguageModel
from domain.interfaces.services.tool_gateway import IToolGateway

COMMIT = "4f04f3d9795fbca7f2057104df51b1aa0bf75913"
PROFILES = [
    AreaProfile("area: CAN", ("Drivers: CAN",), ("drivers/can/",)),
    AreaProfile("area: SPI", ("Drivers: SPI",), ("drivers/spi/",)),
    AreaProfile("area: Shell", ("Shell",), ("subsys/shell/",)),
]


def similar(number=100, title="can: wrong timing", areas=("area: CAN",), score=0.3):
    url = f"https://github.com/zephyrproject-rtos/zephyr/issues/{number}"
    return SimilarIssue(number, title, url, areas, COMMIT, "drivers: can: fix timing", score)


PASSAGE = DocPassage("CAN", "https://docs.zephyrproject.org/latest/can.html", "Text", (), 0.2)
DRIVER = HardwareMatch("spi_nrfx_spim", "Driver", (), (), ("area: SPI",))
BOARD = HardwareMatch("nrf52840dk", "Board", ("nordic",), ("nrf52840",), ("platform: nRF",))


class FakeKnowledge(IIssueSearch, IDocSearch, IHardwareOntology, IIssueSource):
    """Backs the MCP server. `busy` is how many get_issue calls fail before one works."""

    def __init__(self, busy=0, retry_after=None):
        self.busy = busy
        self.retry_after = retry_after
        self.calls = 0

    def search(self, query, limit):
        return [similar()][:limit]

    def find(self, text):
        return [BOARD] if "nrf52840dk" in text else []

    async def get_issue(self, number):
        self.calls += 1
        if self.calls <= self.busy:
            raise UpstreamBusyError("GitHub answered 503.", self.retry_after)
        if number == 404:
            raise IssueNotFoundError(number)
        return Issue("can: wrong timing", "On nrf52840dk", number, "https://example.org")


class FakeDocs(IDocSearch):
    def search(self, query, limit):
        return [PASSAGE]


class FakeTools(IToolGateway):
    def __init__(self, broken=()):
        self.broken = broken

    async def get_issue(self, number):
        return Issue("can: wrong timing", "", number)

    async def _answer(self, name, value):
        if name in self.broken:
            raise ToolUnavailableError(name, "down")
        return value

    async def search_issues(self, query, limit):
        return await self._answer("issues", [similar()])

    async def search_docs(self, query, limit):
        return await self._answer("docs", [PASSAGE])

    async def lookup_hardware(self, text):
        return await self._answer("hardware", [BOARD])


class FakeModel(ILanguageModel):
    name = "fake-model"

    def __init__(self, *answers):
        self.answers = list(answers)
        self.prompts = []

    async def complete_json(self, system, user, schema):
        self.prompts.append(user)
        answer = self.answers.pop(0)
        if answer is None:
            raise LanguageModelError("down")
        return answer
