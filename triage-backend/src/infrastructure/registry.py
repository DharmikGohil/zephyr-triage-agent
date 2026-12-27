"""Infrastructure registry: builds every concrete repository and service once."""

from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import anthropic
import httpx

from domain.interfaces.repos.corpus_repo import ICorpusRepository
from domain.interfaces.services.knowledge_services import (
    IDocSearch,
    IHardwareOntology,
    IIssueSearch,
    IIssueSource,
)
from domain.interfaces.services.language_model import ILanguageModel
from infrastructure.ontology.rdf_hardware_ontology import RdfHardwareOntology
from infrastructure.repository.implementation.jsonl_corpus_repo_impl import JsonlCorpusRepository
from infrastructure.search.hybrid_index import SearchMode
from infrastructure.search.knowledge_search import DocSearch, IssueSearch
from infrastructure.services.github.github_issue_client import GithubIssueClient
from infrastructure.services.llm.anthropic_language_model import AnthropicLanguageModel


@dataclass(frozen=True)
class InfrastructureConfig:
    data_dir: Path
    github_token: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = ""


class InfrastructureRegistry:
    """Everything is built on first use: the API does not load indexes a remote server holds."""

    def __init__(self, config: InfrastructureConfig) -> None:
        self._config = config

    @cached_property
    def corpus(self) -> ICorpusRepository:
        return JsonlCorpusRepository(self._config.data_dir)

    @cached_property
    def issue_search(self) -> IIssueSearch:
        return IssueSearch(self.corpus.past_issues(), SearchMode.HYBRID)

    @cached_property
    def doc_search(self) -> IDocSearch:
        return DocSearch(self.corpus.doc_pages(), SearchMode.HYBRID)

    @cached_property
    def ontology(self) -> IHardwareOntology:
        return RdfHardwareOntology(self._config.data_dir / "ontology/zephyr.ttl")

    @cached_property
    def issue_source(self) -> IIssueSource:
        return GithubIssueClient(httpx.AsyncClient(timeout=10.0), self._config.github_token)

    @cached_property
    def language_model(self) -> ILanguageModel | None:
        if not self._config.anthropic_api_key:
            return None
        client = anthropic.AsyncAnthropic(api_key=self._config.anthropic_api_key, timeout=60.0)
        return AnthropicLanguageModel(client, self._config.anthropic_model)
