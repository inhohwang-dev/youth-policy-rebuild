from abc import ABC, abstractmethod
from typing import Optional

from youth_rag.metadata.filters import FilterSpec
from youth_rag.schema import ScoredChunk


class BaseRetriever(ABC):
    """생성자에서 embedder·vectorstore 등 필요한 부품을 받는다(registry.build의 deps)."""

    def __init__(self, top_k: int, **kwargs):
        self.top_k = top_k

    @abstractmethod
    def retrieve(self, query: str, filters: Optional[FilterSpec] = None) -> list[ScoredChunk]: ...
