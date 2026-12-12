from abc import ABC, abstractmethod
from pathlib import Path

from youth_rag.schema import Document


class BaseLoader(ABC):
    """PDF 한 개를 쪽 단위 Document 목록으로 읽는다. 쪽 번호(page)는 1부터."""

    @abstractmethod
    def load(self, path: Path) -> list[Document]: ...
