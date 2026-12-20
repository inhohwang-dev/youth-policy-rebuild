"""벡터 DB에 상관없는 공통 필터 표현.

벡터 DB마다 필터 문법이 다르다(Chroma는 `$and`·`$in`, FAISS는 필터 기능 없음 등).
파이프라인은 FilterSpec만 만들고, 각 vectorstore 구현체가 자기 문법으로 바꾼다(BaseVectorStore.translate_filter).
→ 벡터 DB를 바꿔도 필터 코드가 깨지지 않는다.

hard/soft 구분 (docs/METADATA_SCHEMA.md 4장)
- hard: 조건에 안 맞으면 검색 전에 뺀다. PDF와 충돌할 여지가 없는 값만.
- soft: 빼지 않고 재정렬 단계에서 점수를 조정한다. 애매하거나 PDF와 다를 수 있는 값.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

HARD_FIELDS = frozenset({"plcyNo", "lclsfNm", "scope", "version", "version_status"})
SOFT_FIELDS = frozenset(
    {
        "mclsfNm",
        "doc_role",
        "apply_status_asof",
        "aplyPrdSeCd",
        "age_min",
        "age_max",
        "meta_conflict",
    }
)

Op = Literal["eq", "ne", "in", "gte", "lte"]


@dataclass(frozen=True)
class Condition:
    field: str
    op: Op
    value: Any

    def match(self, meta: dict[str, Any]) -> bool:
        """메타데이터 한 건이 조건에 맞는지. 빈 값(None, "", -1)은 '제한 없음'으로 보고 통과."""
        v = meta.get(self.field)
        if v in (None, "", -1):
            return True
        if self.op == "eq":
            return v == self.value
        if self.op == "ne":
            return v != self.value
        if self.op == "in":
            return v in self.value
        if self.op == "gte":
            return v >= self.value
        if self.op == "lte":
            return v <= self.value
        raise ValueError(self.op)


@dataclass
class FilterSpec:
    hard: list[Condition] = field(default_factory=list)
    soft: list[Condition] = field(default_factory=list)

    def __post_init__(self) -> None:
        bad_h = [c.field for c in self.hard if c.field not in HARD_FIELDS]
        bad_s = [c.field for c in self.soft if c.field not in SOFT_FIELDS]
        if bad_h:
            raise ValueError(
                f"hard filter에 쓸 수 없는 필드: {bad_h} (가능: {sorted(HARD_FIELDS)})"
            )
        if bad_s:
            raise ValueError(
                f"soft filter에 쓸 수 없는 필드: {bad_s} (가능: {sorted(SOFT_FIELDS)})"
            )

    def match_hard(self, meta: dict[str, Any]) -> bool:
        return all(c.match(meta) for c in self.hard)

    def soft_misses(self, meta: dict[str, Any]) -> list[Condition]:
        """맞지 않는 soft 조건 목록. meta_conflict=Y면 감점 없이 통과(결정 4·10)."""
        if meta.get("meta_conflict") == "Y":
            return []
        return [c for c in self.soft if not c.match(meta)]

    def to_dict(self) -> dict[str, Any]:
        return {"hard": [vars(c) for c in self.hard], "soft": [vars(c) for c in self.soft]}
