"""레지스트리: 등록·이름으로 생성·오류 메시지."""

import pytest

from youth_rag import registry
from youth_rag.chunking.base import BaseChunker
from youth_rag.config import RAGConfig
from youth_rag.pipelines import check_ready
from youth_rag.pipelines.readiness import QUERY_PARTS
from youth_rag.schema import Chunk, ScoredChunk


@pytest.fixture
def clean_kind():
    saved = dict(registry._REGISTRY["chunker"])
    yield
    registry._REGISTRY["chunker"].clear()
    registry._REGISTRY["chunker"].update(saved)


def test_register_and_build(clean_kind):
    @registry.register("chunker", "_dummy")
    class Dummy(BaseChunker):
        def split(self, docs):
            return []

    obj = registry.build("chunker", "_dummy", {"size": 100, "overlap": 10})
    assert isinstance(obj, Dummy) and obj.size == 100
    assert "_dummy" in registry.available("chunker")


def test_duplicate_rejected(clean_kind):
    @registry.register("chunker", "_dup")
    class A(BaseChunker):
        def split(self, docs):
            return []

    with pytest.raises(ValueError, match="이미 등록"):
        registry.register("chunker", "_dup")(A)


def test_unknown_kind_and_name():
    with pytest.raises(ValueError, match="알 수 없는 부품 종류"):
        registry.register("nope", "x")
    with pytest.raises(registry.ComponentNotFoundError, match="등록되지 않음"):
        registry.get("loader", "없는로더")


def test_builtin_none_components():
    registry.load_builtins()
    assert "none" in registry.available("preprocessor")
    rr = registry.build("reranker", "none", {"top_k": 2})
    hits = [ScoredChunk(Chunk(str(i), "d", "t"), 1.0 - i / 10) for i in range(5)]
    assert [h.chunk.chunk_id for h in rr.rerank("q", hits)] == ["0", "1"]


def test_check_ready_reports_unset():
    problems = check_ready(RAGConfig(name="x"), QUERY_PARTS)
    assert any("generator" in p and "정하지 않음" in p for p in problems)
    cfg = RAGConfig(name="x", generator={"name": "없는생성기"})
    assert any("등록되지 않음" in p for p in check_ready(cfg, ("generator",)))
