from abc import ABC, abstractmethod
from typing import Any


class ILanguageModel(ABC):
    """Optional. Without one the agent ranks areas by evidence and writes from a template."""

    name: str

    @abstractmethod
    async def complete_json(
        self, system: str, user: str, schema: dict[str, Any]
    ) -> dict[str, Any]: ...
