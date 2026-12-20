from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from youth_rag.metadata.filters import FilterSpec
from youth_rag.schema import Chunk, ScoredChunk


class BaseVectorStore(ABC):
    @abstractmethod
    def add(self, chunks: list[Chunk], vectors: list[list[float]]) -> None: ...

    @abstractmethod
    def search(
        self, vector: list[float], top_k: int, filters: FilterSpec | None = None
    ) -> list[ScoredChunk]:
        """hard filter만 적용한다. soft filter는 retriever/재정렬 단계에서."""

    @abstractmethod
    def translate_filter(self, filters: FilterSpec) -> Any:
        """공통 FilterSpec → 이 DB의 필터 문법. 필터를 지원하지 않는 DB는 검색 후 걸러내는 방식으로 구현."""

    @abstractmethod
    def save(self, path: Path) -> None: ...

    @classmethod
    @abstractmethod
    def load(cls, path: Path, **kwargs) -> "BaseVectorStore": ...

    @abstractmethod
    def count(self) -> int: ...
