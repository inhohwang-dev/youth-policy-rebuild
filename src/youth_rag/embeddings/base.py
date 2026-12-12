from abc import ABC, abstractmethod


class BaseEmbedder(ABC):
    """문서와 질문 임베딩을 나눈다(일부 모델은 질문/문서에 다른 접두어를 붙임)."""

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    @abstractmethod
    def embed_query(self, text: str) -> list[float]: ...
