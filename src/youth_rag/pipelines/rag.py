"""질의응답: 질문 → 조건 추출 → hard filter 검색 → soft 재정렬 → 리랭크 → 답변(PDF 기준)."""

from __future__ import annotations

from youth_rag import registry
from youth_rag.config import RAGConfig
from youth_rag.metadata.filters import Condition, FilterSpec
from youth_rag.pipelines.readiness import QUERY_PARTS, PipelineNotReady, check_ready
from youth_rag.schema import Answer, ScoredChunk
from youth_rag.utils.timing import Timer


def apply_soft(chunks: list[ScoredChunk], filters: FilterSpec) -> list[ScoredChunk]:
    """soft 조건을 어긴 개수가 적은 순으로 안정 정렬(같으면 검색 점수 순서 유지). 아무것도 빼지 않는다."""
    return sorted(chunks, key=lambda c: len(filters.soft_misses(c.chunk.metadata)))


class RAGPipeline:
    def __init__(self, cfg: RAGConfig):
        problems = check_ready(cfg, QUERY_PARTS)
        if problems:
            raise PipelineNotReady(problems)
        self.cfg = cfg
        embedder = registry.build("embedder", cfg.embedder.name, cfg.embedder.params)
        store = registry.get("vectorstore", cfg.vectorstore.name).load(
            cfg.data.resolve("indexes") / cfg.index_id(), **cfg.vectorstore.params
        )
        self.retriever = registry.build(
            "retriever",
            cfg.retriever.name,
            cfg.retriever.params,
            embedder=embedder,
            vectorstore=store,
        )
        self.reranker = registry.build("reranker", cfg.reranker.name, cfg.reranker.params)
        self.generator = registry.build("generator", cfg.generator.name, cfg.generator.params)
        self.extractor = registry.build(
            "query_extractor", cfg.query_extractor.name, cfg.query_extractor.params
        )

    def _filters(self, cond) -> FilterSpec:
        spec = self.extractor.to_filters(cond)
        f = self.cfg.filters
        hard = list(spec.hard) if f.use_hard else []
        if (
            f.use_hard
            and f.version_status == "latest"
            and not any(c.field == "version_status" for c in hard)
        ):
            hard.append(Condition("version_status", "eq", "latest"))
        return FilterSpec(hard=hard, soft=list(spec.soft) if f.use_soft else [])

    def answer(self, question: str) -> Answer:
        t = Timer()
        with t.step("query_extraction"):
            cond = self.extractor.extract(question)
            filters = self._filters(cond)
        with t.step("retrieval"):
            hits = self.retriever.retrieve(question, filters)
        with t.step("soft_rerank"):
            hits = apply_soft(hits, filters)
        with t.step("rerank"):
            hits = self.reranker.rerank(question, hits)
        with t.step("generation"):
            text = self.generator.generate(question, hits)
        return Answer(
            question=question,
            text=text,
            contexts=hits,
            conditions=cond.values,
            filters=filters.to_dict(),
            timings=t.timings,
        )
