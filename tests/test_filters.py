"""공통 필터 표현: hard/soft 필드 제한, 빈 값 통과, meta_conflict, soft 재정렬."""

import pytest

from youth_rag.metadata.filters import Condition, FilterSpec
from youth_rag.pipelines.rag import apply_soft
from youth_rag.schema import Chunk, ScoredChunk


def test_field_roles_enforced():
    with pytest.raises(ValueError, match="hard filter"):
        FilterSpec(hard=[Condition("age_min", "lte", 27)])  # 나이는 soft
    with pytest.raises(ValueError, match="soft filter"):
        FilterSpec(soft=[Condition("plcyNo", "eq", "1")])


def test_empty_values_pass():
    c = Condition("age_max", "gte", 27)
    assert c.match({"age_max": -1}) and c.match({"age_max": ""}) and c.match({})
    assert c.match({"age_max": 34}) and not c.match({"age_max": 24})


def test_hard_and_soft():
    spec = FilterSpec(
        hard=[Condition("version_status", "eq", "latest")],
        soft=[Condition("age_max", "gte", 27), Condition("apply_status_asof", "eq", "가능")],
    )
    assert spec.match_hard({"version_status": "latest"}) and not spec.match_hard(
        {"version_status": "past"}
    )
    assert len(spec.soft_misses({"age_max": 24, "apply_status_asof": "불확실"})) == 2
    assert (
        spec.soft_misses({"age_max": 24, "apply_status_asof": "불확실", "meta_conflict": "Y"}) == []
    )


def test_apply_soft_reorders_without_dropping():
    spec = FilterSpec(soft=[Condition("age_max", "gte", 27)])
    hits = [
        ScoredChunk(Chunk("a", "d", "", {"age_max": 24}), 0.9),
        ScoredChunk(Chunk("b", "d", "", {"age_max": 34}), 0.8),
        ScoredChunk(Chunk("c", "d", "", {"age_max": -1}), 0.7),
    ]
    assert [h.chunk.chunk_id for h in apply_soft(hits, spec)] == ["b", "c", "a"]
