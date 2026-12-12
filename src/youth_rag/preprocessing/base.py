from abc import ABC, abstractmethod

from youth_rag.registry import register
from youth_rag.schema import Document


class BasePreprocessor(ABC):
    @abstractmethod
    def process(self, docs: list[Document]) -> list[Document]: ...


@register("preprocessor", "none")
class NoPreprocessor(BasePreprocessor):
    """전처리 없음 (베이스라인 비교 기준)."""

    def process(self, docs: list[Document]) -> list[Document]:
        return docs
