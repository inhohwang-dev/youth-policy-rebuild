from abc import ABC, abstractmethod
from typing import Optional

from youth_rag.registry import register
from youth_rag.schema import ScoredChunk


class BaseReranker(ABC):
    def __init__(self, top_k: Optional[int] = None, **kwargs):
        self.top_k = top_k

    @abstractmethod
    def rerank(self, query: str, chunks: list[ScoredChunk]) -> list[ScoredChunk]: ...


@register("reranker", "none")
class NoReranker(BaseReranker):
    """재정렬 없음 (베이스라인 비교 기준)."""

    def rerank(self, query: str, chunks: list[ScoredChunk]) -> list[ScoredChunk]:
        return chunks[: self.top_k] if self.top_k else chunks
