from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from youth_rag.metadata.filters import FilterSpec


@dataclass
class QueryConditions:
    """추출 결과. values = 필드별 값, evidence = 그 값의 근거가 된 질문 속 문구(규칙 검증용).
    user_stated = 사용자가 직접 말한 필드(대분류는 직접 말했을 때만 hard, 결정 2)."""
    values: dict[str, Any] = field(default_factory=dict)
    evidence: dict[str, str] = field(default_factory=dict)
    user_stated: set[str] = field(default_factory=set)


class BaseQueryExtractor(ABC):
    def __init__(self, prompt_path: Optional[Path] = None, **kwargs):
        self.prompt = prompt_path.read_text(encoding="utf-8") if prompt_path else ""

    @abstractmethod
    def extract(self, question: str) -> QueryConditions: ...

    @abstractmethod
    def to_filters(self, cond: QueryConditions) -> FilterSpec:
        """추출 조건 → hard/soft 필터. 근거 문구가 없는 값은 hard로 쓰지 않는다."""
