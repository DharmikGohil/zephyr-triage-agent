from abc import ABC, abstractmethod

from domain.entities.evidence_entity import DocPassage, HardwareMatch, SimilarIssue
from domain.entities.issue_entity import Issue


class IToolGateway(ABC):
    """The agent's only way to reach data.

    Raises ToolUnavailableError once retries are used up, or ToolRejectedError straight away.
    """

    @abstractmethod
    async def get_issue(self, number: int) -> Issue: ...

    @abstractmethod
    async def search_issues(self, query: str, limit: int) -> list[SimilarIssue]: ...

    @abstractmethod
    async def search_docs(self, query: str, limit: int) -> list[DocPassage]: ...

    @abstractmethod
    async def lookup_hardware(self, text: str) -> list[HardwareMatch]: ...
