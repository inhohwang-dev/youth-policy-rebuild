from abc import ABC, abstractmethod

from youth_rag.schema import Chunk, Document


class BaseChunker(ABC):
    def __init__(self, size: int, overlap: int, **kwargs):
        self.size, self.overlap = size, overlap

    @abstractmethod
    def split(self, docs: list[Document]) -> list[Chunk]: ...
