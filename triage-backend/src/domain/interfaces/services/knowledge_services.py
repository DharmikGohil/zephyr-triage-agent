"""The data behind the tools. Implemented in infrastructure, served by the MCP server."""

from abc import ABC, abstractmethod

from domain.entities.evidence_entity import DocPassage, HardwareMatch, SimilarIssue
from domain.entities.issue_entity import Issue


class IIssueSearch(ABC):
    @abstractmethod
    def search(self, query: str, limit: int) -> list[SimilarIssue]: ...


class IDocSearch(ABC):
    @abstractmethod
    def search(self, query: str, limit: int) -> list[DocPassage]: ...


class IHardwareOntology(ABC):
    @abstractmethod
    def find(self, text: str) -> list[HardwareMatch]: ...


class IIssueSource(ABC):
    @abstractmethod
    async def get_issue(self, number: int) -> Issue: ...
