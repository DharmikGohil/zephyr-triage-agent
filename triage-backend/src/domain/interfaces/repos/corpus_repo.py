from abc import ABC, abstractmethod

from domain.entities.issue_entity import AreaProfile, DocPage, PastIssue


class ICorpusRepository(ABC):
    @abstractmethod
    def past_issues(self) -> list[PastIssue]: ...

    @abstractmethod
    def golden_issues(self, split: str) -> list[PastIssue]: ...

    @abstractmethod
    def doc_pages(self) -> list[DocPage]: ...

    @abstractmethod
    def area_profiles(self) -> list[AreaProfile]: ...
