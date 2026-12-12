from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from youth_rag.schema import ScoredChunk


class BaseGenerator(ABC):
    def __init__(self, prompt_path: Optional[Path] = None, **kwargs):
        self.prompt = prompt_path.read_text(encoding="utf-8") if prompt_path else ""

    @abstractmethod
    def generate(self, question: str, contexts: list[ScoredChunk]) -> str: ...
